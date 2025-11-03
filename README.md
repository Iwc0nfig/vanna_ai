# Vanna SQL Chat Agent (FastAPI + SQL Server)

Chat with your SQL Server database using natural language.

This project exposes a FastAPI server that wires together:

- **Vanna `Agent`** for natural-language-to-SQL reasoning  
- **OpenAI** as the LLM backend  
- **SQLAlchemy + pyodbc** for **read-only** access to SQL Server  
- A schema tool that reads your database views/tables from a `.sql` DDL file  
- HTTP(S) + WebSocket endpoints for interactive chat and streaming responses  

## Features

- 🧠 **Chat-to-SQL**: Ask questions in plain English, get SQL-generated answers.  
- 🔒 **Read-only SQL**: Only `SELECT` queries are allowed at the tool level.  
- 🗺️ **Schema-aware**: LLM reads your schema from `forvanaai.sql` and is instructed **not** to invent tables.  
- 🧾 **In-memory question history**: Simple question/answer memory (per access group).  
- 🔌 **Multiple protocols**:
  - `GET /health` – health check
  - `POST /api/vanna/v2/chat_sse` – Server-Sent Events streaming
  - `WS /api/vanna/v2/chat_websocket` – WebSocket real-time chat  

## Project Structure

```text
.
├─ my_app.py          # FastAPI app + Vanna agent wiring (ASGI entrypoint: app)
├─ config.py          # Config dataclass (model, DB connection, schema path, etc.)
├─ db.py              # SQLAlchemy engine builder for SQL Server (pyodbc + ODBC Driver 18)
├─ schema_tools.py    # Vanna tools: run_sql (read-only) + get_schema_map (from .sql file)
├─ forvanaai.sql      # Database schema DDL (e.g. views like CarView / RentalView)
├─ uni_test.py        # Simple smoke tests for /health and chat endpoints
├─ requirements.txt   # Python dependencies
├─ .env               # Local env vars (e.g. OPENAI_API_KEY)
└─ README.md          # This file
```

## Requirements

- Python 3.x with `pip`
- SQL Server instance reachable from where you run the app
- **ODBC Driver 18 for SQL Server** installed
- An **OpenAI API key**

## Configuration

### 1. OpenAI API key (`.env`)

Create a `.env` file in the project root:

```env
OPENAI_API_KEY="your-api-key"
```

`my_app.py` loads this via `python-dotenv`.

### 2. Application config (`config.py`)

`Config` centralizes runtime settings:

```python
@dataclass
class Config:
    model: str = "your_model"             # e.g. "gpt-4.1-mini"
    host: str = "ip address (eg 192.168.1.4)"
    database: str = "the name of the database"
    user: str = "username"
    password: str = "password"
    port: int = 1433

    schema_path: str = "forvanaai.sql"    # path to your DDL file

    max_tool_iterations: int = 30
    model_temperature: float = 0.1
    model_streaming: bool = True

    access_group: list[str] = field(default_factory=lambda: ["admin", "user"])
    id: str = "user"
```

Update:

- `model` with your OpenAI model name  
- `host`, `database`, `user`, `password` with your SQL Server credentials  
- `schema_path` if your schema file name/location is different  
- `access_group` / `id` if you want more fine-grained authorization later  

### 3. Database connection (`db.py`)

`BuildEngine` uses SQLAlchemy + pyodbc to create a connection:

```python
ODBC = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER={cfg.host};"
    f"DATABASE={cfg.database};"
    f"UID={cfg.user};"
    f"PWD={cfg.password};"
    "Encrypt=no;"
    "TrustServerCertificate=yes"
)
```

Make sure:

- The SQL Server is reachable  
- Credentials are valid  
- ODBC Driver 18 is installed and recognized by the system  

### 4. Schema DDL (`forvanaai.sql`)

`SchemaFromFileTool` loads the DDL from `Config.schema_path`:

- It tries `utf-16` first and falls back to `utf-8`  
- The LLM is instructed to *only* use tables/views defined in this script  
- Typical usage: define views such as `CarView`, `RentalCarView`, `RentalView`, etc., that the agent can safely query

## Installation

