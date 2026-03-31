# Deployment Guide

This project is easiest to deploy with:

- backend: Render
- frontend: Vercel
- database: MongoDB Atlas

## 1. MongoDB Atlas

Create a free Atlas cluster, create a database user, and copy the SRV connection string. MongoDB documents recommend using the `mongodb+srv://` format when possible.

Example:

```text
mongodb+srv://USERNAME:PASSWORD@cluster0.xxxxx.mongodb.net/?retryWrites=true&w=majority
```

Sources:

- https://www.mongodb.com/docs/guides/atlas/connection-string/
- https://www.mongodb.com/docs/atlas/connect-to-database-deployment/

## 2. Backend on Render

Render documents a FastAPI deployment with:

- build command: `pip install -r requirements.txt`
- start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`

This repo includes [render.yaml](C:/Users/Anushka/Fraud_detection/render.yaml) adapted for the `backend/` package.

### Render steps

1. Push this repo to GitHub.
2. In Render, create a new Web Service from the repo.
3. Confirm these settings:
   - Build Command: `pip install -r backend/requirements.txt`
   - Start Command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
4. Add environment variables:
   - `MONGO_URI`
   - `MONGO_DB_NAME=fraud_saas`
   - `JWT_SECRET`
   - `JWT_ALGORITHM=HS256`
   - `ACCESS_TOKEN_EXPIRY_MINUTES=120`
   - `MODEL_PATH=models/fraud_detector.joblib`
5. After Vercel gives you the frontend URL, add:
   - `CORS_ORIGINS=https://your-frontend.vercel.app`

Source:

- https://render.com/docs/deploy-fastapi

## 3. Frontend on Vercel

Vercel supports Vite apps directly. This repo includes [vercel.json](C:/Users/Anushka/Fraud_detection/frontend/vercel.json) so SPA routing works.

### Vercel steps

1. In Vercel, import the same GitHub repo.
2. Set the project root to `frontend`.
3. Framework preset: `Vite`
4. Add environment variable:
   - `VITE_API_BASE_URL=https://your-backend.onrender.com`
5. Deploy.

Sources:

- https://vercel.com/docs/frameworks/frontend/vite
- https://vercel.com/kb/guide/deploying-react-with-vercel

## 4. Final Wiring

After both deployments are live:

1. Copy the Vercel production URL.
2. Update Render `CORS_ORIGINS` with that URL.
3. Redeploy the backend.
4. Test:
   - signup
   - login
   - CSV upload
   - explanation
   - download scored CSV
   - history
