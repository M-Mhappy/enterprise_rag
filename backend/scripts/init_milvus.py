from app.core.config import settings
from app.core.milvus_client import ensure_collection


if __name__ == "__main__":
    print(ensure_collection())
    print(
        ensure_collection(
            collection_name=settings.milvus_structure_collection,
            include_structure_text=True,
        )
    )
