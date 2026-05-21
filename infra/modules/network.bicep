param vnetName string
param subnetName string
param location string
param vnetAddressPrefix string = '10.0.0.0/16'
param acaSubnetPrefix string = '10.0.0.0/27'

resource vnet 'Microsoft.Network/virtualNetworks@2023-09-01' = {
  name: vnetName
  location: location
  properties: {
    addressSpace: {
      addressPrefixes: [vnetAddressPrefix]
    }
    subnets: [
      {
        name: subnetName
        properties: {
          addressPrefix: acaSubnetPrefix
          delegations: [
            {
              name: 'acaDelegation'
              properties: {
                serviceName: 'Microsoft.App/environments'
              }
            }
          ]
        }
      }
    ]
  }
}

output acaSubnetId string = vnet.properties.subnets[0].id
