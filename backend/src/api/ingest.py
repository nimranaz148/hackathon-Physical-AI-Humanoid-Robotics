from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from starlette.responses import JSONResponse
import os

from src.services.document_loader import DocumentLoader
from src.services.embedding_service import EmbeddingService
from src.services.vector_store_service import VectorStoreService
from src.api.security import get_api_key
from src.core.config import settings

router = APIRouter()

@router.post("/ingest", summary="Trigger the document ingestion process", dependencies=[Depends(get_api_key)])
async def ingest_documents(background_tasks: BackgroundTasks):
    """
    Triggers the document ingestion process.
    Reads markdown files, chunks them, creates embeddings, and stores them in Qdrant.
    The process runs in the background.
    """
    
    # Find the textbook markdown docs. DOCS_PATH env var wins; otherwise look in
    # <repo>/docs (current layout), <repo>/docs/docs (old layout) and backend/docs
    # (copy the docs there when deploying only the backend folder).
    current_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.abspath(os.path.join(current_dir, "..", ".."))
    repo_dir = os.path.abspath(os.path.join(backend_dir, ".."))
    candidates = [
        settings.DOCS_PATH,
        os.path.join(repo_dir, "docs"),
        os.path.join(repo_dir, "docs", "docs"),
        os.path.join(backend_dir, "docs"),
    ]
    textbook_docs_path = next((p for p in candidates if p and os.path.isdir(p)), None)

    if not textbook_docs_path:
        raise HTTPException(
            status_code=404,
            detail=f"Textbook docs not found. Set DOCS_PATH. Tried: {[p for p in candidates if p]}",
        )

    async def run_ingestion():
        try:
            document_loader = DocumentLoader(docs_path=textbook_docs_path)
            embedding_service = EmbeddingService()
            vector_store_service = VectorStoreService()

            print("Starting document loading and chunking...")
            chunks = document_loader.load_and_chunk_documents()
            print(f"Loaded and chunked {len(chunks)} documents.")

            if not chunks:
                print("No documents found to ingest.")
                return

            print("Generating embeddings...")
            texts_to_embed = [chunk["content"] for chunk in chunks]
            embeddings = embedding_service.get_embeddings(texts_to_embed)
            print("Embeddings generated.")

            print("Recreating Qdrant collection and upserting vectors...")
            vector_store_service.recreate_collection(vector_size=len(embeddings[0]))
            upsert_result = vector_store_service.upsert_vectors(chunks, embeddings)
            print(f"Ingestion complete. Upsert status: {upsert_result}")

        except Exception as e:
            print(f"Error during ingestion: {e}")
            # Optionally log the error to a file or monitoring system

    background_tasks.add_task(run_ingestion)
    return JSONResponse(status_code=200, content={"message": "Ingestion process started in the background."})