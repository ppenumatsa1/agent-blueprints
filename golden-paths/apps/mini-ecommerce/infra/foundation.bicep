targetScope = 'resourceGroup'

@description('Short lowercase prefix, unique within the resource group.')
@minLength(3)
@maxLength(16)
param prefix string
param location string = 'eastus2'
@description('PostgreSQL region; an authorized fallback does not move the application resources.')
param postgresLocation string = location
@description('Database-only name override for an authorized regional retry when Azure retains a failed name in its original region.')
param postgresServerName string = '${prefix}-pg'
@description('Globally unique lowercase alphanumeric registry name.')
param registryName string
@description('Verified existing diagnostics workspace, including any workspace created by policy.')
param workspaceName string
param workspaceResourceGroup string = resourceGroup().name
@description('Microsoft Entra object ID of the PostgreSQL administrator.')
param postgresAdminObjectId string
param postgresAdminName string
@allowed(['User', 'Group', 'ServicePrincipal'])
param postgresAdminType string
param postgresSku string = 'Standard_B1ms'
param postgresDatabase string = 'ecommerce'

var acrPullRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')

resource runtime 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${prefix}-api'
  location: location
}
resource frontend 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${prefix}-web'
  location: location
}
resource job 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${prefix}-job'
  location: location
}
resource migration 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${prefix}-migration'
  location: location
}

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: registryName
  location: location
  sku: { name: 'Basic' }
  properties: {
    adminUserEnabled: false
  }
}
var pullIdentities = ['api', 'web', 'job', 'migration']
resource registryPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for identity in pullIdentities: {
  name: guid(registry.id, '${prefix}-${identity}', acrPullRole)
  scope: registry
  properties: {
    roleDefinitionId: acrPullRole
    principalId: identity == 'api' ? runtime.properties.principalId : identity == 'web' ? frontend.properties.principalId : identity == 'job' ? job.properties.principalId : migration.properties.principalId
    principalType: 'ServicePrincipal'
  }
}]

resource postgres 'Microsoft.DBforPostgreSQL/flexibleServers@2025-08-01' = {
  name: postgresServerName
  location: postgresLocation
  sku: { name: postgresSku, tier: 'Burstable' }
  properties: {
    version: '17'
    authConfig: {
      activeDirectoryAuth: 'Enabled'
      passwordAuth: 'Disabled'
      tenantId: tenant().tenantId
    }
    backup: { backupRetentionDays: 7, geoRedundantBackup: 'Disabled' }
    highAvailability: { mode: 'Disabled' }
    network: { publicNetworkAccess: 'Enabled' }
    storage: { autoGrow: 'Enabled', storageSizeGB: 32 }
  }
}
resource postgresAdmin 'Microsoft.DBforPostgreSQL/flexibleServers/administrators@2025-08-01' = {
  parent: postgres
  name: postgresAdminObjectId
  properties: {
    principalName: postgresAdminName
    principalType: postgresAdminType
    tenantId: tenant().tenantId
  }
  // Concurrent PostgreSQL child writes can make Entra administration inaccessible.
  dependsOn: [minimumTls]
}
resource database 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2025-08-01' = {
  parent: postgres
  name: postgresDatabase
  properties: { charset: 'UTF8', collation: 'en_US.utf8' }
  dependsOn: [postgresAdmin]
}
resource requireTls 'Microsoft.DBforPostgreSQL/flexibleServers/configurations@2025-08-01' = {
  parent: postgres
  name: 'require_secure_transport'
  properties: { source: 'user-override', value: 'ON' }
}
resource minimumTls 'Microsoft.DBforPostgreSQL/flexibleServers/configurations@2025-08-01' = {
  parent: postgres
  name: 'ssl_min_protocol_version'
  properties: { source: 'user-override', value: 'TLSv1.2' }
  dependsOn: [requireTls]
}
resource workspace 'Microsoft.OperationalInsights/workspaces@2023-09-01' existing = {
  scope: resourceGroup(workspaceResourceGroup)
  name: workspaceName
}
resource insights 'Microsoft.Insights/components@2020-02-02' = {
  name: '${prefix}-insights'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: workspace.id
  }
}
resource environment 'Microsoft.App/managedEnvironments@2025-07-01' = {
  name: '${prefix}-env'
  location: location
  properties: {
    publicNetworkAccess: 'Enabled'
    workloadProfiles: [{
      name: 'Consumption'
      workloadProfileType: 'Consumption'
    }]
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: workspace.properties.customerId
        sharedKey: workspace.listKeys().primarySharedKey
      }
    }
  }
}

output registryServer string = registry.properties.loginServer
output postgresServerName string = postgres.name
output postgresHost string = postgres.properties.fullyQualifiedDomainName
output databaseName string = database.name
output diagnosticsWorkspaceId string = workspace.id
output environmentId string = environment.id
output runtimeIdentityId string = runtime.id
output runtimeClientId string = runtime.properties.clientId
output runtimePrincipalId string = runtime.properties.principalId
output runtimeIdentityName string = runtime.name
output frontendIdentityId string = frontend.id
output jobIdentityId string = job.id
output jobClientId string = job.properties.clientId
output jobPrincipalId string = job.properties.principalId
output jobIdentityName string = job.name
output migrationIdentityId string = migration.id
output migrationClientId string = migration.properties.clientId
output migrationPrincipalId string = migration.properties.principalId
output migrationIdentityName string = migration.name
output insightsConnectionString string = insights.properties.ConnectionString
