# RAGbot

A basic **Retrieval-Augmented Generation (RAG)** app. Upload documents (PDF, TXT, Markdown), then ask questions and get answers grounded in their content.

- **Backend:** FastAPI
- **Embeddings & LLM:** [OpenRouter](https://openrouter.ai/) (single API key for both)
- **Vector store:** LanceDB (local, embedded)
- **PDF parsing:** PyMuPDF
- **Frontend:** React (Vite) + Tailwind CSS

## How it works

```
Upload  ->  extract text  ->  chunk  ->  embed (OpenRouter)  ->  LanceDB
Ask     ->  embed query   ->  search LanceDB  ->  build context  ->  OpenRouter chat  ->  answer
```

## Prerequisites

- Python 3.10+
- Node.js 18+
- An OpenRouter API key: https://openrouter.ai/keys

## 1. Backend setup

```bash
cd backend
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

Create your `.env` from the example and add your key:

```bash
# Windows (PowerShell):
copy .env.example .env
# macOS/Linux:
# cp .env.example .env
```

Then edit `.env` and set `OPENROUTER_API_KEY`. You can also change `CHAT_MODEL`
and `EMBED_MODEL` (see the [OpenRouter models page](https://openrouter.ai/models)).

Run the backend:

```bash
uvicorn main:app --reload
```

The API is now at `http://localhost:8000` (interactive docs at `/docs`).

## 2. Frontend setup

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the URL Vite prints (default `http://localhost:5173`).

## Usage

1. Click **Upload document** and pick a `.pdf`, `.txt`, or `.md` file.
2. Wait for the confirmation chip showing how many chunks were indexed.
3. Type a question and press **Send**. The answer includes the source files used.

## Configuration

| Variable             | Default                          | Description                          |
| -------------------- | -------------------------------- | ------------------------------------ |
| `OPENROUTER_API_KEY` | _(required)_                     | Your OpenRouter API key              |
| `CHAT_MODEL`         | `openai/gpt-4o-mini`             | Model used to generate answers       |
| `EMBED_MODEL`        | `openai/text-embedding-3-small`  | Model used to embed documents/queries|
| `LANCEDB_PATH`       | `./lancedb`                      | Local path for the vector database   |

## Notes

- The vector database is stored on disk at `LANCEDB_PATH`. Delete that folder to reset the index.
- The LanceDB table is created on the first upload, so the embedding dimension is detected automatically. If you switch `EMBED_MODEL` to one with a different dimension, delete the `lancedb` folder first.
