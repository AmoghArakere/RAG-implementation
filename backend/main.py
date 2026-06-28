"""FastAPI app exposing the RAG backend: upload documents and chat over them."""
import io

import fitz  # PyMuPDF
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import rag

app = FastAPI(title="RAGbot", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    question: str


def extract_text(filename: str, data: bytes) -> str:
    """Extract plain text from an uploaded file (pdf via PyMuPDF, else decode)."""
    name = filename.lower()
    if name.endswith(".pdf"):
        with fitz.open(stream=io.BytesIO(data), filetype="pdf") as doc:
            return "\n".join(page.get_text() for page in doc)
    if name.endswith((".txt", ".md", ".markdown")):
        return data.decode("utf-8", errors="ignore")
    raise HTTPException(
        status_code=400,
        detail="Unsupported file type. Upload a .pdf, .txt, or .md file.",
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file.")

    text = extract_text(file.filename, data)
    if not text.strip():
        raise HTTPException(status_code=400, detail="No extractable text found in file.")

    chunks_added = rag.add_document(file.filename, text)
    return {"filename": file.filename, "chunks_added": chunks_added}


@app.post("/chat")
def chat(req: ChatRequest):
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    return rag.answer_question(question)
