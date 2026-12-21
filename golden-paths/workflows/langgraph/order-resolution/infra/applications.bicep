targetScope = 'resourceGroup'

@minLength(3)
@maxLength(16)
param namePrefix string
@description('Read back from the dedicated foundation managed environment in this resource group.')
param containerEnvironmentName string
param location string = resourceGroup().location
param registryLoginServer string
param apiIdentityName string
param businessIdentityName string
param webIdentityName string

param apiRepository string
param webRepository string
@minLength(64)
@maxLength(64)
param apiDigestHex string
@minLength(64)
@maxLength(64)
param webDigestHex string
param deploymentRevision string

param postgresHost string
param postgresDatabase string
param apiDatabasePrincipal string

param apiEntraClientId string
@discriminator('stage')
type Release = {
  stage: 'bootstrap'
} | {
  stage: 'discovery'
  @minLength(1)
  businessDatabasePrincipal: string
  @minLength(1)
  businessAllowedClientIds: string[]
} | {
  stage: 'hosted'
  @minLength(1)
  businessDatabasePrincipal: string
  @minLength(1)
  reviewBlueprintClientId: string
  @minLength(1)
  hostedRuntimePrincipalId: string
  @minLength(1)
  hostedResponsesEndpoint: string
  @minLength(1)
  hostedConversationsEndpoint: string
  @minLength(1)
  businessAllowedClientIds: string[]
  @description('Enable only after the selected native summary Toolbox and delegation are verified.')
  protectedSummariesEnabled: bool?
}
@description('Bootstrap and discovery disable workflow execution. Hosted requires verified real identity and endpoints.')
param release Release
param approvalMode 'assigned_reviewer' | 'app_users'

@secure()
@description('Existing Application Insights connection string only if export is selected; otherwise local telemetry.')
param applicationInsightsConnectionString string = ''

resource environment 'Microsoft.App/managedEnvironments@2025-07-01' existing = {
  name: containerEnvironmentName
}
resource apiIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' existing = {
  name: apiIdentityName
}
resource businessIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' existing = {
  name: businessIdentityName
}
resource webIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' existing = {
  name: webIdentityName
}

var apiName = '${namePrefix}-api'
var webName = '${namePrefix}-web'
var apiHost = '${apiName}.${environment.properties.defaultDomain}'
var webHost = '${webName}.${environment.properties.defaultDomain}'
var isHosted = release.stage == 'hosted'
var summariesEnabled = isHosted && (release.?protectedSummariesEnabled ?? false)
var businessEnabled = release.stage != 'bootstrap'
var postgresTarget = '${postgresHost}:5432/${uriComponent(postgresDatabase)}?sslmode=verify-full&sslrootcert=system'
var exportTelemetry = !empty(applicationInsightsConnectionString)
var apiSettings = union({
  WORKFLOW_HOST: isHosted ? 'hosted' : 'api-only'
  ACCEPTANCE_MODE: 'false'
  ENTRA_TENANT_ID: tenant().tenantId
  ENTRA_API_CLIENT_ID: apiEntraClientId
  ENTRA_API_APP_ID_URI: 'api://${apiEntraClientId}'
  CORS_ORIGINS: 'https://${webHost}'
  DATABASE_URL: 'postgresql://${uriComponent(apiDatabasePrincipal)}@${postgresTarget}'
  DATABASE_AUTH_MODE: 'managed-identity'
  DATABASE_MANAGED_IDENTITY_CLIENT_ID: apiIdentity.properties.clientId
  DATABASE_TLS_MODE: 'verify-full'
  DATABASE_TLS_ROOT_CERT: 'system'
  DATABASE_POOL_MAX_SIZE: '8'
  DATABASE_POOL_MIN_SIZE: '0'
  DATABASE_POOL_TIMEOUT_SECONDS: '30'
  DATABASE_CONNECTION_MAX_LIFETIME_SECONDS: '900'
  OBO_ENABLED: isHosted ? 'true' : 'false'
  ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED: businessEnabled ? 'true' : 'false'
  ORDER_RESOLUTION_NATIVE_SUMMARIES_ENABLED: summariesEnabled ? 'true' : 'false'
  ORDER_RESOLUTION_TOOL_MCP_ENABLED: 'false'
  ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED: 'false'
  ORDER_RESOLUTION_APPROVAL_MODE: approvalMode
  ORDER_RESOLUTION_POC_SCOPE: approvalMode == 'app_users' ? 'isolated-development' : ''
  TELEMETRY_MODE: exportTelemetry ? 'azure-monitor' : 'local'
  DEPLOYMENT_REVISION: deploymentRevision
}, businessEnabled ? {
  BUSINESS_ALLOWED_CLIENT_IDS: join(release.businessAllowedClientIds, ',')
  BUSINESS_ALLOWED_HOSTS: apiHost
  BUSINESS_RESOURCE_URL: 'https://${apiHost}/api/business'
  BUSINESS_DATABASE_DSN: 'postgresql://${uriComponent(release.businessDatabasePrincipal)}@${postgresTarget}'
  BUSINESS_DATABASE_MI_CLIENT_ID: businessIdentity.properties.clientId
} : {}, isHosted ? {
  API_MANAGED_IDENTITY_CLIENT_ID: apiIdentity.properties.clientId
  HOSTED_SERVICE_PRINCIPAL_ID: release.hostedRuntimePrincipalId
  HOSTED_SERVICE_APP_ROLE: 'Hosted.Workflow.Invoke'
  HOSTED_WORKFLOW_ENDPOINT: release.hostedResponsesEndpoint
  HOSTED_CONVERSATION_ENDPOINT: release.hostedConversationsEndpoint
  HOSTED_WORKFLOW_SCOPE: 'https://ai.azure.com/.default'
  OBO_MANAGED_IDENTITY_CLIENT_ID: apiIdentity.properties.clientId
  OBO_ALLOWED_SCOPES: 'api://${release.reviewBlueprintClientId}/access_agent'
  ORDER_RESOLUTION_NATIVE_RESUME_REVIEW_ENABLED: 'true'
  ORDER_RESOLUTION_REVIEW_BLUEPRINT_SCOPE: 'api://${release.reviewBlueprintClientId}/access_agent'
} : {})
var apiEnvironment = map(items(apiSettings), setting => {
  name: setting.key
  value: setting.value
})
var scale = {
  minReplicas: 0
  maxReplicas: 2
}
var tags = {
  workload: 'langgraph-order-resolution'
}

