targetScope = 'resourceGroup'

param serverName string
@description('Provider-reported ACA workload outbound addresses. Used unless the Azure-services POC exception is explicitly enabled.')
@minLength(1)
param acaEgressIpAddresses string[]
@description('Explicitly approved POC exception: permit Azure-origin traffic from any subscription/tenant. Entra authentication and TLS still apply.')
param allowAzureServices bool = false
@description('Optional reviewed single public operator IPv4 address, validated before deployment. No ranges or CIDRs.')
param operatorIpAddress string = ''

resource postgres 'Microsoft.DBforPostgreSQL/flexibleServers@2025-08-01' existing = {
  name: serverName
}

resource firewall 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2025-08-01' = [for address in acaEgressIpAddresses: if (!allowAzureServices) {
  parent: postgres
  name: 'aca-${replace(address, '.', '-')}'
  properties: {
    startIpAddress: address
    endIpAddress: address
  }
}]

resource azureServices 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2025-08-01' = if (allowAzureServices) {
  parent: postgres
  name: 'AllowAzureServices'
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
}

resource operatorFirewall 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2025-08-01' = if (!empty(operatorIpAddress)) {
  parent: postgres
  name: 'operator-current'
  properties: {
    startIpAddress: operatorIpAddress
    endIpAddress: operatorIpAddress
  }
}
