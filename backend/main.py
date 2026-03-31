from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import settings
from backend.routes import auth, history, predict

app = FastAPI(
    title="Fraud Detection as a Service",
    version="0.1.0",
    description="Multi-user fraud detection backend with authentication, CSV upload scoring, and analysis history.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(predict.router, prefix="/api/predict", tags=["predict"])
app.include_router(history.router, prefix="/api/history", tags=["history"])


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