resource api 'Microsoft.App/containerApps@2025-07-01' = {
  name: apiName
  location: location
  tags: tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${apiIdentity.id}': {}
      '${businessIdentity.id}': {}
    }
  }
  properties: {
    environmentId: environment.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        allowInsecure: false
        targetPort: 8000
        transport: 'auto'
      }
      registries: [
        {
          identity: apiIdentity.id
          server: registryLoginServer
        }
      ]
      secrets: exportTelemetry ? [
        {
          name: 'applicationinsights-connection-string'
          value: applicationInsightsConnectionString
        }
      ] : []
    }
    template: {
      scale: scale
      containers: [
        {
          name: 'api'
          image: '${registryLoginServer}/${apiRepository}@sha256:${apiDigestHex}'
          env: concat(apiEnvironment, exportTelemetry ? [
            {
              name: 'APPLICATIONINSIGHTS_CONNECTION_STRING'
              secretRef: 'applicationinsights-connection-string'
            }
          ] : [])
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          probes: [
            {
              type: 'Readiness'
              httpGet: {
                path: '/healthz'
                port: 8000
              }
            }
          ]
        }
      ]
    }
  }
}

resource web 'Microsoft.App/containerApps@2025-07-01' = {
  name: webName
  location: location
  tags: tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${webIdentity.id}': {}
    }
  }
  properties: {
    environmentId: environment.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        allowInsecure: false
        targetPort: 8080
        transport: 'auto'
      }
      registries: [
        {
          identity: webIdentity.id
          server: registryLoginServer
        }
      ]
    }
    template: {
      scale: scale
      containers: [
        {
          name: 'web'
          image: '${registryLoginServer}/${webRepository}@sha256:${webDigestHex}'
          env: [
            {
              name: 'API_UPSTREAM_SCHEME'
              value: 'https'
            }
            {
              name: 'API_UPSTREAM_HOST'
              value: apiHost
            }
          ]
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
          probes: [
            {
              type: 'Readiness'
              httpGet: {
                path: '/index.html'
                port: 8080
              }
            }
          ]
        }
      ]
    }
  }
}

output apiFqdn string = api.properties.configuration.ingress.fqdn
output webFqdn string = web.properties.configuration.ingress.fqdn
