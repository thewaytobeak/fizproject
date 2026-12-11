"""FastAPI application entry point (REST + OpenAPI/Swagger)."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.models
from app.api import api_router

app = FastAPI(
    title="Портал проверки лабораторных отчетов УрФУ",
    description="Backend for the physics lab report checking portal (ТЗ, кафедра физики УрФУ)",
    version="0.1.0",
)

# dev-friendly CORS; restrict in production via env
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "backend"}
