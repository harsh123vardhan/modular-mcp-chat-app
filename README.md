# Modular MCP-Enabled Full-Stack Chat Application

A modular, extensible full-stack chat application connecting Google Gemini LLM inference with dynamic external tools via the **Model Context Protocol (MCP)**.

---

## 🌟 Key Features

- **Model Context Protocol (MCP) Integration**: Real-time tool discovery and execution over standard I/O (stdio) protocol using Python `mcp` SDK.
- **Dynamic Tool Calling**: Seamlessly executes external tools (SQLite inventory queries, live system time/timezone calculation, and safe math evaluations) when required by the model.
- **FastAPI Modular Backend**: Structured routes, CORS middleware, lifespan lifecycle management, and clean service layers (`mcp_client.py`, `llm_service.py`, `main.py`).
- **Responsive Tailwind CSS UI**: Dark-themed modern chat interface with sticky input, message history, live MCP server connection status pill, and collapsible tool execution traces.

---

## 📁 Repository Structure

```text
project-root/
├── backend/
│   ├── main.py              # FastAPI server, endpoints, and CORS
│   ├── llm_service.py       # Gemini API client & tool-calling loop
│   ├── mcp_client.py        # Asynchronous MCP Client wrapper
│   ├── mcp_server.py        # FastMCP / MCPServer exposing SQLite & utility tools
│   ├── requirements.txt     # Python dependencies
│   ├── .env.example         # Environment template
│   └── .env                 # API Keys (Git ignored)
├── frontend/
│   ├── index.html           # Semantic HTML structure & layout
│   ├── css/
│   │   └── styles.css       # Custom styling & animations
│   └── js/
│       └── chat_logic.js    # Asynchronous Fetch API & UI state
├── .gitignore
└── README.md
```

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- Python 3.10+ (tested on Python 3.10 – 3.14)
- A Google Gemini API Key (Get a free key from [Google AI Studio](https://aistudio.google.com/))

---

### 2. Backend Setup

1. **Navigate to the backend directory and create a virtual environment**:
   ```bash
   cd backend
   python -m venv .venv
   ```

2. **Activate the virtual environment**:
   - **Windows (PowerShell)**:
     ```powershell
     .\.venv\Scripts\Activate.ps1
     ```
   - **Linux / macOS**:
     ```bash
     source .venv/bin/activate
     ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure your API Key**:
   Create a `.env` file in the `backend/` folder (or copy from `.env.example`):
   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key
   ```

5. **Start the FastAPI Backend**:
   From the project root:
   ```bash
   python -m uvicorn backend.main:app --reload --port 8000
   ```
   *Note: On startup, FastAPI will automatically launch the MCP Server process and establish the stdio client session.*

---

### 3. Frontend Setup

You can serve the frontend using any static file server or simply open `frontend/index.html` in your browser.

**Option A: Using Python HTTP server (Recommended)**:
In a new terminal window:
```bash
cd frontend
python -m http.server 3000
```
Then open your browser to: **[http://localhost:3000](http://localhost:3000)**

**Option B: Direct Browser Access**:
Double-click `frontend/index.html` to open it directly in Chrome, Edge, or Firefox.

---

## 🧪 Available MCP Tools

The built-in MCP server provides 3 core tools:

1. **`query_database(sql_query)`**: Queries the local SQLite inventory database (pre-seeded with electronics and furniture items).
   - *Example prompt:* `"What electronics do we have in stock?"`
2. **`get_current_time(timezone_offset_hours)`**: Fetches live server time with timezone offset.
   - *Example prompt:* `"What time is it right now in UTC+5.5?"`
3. **`calculate(expression)`**: Evaluates mathematical formulas securely.
   - *Example prompt:* `"Calculate total revenue if we sell 12 chairs at 249.50 each."`

---

## 🛡️ Edge Cases & Error Handling

- **Missing API Key**: Returns an informative warning badge in the chat UI guiding the user to configure `.env`.
- **MCP Server Downtime**: FastAPI handles disconnections gracefully and provides status monitoring via `/api/health`.
- **Tool Execution Exceptions**: Caught and safely fed back to the LLM so it can formulate an informative response rather than crashing.

