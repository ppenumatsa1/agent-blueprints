targetScope = 'resourceGroup'

@description('Explicitly selected common region after model, CU, IQ and Serverless compatibility checks.')
param location string

@minLength(3)
@maxLength(18)
param namePrefix string

@description('Two explicitly selected model deployments: answer/query model and embedding model. No implicit upgrade or regional fallback.')
@minLength(2)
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
