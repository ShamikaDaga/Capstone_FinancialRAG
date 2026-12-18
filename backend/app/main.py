import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router

# The web app. The UI talks to it through the /api routes.
app = FastAPI(title="India Financial RAG Benchmark")
# CORS lets the web UI, which runs on a different port, call this server.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
# Adds all the routes from routes.py under /api.
app.include_router(router, prefix="/api")


@app.get("/")
def root():
    return {"status": "ok"}
