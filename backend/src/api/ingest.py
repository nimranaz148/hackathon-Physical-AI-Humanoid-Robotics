from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from starlette.responses import JSONResponse
from typing import Optional
import os

from src.services.document_loader import DocumentLoader
from src.services.embedding_service import EmbeddingService
from src.services.vector_store_service import VectorStoreService
from src.api.security import get_api_key
from src.core.config import settings

router = APIRouter()


def find_docs_path() -> Optional[str]:
    """Find the textbook markdown docs.

    DOCS_PATH env var wins; otherwise look in <repo>/docs (current layout),
    <repo>/docs/docs (old layout) and backend/docs (copy the docs there when
    deploying only the backend folder).
    """
    current_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.abspath(os.path.join(current_dir, "..", ".."))
    repo_dir = os.path.abspath(os.path.join(backend_dir, ".."))
    candidates = [
        settings.DOCS_PATH,
        os.path.join(repo_dir, "docs"),
        os.path.join(repo_dir, "docs", "docs"),
        os.path.join(backend_dir, "docs"),
    ]
    return next((p for p in candidates if p and os.path.isdir(p)), None)


def run_ingestion(docs_path: str) -> None:
    """Load and chunk the docs, embed them and (re)build the vector collection."""
    try:
        document_loader = DocumentLoader(docs_path=docs_path)
        embedding_service = EmbeddingService()
        vector_store_service = VectorStoreService()

        print(f"Starting document loading and chunking from {docs_path}...")
        chunks = document_loader.load_and_chunk_documents()
        print(f"Loaded and chunked {len(chunks)} documents.")

        if not chunks:
            print("No documents found to ingest.")
            return

        print("Generating embeddings...")
        texts_to_embed = [chunk["content"] for chunk in chunks]
        embeddings = embedding_service.get_embeddings(texts_to_embed)
        print("Embeddings generated.")

        print("Recreating vector collection and upserting vectors...")
        vector_store_service.recreate_collection(vector_size=len(embeddings[0]))
        upsert_result = vector_store_service.upsert_vectors(chunks, embeddings)
        print(f"Ingestion complete. Upsert status: {upsert_result}")

    except Exception as e:
        print(f"Error during ingestion: {e}")


def start_auto_ingest() -> None:
    """Ingest the docs in a background thread if the vector store is empty.

    Needed for local Qdrant mode, whose storage is lost when the server's disk
    is reset (e.g. a Hugging Face Space restart). Runs at import time so it also
    works when the routes are served by another app (Gradio on HF Spaces).
    """
    import threading
    from src.services.vector_store_service import collection_has_data

    def worker():
        try:
            if collection_has_data():
                print("Vector store already has data; skipping auto-ingest.")
                return
            docs_path = find_docs_path()
            if not docs_path:
                print("Auto-ingest skipped: textbook docs not found (set DOCS_PATH).")
                return
            run_ingestion(docs_path)
        except Exception as e:
            print(f"Auto-ingest failed: {e}")

    threading.Thread(target=worker, name="auto-ingest", daemon=True).start()


@router.post("/ingest", summary="Trigger the document ingestion process", dependencies=[Depends(get_api_key)])
async def ingest_documents(background_tasks: BackgroundTasks):
    """
    Triggers the document ingestion process.
    Reads markdown files, chunks them, creates embeddings, and stores them in the vector store.
    The process runs in the background.
    """
    textbook_docs_path = find_docs_path()
    if not textbook_docs_path:
        raise HTTPException(
            status_code=404,
            detail="Textbook docs not found. Set DOCS_PATH.",
        )

    background_tasks.add_task(run_ingestion, textbook_docs_path)
    return JSONResponse(status_code=200, content={"message": "Ingestion process started in the background."})
