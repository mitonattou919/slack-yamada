targetScope = 'resourceGroup'

param location string
param workload string = 'ymd'
param env string = 'dev'
param instance string = '001'

var suffix = '${workload}-${env}-${instance}'

module identity 'modules/identity.bicep' = {
  name: 'identity'
  params: {
    name: 'id-${suffix}'
    location: location
  }
}

module network 'modules/network.bicep' = {
  name: 'network'
  params: {
    vnetName: 'vnet-${suffix}'
    subnetName: 'snet-aca-${suffix}'
    location: location
  }
}

module keyvault 'modules/keyvault.bicep' = {
  name: 'keyvault'
  params: {
    name: 'kv-${suffix}'
    location: location
    managedIdentityPrincipalId: identity.outputs.principalId
  }
}

module acr 'modules/acr.bicep' = {
  name: 'acr'
  params: {
    name: 'acr${workload}${env}${instance}'
    location: location
    managedIdentityPrincipalId: identity.outputs.principalId
  }
}

module aca 'modules/aca.bicep' = {
  name: 'aca'
  params: {
    envName: 'cae-${suffix}'
    appName: 'ca-${suffix}'
    location: location
    infrastructureSubnetId: network.outputs.acaSubnetId
    managedIdentityId: identity.outputs.id
    managedIdentityClientId: identity.outputs.clientId
    acrLoginServer: acr.outputs.loginServer
    keyVaultUri: keyvault.outputs.uri
  }
}
