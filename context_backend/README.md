# YouTube RAG

A modular Retrieval-Augmented Generation starter project for asking questions about YouTube transcripts.

## Structure

- `rag/ingestion`: load and clean transcripts
- `rag/chunking`: split transcripts into searchable chunks
- `rag/embeddings`: create vector embeddings
- `rag/vectorstore`: persist vectors with ChromaDB
- `rag/retrieval`: retrieve and rerank context
- `rag/generation`: build prompts and call an LLM
- `rag/pipeline`: compose indexing and query workflows
- `data/raw`: source transcripts
- `data/processed`: cleaned transcripts
- `vectorstore`: local ChromaDB data

## Setup

Create and activate a virtual environment, then install dependencies from `requirements.txt`.
Copy your API credentials into `.env` when enabling an LLM provider.

Run tests with `pytest` from this directory.
# Render storage and model cache

Render's filesystem is ephemeral unless a persistent disk is attached. ChromaDB
data stored under `CHROMA_PATH` can be lost on service replacement or restart
without such a disk. Mount a persistent disk and set `CHROMA_PATH` to its mount
path to retain indexed data. The Hugging Face model cache is stored under
`/tmp/huggingface` in the container and may need to be downloaded again after a
new instance starts. Keep this cache separate from the ChromaDB directory.
