// Azure Static Web App – hosts the React SPA.
// Frontend calls the backend Container App directly via VITE_API_BASE_URL.

param name string
param location string

resource swa 'Microsoft.Web/staticSites@2023-12-01' = {
  name: name
  location: location
  tags: {
    'azd-service-name': 'frontend'
  }
  sku: { name: 'Free', tier: 'Free' }
  properties: {
    buildProperties: {
      skipGithubActionWorkflowGeneration: true   // azd handles deployment
    }
  }
}

output name string = swa.name
output defaultHostname string = swa.properties.defaultHostname
