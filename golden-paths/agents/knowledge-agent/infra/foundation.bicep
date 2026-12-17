targetScope = 'resourceGroup'

@description('Explicitly selected common region after model, CU, IQ and Serverless compatibility checks.')
param location string

@minLength(3)
@maxLength(18)
param namePrefix string

@description('Authorized operator user object ID for Foundry/Search roles scoped to these dedicated resources.')
param operatorPrincipalId string

@description('Explicitly selected available model deployments. An unavailable requested model is reported separately, never replaced implicitly.')
@minLength(1)
@maxLength(2)
param modelDeployments modelDeployment[]

type modelDeployment = {
  name: string
  modelName: string
  modelVersion: string
  skuName: 'Standard' | 'GlobalStandard' | 'DataZoneStandard'
  capacity: int
}

var suffix = uniqueString(resourceGroup().id)
var tags = {
  application: 'knowledge-agent'
  maturity: 'poc'
}

resource workspace 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${namePrefix}-logs-${suffix}'
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
    features: {
      disableLocalAuth: true
    }
  }
}

resource insights 'Microsoft.Insights/components@2020-02-02' = {
  name: '${namePrefix}-insights-${suffix}'
  location: location
  kind: 'web'
  tags: tags
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: workspace.id
    DisableLocalAuth: true
    IngestionMode: 'LogAnalytics'
  }
}

resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: '${namePrefix}-ai-${suffix}'
  location: location
  kind: 'AIServices'
  tags: tags
  sku: {
    name: 'S0'
  }
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    customSubDomainName: '${namePrefix}-ai-${suffix}'
    allowProjectManagement: true
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: foundry
  name: 'knowledge-agent'
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    displayName: 'Knowledge Agent'
    description: 'Isolated synthetic native prompt-agent reference.'
  }
}

@batchSize(1)
resource models 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = [
  for model in modelDeployments: {
    parent: foundry
    name: model.name
    sku: {
      name: model.skuName
      capacity: model.capacity
    }
    properties: {
      model: {
        format: 'OpenAI'
        name: model.modelName
        version: model.modelVersion
      }
      versionUpgradeOption: 'NoAutoUpgrade'
    }
    dependsOn: [
      project
    ]
  }
]

resource search 'Microsoft.Search/searchServices@2026-11-01' = {
  name: '${namePrefix}-search-${suffix}'
  location: location
  tags: tags
  sku: {
    name: 'serverless'
  }
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
    semanticSearch: 'standard'
    knowledgeRetrieval: 'standard'
  }
}

output projectResourceId string = project.id
output projectPrincipalId string = project.identity.principalId
output projectEndpoint string = 'https://${foundry.name}.services.ai.azure.com/api/projects/${project.name}'
output searchResourceId string = search.id
output searchPrincipalId string = search.identity.principalId
output searchEndpoint string = 'https://${search.name}.search.windows.net'
output applicationInsightsResourceId string = insights.id
output logAnalyticsResourceId string = workspace.id

var foundryUserRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '53ca6127-db72-4b80-b1b0-d745d6d5456d')
var searchReaderRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '1407120a-92aa-4202-b7e9-c0e197c71c8f')
var searchServiceRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7ca78c08-252a-4471-8644-bb5ff32d4ba0')
var searchContributorRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '8ebe5a00-799e-43f5-93ac-243d3dce84a7')
var modelUserRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd')
var cognitiveUserRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'a97b65f3-24c7-4388-baec-2e87135dc908')

resource operatorFoundryUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, operatorPrincipalId, foundryUserRole)
  properties: {
    principalId: operatorPrincipalId
    principalType: 'User'
    roleDefinitionId: foundryUserRole
  }
}

resource operatorSearchService 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, operatorPrincipalId, searchServiceRole)
  properties: {
    principalId: operatorPrincipalId
    principalType: 'User'
    roleDefinitionId: searchServiceRole
  }
}

resource operatorSearchData 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, operatorPrincipalId, searchContributorRole)
  properties: {
    principalId: operatorPrincipalId
    principalType: 'User'
    roleDefinitionId: searchContributorRole
  }
}

resource projectSearchReader 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, project.id, searchReaderRole)
  properties: {
    principalId: project.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: searchReaderRole
  }
}

resource searchModelUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, search.id, modelUserRole)
  properties: {
    principalId: search.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: modelUserRole
  }
}

resource searchContentUnderstanding 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, search.id, cognitiveUserRole)
  properties: {
    principalId: search.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: cognitiveUserRole
  }
}

output foundryResourceId string = foundry.id
output foundryEndpoint string = 'https://${foundry.name}.services.ai.azure.com'
output foundryPrincipalId string = foundry.identity.principalId
