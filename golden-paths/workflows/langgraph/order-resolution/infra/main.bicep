targetScope = 'subscription'

@description('Fresh, dedicated resource group. Never point this template at an existing workload.')
param resourceGroupName string
param location string = 'eastus2'
@minLength(3)
@maxLength(16)
param namePrefix string
param postgresAdministratorObjectId string
param postgresAdministratorPrincipalName string
@allowed([
  'Group'
  'ServicePrincipal'
  'User'
])
param postgresAdministratorPrincipalType string
@description('Reviewed egress IPv4 ranges only; an empty array permits no public clients.')
param postgresFirewallRules array = []
@description('Explicitly selected and regionally verified model deployment.')
param modelName string
param modelVersion string
param modelDeploymentName string
param modelCapacity int = 10

resource resourceGroup 'Microsoft.Resources/resourceGroups@2025-04-01' = {
  name: resourceGroupName
  location: location
  tags: {
    workload: 'langgraph-order-resolution'
  }
}

module foundation './modules/foundation.bicep' = {
  name: 'langgraph-foundation'
  scope: resourceGroup
  params: {
    namePrefix: namePrefix
    location: location
    postgresAdministratorObjectId: postgresAdministratorObjectId
    postgresAdministratorPrincipalName: postgresAdministratorPrincipalName
    postgresAdministratorPrincipalType: postgresAdministratorPrincipalType
    postgresFirewallRules: postgresFirewallRules
    modelName: modelName
    modelVersion: modelVersion
    modelDeploymentName: modelDeploymentName
    modelCapacity: modelCapacity
  }
}

output resourceGroupId string = resourceGroup.id
output registryName string = foundation.outputs.registryName
output registryLoginServer string = foundation.outputs.registryLoginServer
output postgresName string = foundation.outputs.postgresName
output postgresHost string = foundation.outputs.postgresHost
output postgresDatabase string = foundation.outputs.postgresDatabase
output foundryAccountName string = foundation.outputs.foundryAccountName
output foundryProjectId string = foundation.outputs.foundryProjectId
output foundryProjectEndpoint string = foundation.outputs.foundryProjectEndpoint
output containerEnvironmentId string = foundation.outputs.containerEnvironmentId
output apiIdentityId string = foundation.outputs.apiIdentityId
output apiIdentityClientId string = foundation.outputs.apiIdentityClientId
output businessIdentityId string = foundation.outputs.businessIdentityId
output businessIdentityClientId string = foundation.outputs.businessIdentityClientId
output webIdentityId string = foundation.outputs.webIdentityId
output applicationInsightsId string = foundation.outputs.applicationInsightsId
