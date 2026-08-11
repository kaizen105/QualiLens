# AIVOA Complaint Management System

AI-Powered Customer Complaint Management System for pharmaceutical manufacturing Quality Assurance (QA).
This application leverages Groq (llama3-70b) and LangGraph to ingest complaint documents (PDFs, emails) and rapidly extract, parse, and structure QMS Ledger data, along with an AI Risk Assessment module.

## Architecture Overview
- **Frontend**: React + Redux (Vite), styled with Tailwind CSS. Features a dual-panel layout (QMS Ledger Form & AI Copilot Chat).
- **Backend**: Python + FastAPI. Uses `uvicorn` as the ASGI server.
- **AI Engine**: LangChain & LangGraph utilizing Groq's high-speed inference for conversational extraction.
- **Database**: PostgreSQL (via SQLAlchemy ORM).

---

## Notes on Deviations
- **AI Model Selection**: While the original architecture may have implied the use of `gemma2-9b-it`, the codebase has been optimized to utilize `llama3-70b-8192` (and `llama-3.1-8b-instant`) via the Groq API. This deviation was intentionally made to drastically improve structured JSON extraction accuracy and conversational reasoning speed for complex pharmaceutical QA documents, ensuring a much more robust demonstration.
- **PDF Parsing**: The initial spec suggested `pypdf`, but this was swapped out for `PyMuPDF` (`fitz`). During testing, `PyMuPDF` proved significantly more reliable at preserving the complex table structures and reading order of pharmaceutical PDFs, resulting in much cleaner text for the LLM to extract from.

---

## Setup Instructions

### 1. Database Setup (PostgreSQL)
A `docker-compose.yml` file is included to easily spin up a local PostgreSQL database.
Ensure you have Docker installed and running.
```bash
# From the root of the project
docker-compose up -d
```

### 2. Backend Setup
Navigate to the `backend` directory and install the requirements:
```bash
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1  # On Windows
pip install -r requirements.txt
```

Create a `.env` file in the `backend/` folder (you can copy `.env.example`):
```env
GROQ_API_KEY=your_groq_api_key_here
DATABASE_URL=postgresql://postgres:postgrespassword@localhost:5432/aivoa
```

Initialize the database tables:
```bash
python -m app.db.init_db
```

Start the FastAPI server:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 3. Frontend Setup
Open a new terminal and navigate to the `frontend` directory:
```bash
cd frontend
npm install
```

Create a `.env` file in the `frontend/` folder:
```env
VITE_API_BASE_URL=http://localhost:8000
```

Start the development server:
```bash
npm run dev
```

---

## Usage Guide
1. Open `http://localhost:5173` in your browser.
2. In the right panel (AI Copilot), click the **Paperclip icon** to upload a sample PDF (e.g., from `sample-docs/`).
3. The AI will parse the document and populate the left panel (QMS Ledger).
4. You can chat with the AI to refine fields (e.g., "Set the batch number to XYZ123").
5. Click **Commit to QMS Ledger** to permanently save the structured record to the PostgreSQL database.
