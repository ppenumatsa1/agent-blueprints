import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
INFRA = ROOT / "infra"


def build_template():
    az = shutil.which("az")
    if not az:
        raise AssertionError("Azure CLI is required for Bicep compilation.")
    result = subprocess.run(
        [az, "bicep", "build", "--file", str(INFRA / "main.bicep"), "--stdout"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout)


def resources(template):
    collection = template.get("resources", {})
    items = collection.values() if isinstance(collection, dict) else collection
    for resource in items:
        yield resource
        properties = resource.get("properties")
        nested = properties.get("template") if isinstance(properties, dict) else None
        if nested:
            yield from resources(nested)


def environment_names(environment):
    if isinstance(environment, list):
        return {
            item["name"]
            for item in environment
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        }
    if isinstance(environment, str):
        return set(re.findall(r"createObject\('name', '([^']+)'", environment))
    raise AssertionError(f"Unexpected Container App environment shape: {type(environment)}")


class InfrastructureContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template = build_template()
        cls.resources = list(resources(cls.template))
        cls.serialized = json.dumps(cls.template)

    def of_type(self, resource_type):
        return [
            resource for resource in self.resources if resource.get("type") == resource_type
        ]

    def test_public_topology_has_no_private_network_resources(self):
        source = "\n".join(
            path.read_text(encoding="utf-8")
            for path in INFRA.rglob("*.bicep")
        )
        for marker in (
            "Microsoft.Network/privateEndpoints",
            "Microsoft.Network/privateDnsZones",
            "Microsoft.Network/virtualNetworks",
            "delegatedSubnetResourceId",
            "privateDnsZoneArmResourceId",
        ):
            self.assertNotIn(marker, source)

    def test_foundry_model_is_explicit_and_local_auth_is_disabled(self):
        accounts = self.of_type("Microsoft.CognitiveServices/accounts")
        self.assertEqual(len(accounts), 1)
        account = accounts[0]
        self.assertEqual(account["kind"], "AIServices")
        self.assertTrue(account["properties"]["disableLocalAuth"])
        self.assertEqual(account["properties"]["publicNetworkAccess"], "Enabled")

        deployments = self.of_type("Microsoft.CognitiveServices/accounts/deployments")
        self.assertEqual(len(deployments), 1)
        model = deployments[0]["properties"]["model"]
        self.assertEqual(model["format"], "[parameters('modelFormat')]")
        self.assertEqual(model["name"], "[parameters('modelName')]")
        self.assertEqual(model["version"], "[parameters('modelVersion')]")
        self.assertEqual(deployments[0]["sku"]["name"], "[parameters('modelSkuName')]")
        self.assertEqual(deployments[0]["sku"]["capacity"], "[parameters('modelCapacity')]")

    def test_foundry_trace_ingestion_uses_project_managed_identity(self):
        connections = self.of_type(
            "Microsoft.CognitiveServices/accounts/projects/connections"
        )
        application_insights = next(
            connection
            for connection in connections
            if connection["properties"]["category"] == "AppInsights"
        )
        properties = application_insights["properties"]
        self.assertEqual(properties["authType"], "ProjectManagedIdentity")
        self.assertEqual(properties["category"], "AppInsights")
        self.assertFalse(properties["isSharedToAll"])
        self.assertNotIn("credentials", properties)
        self.assertEqual(
            properties["metadata"]["ApplicationInsightsConnectionString"],
            "[parameters('applicationInsightsConnectionString')]",
        )

        deployment = next(
            resource
            for resource in self.of_type("Microsoft.Resources/deployments")
            if resource["name"] == "foundry-project-telemetry-role"
        )
        parameters = deployment["properties"]["parameters"]
        self.assertEqual(
            parameters["applicationInsightsName"]["value"],
            "[reference('observability').outputs.applicationInsightsName.value]",
        )
        self.assertEqual(
            parameters["principalId"]["value"],
            "[reference('foundry').outputs.projectPrincipalId.value]",
        )
        self.assertEqual(parameters["principalType"]["value"], "ServicePrincipal")
        self.assertEqual(
            parameters["assignmentSeed"]["value"],
            "foundry-project-monitoring-metrics-publisher",
        )
        self.assertIn(
            "3913510d-42f4-4e42-8a64-420c390055eb",
            parameters["roleDefinitionId"]["value"],
        )
        assignment = next(
            resource
            for resource in resources(deployment["properties"]["template"])
            if resource["type"] == "Microsoft.Authorization/roleAssignments"
        )
        self.assertEqual(
            assignment["scope"],
            "[resourceId('Microsoft.Insights/components', "
            "parameters('applicationInsightsName'))]",
        )

    def test_postgres_is_entra_only_public_and_tls_enforced(self):
        source = (INFRA / "modules" / "postgres.bicep").read_text(encoding="utf-8")
        servers = self.of_type("Microsoft.DBforPostgreSQL/flexibleServers")
        self.assertEqual(len(servers), 1)
        properties = servers[0]["properties"]
        self.assertEqual(properties["authConfig"]["activeDirectoryAuth"], "Enabled")
        self.assertEqual(properties["authConfig"]["passwordAuth"], "Disabled")
        self.assertEqual(properties["network"]["publicNetworkAccess"], "Enabled")
        self.assertNotIn("administratorLogin", self.serialized)
        self.assertNotIn("administratorLoginPassword", self.serialized)

        configurations = self.of_type(
            "Microsoft.DBforPostgreSQL/flexibleServers/configurations"
        )
        values = {resource["name"]: resource["properties"]["value"] for resource in configurations}
        self.assertTrue(
            any("require_secure_transport" in name and value == "ON" for name, value in values.items())
        )
        self.assertTrue(
            any("ssl_min_protocol_version" in name and value == "TLSv1.2" for name, value in values.items())
        )
        self.assertIn("dependsOn: [\n    administrator\n  ]", source)
        self.assertIn("dependsOn: [\n    requireTls\n  ]", source)
        self.assertIn("dependsOn: [\n    minimumTls\n  ]", source)

    def test_container_apps_are_tls_only_bounded_and_api_authenticated(self):
        environments = self.of_type("Microsoft.App/managedEnvironments")
        self.assertEqual(len(environments), 1)
        self.assertEqual(environments[0]["properties"]["publicNetworkAccess"], "Enabled")
        self.assertFalse(environments[0]["properties"]["zoneRedundant"])

        apps = self.of_type("Microsoft.App/containerApps")
        self.assertEqual(len(apps), 2)
        for app in apps:
            ingress = app["properties"]["configuration"]["ingress"]
            self.assertTrue(ingress["external"])
            self.assertFalse(ingress["allowInsecure"])
            scale = app["properties"]["template"]["scale"]
            self.assertEqual(scale["minReplicas"], "[parameters('minReplicas')]")
            self.assertEqual(scale["maxReplicas"], "[parameters('maxReplicas')]")

        api_app = next(
            app
            for app in apps
            if app["properties"]["template"]["containers"][0]["name"] == "api"
        )
        api_environment = environment_names(
            api_app["properties"]["template"]["containers"][0]["env"]
        )
        for name in (
            "APPLICATIONINSIGHTS_AUTHENTICATION_STRING",
            "APPLICATIONINSIGHTS_CONNECTION_STRING",
            "API_MANAGED_IDENTITY_CLIENT_ID",
            "AZURE_AI_MODEL_DEPLOYMENT_NAME",
            "AZURE_AI_PROJECT_ENDPOINT",
            "AZURE_CLIENT_ID",
            "CORS_ORIGINS",
            "DATABASE_AUTH_MODE",
            "DATABASE_CONNECTION_MAX_LIFETIME_SECONDS",
            "DATABASE_MANAGED_IDENTITY_CLIENT_ID",
            "DATABASE_POOL_MAX_SIZE",
            "DATABASE_POOL_MIN_SIZE",
            "DATABASE_POOL_TIMEOUT_SECONDS",
            "DATABASE_TLS_MODE",
            "DATABASE_URL",
            "ENTRA_API_CLIENT_ID",
            "ENTRA_TENANT_ID",
            "HOSTED_WORKFLOW_ENDPOINT",
            "HOSTED_WORKFLOW_SCOPE",
            "PGSSLROOTCERT",
            "TELEMETRY_MODE",
            "WORKFLOW_HOST",
        ):
            self.assertIn(name, api_environment)
        self.assertNotIn("BLUEPRINT_APPLICATION", api_environment)
        self.assertNotIn("CHECKPOINT_ROOT", api_environment)
        self.assertNotIn("SSL_CERT_FILE", api_environment)
        api_environment_expression = api_app["properties"]["template"]["containers"][0][
            "env"
        ]
        self.assertIn("'WORKFLOW_HOST', 'value', 'hosted'", api_environment_expression)
        self.assertIn("'PGSSLROOTCERT', 'value', 'system'", api_environment_expression)
        self.assertIn("sslrootcert=system", api_environment_expression)
        self.assertNotIn("'WORKFLOW_HOST', 'value', 'local'", api_environment_expression)

        auth = self.of_type("Microsoft.App/containerApps/authConfigs")
        self.assertEqual(len(auth), 1)
        properties = auth[0]["properties"]
        self.assertTrue(properties["platform"]["enabled"])
        self.assertTrue(properties["httpSettings"]["requireHttps"])
        self.assertEqual(
            properties["globalValidation"]["unauthenticatedClientAction"], "Return401"
        )
        self.assertEqual(properties["globalValidation"]["excludedPaths"], ["/healthz"])
        self.assertIn(
            "[parameters('apiEntraAppIdUri')]",
            properties["identityProviders"]["azureActiveDirectory"]["validation"][
                "allowedAudiences"
            ],
        )

    def test_registry_key_vault_and_outputs_do_not_enable_secret_bypass(self):
        registries = [
            resource
            for resource in self.of_type("Microsoft.ContainerRegistry/registries")
            if isinstance(resource.get("properties"), dict)
        ]
        self.assertEqual(len(registries), 1)
        properties = registries[0]["properties"]
        self.assertEqual(properties["adminUserEnabled"], "[parameters('acrAdminUserEnabled')]")
        self.assertEqual(
            properties["anonymousPullEnabled"], "[parameters('anonymousPullEnabled')]"
        )
        registry_source = (INFRA / "modules" / "registry.bicep").read_text(
            encoding="utf-8"
        )
        self.assertIn("acrAdminUserEnabled: false", registry_source)
        self.assertIn("anonymousPullEnabled: false", registry_source)

        vaults = [
            resource
            for resource in self.of_type("Microsoft.KeyVault/vaults")
            if isinstance(resource.get("properties"), dict)
            and "enableRbacAuthorization" in resource["properties"]
        ]
        self.assertEqual(len(vaults), 1)
        vault = vaults[0]["properties"]
        self.assertTrue(vault["enableRbacAuthorization"])
        self.assertTrue(vault["enablePurgeProtection"])

        outputs = json.dumps(self.template.get("outputs", {})).casefold()
        self.assertNotIn("listkeys", outputs)
        self.assertNotIn("connectionstring", outputs)
        self.assertNotIn("password", outputs)
        self.assertNotIn("eed3b665-ab3a-47b6-8f48-c9382fb1dad6", self.serialized)
        self.assertNotIn("53ca6127-db72-4b80-b1b0-d745d6d5456d", self.serialized)

    def test_azd_configuration_is_infrastructure_only(self):
        text = (ROOT / "azure.yaml").read_text(encoding="utf-8")
        self.assertNotRegex(text, r"(?m)^services:")
        self.assertNotIn("blueprints/maf/workflow", text)
        self.assertIn(
            "deployment/azure/preflight.ps1 -DeploymentMode Azd -FromAzdEnvironment",
            text,
        )

    def test_operations_fail_closed_and_teardown_is_explicit(self):
        scripts = {
            path.name: path.read_text(encoding="utf-8")
            for path in (ROOT / "deployment" / "azure").glob("*")
            if path.is_file()
        }
        combined = "\n".join(scripts.values())
        self.assertNotIn("az account set", combined)
        self.assertIn(
            "Azure CLI and azd account or tenant differ", scripts["preflight.py"]
        )
        self.assertIn('"auth", "token", "--no-prompt"', scripts["preflight.py"])
        self.assertIn('azd_claims.get("tid"', scripts["preflight.py"])
        self.assertIn('"azure-cli"', scripts["preflight.py"])
        self.assertIn("azd mode must stop", scripts["preflight.py"])
        self.assertIn('("agentsV2", "responses")', scripts["preflight.py"])
        self.assertIn("firewall-rule delete", scripts["configure-postgres.ps1"])
        self.assertIn("--server-name $postgresName", scripts["configure-postgres.ps1"])
        self.assertNotIn("--rule-name", scripts["configure-postgres.ps1"])
        self.assertIn(
            "container-apps-$($address.Replace('.', '-'))",
            scripts["configure-postgres.ps1"],
        )
        self.assertIn(
            "$existingRule.startIpAddress -ceq $address",
            scripts["configure-postgres.ps1"],
        )
        self.assertIn("--server-name $ServerName", scripts["common.ps1"])
        self.assertNotIn("--rule-name", scripts["common.ps1"])
        self.assertIn("az containerapp show", scripts["configure-postgres.ps1"])
        self.assertIn(
            "pgaadauth_create_principal_with_oid",
            scripts["configure-postgres.ps1"],
        )
        self.assertIn("deployment-operator", scripts["common.ps1"])
        self.assertIn("configure-entra.ps1", scripts["deploy.ps1"])
        self.assertIn("[switch]$SkipPostgresConfiguration", scripts["deploy.ps1"])
        self.assertIn(
            "if (-not $SkipPostgresConfiguration)",
            scripts["deploy.ps1"],
        )
        self.assertRegex(
            scripts["deploy.ps1"],
            r"\[Parameter\(Mandatory\)\]\s*\[string\]\$WorkingRoot",
        )
        self.assertIn(
            "WorkingRoot must be outside the blueprint repository.",
            scripts["deploy.ps1"],
        )
        preflight = re.search(
            r'& "\$PSScriptRoot\\preflight\.ps1"(?P<arguments>.*?)\n\s*\$entraJson',
            scripts["deploy.ps1"],
            re.DOTALL,
        )
        self.assertIsNotNone(preflight)
        self.assertNotIn("-OperatorObjectId", preflight.group("arguments"))
        self.assertIn(
            "scripts\\instantiate_maf.py --profile order-resolution",
            scripts["deploy.ps1"],
        )
        self.assertIn("Assert-GeneratedOrderResolutionProject", scripts["deploy.ps1"])
        self.assertIn("publish_order_resolution_hosted.py", combined)
        self.assertIn("az deployment sub create", scripts["deploy.ps1"])
        self.assertIn("$name.ToUpperInvariant()", scripts["deploy.ps1"])
        self.assertIn("az acr build", scripts["deploy.ps1"])
        self.assertEqual(scripts["deploy.ps1"].count("--no-logs"), 2)
        self.assertIn("function Invoke-AzureCliDirect", scripts["deploy.ps1"])
        self.assertIn("-IBm azure.cli @Arguments", scripts["deploy.ps1"])
        self.assertEqual(
            scripts["deploy.ps1"].count("Invoke-AzureCliDirect -Arguments"),
            2,
        )
        self.assertIn(
            "function Get-ContainerAppDeploymentImages",
            scripts["deploy.ps1"],
        )
        self.assertIn(
            "Existing $service application has immutable revisions but its deployment template is the placeholder image.",
            scripts["deploy.ps1"],
        )
        self.assertIn(
            "Existing $service application image must use an immutable sha256 digest.",
            scripts["deploy.ps1"],
        )
        self.assertIn("apiImage = @{ value = $deploymentImages.api }", scripts["deploy.ps1"])
        self.assertIn("webImage = @{ value = $deploymentImages.web }", scripts["deploy.ps1"])
        container_apps = (ROOT / "infra" / "modules" / "container-apps.bicep").read_text(
            encoding="utf-8"
        )
        self.assertIn("param apiImage string", container_apps)
        self.assertIn("param webImage string", container_apps)
        self.assertNotIn(
            "param apiImage string = 'mcr.microsoft.com/azuredocs/containerapps-helloworld:latest'",
            container_apps,
        )
        self.assertNotIn(
            "param webImage string = 'mcr.microsoft.com/azuredocs/containerapps-helloworld:latest'",
            container_apps,
        )
        self.assertIn(
            "networkRuleSetDefaultAction: 'Allow'",
            (ROOT / "infra" / "modules" / "registry.bicep").read_text(
                encoding="utf-8"
            ),
        )
        self.assertIn("--file Dockerfile", scripts["deploy.ps1"])
        self.assertNotIn(".azure-api.Dockerfile", scripts["deploy.ps1"])
        self.assertIn(
            "Assert-GeneratedApiImageContext",
            scripts["deploy.ps1"],
        )
        self.assertIn(
            "PythonPackageIndex must be a credentialless HTTPS package index URL.",
            scripts["test-generated-api-image.ps1"],
        )
        self.assertIn("docker run", scripts["test-generated-api-image.ps1"])
        self.assertIn(
            "smoke-generated-api-image.py",
            scripts["test-generated-api-image.ps1"],
        )
        self.assertIn("runpy.run_path", scripts["test-generated-api-image.ps1"])
        self.assertIn("'WORKFLOW_HOST=hosted'", scripts["deploy.ps1"])
        self.assertIn(
            "eed3b665-ab3a-47b6-8f48-c9382fb1dad6",
            scripts["deploy.ps1"],
        )
        self.assertIn(
            "3913510d-42f4-4e42-8a64-420c390055eb",
            scripts["deploy.ps1"],
        )
        self.assertIn("--scope $applicationInsightsResourceId", scripts["deploy.ps1"])
        self.assertIn("publishRecord.identity_principal_id", scripts["deploy.ps1"])
        self.assertIn("publishRecord.identity_client_id", scripts["deploy.ps1"])
        self.assertIn("publishRecord.provisioning_status", scripts["deploy.ps1"])
        self.assertNotIn("publishRecord.principal_id", scripts["deploy.ps1"])
        self.assertIn(
            '"AZURE_HOSTED_AGENT_PROVISIONING_STATUS"',
            scripts["health-check.py"],
        )
        self.assertIn(
            'environment.get("DATABASE_AUTH_MODE") != "managed-identity"',
            scripts["health-check.py"],
        )
        self.assertIn(
            'request_status(f"https://{api[\'fqdn\']}/healthz", {204})',
            scripts["health-check.py"],
        )
        self.assertIn(
            'request_status(f"https://{api[\'fqdn\']}/api/cases", {401})',
            scripts["health-check.py"],
        )
        self.assertNotIn("{200, 204}", scripts["health-check.py"])
        self.assertNotIn("{401, 403}", scripts["health-check.py"])
        self.assertIn("Assert-PublicIpv4 -Address $address", scripts["configure-postgres.ps1"])
        self.assertNotIn("hosted-agent-", scripts["configure-postgres.ps1"])
        self.assertNotIn("AdditionalPrincipal", scripts["configure-postgres.ps1"])
        self.assertEqual(
            scripts["configure-postgres.ps1"].count(
                "pgaadauth_create_principal_with_oid"
            ),
            1,
        )
        self.assertNotIn("AZURE_HOSTED_DATABASE_URL", scripts["deploy.ps1"])
        self.assertIn("Hosted.Workflow.Invoke", scripts["configure-entra.ps1"])
        self.assertIn("appRoleAssignments", scripts["configure-entra.ps1"])
        self.assertIn("-Encoding utf8NoBOM", scripts["configure-entra.ps1"])
        self.assertIn('$bodyArgument = "@$bodyPath"', scripts["configure-entra.ps1"])
        self.assertIn(
            "Remove-Item -LiteralPath $bodyPath",
            scripts["configure-entra.ps1"],
        )
        self.assertIn(
            "Microsoft Graph did not publish the configured delegated scopes.",
            scripts["configure-entra.ps1"],
        )
        self.assertIn(
            "API bootstrap service principal must not hold the hosted-service role.",
            scripts["configure-entra.ps1"],
        )
        self.assertIn("sslrootcert=system", combined)
        self.assertIn("PostgreSQL client 17 or later", scripts["common.ps1"])
        self.assertIn("${database}?sslmode=verify-full", scripts["migrate.ps1"])
        self.assertIn("import certifi; print(certifi.where())", scripts["migrate.ps1"])
        self.assertIn(
            "$env:DATABASE_TLS_ROOT_CERT = $databaseTlsRootCert",
            scripts["migrate.ps1"],
        )
        self.assertIn(
            "test -r /etc/ssl/certs/ca-certificates.crt",
            scripts["deploy.ps1"],
        )
        self.assertNotIn("SSL_CERT_FILE=", scripts["deploy.ps1"])
        self.assertIn("proxy_pass http://api:8000;", scripts["deploy.ps1"])
        self.assertIn("proxy_ssl_server_name on;", scripts["deploy.ps1"])
        self.assertNotIn("blueprints\\maf\\workflow", scripts["deploy.ps1"])
        self.assertNotIn("CHECKPOINT_ROOT", scripts["deploy.ps1"])
        self.assertNotIn("BLUEPRINT_APPLICATION", scripts["deploy.ps1"])
        self.assertIn("Remove-PostgresOperatorFirewallRule", scripts["migrate.ps1"])
        self.assertIn(
            "Remove-PostgresOperatorFirewallRule", scripts["configure-postgres.ps1"]
        )
        self.assertNotIn("0.0.0.0", combined)
        self.assertNotIn("sslmode=require", combined)
        self.assertIn("sslmode=verify-full", combined)
        self.assertIn("DESTRUCTIVE", scripts["teardown.ps1"])
        self.assertIn("DESTRUCTIVE", scripts["teardown-entra.ps1"])
        self.assertIn("workflow.approve", scripts["configure-entra.ps1"])
        self.assertIn("Workflow.Approver", scripts["configure-entra.ps1"])
        self.assertNotIn("password", scripts["configure-entra.ps1"].casefold())
        self.assertIn("ConfirmEnvironmentName", scripts["teardown.ps1"])
        self.assertIn("azd down", scripts["teardown.ps1"])
        self.assertIn("az group delete", scripts["teardown.ps1"])

    def test_hosted_publication_is_restart_safe_and_staged(self):
        deploy = (ROOT / "deployment" / "azure" / "deploy.ps1").read_text(
            encoding="utf-8"
        )
        self.assertIn("--require-active", deploy)
        pending_publish = deploy.index("-Record (Invoke-HostedPublisher)")
        bootstrap_api = deploy.index("Generated API bootstrap deployment failed.")
        bootstrap_identity = deploy.index(
            "HOSTED_SERVICE_PRINCIPAL_ID=$($entra.apiServicePrincipalObjectId)"
        )
        hosted_grant = deploy.index(
            "-HostedServicePrincipalObjectId $pendingPublishRecord.identity_principal_id"
        )
        monitoring_grant = deploy.index(
            "--assignee-object-id $pendingPublishRecord.identity_principal_id"
        )
        scope_verification = deploy.index("verify_hosted_agent_scope.py")
        role_assignment = deploy.index("az role assignment create")
        active_publish = deploy.index(
            "-Record (Invoke-HostedPublisher -RequireActive)"
        )
        self.assertLess(bootstrap_api, pending_publish)
        self.assertLess(bootstrap_identity, pending_publish)
        self.assertLess(pending_publish, hosted_grant)
        self.assertLess(pending_publish, monitoring_grant)
        self.assertLess(monitoring_grant, active_publish)
        self.assertLess(hosted_grant, active_publish)
        self.assertLess(scope_verification, role_assignment)
        self.assertIn("-ExpectedIdentity $pendingPublishRecord", deploy)
        self.assertEqual(deploy.count("'--publish'"), 1)
        self.assertEqual(deploy.count("function Invoke-HostedPublisher"), 1)
        publisher_environment = deploy[
            deploy.index("$env:FOUNDRY_PROJECT_ENDPOINT"):pending_publish
        ]
        self.assertIn("ORDER_RESOLUTION_API_ENDPOINT", publisher_environment)
        self.assertIn("ORDER_RESOLUTION_API_SCOPE", publisher_environment)
        self.assertIn(
            "$env:APPLICATIONINSIGHTS_CONNECTION_STRING",
            publisher_environment,
        )
        self.assertIn("$env:SOURCE_REVISION = $sourceRevision", publisher_environment)
        self.assertIn(
            "$env:DEPLOYMENT_REVISION = $sourceRevision",
            publisher_environment,
        )
        self.assertIn("HOSTED_AGENT_VERSION=$($publishRecord.agent_version)", deploy)
        self.assertIn("AZURE_HOSTED_APPINSIGHTS_ROLE_ASSIGNMENT_ID", deploy)
        container_apps = (
            ROOT / "infra" / "modules" / "container-apps.bicep"
        ).read_text(encoding="utf-8")
        self.assertIn("name: 'HOSTED_AGENT_VERSION'", container_apps)
        self.assertIn("properties.ConnectionString", deploy)
        self.assertIn("APPLICATIONINSIGHTS_RESOURCE_ID", deploy)
        self.assertNotIn("[System.IO.Path]::GetTempPath()", deploy)
        self.assertNotIn("'.azure\\deployment-work'", deploy)
        self.assertIn("WorkingRoot must be outside the blueprint repository.", deploy)
        self.assertNotIn("$env:DATABASE_URL =", publisher_environment)
        self.assertNotIn("$env:DATABASE_AUTH_MODE =", publisher_environment)
        self.assertNotIn("$env:PGSSLROOTCERT =", publisher_environment)
        self.assertIn("StartsWith('DATABASE_')", deploy)
        self.assertIn("/api/internal/hosted/v1", deploy)
        self.assertIn("HOSTED_SERVICE_APP_ROLE=Hosted.Workflow.Invoke", deploy)
        self.assertIn(
            "backend\\app\\api\\routes\\hosted_service.py",
            (ROOT / "deployment" / "azure" / "common.ps1").read_text(
                encoding="utf-8"
            ),
        )
        self.assertIn(
            "hosted-agent\\src\\order_resolution_hosted\\bridge.py",
            (ROOT / "deployment" / "azure" / "common.ps1").read_text(
                encoding="utf-8"
            ),
        )
        self.assertIn("build_workflow_host", deploy)
        common = (ROOT / "deployment" / "azure" / "common.ps1").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "'hosted-agent\\src\\order_resolution_hosted'",
            common,
        )
        self.assertIn(
            "'backend\\order_resolution_hosted\\client.py'",
            common,
        )
        self.assertIn(
            "'backend\\order_resolution_hosted\\credentials.py'",
            common,
        )
        self.assertIn(
            "$targetPackage = Join-Path $backend 'order_resolution_hosted'",
            common,
        )
        self.assertIn(
            "Generated backend bridge source is not byte-identical",
            common,
        )
        self.assertIn(
            "The API bridge depends on the full hosted runtime",
            common,
        )
        self.assertIn(
            "The API bridge sends caller-selected Foundry identity or session metadata.",
            common,
        )
        self.assertIn(r"\bagent_session_id\b", common)
        self.assertIn('"caller_id"', common)
        self.assertIn(r'"actor(?:\.|_)subject"', common)
        self.assertIn(
            "SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt",
            common,
        )
        self.assertIn(
            "Generated backend Dockerfile does not contain the canonical bridge contract.",
            common,
        )
        smoke = (
            ROOT / "deployment" / "azure" / "smoke-generated-api-image.py"
        ).read_text(encoding="utf-8")
        self.assertIn("create_app(", smoke)
        self.assertIn("order_resolution_hosted.bridge", smoke)
        self.assertIn("credentials", smoke)
        self.assertIn("/api/internal/hosted/v1", deploy)
        self.assertIn("HOSTED_SERVICE_PRINCIPAL_ID", deploy)
        self.assertIn(
            'Suffix = "/agents/$HostedAgentName/endpoint/protocols/openai/responses"',
            deploy,
        )
        self.assertIn(
            'Suffix = "/agents/$HostedAgentName/endpoint/protocols/openai/conversations"',
            deploy,
        )
        self.assertIn(
            "HostedWorkflowEndpoint and HostedResponsesEndpoint must identify",
            deploy,
        )
        self.assertIn("configure-container-app-auth-clients.py", deploy)
        self.assertIn("04b07795-8ddb-461a-bbee-02f9e1bf7b46", deploy)
        self.assertNotIn("WORKFLOW_HOST=local", deploy)
        self.assertNotIn("CHECKPOINT_ROOT", deploy)
        self.assertNotIn("bootstrap.invalid", deploy)
        self.assertIn("MIGRATION_DATABASE_PASSWORD_REFERENCE", deploy)
        self.assertNotIn("$values['MIGRATION_DATABASE_PASSWORD']", deploy)
        self.assertIn("AZURE_HOSTED_AGENT_RBAC_SCOPE_SOURCE", deploy)
        self.assertNotIn("[string]$HostedAgentRbacScope", deploy)

    def test_parameter_binding_contains_only_nonsecret_required_inputs(self):
        binding = json.loads((INFRA / "main.parameters.json").read_text(encoding="utf-8"))
        parameters = binding["parameters"]
        self.assertEqual(
            set(parameters),
            {
                "apiEntraClientId",
                "apiEntraAppIdUri",
                "apiImage",
                "environmentName",
                "hostedWorkflowEndpoint",
                "location",
                "postgresAdministratorObjectId",
                "postgresAdministratorPrincipalName",
                "spaEntraClientId",
                "webImage",
            },
        )
        for item in parameters.values():
            self.assertRegex(item["value"], r"^\$\{[A-Z][A-Z0-9_]*\}$")

        source = (INFRA / "main.bicep").read_text(encoding="utf-8")
        self.assertIn(
            "resourceGroupName string = 'rg-agent-blueprints-ors-foundry-e2e'",
            source,
        )
        self.assertIn("uniqueString(subscription().id, resourceGroupName)", source)
        self.assertIn("param hostedWorkflowEndpoint string", source)
        self.assertNotIn("param blueprintApplication", source)


if __name__ == "__main__":
    unittest.main()
