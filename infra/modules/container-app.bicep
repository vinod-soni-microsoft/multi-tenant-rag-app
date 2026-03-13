// Azure Container App – runs the Quart backend with env vars pointing
// to all dependent Azure services.  Uses the user-assigned managed identity.

param name string
param location string
param environmentId string
param image string
param identityId string
param identityClientId string

param storageAccountUrl string
param searchEndpoint string
param keyvaultUrl string
@secure()
param redisUrl string = ''
param aiEndpoint string
param aiModelDeployment string

param searchIndexName string = 'rag-documents'
param storageContainerName string = 'user-documents'
param searchConnectionId string = ''
param allowedOrigins string = '*'
param cosmosDbEndpoint string = ''

param cpu string = '0.5'
param memory string = '1Gi'
param minReplicas int = 1
param maxReplicas int = 10
param acrLoginServer string = ''

resource app 'Microsoft.App/containerApps@2023-05-01' = {
  name: name
  location: location
  tags: {
    'azd-service-name': 'backend'
  }
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${identityId}': {}
    }
  }
  properties: {
    managedEnvironmentId: environmentId
    configuration: {
      secrets: [
        {
          name: 'redis-url'
          value: redisUrl
        }
      ]
      registries: !empty(acrLoginServer) ? [
        {
          server: acrLoginServer
          identity: identityId
        }
      ] : []
      ingress: {
        external: true
        targetPort: 8000
        transport: 'http'
        corsPolicy: {
          allowedOrigins: [ allowedOrigins ]
          allowedMethods: [ 'GET', 'POST', 'PUT', 'DELETE', 'OPTIONS' ]
          allowedHeaders: [ '*' ]
          maxAge: 3600
        }
      }
    }
    template: {
      containers: [
        {
          name: 'backend'
          image: image
          resources: { cpu: json(cpu), memory: memory }
          env: [
            { name: 'AZURE_CLIENT_ID', value: identityClientId }
            { name: 'AZURE_STORAGE_ACCOUNT_URL', value: storageAccountUrl }
            { name: 'AZURE_SEARCH_ENDPOINT', value: searchEndpoint }
            { name: 'AZURE_KEYVAULT_URL', value: keyvaultUrl }
            { name: 'REDIS_URL', secretRef: 'redis-url' }
            { name: 'AZURE_FOUNDRY_ENDPOINT', value: aiEndpoint }
            { name: 'AZURE_FOUNDRY_MODEL_DEPLOYMENT', value: aiModelDeployment }
            { name: 'AZURE_SEARCH_INDEX_NAME', value: searchIndexName }
            { name: 'AZURE_STORAGE_CONTAINER_NAME', value: storageContainerName }
            { name: 'AZURE_SEARCH_CONNECTION_ID', value: searchConnectionId }
            { name: 'ALLOWED_ORIGINS', value: allowedOrigins }
            { name: 'APP_ENV', value: 'production' }
            { name: 'DEV_AUTH_ENABLED', value: 'true' }
            { name: 'THREAD_STORE_BACKEND', value: 'cosmosdb' }
            { name: 'COSMOS_DB_ENDPOINT', value: cosmosDbEndpoint }
          ]
        }
      ]
      scale: {
        minReplicas: minReplicas
        maxReplicas: maxReplicas
        rules: [
          {
            name: 'http-scaling'
            http: { metadata: { concurrentRequests: '50' } }
          }
        ]
      }
    }
  }
}

output fqdn string = app.properties.configuration.ingress.fqdn
