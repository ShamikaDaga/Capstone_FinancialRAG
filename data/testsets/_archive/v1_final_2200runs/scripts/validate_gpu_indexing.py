import sys
import shutil
from pathlib import Path

# Add backend to path so imports work
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core import config
import app.indexing.stores

_real_parse_corpus = app.indexing.stores.parse_corpus

def mock_parse_corpus():
    print("Mocking parse_corpus to return only 5 documents for validation test...")
    docs = _real_parse_corpus()
    print(f"Total documents originally: {len(docs)}")
    return docs[:5]

app.indexing.stores.parse_corpus = mock_parse_corpus

if __name__ == "__main__":
    print("Running validation test...")
    # Isolate cache for testing
    val_cache = config.CACHE_DIR / "validation_test"
    if val_cache.exists():
        shutil.rmtree(val_cache)
    val_cache.mkdir(parents=True, exist_ok=True)
    config.CACHE_DIR = val_cache
    
    bundle = app.indexing.stores.build_or_load_bundle()
    
    print("\n--- VALIDATION RESULTS ---")
    print("Validation test completed successfully.")
    print(f"Number of chunks embedded: {len(bundle.chunks)}")
    print(f"Embeddings shape: {bundle.embeddings.shape}")
    
    # Cleanup validation cache
    shutil.rmtree(val_cache)
