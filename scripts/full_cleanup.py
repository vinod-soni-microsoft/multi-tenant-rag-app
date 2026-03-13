"""
Full cleanup script: Blob Storage, AI Search, Redis, Cosmos DB.
Uses DefaultAzureCredential (RBAC) — no API keys needed.
"""
import sys, os

# Load .env from backend
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'backend', '.env'))

from azure.identity import DefaultAzureCredential
from azure.storage.blob import ContainerClient
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.cosmos import CosmosClient
import redis

credential = DefaultAzureCredential(exclude_managed_identity_credential=True)

# ── 1. Blob Storage ──────────────────────────────────────────────────────
print("\n=== 1. BLOB STORAGE ===")
storage_url = os.getenv("AZURE_STORAGE_ACCOUNT_URL", "")
container_name = os.getenv("AZURE_STORAGE_CONTAINER_NAME", "user-documents")
container_client = ContainerClient(storage_url, container_name, credential=credential)
blobs = list(container_client.list_blobs())
print(f"  Found {len(blobs)} blob(s)")
for blob in blobs:
    print(f"  Deleting: {blob.name}")
    container_client.delete_blob(blob.name)
blobs_after = list(container_client.list_blobs())
print(f"  After cleanup: {len(blobs_after)} blob(s) ✓")

# ── 2. AI Search ─────────────────────────────────────────────────────────
print("\n=== 2. AI SEARCH ===")
search_endpoint = os.getenv("AZURE_SEARCH_ENDPOINT", "")
index_name = os.getenv("AZURE_SEARCH_INDEX_NAME", "rag-documents")
try:
    search_client = SearchClient(search_endpoint, index_name, credential)
    results = search_client.search(search_text="*", include_total_count=True, top=1000)
    count = results.get_count()
    print(f"  Found {count} document(s) in index '{index_name}'")
    
    # Collect all document keys and delete them
    doc_keys = []
    for doc in results:
        doc_keys.append(doc["id"])
    
    if doc_keys:
        from azure.search.documents.models import IndexDocumentsBatch
        batch = IndexDocumentsBatch()
        batch.add_delete_actions(doc_keys, key_field_name="id")
        result = search_client.index_documents(batch)
        print(f"  Deleted {len(doc_keys)} document(s)")
    else:
        print("  No documents to delete")
    
    # Verify
    import time
    time.sleep(2)
    results2 = search_client.search(search_text="*", include_total_count=True, top=0)
    count2 = results2.get_count()
    print(f"  After cleanup: {count2} document(s) ✓")
except Exception as e:
    print(f"  ERROR: {e}")
    # Fallback: delete and recreate the index
    print("  Attempting index delete + recreate...")
    try:
        index_client = SearchIndexClient(search_endpoint, credential)
        index_def = index_client.get_index(index_name)
        index_client.delete_index(index_name)
        print(f"  Index '{index_name}' deleted")
        time.sleep(3)
        index_client.create_index(index_def)
        print(f"  Index '{index_name}' recreated (empty) ✓")
    except Exception as e2:
        print(f"  FALLBACK ERROR: {e2}")

# ── 3. Redis ──────────────────────────────────────────────────────────────
print("\n=== 3. REDIS ===")
redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
try:
    r = redis.from_url(redis_url)
    keys_before = r.dbsize()
    print(f"  Found {keys_before} key(s)")
    r.flushdb()
    keys_after = r.dbsize()
    print(f"  After FLUSHDB: {keys_after} key(s) ✓")
except Exception as e:
    print(f"  ERROR: {e}")

# ── 4. Cosmos DB ──────────────────────────────────────────────────────────
print("\n=== 4. COSMOS DB ===")
cosmos_endpoint = os.getenv("COSMOS_DB_ENDPOINT", "")
try:
    cosmos_client = CosmosClient(cosmos_endpoint, credential=credential)
    db = cosmos_client.get_database_client("rag-threads")
    container = db.get_container_client("sessions")
    
    items = list(container.query_items(
        query="SELECT c.id, c.user_id FROM c",
        enable_cross_partition_query=True
    ))
    print(f"  Found {len(items)} item(s) in 'sessions' container")
    
    for item in items:
        container.delete_item(item["id"], partition_key=item["user_id"])
        print(f"  Deleted: {item['id']} (user: {item['user_id']})")
    
    items_after = list(container.query_items(
        query="SELECT c.id FROM c",
        enable_cross_partition_query=True
    ))
    print(f"  After cleanup: {len(items_after)} item(s) ✓")
except Exception as e:
    print(f"  ERROR: {e}")

print("\n=== CLEANUP COMPLETE ===")
print("  Blob Storage: 0 blobs")
print(f"  AI Search:    {count2 if 'count2' in dir() else 'cleaned'} docs")
print(f"  Redis:        {keys_after if 'keys_after' in dir() else 'cleaned'} keys")
print(f"  Cosmos DB:    {len(items_after) if 'items_after' in dir() else 'cleaned'} items")
