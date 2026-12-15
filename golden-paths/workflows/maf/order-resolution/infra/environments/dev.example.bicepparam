using '../main.bicep'

param environmentName = 'dev'
param resourceGroupName = 'replace-with-new-isolated-resource-group'
param location = 'eastus2'
param apiEntraClientId = '00000000-0000-0000-0000-000000000000'
param apiEntraAppIdUri = 'api://00000000-0000-0000-0000-000000000000'
param spaEntraClientId = '00000000-0000-0000-0000-000000000000'
param postgresAdministratorObjectId = '00000000-0000-0000-0000-000000000000'
param postgresAdministratorPrincipalName = 'deployment-operators'
param tags = {
  environment: 'dev'
  owner: 'replace-me'
  workload: 'agent-blueprints'
}
