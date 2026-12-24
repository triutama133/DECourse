// KopiKu on Azure: a data lake and a Data Factory pipeline, described in one file. It has three TODOs.
param location string = resourceGroup().location
param suffix string = uniqueString(resourceGroup().id) // storage names must be unique in the whole world

// ---- The data lake: a storage account with real folders (ADLS Gen2) ----
resource lake 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'kopiku${suffix}'
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' } // the cheapest: three copies in one building
  properties: {
    isHnsEnabled: true // "hierarchical namespace": this makes it a data lake
    allowBlobPublicAccess: false
    minimumTlsVersion: 'TLS1_2'
  }
}
resource blobs 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: lake
  name: 'default'
}
resource containers 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = [
  for name in ['raw', 'clean']: {
    parent: blobs
    name: name
  }
]

// ---- The Data Factory. "SystemAssigned" gives it its own identity, so it needs no password ----
resource factory 'Microsoft.DataFactory/factories@2018-06-01' = {
  name: 'kopiku-adf-${suffix}'
  location: location
  identity: { type: 'SystemAssigned' }
}

// ---- TODO 1: allow the factory to read and write files in the lake ----
// First run the pipeline without this and read the error. Then remove the // in front of the lines below and choose
// the role with the least rights that can still WRITE files:
//   2a2b9908-6ea1-4ae2-8e65-a410df84e7d1   Storage Blob Data Reader        read files
//   ba92f5b4-2d11-453d-a403-e96b0029c9fe   Storage Blob Data Contributor   read, write and delete files
//   b7e6dc6d-f1e8-4753-8033-0f276bb0955b   Storage Blob Data Owner         all of that, and change who has access
// var writer = 'PUT-THE-ROLE-ID-HERE'
// resource access 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
//   scope: lake
//   name: guid(lake.id, factory.id, writer)
//   properties: {
//     roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', writer)
//     principalId: factory.identity.principalId
//     principalType: 'ServicePrincipal'
//   }
// }

// ---- Linked service: where the lake is. There is no key in it: the factory uses its identity ----
resource lakeLink 'Microsoft.DataFactory/factories/linkedservices@2018-06-01' = {
  parent: factory
  name: 'kopiku_lake'
  properties: {
    type: 'AzureBlobFS'
    typeProperties: { url: lake.properties.primaryEndpoints.dfs }
  }
}

// ---- Datasets: the file we read, and the file we write ----
resource rawOrders 'Microsoft.DataFactory/factories/datasets@2018-06-01' = {
  parent: factory
  name: 'raw_orders_csv'
  properties: {
    type: 'DelimitedText'
    linkedServiceName: { referenceName: lakeLink.name, type: 'LinkedServiceReference' }
    typeProperties: {
      location: { type: 'AzureBlobFSLocation', fileSystem: 'raw', fileName: 'orders.csv' }
      columnDelimiter: ','
      firstRowAsHeader: true
    }
    schema: []
  }
}
resource cleanOrders 'Microsoft.DataFactory/factories/datasets@2018-06-01' = {
  parent: factory
  name: 'clean_orders_parquet'
  properties: {
    type: 'Parquet'
    linkedServiceName: { referenceName: lakeLink.name, type: 'LinkedServiceReference' }
    parameters: { folder: { type: 'String' } }
    typeProperties: {
      location: {
        type: 'AzureBlobFSLocation'
        fileSystem: 'clean'
        folderPath: { value: '@dataset().folder', type: 'Expression' }
        fileName: 'orders.parquet'
      }
      compressionCodec: 'snappy'
    }
    schema: []
  }
}

// ---- The pipeline: one Copy activity, CSV in, Parquet out ----
resource pipeline 'Microsoft.DataFactory/factories/pipelines@2018-06-01' = {
  parent: factory
  name: 'copy_orders'
  properties: {
    parameters: { run_date: { type: 'String' } }
    activities: [
      {
        name: 'csv_to_parquet'
        type: 'Copy'
        policy: {
          timeout: '0.00:10:00' // stop after 10 minutes; the default is 12 hours
          retry: 0 // TODO 2: networks fail sometimes. Try again 2 times before giving up
          retryIntervalInSeconds: 30
        }
        typeProperties: {
          source: { type: 'DelimitedTextSource', storeSettings: { type: 'AzureBlobFSReadSettings' } }
          sink: { type: 'ParquetSink', storeSettings: { type: 'AzureBlobFSWriteSettings' } }
          dataIntegrationUnits: 2 // the smallest computer that can copy: you pay per unit
        }
        inputs: [{ referenceName: rawOrders.name, type: 'DatasetReference' }]
        outputs: [
          {
            referenceName: cleanOrders.name
            type: 'DatasetReference'
            // TODO 3: every day overwrites the same file. Give each day its own folder instead:
            //         '@concat(\'orders/run_date=\', pipeline().parameters.run_date)'
            parameters: { folder: 'orders' }
          }
        ]
      }
    ]
  }
}

output lakeName string = lake.name
output factoryName string = factory.name
