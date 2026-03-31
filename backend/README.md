# Backend Scaffold

This folder contains the starter FastAPI backend for the multi-user fraud detection SaaS version.

## Planned Capabilities

- JWT-based registration and login
- MongoDB-backed users and upload history
- single-transaction prediction
- CSV upload and fraud scoring
- per-user analysis history

## Run Locally

1. Create a `.env` from `.env.example`
2. Install dependencies from `backend/requirements.txt`
3. Start MongoDB locally or point `MONGO_URI` to MongoDB Atlas
4. Run:

```powershell
.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

## First API Endpoints

- `POST /api/auth/register`
- `POST /api/auth/login`
- `POST /api/predict/single`
- `POST /api/predict/upload`
- `GET /api/history`
- `GET /api/health`