```bash
git clone <your-repo-url>
cd <your-repo-folder>

# (Optional) create a virtual environment
python -m venv .venv
source .venv/bin/activate    # on Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

Dependencies include:

- `fastapi`
- `uvicorn[standard]`
- `openai`
- `sqlalchemy`
- `pyodbc`
- `pydantic`
- `pandas`
- `plotly`
- `websocket-client`
- `requests`
- `python-dotenv`

## Running the Server

From the project root:

```bash
uvicorn my_app:app --reload
```

By default this starts the server at `http://localhost:8000`.

You should now be able to hit:

- `GET http://localhost:8000/health`  

## API Endpoints

These are provided by `VannaFastAPIServer`:

### Health Check

```http
GET /health
```

**Response**: `200 OK` when the app and agent are healthy.

### Chat via Server-Sent Events (SSE)

```http
POST /api/vanna/v2/chat_sse
Content-Type: application/json
Accept: text/event-stream
```

**Example request body:```json
{
  "message": "How many rentals did we have last month?",
  "conversation_id": null
}
```

**Example `curl`:**

```bash
curl -N   -H "Accept: text/event-stream"   -H "Content-Type: application/json"   -d '{"message": "Show me the top 10 cars by mileage", "conversation_id": null}'   http://localhost:8000/api/vanna/v2/chat_sse
```

You will receive a stream of `data: { ... }` events until the response is complete.

### Chat via WebSocket

```text
WS /api/vanna/v2/chat_websocket
```

Example (pseudo-code):

```python
import json
from websocket import create_connection

ws = create_connection("ws://localhost:8000/api/vanna/v2/chat_websocket")
ws.send(json.dumps({
    "message": "List the 5 most rented cars.",
    "conversation_id": None
}))
while True:
    msg = ws.recv()
    print(msg)  # each message is typically JSON
```

## Testing the Endpoints

Use the included `uni_test.py` script for a simple smoke test of:

- `GET /health`
- `POST /api/vanna/v2/chat_sse`
- `WS  /api/vanna/v2/chat_websocket`

### Run with defaults

```bash
python uni_test.py --message "Show me the last 5 rentals."
```

Defaults:

- `--base-url` = `http://localhost:8000` or the value of `$VANNA_BASE_URL`
- `--message` is the test question sent to chat endpoints

If everything is working, you should see:

```text
✓ GET /health
✓ POST /api/vanna/v2/chat_sse (SSE stream)
✓ WS /api/vanna/v2/chat_websocket

All endpoint tests passed ✅
```

If an endpoint fails, the script will print which one and exit with a non-zero status code.

## How It Works (High Level)

1. **Config + DB engine**
   - `Config` defines DB connection + model settings.
   - `BuildEngine` creates a SQLAlchemy engine using pyodbc.

2. **Tools**
   - `SqlAlchemyRunSqlTool` exposes a `run_sql` tool:
     - Only allows `SELECT` queries (simple safety guard).
     - Returns rows as JSON for the LLM to analyze.
   - `SchemaFromFileTool` exposes a `get_schema_map` tool:
     - Returns the raw DDL from `forvanaai.sql`.
     - The LLM is told to **always** call this **before** generating SQL.

3. **Vanna Agent**
   - Uses `OpenAILlmService` with your chosen OpenAI model.
   - Uses the `ToolRegistry` to call `get_schema_map`, `run_sql`, memory tools, etc.
   - Configured with temperature, streaming, and max tool iterations.

4. **FastAPI App**
   - `create_app()` builds the agent and wraps it with `VannaFastAPIServer`.
   - Exposes REST and WebSocket endpoints for chat and health checks.

## Adapting to Your Own Database

To point this project at a different SQL Server database:

1. **Update `config.py`:**
   - Set `host`, `database`, `user`, `password`, `schema_path`.

2. **Generate a new schema DDL:**
   - Export views/tables you want the agent to use into a `.sql` file.
   - Make sure it includes `CREATE VIEW` / `CREATE TABLE` statements the LLM can rely on.

3. **Restart the server** so the new schema is loaded.

## Security & Limitations

- The `run_sql` tool **rejects anything that doesn’t start with `SELECT`**.  
- There is no authentication/authorization on the HTTP layer by default:
  - If you expose this publicly, add auth (API keys, JWT, proxies, etc.).  
- Agent memory is in-process and for demo purposes only.

## License

Add your preferred license for this project (e.g. MIT) and update this section.

If you find this useful, feel free to ⭐ the repo or open issues/PRs with improvements.
