# React Frontend

This folder contains the first user-facing React client for the fraud detection SaaS workflow.

## Included Screens

- login
- signup
- CSV upload
- latest fraud summary
- suspicious row preview
- upload history comparison
- scored CSV download button

## Setup

1. Copy `.env.example` to `.env`
2. Install dependencies:

```powershell
cd frontend
npm install
```

3. Run the frontend:

```powershell
npm run dev
```

4. Make sure the backend is already running at `http://127.0.0.1:8000`

## Current Backend Dependency

The React app expects these backend routes:

- `POST /api/auth/register`
- `POST /api/auth/login`
- `POST /api/predict/upload`
- `GET /api/history`
