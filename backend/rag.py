"""Core RAG logic: chunking, embeddings (OpenRouter), storage (LanceDB), retrieval."""
import os
import uuid

import lancedb
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
CHAT_MODEL = os.getenv("CHAT_MODEL", "openai/gpt-4o-mini")
EMBED_MODEL = os.getenv("EMBED_MODEL", "openai/text-embedding-3-small")
LANCEDB_PATH = os.getenv("LANCEDB_PATH", "./lancedb")
TABLE_NAME = "documents"

db = lancedb.connect(LANCEDB_PATH)

_client: OpenAI | None = None


def get_client() -> OpenAI:
    """Lazily build the OpenRouter client so the app imports without a key set."""
    global _client
    if _client is None:
        if not OPENROUTER_API_KEY:
            raise RuntimeError(
                "OPENROUTER_API_KEY is not set. Copy backend/.env.example to "
                "backend/.env and add your key from https://openrouter.ai/keys"
            )
        _client = OpenAI(
            base_url="https://openrouter.ai/api/v1", api_key=OPENROUTER_API_KEY
        )
    return _client


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 100) -> list[str]:
    """Split text into overlapping, word-aware chunks of roughly chunk_size chars."""
    words = text.split()
    if not words:
        return []

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for word in words:
        current.append(word)
        current_len += len(word) + 1
        if current_len >= chunk_size:
            chunks.append(" ".join(current))
            # keep an overlap of trailing words for context continuity
            overlap_words: list[str] = []
            overlap_len = 0
            for w in reversed(current):
                overlap_len += len(w) + 1
                overlap_words.insert(0, w)
                if overlap_len >= overlap:
                    break
            current = overlap_words
            current_len = sum(len(w) + 1 for w in current)

    if current:
        chunks.append(" ".join(current))
    return chunks


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts via the OpenRouter embeddings endpoint."""
    if not texts:
        return []
    resp = get_client().embeddings.create(model=EMBED_MODEL, input=texts)
    # preserve input order
    items = sorted(resp.data, key=lambda d: d.index)
    return [item.embedding for item in items]


def _get_table():
    if TABLE_NAME in db.table_names():
        return db.open_table(TABLE_NAME)
    return None


def add_document(filename: str, text: str) -> int:
    """Chunk, embed and store a document. Returns the number of chunks stored."""
    chunks = chunk_text(text)
    if not chunks:
        return 0

    vectors = embed_texts(chunks)
    records = [
        {
            "id": str(uuid.uuid4()),
            "text": chunk,
            "source": filename,
            "vector": vector,
        }
        for chunk, vector in zip(chunks, vectors)
    ]

    table = _get_table()
    if table is None:
        # creating from data lets LanceDB infer the vector dimension automatically
        db.create_table(TABLE_NAME, data=records)
    else:
        table.add(records)
    return len(records)


def retrieve(query: str, k: int = 4) -> list[dict]:
    """Embed the query and return the top-k most similar chunks."""
    table = _get_table()
    if table is None:
        return []

    query_vector = embed_texts([query])[0]
    hits = table.search(query_vector).limit(k).to_list()
    return [
        {
            "text": hit["text"],
            "source": hit["source"],
            "score": hit.get("_distance"),
        }
        for hit in hits
    ]


def build_messages(query: str, chunks: list[dict]) -> list[dict]:
    """Build the chat messages, grounding the model in the retrieved context."""
    context = "\n\n".join(
        f"[Source: {c['source']}]\n{c['text']}" for c in chunks
    )
    system = (
        "You are a helpful assistant that answers questions using ONLY the "
        "provided context. If the answer is not in the context, say you don't "
        "know. Cite the source filenames you used."
    )
    user = f"Context:\n{context}\n\nQuestion: {query}"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def answer_question(query: str, k: int = 4) -> dict:
    """Full RAG step: retrieve context, then ask the chat model."""
    chunks = retrieve(query, k=k)
    if not chunks:
        return {
            "answer": "No documents have been uploaded yet, so I have nothing to search.",
            "sources": [],
        }

    messages = build_messages(query, chunks)
    completion = get_client().chat.completions.create(
        model=CHAT_MODEL, messages=messages
    )
    answer = completion.choices[0].message.content

    seen = []
    for c in chunks:
        if c["source"] not in seen:
            seen.append(c["source"])
    return {"answer": answer, "sources": seen}
