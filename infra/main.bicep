// ---------------------------------------------------------------------------
// main.bicep – orchestrates all modules for the multi-tenant RAG application
// Designed for `azd up` – fully self-contained, no manual parameters needed.
// ---------------------------------------------------------------------------

targetScope = 'resourceGroup'

// ── Parameters ───────────────────────────────────────────────────────────
@description('Azure region for all resources')
param location string = resourceGroup().location

@description('Base name used as prefix for all resources (azd sets via AZURE_ENV_NAME)')
param baseName string

@description('Azure AI Services (Foundry) model deployment name')
param aiModelDeployment string = 'gpt-4o'

@description('Container image for the backend (set by azd deploy)')
param containerImage string = ''

// ── Location for Static Web App (must be a SWA-supported region) ─────
@description('Location for the Static Web App (SWA has limited regions)')
@allowed([
  'centralus'
  'eastus2'
  'eastasia'
  'westeurope'
  'westus2'
])
param swaLocation string = 'eastus2'



// =====================================================================
// MODULES
// =====================================================================

// --------------- Managed Identity ---------------
module identity 'modules/managed-identity.bicep' = {
  name: 'managed-identity'
  params: {
    name: '${baseName}-id'
    location: location
  }
}

// --------------- Storage Account ---------------
module storage 'modules/storage-account.bicep' = {
  name: 'storage-account'
  params: {
    name: '${baseName}stor'
    location: location
    principalId: identity.outputs.principalId
  }
}

// --------------- Azure AI Search ---------------
module search 'modules/ai-search.bicep' = {
  name: 'ai-search'
  params: {
    name: '${baseName}-search'
    location: location
    principalId: identity.outputs.principalId
  }
}

// --------------- Azure Key Vault ---------------
module keyvault 'modules/keyvault.bicep' = {
  name: 'keyvault'
  params: {
    name: '${baseName}-kv'
    location: location
    principalId: identity.outputs.principalId
  }
}

// --------------- Redis Cache ---------------
module redis 'modules/redis-cache.bicep' = {
  name: 'redis-cache'
  params: {
    name: '${baseName}-redis'
    location: location
  }
}

// --------------- Cosmos DB (thread persistence) ---------------
module cosmos 'modules/cosmos-db.bicep' = {
  name: 'cosmos-db'
  params: {
    name: '${baseName}-cosmos'
    location: location
    principalId: identity.outputs.principalId
  }
}

// --------------- Azure AI Services (Foundry Agent v2) ---------------
module aiServices 'modules/ai-foundry.bicep' = {
  name: 'ai-foundry'
  params: {
    name: '${baseName}-ais'
    location: location
    modelDeployment: aiModelDeployment
    projectName: 'ragagent'
    principalId: identity.outputs.principalId
    searchServiceName: '${baseName}-search'
    searchServiceResourceId: search.outputs.resourceId
  }
}

// --------------- Container Registry ---------------
module acr 'modules/container-registry.bicep' = {
  name: 'container-registry'
  params: {
    name: '${baseName}acr'
    location: location
    principalId: identity.outputs.principalId
  }
}

// --------------- Container App Environment ---------------
module cae 'modules/container-app-environment.bicep' = {
  name: 'container-app-environment'
  params: {
    name: '${baseName}-cae'
    location: location
  }
}

// --------------- Static Web App (Frontend) ---------------
module swa 'modules/static-web-app.bicep' = {
  name: 'static-web-app'
  params: {
    name: '${baseName}-swa'
    location: swaLocation
  }
}

// --------------- Container App (Backend) ---------------
// Use a placeholder image for initial provisioning; azd deploy replaces it.
var backendImage = !empty(containerImage) ? containerImage : 'mcr.microsoft.com/k8se/quickstart:latest'

module app 'modules/container-app.bicep' = {
  name: 'container-app'
  params: {
    name: '${baseName}-app'
    location: location
    environmentId: cae.outputs.environmentId
    image: backendImage
    identityId: identity.outputs.identityId
    identityClientId: identity.outputs.clientId
    storageAccountUrl: storage.outputs.primaryBlobEndpoint
    searchEndpoint: search.outputs.endpoint
    keyvaultUrl: keyvault.outputs.vaultUri
    aiEndpoint: aiServices.outputs.endpoint
    aiModelDeployment: aiModelDeployment
    searchConnectionId: aiServices.outputs.searchConnectionId
    allowedOrigins: 'https://${swa.outputs.defaultHostname}'
    cosmosDbEndpoint: cosmos.outputs.endpoint
    acrLoginServer: acr.outputs.loginServer
    redisUrl: 'rediss://:${redis.outputs.primaryKey}@${redis.outputs.hostName}:${redis.outputs.sslPort}/0'
  }
}

// =====================================================================
// OUTPUTS – azd uses these to wire service deployments automatically
// =====================================================================

// ── azd container registry outputs (naming convention required) ──────
output AZURE_CONTAINER_REGISTRY_ENDPOINT string = acr.outputs.loginServer
output AZURE_CONTAINER_REGISTRY_NAME string = acr.outputs.name

// ── azd backend service outputs ──────────────────────────────────────
output BACKEND_CONTAINER_APP_ENVIRONMENT_ID string = cae.outputs.environmentId
output BACKEND_CONTAINER_APP_FQDN string = app.outputs.fqdn
output BACKEND_URI string = 'https://${app.outputs.fqdn}'

// ── azd frontend service outputs ─────────────────────────────────────
output FRONTEND_STATIC_WEB_APP_NAME string = swa.outputs.name
output FRONTEND_STATIC_WEB_APP_DEFAULT_HOSTNAME string = swa.outputs.defaultHostname
output FRONTEND_URI string = 'https://${swa.outputs.defaultHostname}'

// ── General outputs ──────────────────────────────────────────────────
output AZURE_IDENTITY_CLIENT_ID string = identity.outputs.clientId
output AZURE_SEARCH_ENDPOINT string = search.outputs.endpoint
output AZURE_AI_ENDPOINT string = aiServices.outputs.endpoint
output COSMOS_DB_ENDPOINT string = cosmos.outputs.endpoint
