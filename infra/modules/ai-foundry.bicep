// Azure AI Services (AIServices kind) with project and gpt-4o deployment.
// Uses the NEW Foundry approach: AIServices + project (not Hub/Project ML workspaces).

param name string
param location string
param modelDeployment string = 'gpt-4o'
param projectName string = 'ragagent'
param principalId string
param searchServiceName string
param searchServiceResourceId string

// ── AI Services account ──────────────────────────────────────────────
resource aiAccount 'Microsoft.CognitiveServices/accounts@2025-04-01-preview' = {
  name: name
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    customSubDomainName: name
    publicNetworkAccess: 'Enabled'
    allowProjectManagement: true
  }
}

// ── Foundry project under the AI Services account ────────────────────
resource project 'Microsoft.CognitiveServices/accounts/projects@2025-04-01-preview' = {
  parent: aiAccount
  name: projectName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    displayName: 'RAG Agent Project'
  }
}

// ── Model deployment (gpt-4o with Agent v2 support) ──────────────────
resource deployment 'Microsoft.CognitiveServices/accounts/deployments@2025-04-01-preview' = {
  parent: aiAccount
  name: modelDeployment
  sku: {
    name: 'GlobalStandard'
    capacity: 10
  }
  properties: {
    model: {
      format: 'OpenAI'
      name: 'gpt-4o'
      version: '2024-11-20'
    }
  }
}

// ── RBAC: Cognitive Services OpenAI User ─────────────────────────────
var cogOpenAIUser = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'

resource aiRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiAccount.id, principalId, cogOpenAIUser)
  scope: aiAccount
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', cogOpenAIUser)
    principalId: principalId
    principalType: 'ServicePrincipal'
  }
}

// ── RBAC: Azure AI Developer ─────────────────────────────────────────
var azureAIDeveloper = '64702f94-c441-49e6-a78b-ef80e0188fee'

resource aiDevRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiAccount.id, principalId, azureAIDeveloper)
  scope: aiAccount
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', azureAIDeveloper)
    principalId: principalId
    principalType: 'ServicePrincipal'
  }
}

// ── RBAC: Cognitive Services User (data-plane actions for Agents API) ─
var cogServicesUser = 'a97b65f3-24c7-4388-baec-2e87135dc908'

resource cogUserRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiAccount.id, principalId, cogServicesUser)
  scope: aiAccount
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', cogServicesUser)
    principalId: principalId
    principalType: 'ServicePrincipal'
  }
}

// ── RBAC: Cognitive Services Contributor (management actions for Agents API) ─
var cogServicesContributor = '25fbc0a9-bd7c-42a3-aa1a-3b75d497ee68'

resource cogContribRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiAccount.id, principalId, cogServicesContributor)
  scope: aiAccount
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', cogServicesContributor)
    principalId: principalId
    principalType: 'ServicePrincipal'
  }
}

// ── AI Search connection in the project ───────────────────────────────
var searchConnectionName = '${name}-search-connection'

resource searchConnection 'Microsoft.CognitiveServices/accounts/projects/connections@2025-04-01-preview' = {
  parent: project
  name: searchConnectionName
  properties: {
    authType: 'AAD'
    category: 'CognitiveSearch'
    target: 'https://${searchServiceName}.search.windows.net'
    isSharedToAll: false
    metadata: {
      ApiVersion: '2024-05-01-preview'
      DeploymentApiVersion: '2023-11-01'
      ResourceId: searchServiceResourceId
    }
    useWorkspaceManagedIdentity: true
  }
}

// ── Outputs ─────────────────────────────────────────────────────────
output endpoint string = '${aiAccount.properties.endpoint}api/projects/${projectName}'
output aiServicesEndpoint string = aiAccount.properties.endpoint
output projectResourceId string = project.id
output searchConnectionId string = searchConnection.id
