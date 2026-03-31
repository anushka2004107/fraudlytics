# Fraudlytics

Fraudlytics is a mini fraud operations platform built on the Kaggle credit card fraud dataset. It combines rule-based heuristics, a trained imbalanced-learning model, explainable AI, user accounts, upload history, and case review into one product-style system.

It is designed for MSc coursework, interviews, GitHub portfolios, and live demos.

## What It Does

- lets users sign up and log in
- accepts CSV uploads for fraud scoring
- combines ML probability and rule-based signals into a final hybrid risk score
- labels rows as `High Risk`, `Medium Risk`, or `Low Risk`
- highlights suspicious rows from the current upload
- provides row-level explanations for why a transaction looks suspicious
- saves upload history and fraud-rate comparisons per user
- creates a review queue with analyst case statuses and notes
- lets users download a fully scored CSV

## System Overview

Fraudlytics follows a simple fraud-operations architecture:

1. User uploads a CSV file.
2. Backend validates and scores each transaction.
3. The hybrid engine combines:
   `ML score + rule score -> final score`
4. The UI shows:
   current upload summary, suspicious rows, explanations, alert queue, and history.
5. Users can review flagged cases and save analyst decisions.

## Tech Stack

- Frontend: React + Vite
- Backend: FastAPI
- Database: MongoDB
- Model layer: scikit-learn, imbalanced-learn, XGBoost
- Explainability: local feature contribution workflow inspired by SHAP-style analysis
- Notebook workflow: Jupyter

## Key Features

- Hybrid fraud engine
  ML probability is combined with rule-based risk signals to mimic real fraud systems more closely than model-only scoring.

- Current-upload workspace
  The main screen focuses on the file currently being analyzed instead of mixing upload, history, and review into one page.

- Alert review queue
  Medium-risk and high-risk rows become cases that analysts can mark as `New`, `Reviewing`, `Resolved Fraud`, or `Resolved Safe`.

- Explainable decisions
  Users can inspect top contributing features and rule-engine signals for suspicious rows.

- Fraud history tracking
  Each user gets saved upload history, fraud-exposure trends, and comparison tables.

## Screenshots

### Product Overview

![Fraudlytics overview](docs/screenshots/hero-dashboard.png)

### Current Upload Workspace

![Current upload workspace](docs/screenshots/current-upload.png)

### Row-Level Explanation

![Row-level explanation](docs/screenshots/row-explanation.png)

### Alert Review Queue

![Alert review queue](docs/screenshots/alert-queue.png)

### Upload History And Trend View

![Upload history trend view](docs/screenshots/history-trend.png)

## Project Structure

- [notebooks/Fraud_detection.ipynb](C:/Users/Anushka/Fraud_detection/notebooks/Fraud_detection.ipynb)
  MSc-ready notebook with EDA, imbalance discussion, model comparison, threshold tuning, and explainability.

- [src/fraud_pipeline.py](C:/Users/Anushka/Fraud_detection/src/fraud_pipeline.py)
  Shared training, feature engineering, rule engine, hybrid scoring, thresholding, and explanation logic.

- [backend/main.py](C:/Users/Anushka/Fraud_detection/backend/main.py)
  FastAPI entry point.

- [backend/routes/predict.py](C:/Users/Anushka/Fraud_detection/backend/routes/predict.py)
  Single prediction, CSV upload scoring, download, and explanation endpoints.

- [backend/routes/auth.py](C:/Users/Anushka/Fraud_detection/backend/routes/auth.py)
  Register and login endpoints.

- [backend/routes/history.py](C:/Users/Anushka/Fraud_detection/backend/routes/history.py)
  Upload history and case review endpoints.

- [frontend/src/App.jsx](C:/Users/Anushka/Fraud_detection/frontend/src/App.jsx)
  React user interface for upload, current-file review, case review, and history.

- [models/fraud_detector.joblib](C:/Users/Anushka/Fraud_detection/models/fraud_detector.joblib)
  Trained fraud model artifact.

## Running The Project

### 1. Train or retrain the model

```powershell
.\venv\Scripts\python.exe train_model.py
```

### 2. Start MongoDB locally

Make sure your MongoDB service is running.

### 3. Run the FastAPI backend

```powershell
.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

Backend docs:

- `http://127.0.0.1:8000/docs`

### 4. Run the React frontend

```powershell
cd frontend
npm run dev
```

Frontend app:

- usually `http://localhost:3000`

## Main API Routes

- `POST /api/auth/register`
- `POST /api/auth/login`
- `POST /api/predict/single`
- `POST /api/predict/upload`
- `GET /api/predict/download/{upload_id}`
- `GET /api/predict/explain/{upload_id}/{row_index}`
- `GET /api/history`
- `GET /api/history/cases`
- `PATCH /api/history/cases/{case_id}`

## Model Approach

The ML side of the project was built around the imbalanced Kaggle fraud dataset.

Core steps:

1. Load the dataset and engineer lightweight features such as `Hour` and `LogAmount`.
2. Compare fraud-detection models suitable for imbalanced data.
3. Tune the decision threshold instead of using a fixed `0.50`.
4. Save the selected model for backend and frontend use.
5. Combine the model score with rule-based signals into a hybrid risk score.

The project focuses on fraud-relevant metrics such as recall, PR AUC, and threshold tradeoffs rather than plain accuracy.

## Interview Value

This project is stronger than a basic "trained a classifier" notebook because it demonstrates:

- imbalanced learning
- threshold tuning
- explainability
- backend API design
- frontend product thinking
- authentication and persistence
- analyst workflow design

Good interview summary:

> I built a hybrid fraud detection platform that combines rule-based risk signals and machine learning, supports multi-user CSV uploads, exposes FastAPI endpoints, stores user activity in MongoDB, and provides explainable alert review through a React frontend.

## Next Upgrades

- deploy backend on Render or Railway
- deploy frontend on Vercel
- connect MongoDB Atlas for cloud use
- add an admin dashboard
- add export for reviewed cases
- add stronger CSV validation and user-facing error handling
