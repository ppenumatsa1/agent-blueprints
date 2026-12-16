using './applications.bicep'

// Offline compilation fixture only. Do not deploy these values.
param namePrefix = 'lg-example'
param containerEnvironmentName = 'lg-example-cae'
param location = 'eastus2'
param registryLoginServer = 'example.azurecr.io'
param apiIdentityName = 'lg-example-api-id'
param businessIdentityName = 'lg-example-business-id'
param webIdentityName = 'lg-example-web-id'
param apiRepository = 'order-resolution-api'
param webRepository = 'order-resolution-web'
param apiDigestHex = '1111111111111111111111111111111111111111111111111111111111111111'
param webDigestHex = '2222222222222222222222222222222222222222222222222222222222222222'
param deploymentRevision = 'synthetic-example'
param postgresHost = 'example.postgres.database.azure.com'
param postgresDatabase = 'workflow'
param apiDatabasePrincipal = 'lg-example-api-id'
param apiEntraClientId = '00000000-0000-4000-8000-000000000001'
param release = {
  stage: 'bootstrap'
}
param approvalMode = 'assigned_reviewer'
