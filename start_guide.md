# Startup Guide - AI Stock Intelligence & Portfolio Management Platform

Follow these instructions to start the development servers for both the backend API and the frontend application.

## Prerequisites
Ensure you have Python 3.10+ and Node.js 18+ installed on your system.

---

## Quick Start (Automatic Script)
We have created a convenient Windows batch script in the root folder that will launch both servers in separate terminal windows.

Just double-click:
* **[run_all.bat](file:///c:/Users/HP/OneDrive/Desktop/stocks/run_all.bat)**

---

## Manual Start

### 1. Run the Backend API (FastAPI)
1. Open a terminal window in the `backend` folder.
2. Activate the virtual environment:
   ```cmd
   venv\Scripts\activate.bat
   ```
3. Start the Uvicorn server:
   ```cmd
   python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
* **API Documentation**: [http://localhost:8000/docs](http://localhost:8000/docs)

### 2. Run the Frontend App (Vite React)
1. Open a new terminal window in the `frontend` folder.
2. Start the Vite development server:
   ```cmd
   npm run dev
   ```
* **Frontend Application**: [http://localhost:5173](http://localhost:5173)
