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
        return [resource for resource in self.resources if resource.get("type") == resource_type]

    def test_public_topology_has_no_private_network_resources(self):
        source = "\n".join(path.read_text(encoding="utf-8") for path in INFRA.rglob("*.bicep"))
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
        connections = self.of_type("Microsoft.CognitiveServices/accounts/projects/connections")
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
            "[resourceId('Microsoft.Insights/components', parameters('applicationInsightsName'))]",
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

        configurations = self.of_type("Microsoft.DBforPostgreSQL/flexibleServers/configurations")
        values = {resource["name"]: resource["properties"]["value"] for resource in configurations}
        self.assertTrue(
            any(
                "require_secure_transport" in name and value == "ON"
                for name, value in values.items()
            )
        )
        self.assertTrue(
            any(
                "ssl_min_protocol_version" in name and value == "TLSv1.2"
                for name, value in values.items()
            )
        )
        self.assertIn("dependsOn: [\n    administrator\n  ]", source)
        self.assertIn("dependsOn: [\n    requireTls\n  ]", source)
        self.assertIn("dependsOn: [\n    minimumTls\n  ]", source)

    def test_container_apps_are_tls_only_and_use_application_auth(self):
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
            app for app in apps if app["properties"]["template"]["containers"][0]["name"] == "api"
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
            "BUSINESS_DATABASE_DSN",
            "BUSINESS_DATABASE_MI_CLIENT_ID",
            "BUSINESS_ALLOWED_CLIENT_IDS",
            "BUSINESS_ALLOWED_HOSTS",
            "BUSINESS_RESOURCE_URL",
            "ENTRA_API_APP_ID_URI",
            "ENTRA_API_CLIENT_ID",
            "ENTRA_TENANT_ID",
            "HOSTED_CONVERSATION_ENDPOINT",
            "HOSTED_SERVICE_PRINCIPAL_ID",
            "HOSTED_SERVICE_APP_ROLE",
            "HOSTED_WORKFLOW_ENDPOINT",
            "HOSTED_WORKFLOW_SCOPE",
            "OBO_ALLOWED_SCOPES",
            "OBO_MANAGED_IDENTITY_CLIENT_ID",
            "ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED",
            "ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED",
            "PGSSLROOTCERT",
            "TELEMETRY_MODE",
            "WORKFLOW_HOST",
        ):
            self.assertIn(name, api_environment)
        self.assertNotIn("BLUEPRINT_APPLICATION", api_environment)
        self.assertNotIn("CHECKPOINT_ROOT", api_environment)
        self.assertNotIn("SSL_CERT_FILE", api_environment)
        api_environment_expression = api_app["properties"]["template"]["containers"][0]["env"]
        self.assertIn("'WORKFLOW_HOST', 'value', 'hosted'", api_environment_expression)
        self.assertIn("'PGSSLROOTCERT', 'value', 'system'", api_environment_expression)
        self.assertIn(
            "'ORDER_RESOLUTION_REVIEW_BLUEPRINT_SCOPE', 'value', parameters('reviewBlueprintScope')",
            api_environment_expression,
        )
        for flag in (
            "ORDER_RESOLUTION_TOOL_MCP_ENABLED",
            "ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED",
        ):
            self.assertIn(
                f"'{flag}', 'value', string(parameters('hostedToolsEnabled'))",
                api_environment_expression,
            )
        self.assertIn(
            "'ORDER_RESOLUTION_APPROVAL_MODE', 'value', parameters('approvalMode')",
            api_environment_expression,
        )
        self.assertIn(
            "'ORDER_RESOLUTION_POC_SCOPE', 'value', "
            "if(equals(parameters('approvalMode'), 'app_users'), 'isolated-development', '')",
            api_environment_expression,
        )
        self.assertIn("sslrootcert=system", api_environment_expression)
        self.assertNotIn("'WORKFLOW_HOST', 'value', 'local'", api_environment_expression)
        self.assertNotIn("ORDER_RESOLUTION_POC_SELF_DECISION", api_environment_expression)

        self.assertEqual(self.of_type("Microsoft.App/containerApps/authConfigs"), [])

    def test_registry_key_vault_and_outputs_do_not_enable_secret_bypass(self):
        registries = [
            resource
            for resource in self.of_type("Microsoft.ContainerRegistry/registries")
            if isinstance(resource.get("properties"), dict)
        ]
        self.assertEqual(len(registries), 1)
        properties = registries[0]["properties"]
        self.assertEqual(properties["adminUserEnabled"], "[parameters('acrAdminUserEnabled')]")
        self.assertEqual(properties["anonymousPullEnabled"], "[parameters('anonymousPullEnabled')]")
        registry_source = (INFRA / "modules" / "registry.bicep").read_text(encoding="utf-8")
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

    def test_azd_configuration_keeps_runtime_publication_separate(self):
        text = (ROOT / "azure.yaml").read_text(encoding="utf-8")
        self.assertEqual(
            re.findall(r"(?m)^    host:\s*(\S+)\s*$", text),
            ["azure.ai.toolbox"],
        )
        self.assertNotIn("blueprints/maf/workflow", text)
        self.assertIn(
            "deployment/azure/preflight.ps1 -DeploymentMode Azd -FromAzdEnvironment",
            text,
        )
        allowlist = re.search(
            r"(?m)^\s+allowed_tools:\s*\n((?:\s+- [a-z_]+\s*\n)+)",
            text,
        )
        self.assertIsNotNone(allowlist)
        self.assertEqual(
            re.findall(r"(?m)^\s+- ([a-z_]+)\s*$", allowlist.group(1)),
            ["verify_resume_review", "get_payment_summary"],
        )

    def test_operations_fail_closed_and_teardown_is_explicit(self):
        scripts = {
            path.name: path.read_text(encoding="utf-8")
            for path in (ROOT / "deployment" / "azure").glob("*")
            if path.is_file()
        }
        combined = "\n".join(scripts.values())
        self.assertNotIn("az account set", combined)
        self.assertIn("Azure CLI and azd account or tenant differ", scripts["preflight.py"])
        self.assertIn('"auth", "token", "--no-prompt"', scripts["preflight.py"])
        self.assertIn('azd_claims.get("tid"', scripts["preflight.py"])
        self.assertIn('"azure-cli"', scripts["preflight.py"])
        self.assertIn("azd mode must stop", scripts["preflight.py"])
        self.assertIn('("agentsV2", "responses")', scripts["preflight.py"])
        self.assertNotIn("firewall-rule delete", scripts["configure-postgres.ps1"])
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
            (ROOT / "infra" / "modules" / "registry.bicep").read_text(encoding="utf-8"),
        )
        self.assertIn(
            '"AZURE_HOSTED_AGENT_PROVISIONING_STATUS"',
            scripts["health-check.py"],
        )
        self.assertIn(
            'environment.get("DATABASE_AUTH_MODE") != "managed-identity"',
            scripts["health-check.py"],
        )
        self.assertIn(
            "request_status(f\"https://{api['fqdn']}/healthz\", {204})",
            scripts["health-check.py"],
        )
        self.assertIn(
            "request_status(f\"https://{api['fqdn']}/api/cases\", {401})",
            scripts["health-check.py"],
        )
        self.assertNotIn("{200, 204}", scripts["health-check.py"])
        self.assertNotIn("{401, 403}", scripts["health-check.py"])
        self.assertIn("Assert-PublicIpv4 -Address $address", scripts["configure-postgres.ps1"])
        self.assertNotIn("hosted-agent-", scripts["configure-postgres.ps1"])
        self.assertNotIn("AdditionalPrincipal", scripts["configure-postgres.ps1"])
        self.assertEqual(
            scripts["configure-postgres.ps1"].count("pgaadauth_create_principal_with_oid"),
            1,
        )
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
        self.assertIn("Remove-PostgresOperatorFirewallRule", scripts["migrate.ps1"])
        self.assertIn("Remove-PostgresOperatorFirewallRule", scripts["configure-postgres.ps1"])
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

    def test_hosted_api_uses_the_canonical_bridge_and_system_ca(self):
        container_apps = (ROOT / "infra" / "modules" / "container-apps.bicep").read_text(
            encoding="utf-8"
        )
        self.assertIn("name: 'HOSTED_AGENT_VERSION'", container_apps)
        dockerfile = (ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt", dockerfile)
        self.assertIn("test -r /etc/ssl/certs/ca-certificates.crt", dockerfile)
        for name in ("__init__.py", "bridge.py", "client.py", "credentials.py"):
            self.assertIn(f"hosted-agent/src/order_resolution_hosted/{name}", dockerfile)
        self.assertNotIn("backend/order_resolution_hosted/", dockerfile)

    def test_parameter_binding_contains_only_nonsecret_required_inputs(self):
        binding = json.loads((INFRA / "main.parameters.json").read_text(encoding="utf-8"))
        parameters = binding["parameters"]
        self.assertEqual(
            set(parameters),
            {
                "apiEntraClientId",
                "apiEntraAppIdUri",
                "environmentName",
                "location",
                "postgresAdministratorObjectId",
                "postgresAdministratorPrincipalName",
                "resourceGroupName",
                "spaEntraClientId",
            },
        )
        for item in parameters.values():
            self.assertRegex(item["value"], r"^\$\{[A-Z][A-Z0-9_]*\}$")

        source = (INFRA / "main.bicep").read_text(encoding="utf-8")
        self.assertIn("param resourceGroupName string", source)
        self.assertNotIn("param resourceGroupName string =", source)
        self.assertIn("uniqueString(subscription().id, resourceGroupName)", source)
        self.assertIn("param appDeployment AppDeployment?", source)
        self.assertNotIn("param blueprintApplication", source)

    def test_foundation_is_independent_of_application_images_and_endpoint(self):
        parameters = self.template["parameters"]
        self.assertNotIn("defaultValue", parameters["resourceGroupName"])
        self.assertIsNone(parameters["appDeployment"].get("defaultValue"))
        self.assertEqual(parameters["approvalMode"]["defaultValue"], "assigned_reviewer")
        app_deployment = next(
            resource
            for resource in self.of_type("Microsoft.Resources/deployments")
            if resource["name"] == "container-apps"
        )
        self.assertIn("appDeployment", app_deployment["condition"])
        environment = next(
            resource
            for resource in self.of_type("Microsoft.Resources/deployments")
            if resource["name"] == "container-environment"
        )
        self.assertNotIn("condition", environment)
        app_parameters = app_deployment["properties"]["parameters"]
        for name in (
            "apiImage",
            "webImage",
            "hostedWorkflowEndpoint",
            "hostedConversationEndpoint",
            "hostedServicePrincipalId",
            "businessAllowedClientIds",
            "oboAllowedScopes",
            "reviewBlueprintScope",
        ):
            self.assertIn("appDeployment", app_parameters[name]["value"])
        self.assertEqual(app_parameters["approvalMode"]["value"], "[parameters('approvalMode')]")
        self.assertEqual(
            app_parameters["hostedToolsEnabled"]["value"],
            "[coalesce(tryGet(parameters('appDeployment'), 'hostedToolsEnabled'), false())]",
        )
        for component in ("API", "WEB"):
            outputs = self.template["outputs"]
            self.assertIn(f"AZURE_{component}_PLANNED_FQDN", outputs)
            self.assertIn("appDeployment", outputs[f"AZURE_{component}_FQDN"]["value"])
        for output in (
            "AZURE_BUSINESS_READER_IDENTITY_ID",
            "AZURE_BUSINESS_DATABASE_READER_ROLE",
            "AZURE_BUSINESS_READER_CLIENT_ID",
            "AZURE_BUSINESS_READER_PRINCIPAL_ID",
        ):
            self.assertIn(output, self.template["outputs"])


if __name__ == "__main__":
    unittest.main()
