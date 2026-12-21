targetScope = 'resourceGroup'

param serverName string
@description('Only provider-reported ACA workload outbound addresses, passed by workloads.bicep. No caller-defined ranges.')
@minLength(1)
param acaEgressIpAddresses string[]

resource postgres 'Microsoft.DBforPostgreSQL/flexibleServers@2025-08-01' existing = {
  name: serverName
}

resource firewall 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2025-08-01' = [for address in acaEgressIpAddresses: {
  parent: postgres
  name: 'aca-${replace(address, '.', '-')}'
  properties: {
    startIpAddress: address
    endIpAddress: address
  }
}]
