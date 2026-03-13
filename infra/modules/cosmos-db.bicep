// Azure Cosmos DB account + database + container for thread persistence.
// Uses serverless capacity mode to keep costs low for dev / test.

param name string
param location string
param databaseName string = 'rag-threads'
param containerName string = 'sessions'
param principalId string

resource cosmos 'Microsoft.DocumentDB/databaseAccounts@2024-02-15-preview' = {
  name: name
  location: location
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    locations: [
      {
        locationName: location
        failoverPriority: 0
      }
    ]
    capabilities: [
      { name: 'EnableServerless' }
    ]
    consistencyPolicy: {
      defaultConsistencyLevel: 'Session'
    }
    disableLocalAuth: false
    publicNetworkAccess: 'Enabled'
  }
}

resource database 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2024-02-15-preview' = {
  parent: cosmos
  name: databaseName
  properties: {
    resource: {
      id: databaseName
    }
  }
}

resource container 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2024-02-15-preview' = {
  parent: database
  name: containerName
  properties: {
    resource: {
      id: containerName
      partitionKey: {
        paths: ['/user_id']
        kind: 'Hash'
      }
      // Enable default TTL so per-document ttl values are honoured
      defaultTtl: -1
    }
  }
}

// Data Contributor role for the managed identity (Cosmos DB Built-in Data Contributor)
var cosmosDataContributorRole = '00000000-0000-0000-0000-000000000002'

resource roleAssignment 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-02-15-preview' = {
  parent: cosmos
  name: guid(cosmos.id, principalId, cosmosDataContributorRole)
  properties: {
    roleDefinitionId: '${cosmos.id}/sqlRoleDefinitions/${cosmosDataContributorRole}'
    principalId: principalId
    scope: cosmos.id
  }
}

output endpoint string = cosmos.properties.documentEndpoint
output databaseName string = databaseName
output containerName string = containerName
