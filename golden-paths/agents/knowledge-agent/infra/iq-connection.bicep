targetScope = 'resourceGroup'

@description('Existing dedicated Knowledge Agent Foundry account.')
param foundryAccountName string

@description('Existing dedicated Search Serverless resource in the same resource group.')
param searchServiceName string

resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = {
  name: foundryAccountName
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' existing = {
  parent: foundry
  name: 'knowledge-agent'
}

resource search 'Microsoft.Search/searchServices@2026-11-01' existing = {
  name: searchServiceName
}

var knowledgeBaseUrl = 'https://${search.name}.search.windows.net/knowledgebases/knowledge-agent-kb/mcp?api-version=2026-11-01-preview'
var searchReaderRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '1407120a-92aa-4202-b7e9-c0e197c71c8f')

resource projectSearchReader 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, project.id, searchReaderRole)
  properties: {
    principalId: project.identity.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: searchReaderRole
  }
}

resource iqConnection 'Microsoft.CognitiveServices/accounts/projects/connections@2026-11-01' = {
  parent: project
  name: 'knowledge-agent-iq'
  properties: {
    category: 'RemoteTool'
    authType: 'ProjectManagedIdentity'
    target: knowledgeBaseUrl
    audience: 'https://search.azure.com/'
    isSharedToAll: true
    metadata: {
      ApiType: 'Azure'
    }
  }
  dependsOn: [
    projectSearchReader
  ]
}

output connectionName string = iqConnection.name
