"""Create the Azure AI Search index used by the RAG backend.

Usage:
    python scripts/create_search_index.py

Requires AZURE_SEARCH_ENDPOINT env var (uses DefaultAzureCredential).
"""

import asyncio
import os

from azure.identity.aio import DefaultAzureCredential
from azure.search.documents.indexes.aio import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchableField,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SimpleField,
)

INDEX_NAME = os.getenv("AZURE_SEARCH_INDEX_NAME", "rag-documents")


async def main() -> None:
    endpoint = os.environ["AZURE_SEARCH_ENDPOINT"]
    credential = DefaultAzureCredential()

    fields = [
        SimpleField(name="id", type=SearchFieldDataType.String, key=True),
        SimpleField(
            name="user_id",
            type=SearchFieldDataType.String,
            filterable=True,
        ),
        SimpleField(
            name="session_id",
            type=SearchFieldDataType.String,
            filterable=True,
        ),
        SimpleField(
            name="document_id",
            type=SearchFieldDataType.String,
            filterable=True,
        ),
        SearchableField(name="content", type=SearchFieldDataType.String),
        SimpleField(name="title", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="filename", type=SearchFieldDataType.String, filterable=True),
        SimpleField(name="chunk_index", type=SearchFieldDataType.Int32, filterable=True),
    ]

    index = SearchIndex(name=INDEX_NAME, fields=fields)

    async with SearchIndexClient(endpoint, credential) as client:
        result = await client.create_or_update_index(index)
        print(f"Index '{result.name}' created / updated.")

    await credential.close()


if __name__ == "__main__":
    asyncio.run(main())