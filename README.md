# AI-First CRM – HCP Module: Log Interaction Screen

This is a full-stack Healthcare Professional (HCP) Interaction Module application built using React 19 + Redux Toolkit on the frontend and FastAPI + SQLAlchemy + LangGraph (with Groq `llama-3.3-70b-versatile`) on the backend.

---

## 🏗️ Architecture Overview

The system follows a two-panel design where the left panel is a structured form and the right panel is an interactive AI chat interface. The chat interface parses conversational descriptions, checks compliance, suggests follow-up actions, synchronizes extracted details to the structured form, and supports **real voice note recording** via the browser's MediaRecorder API.

### LangGraph Agent Node Flow

```mermaid
graph TD
    UserMessage([User Input / Chat Message]) --> AgentNode[call_agent Node]
    AgentNode --> Route{LLM Decides Tool Call?}
    
    Route -- Yes --> ToolNode[execute_tools Node]
    ToolNode --> AgentNode
    
    Route -- No --> End[Return Chat Bubble + <form_sync> JSON Block]
```

1. **`call_agent` Node**: Instructs the LLM (configured with system instructions) to evaluate the conversation, extract CRM entities, and trigger tool calls if necessary.
2. **`execute_tools` Node**: Runs tool execution in a loop and feeds results back to the agent:
   - `compliance_check`: Verifies discussion text against off-label promotional and kickback warnings.
   - `suggest_followups`: Generates 3 clickable follow-up next steps.
   - `hcp_history`: Searches DB for prior visits by the specified HCP.
   - `log_interaction`: Confirms details, runs validations, auto-summarizes, and logs records to MySQL/SQLite.
   - `edit_interaction`: Modifies elements of a previously saved interaction by ID.

---

## ✨ Key Features

- 🧠 **AI Chat Assistant** powered by Groq `llama-3.3-70b-versatile` via LangGraph
- 🎙️ **Real Voice Note Recording** using the browser MediaRecorder API, transcribed via Groq Whisper (`/api/transcribe` endpoint)
- ✅ **Compliance Checking** for off-label promotion and kickback flags
- 📋 **Auto Form Sync** – AI chat responses automatically populate the structured form fields
- 🔁 **Follow-up Suggestions** – AI generates 3 clickable next-step actions
- 🏥 **HCP History Lookup** – Searches prior interaction records per HCP
- 💾 **SQLite / MySQL** database support (auto-seeded with mock data on first run)

---

## 🛠️ Setup Instructions

### Backend Setup (`/backend`)

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   ```
3. Install required packages:
   ```bash
   pip install -r requirements.txt
   ```
4. Create a `.env` file from the example:
   ```bash
   cp .env.example .env
   ```
5. Configure your environment variables in `.env`:
   - `GROQ_API_KEY`: Obtain this from [Groq Console](https://console.groq.com/).
   - `GROQ_MODEL`: Set to `llama-3.3-70b-versatile` (default and recommended).
   - `DATABASE_URL`: Connection string. Defaults to SQLite if empty (`sqlite:///./crm.db`). To connect to MySQL, use: `mysql+pymysql://username:password@localhost:3306/db_name`.

6. Run the FastAPI development server:
   ```bash
   uvicorn app.main:app --reload
   ```
   *Note: On startup, the database is auto-created and pre-seeded with mock HCPs, Materials, and Samples if they are empty.*

---

### Frontend Setup (`/frontend`)

1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```
2. Install npm dependencies:
   ```bash
   npm install
   ```
3. Run the development build:
   ```bash
   npm run dev
   ```
4. Open the application in your browser (usually at `http://localhost:5173`).

---

## ⚙️ Environment Variables Reference

| Variable Name | Required | Default Value | Description |
|---|---|---|---|
| `GROQ_API_KEY` | **Yes** | None | API key from Groq to run the LangGraph LLM and Whisper transcription |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Groq model to use for the AI agent |
| `DATABASE_URL` | No | `sqlite:///./crm.db` | Connection string (supports MySQL `mysql+pymysql://...` and SQLite) |

---

## 🚀 Deployment on Render

### Backend (Web Service)
- **Root Directory**: `backend`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn app.main:app --host 0.0.0.0`

### Frontend (Static Site)
- **Root Directory**: `frontend`
- **Build Command**: `npm install && npm run build`
- **Publish Directory**: `dist`

---

## 📁 Project Structure

```
AI-First-CRM/
├── backend/
│   ├── app/
│   │   ├── agent/
│   │   │   ├── graph.py               # LangGraph agent definition
│   │   │   └── tools/
│   │   │       ├── compliance_check.py
│   │   │       ├── edit_interaction.py
│   │   │       ├── hcp_history.py
│   │   │       ├── log_interaction.py
│   │   │       └── suggest_followups.py
│   │   ├── database.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── routes.py                  # API routes incl. /transcribe endpoint
│   │   └── schemas.py
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    └── src/
        ├── api/axiosClient.js
        ├── components/
        │   ├── AIAssistantChat.jsx    # Voice recording + AI chat
        │   └── InteractionForm.jsx    # Structured form with auto-sync
        └── redux/
            ├── store.js
            ├── chatSlice.js
            └── interactionSlice.js
```
