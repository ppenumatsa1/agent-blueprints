targetScope = 'resourceGroup'

@minLength(3)
@maxLength(16)
param prefix string
param location string = 'eastus2'
param environmentId string
@description('Server created by foundation.bicep in this resource group.')
param postgresServerName string
@description('Explicitly approved POC Azure-services firewall exception; replaces per-egress rule fan-out, not database authentication or TLS.')
param postgresAllowAzureServices bool = false
@description('Optional reviewed and validated single public operator IPv4. Keep environment-specific addresses outside Git.')
param postgresOperatorIpAddress string = ''
param registryServer string
param runtimeIdentityId string
param frontendIdentityId string
param jobIdentityId string
param migrationIdentityId string
@description('Immutable, pre-published image references in the configured registry.')
param apiImage string
param frontendImage string
param jobImage string
param migrationImage string
@description('Non-secret application settings. Identity, database, Entra and telemetry settings must match the application contract.')
param apiEnvironment array
param frontendEnvironment array
param jobEnvironment array
param migrationEnvironment array
param frontendPort int = 8080
param apiPort int = 8000
@description('A supported UTC cron expression.')
param jobSchedule string = '* * * * *'
@minValue(1)
param fulfillmentIntervalSeconds int = 60
@minValue(1)
@maxValue(1000)
param fulfillmentBatchSize int = 1000
@description('Create the fulfillment job in manual mode first so egress rules can be established.')
param deployFulfillment bool = false
@description('Enable only after egress/firewall, schema, privileges and execution authorization are verified.')
param enableFulfillmentSchedule bool = false
@description('Exact application-owned executable and arguments for the migration job.')
param migrationCommand array

resource api 'Microsoft.App/containerApps@2025-07-01' = {
  name: '${prefix}-api'
  location: location
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${runtimeIdentityId}': {} } }
  properties: {
    environmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: { external: true, allowInsecure: false, targetPort: apiPort }
      registries: [{ server: registryServer, identity: runtimeIdentityId }]
    }
    template: {
      containers: [{
        name: 'api'
        image: apiImage
        env: apiEnvironment
        resources: { cpu: json('0.5'), memory: '1Gi' }
      }]
      scale: { minReplicas: 0, maxReplicas: 2 }
    }
  }
}

resource web 'Microsoft.App/containerApps@2025-07-01' = {
  name: '${prefix}-web'
  location: location
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${frontendIdentityId}': {} } }
  properties: {
    environmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: { external: true, allowInsecure: false, targetPort: frontendPort }
      registries: [{ server: registryServer, identity: frontendIdentityId }]
    }
    template: {
      containers: [{
        name: 'web'
        image: frontendImage
        env: concat(
          filter(frontendEnvironment, entry => !contains(['API_UPSTREAM_SCHEME', 'API_UPSTREAM_HOST'], entry.name)),
          [
            { name: 'API_UPSTREAM_SCHEME', value: 'https' }
            { name: 'API_UPSTREAM_HOST', value: api.properties.configuration.ingress.fqdn }
          ]
        )
        resources: { cpu: json('0.25'), memory: '0.5Gi' }
      }]
      scale: { minReplicas: 0, maxReplicas: 2 }
    }
  }
}

resource fulfillment 'Microsoft.App/jobs@2025-07-01' = if (deployFulfillment) {
  name: '${prefix}-fulfillment'
  location: location
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${jobIdentityId}': {} } }
  properties: {
    environmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: union({
      replicaTimeout: 300
      replicaRetryLimit: 0
      registries: [{ server: registryServer, identity: jobIdentityId }]
    }, enableFulfillmentSchedule ? {
      triggerType: 'Schedule'
      scheduleTriggerConfig: { cronExpression: jobSchedule, parallelism: 1, replicaCompletionCount: 1 }
    } : {
      triggerType: 'Manual'
      manualTriggerConfig: { parallelism: 1, replicaCompletionCount: 1 }
    })
    template: {
      containers: [{
        name: 'fulfillment'
        image: jobImage
        command: ['python', '-m', 'fulfillment']
        env: concat([
          { name: 'FULFILLMENT_INTERVAL_SECONDS', value: string(fulfillmentIntervalSeconds) }
          { name: 'FULFILLMENT_BATCH_SIZE', value: string(fulfillmentBatchSize) }
        ], jobEnvironment)
        resources: { cpu: json('0.5'), memory: '1Gi' }
      }]
    }
  }
}

resource migration 'Microsoft.App/jobs@2025-07-01' = {
  name: '${prefix}-migration'
  location: location
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${migrationIdentityId}': {} } }
  properties: {
    environmentId: environmentId
    workloadProfileName: 'Consumption'
    configuration: {
      triggerType: 'Manual'
      replicaTimeout: 900
      replicaRetryLimit: 0
      manualTriggerConfig: { parallelism: 1, replicaCompletionCount: 1 }
      registries: [{ server: registryServer, identity: migrationIdentityId }]
    }
    template: {
      containers: [{
        name: 'migration'
        image: migrationImage
        command: migrationCommand
        env: migrationEnvironment
        resources: { cpu: json('0.5'), memory: '1Gi' }
      }]
    }
  }
}

var acaEgressIpAddresses = union(
  api.properties.outboundIpAddresses,
  migration.properties.outboundIpAddresses,
  deployFulfillment ? fulfillment.properties.outboundIpAddresses : []
)

module postgresFirewall './postgres-firewall.bicep' = {
  name: '${prefix}-postgres-firewall'
  params: {
    serverName: postgresServerName
    acaEgressIpAddresses: acaEgressIpAddresses
    allowAzureServices: postgresAllowAzureServices
    operatorIpAddress: postgresOperatorIpAddress
  }
}

output apiUrl string = 'https://${api.properties.configuration.ingress.fqdn}'
output frontendUrl string = 'https://${web.properties.configuration.ingress.fqdn}'
output fulfillmentJobName string = '${prefix}-fulfillment'
output migrationJobName string = migration.name
output databaseEgressIpAddresses array = acaEgressIpAddresses
