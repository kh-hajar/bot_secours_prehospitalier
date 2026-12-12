import os
from fastapi import FastAPI

app = FastAPI(title="Secours TALN Agent API", version="0.1.0")


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "ollama_url": os.getenv("OLLAMA_BASE_URL", "http://ollama:11434"),
        "qdrant_url": os.getenv("QDRANT_URL", "http://qdrant:6333"),
    }