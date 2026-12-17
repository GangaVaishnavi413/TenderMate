import re
import uuid


def _split_text(text, chunk_size=1000, overlap=150):
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start, end)
            if boundary > start:
                end = boundary
        chunks.append(text[start:end].strip())
        if end == len(text):
            break
        start = max(start + 1, end - overlap)
    return chunks


def create_tender_index(pages):
    """Create an in-memory Chroma collection with page metadata and local embeddings."""
    import chromadb
    from chromadb.config import Settings
    from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

    client = chromadb.Client(Settings(anonymized_telemetry=False))
    collection = client.create_collection(
        name=f"tender-{uuid.uuid4().hex}",
        embedding_function=SentenceTransformerEmbeddingFunction(
            model_name="all-MiniLM-L6-v2"
        ),
    )
    documents = []
    metadatas = []
    identifiers = []
    for page in pages:
        for index, chunk in enumerate(_split_text(page.get("text", ""))):
            documents.append(chunk)
            metadatas.append({"page": int(page["page"])})
            identifiers.append(f"page-{page['page']}-chunk-{index}")
    if documents:
        collection.add(ids=identifiers, documents=documents, metadatas=metadatas)
    return client, collection


def search_tender(collection, query, result_count=4):
    if collection.count() == 0:
        return []
    response = collection.query(
        query_texts=[query],
        n_results=min(result_count, collection.count()),
    )
    return [
        {"text": text, "page": metadata["page"]}
        for text, metadata in zip(
            response["documents"][0], response["metadatas"][0]
        )
    ]
