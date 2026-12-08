"""Ephemeral, patient-filtered Chroma retrieval; no patient vectors persist on disk."""
import uuid
from .document_processor import to_chunks
from .embedding_service import get_embeddings
from .llm_service import answer


def run(question, records, patient_id, history=()):
    from langchain_chroma import Chroma
    docs = to_chunks(records)
    if not docs:
        context = 'No patient records were available.'
    else:
        # Per-request ephemeral store prevents cross-patient vector reuse and persistence.
        store = Chroma.from_documents(docs, get_embeddings(), collection_name=f'hms_{patient_id}_{uuid.uuid4().hex}')
        try:
            hits = store.similarity_search(question, k=min(6, len(docs)), filter={'patient_id': patient_id})
        finally:
            store.delete_collection()
        context = '\n'.join(
            f"[{item.metadata.get('source', 'Unknown source')} — {item.metadata.get('date', 'date unavailable')}] {item.page_content}"
            for item in hits
        ) or 'No relevant records were retrieved.'
    return answer(question, context, history)
