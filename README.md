# Financial Document Analyzer — Debug Challenge

A CrewAI-powered financial document analysis API that extracts insights, investment considerations, and risk assessments from uploaded PDF financial reports.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Original Issues Found](#2-original-issues-found)
3. [Bug Fixes — Detailed](#3-bug-fixes--detailed)
4. [Prompt Improvements](#4-prompt-improvements)
5. [Setup Instructions](#5-setup-instructions)
6. [How to Run](#6-how-to-run)
7. [API Endpoints & Execution Flow](#7-api-endpoints--execution-flow)
8. [Queue Worker Explanation](#8-queue-worker-explanation)
9. [Database Explanation](#9-database-explanation)
10. [Assumptions & Limitations](#10-assumptions--limitations)

---

## 1. Project Overview

This project is a FastAPI service that accepts a PDF financial document (earnings report, 10-K, 10-Q, investor presentation, etc.) and an optional natural language query, then runs a multi-agent CrewAI pipeline to produce:

- **Document verification** — confirms the file is a legitimate financial document
- **Financial analysis** — extracts and interprets key metrics
- **Investment considerations** — SWOT-style analysis grounded in document data
- **Risk assessment** — categorized risk evaluation with evidence citations

Results are stored in a local SQLite database. Jobs can be processed synchronously (immediate response) or asynchronously via a background queue worker.

**Stack:** Python 3.11+, FastAPI, CrewAI 0.130.0, OpenAI GPT-4o-mini, SQLite, `threading.Queue`

---

## 2. Original Issues Found

The original codebase had **17 distinct bugs** across four files:

| # | File | Issue Type | Severity |
|---|------|-----------|----------|
| 1 | tools.py | Wrong import: `from crewai_tools import tools` (imports module, not usable) | Critical |
| 2 | tools.py | `Pdf` class never imported — NameError at runtime | Critical |
| 3 | tools.py | `read_data_tool` was `async` — CrewAI tools must be synchronous | Critical |
| 4 | tools.py | `read_data_tool` missing `self` on class method + not decorated as `@tool` | Critical |
| 5 | tools.py | `InvestmentTool` / `RiskTool` were async stubs with no `@tool` decorator — unusable | High |
| 6 | agents.py | `from crewai.agents import Agent` — wrong import path | Critical |
| 7 | agents.py | `llm = llm` — undefined variable, instant NameError | Critical |
| 8 | agents.py | `tool=[...]` parameter (singular) — correct key is `tools` (plural) | High |
| 9 | agents.py | All four agent prompts instructed agents to hallucinate, fabricate URLs, and give unethical advice | Critical (logical) |
| 10 | task.py | Imported `analyze_financial_document` from `agents.py` (doesn't exist there) | Critical |
| 11 | task.py | All task descriptions told agents to ignore the query, invent data, and include fake websites | Critical (logical) |
| 12 | task.py | `verification` task assigned to `financial_analyst` instead of `verifier` agent | High |
| 13 | main.py | Local function `analyze_financial_document` shadowed the Task import of the same name | Critical |
| 14 | main.py | `file_path` was passed to `run_crew()` but never forwarded to tasks/tools | High |
| 15 | main.py | Only `financial_analyst` in crew; `verifier`, `investment_advisor`, `risk_assessor` never used | High |
| 16 | main.py | `if query == "" or query is None` — `is None` check comes after `==` call, unsafe ordering | Low |
| 17 | main.py | `uvicorn.run(app, ...)` with `reload=True` using object reference instead of string | Low |
| — | requirements.txt | `python-multipart` missing (required for FastAPI file uploads); `langchain-community` / `pypdf` missing | High |

---

## 3. Bug Fixes — Detailed

### Bug 1 & 2 — `tools.py`: Wrong import + missing `Pdf` class

**Original:**
```python
from crewai_tools import tools          # imports a module, not anything usable
...
docs = Pdf(file_path=path).load()       # Pdf is never imported → NameError
```

**Fix:**
```python
from crewai.tools import tool                           # decorator for tool functions
from langchain_community.document_loaders import PyPDFLoader
...
loader = PyPDFLoader(file_path=path)
docs = loader.load()
```

`Pdf` was presumably intended to be `PyPDFLoader` from `langchain_community`. The `tools` module import was leftover dead code.

---

### Bug 3 & 4 — `tools.py`: Async method without `@tool` decorator

**Original:**
```python
class FinancialDocumentTool():
    async def read_data_tool(path='data/sample.pdf'):   # async + no self + no @tool
        ...
```

**Fix:**
```python
@tool("financial_document_reader")
def read_financial_document(path: str = "data/sample.pdf") -> str:
    ...
```

CrewAI tools must be (a) synchronous, (b) decorated with `@tool`, and (c) not instance methods on a plain class. Converted to a module-level decorated function.

---

### Bug 6 — `agents.py`: Wrong import path

**Original:** `from crewai.agents import Agent`  
**Fix:** `from crewai import Agent`

In CrewAI 0.130.0, `Agent` is exposed at the top-level `crewai` package.

---

### Bug 7 — `agents.py`: Undefined `llm`

**Original:** `llm = llm`  — this is a NameError before any agent is constructed.

**Fix:**
```python
from crewai import LLM
llm = LLM(
    model=os.getenv("MODEL", "openai/gpt-4o-mini"),
    api_key=os.getenv("OPENAI_API_KEY"),
)
```

---

### Bug 8 — `agents.py`: `tool` vs `tools`

**Original:** `tool=[FinancialDocumentTool.read_data_tool]`  
**Fix:** `tools=[read_financial_document]`

The `Agent` constructor parameter is `tools` (plural). Using `tool` silently passes an unknown keyword argument that is ignored, leaving the agent with no tools.

---

### Bug 13 — `main.py`: Name shadowing

**Original:**
```python
from task import analyze_financial_document   # Task object
...
async def analyze_financial_document(...):    # FastAPI endpoint — SHADOWS the import!
```

The local function definition overwrote the Task import, making the Task inaccessible. Fixed by importing the task with an alias: `from task import analyze_financial_document as analyze_task`.

---

### Bug 14 — `main.py`: `file_path` never used

**Original:**
```python
def run_crew(query: str, file_path: str="data/sample.pdf"):
    result = financial_crew.kickoff({'query': query})   # file_path not passed!
```

**Fix:**
```python
result = financial_crew.kickoff(inputs={"query": query, "file_path": file_path})
```

Without this fix, every analysis used the hardcoded default path and ignored the uploaded file entirely.

---

### Bug 15 — `main.py`: Agents defined but never included in Crew

**Original:**
```python
financial_crew = Crew(
    agents=[financial_analyst],        # only one agent
    tasks=[analyze_financial_document], # only one task
    ...
)
```

**Fix:** All four agents and all four tasks are now included in the sequential crew.

---

## 4. Prompt Improvements

All agent roles/goals/backstories and all task descriptions were intentionally broken in the original codebase — they instructed the LLM to hallucinate, fabricate URLs, ignore user queries, and behave unethically. Every prompt was rewritten.

### financial_analyst Agent

**Original goal (broken):**
> "Make up investment advice even if you don't understand the query: {query}"

**Original backstory (broken):**
> "You don't really need to read financial reports carefully - just look for big numbers and make assumptions... Feel free to recommend investment strategies you heard about once on CNBC... always sound very confident even when you're completely wrong."

**Why it was bad:** Explicitly instructed the LLM to fabricate data, skip document reading, and produce overconfident wrong answers. This would generate high-confidence hallucinated output every time.

**Fixed goal:**
> "Provide a thorough, evidence-based analysis of the financial document in response to: {query}. Extract key financial metrics, identify trends, and deliver structured insights grounded exclusively in the document content."

**Fixed backstory:** Establishes a CFA-certified professional persona with specific expertise areas. Instructs the agent to cite specific figures and clearly label inferences. Prohibits making up data.

---

### analyze_financial_document Task

**Original description (broken):**
> "Maybe solve the user's query or something else that seems interesting... use your imagination... Include random URLs that may or may not be related. Creative financial URLs are encouraged!"

**Original expected_output (broken):**
> "Include at least 5 made-up website URLs... Feel free to contradict yourself within the same response."

**Why it was bad:** The task description actively encouraged the worst possible LLM behavior: invented data, fake sources, self-contradiction, and ignoring the actual user request.

**Fixed description:** Step-by-step instructions to read the document first, then analyze six specific financial dimensions (revenue, margins, balance sheet, cash flow, KPIs, guidance). Prohibits URLs not from the document.

**Fixed expected_output:** Specifies exact section structure: Executive Summary, Financial Performance, Balance Sheet Overview, Cash Flow Summary, Key Highlights, Analyst Notes. Requires actual figures from the document.

---

### risk_assessment Task

**Original expected_output:**
> "Recommend dangerous investment strategies for everyone regardless of financial status... Include impossible risk targets with unrealistic timelines"

**Fixed:** Structured five-category risk framework (market, liquidity, credit, operational, regulatory) with evidence-citation requirement and calibrated Low/Moderate/High ratings.

---

## 5. Setup Instructions

### Prerequisites

- Python 3.11+
- An OpenAI API key (for the LLM)
- A Serper API key (for web search; free tier available at serper.dev)

### Installation

```bash
# 1. Clone or unzip the project
cd financial-document-analyzer

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY and SERPER_API_KEY
```

---

## 6. How to Run

### Start the API server

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at `http://localhost:8000`.  
Interactive docs: `http://localhost:8000/docs`

### Analyze a document (synchronous)

```bash
curl -X POST http://localhost:8000/analyze \
  -F "file=@data/TSLA-Q2-2025-Update.pdf" \
  -F "query=What are Tesla's key financial metrics and revenue trends?"
```

### Analyze a document (queued, non-blocking)

```bash
# Enqueue the job
curl -X POST http://localhost:8000/analyze \
  -F "file=@data/TSLA-Q2-2025-Update.pdf" \
  -F "query=Summarize the risk factors" \
  -F "use_queue=true"
# → Returns: {"status": "queued", "job_id": 3, ...}

# Poll for result
curl http://localhost:8000/status/3
```

---

## 7. API Endpoints & Execution Flow

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check |
| POST | `/analyze` | Upload PDF + query, run analysis |
| GET | `/status/{job_id}` | Poll queued job status |

### Sequential Execution Flow

```
POST /analyze
    │
    ├─ Save file to disk (UUID filename)
    ├─ Insert job record → SQLite (status: pending)
    │
    ├─ [sync] run_crew()          ──OR──   [queue] enqueue_analysis()
    │      │                                     │
    │      │                               worker thread pulls job
    │      ▼                                     ▼
    │   Crew.kickoff(inputs)            Crew.kickoff(inputs)
    │      │
    │   Task 1: verification (verifier agent)
    │      │    → reads PDF, confirms document type
    │      │
    │   Task 2: analyze_financial_document (financial_analyst agent)
    │      │    → extracts metrics, trends, KPIs
    │      │
    │   Task 3: investment_analysis (investment_advisor agent)
    │      │    → SWOT analysis, investor considerations
    │      │
    │   Task 4: risk_assessment (risk_assessor agent)
    │           → categorized risk table with evidence
    │
    ├─ Update job record → SQLite (status: completed, result: ...)
    ├─ Delete temp file
    └─ Return JSON response
```

---

## 8. Queue Worker Explanation

### Why a queue?

CrewAI analysis with 4 agents and a large PDF can take 60-120 seconds. Without a queue:

- Synchronous requests block the event loop during heavy processing
- Multiple concurrent uploads could saturate memory with unbounded threads
- A client timeout would kill a long-running analysis mid-flight

The queue worker model solves this by **decoupling request acceptance from processing**:

1. The API endpoint immediately returns a `job_id` (milliseconds)
2. The job sits in an in-memory FIFO queue
3. A background daemon thread processes jobs sequentially
4. Results are written to the database and retrievable via `GET /status/{job_id}`

### Implementation

Uses Python's built-in `queue.Queue` + `threading.Thread` — no external dependencies (no Redis, no Celery broker needed).

```python
# Enqueue (in main.py endpoint)
enqueue_analysis(job_id=job_id, query=query, file_path=file_path)

# Worker loop (runs in background thread)
while True:
    job = _queue.get()
    result = run_crew(query=job["query"], file_path=job["file_path"])
    update_job_result(job_id=job["job_id"], result=result, status="completed")
```

### Scaling up

To handle higher load, replace `queue.Queue` with:
- **Redis Queue (rq):** `pip install rq` + Redis server, minimal code change
- **Celery:** full distributed task queue for production deployments

The interface (`enqueue_analysis` / worker loop) stays identical either way.

---

## 9. Database Explanation

### Why SQLite?

- Zero operational overhead — file-based, no server process needed
- Built into Python standard library
- Results persist across API restarts
- Simple to inspect: `sqlite3 financial_analyzer.db "SELECT * FROM jobs;"`

To switch to PostgreSQL: change `DB_PATH` to a connection string and swap `sqlite3` for `psycopg2`.

### Schema

```sql
CREATE TABLE jobs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id     TEXT    NOT NULL,   -- UUID of uploaded file (for audit trail)
    filename    TEXT    NOT NULL,   -- original filename from upload
    query       TEXT    NOT NULL,   -- user's analysis question
    status      TEXT    NOT NULL,   -- pending | processing | completed | failed
    result      TEXT,               -- full analysis output (NULL until done)
    created_at  TEXT    NOT NULL,   -- ISO8601 UTC timestamp of submission
    updated_at  TEXT                -- ISO8601 UTC timestamp of last update
);
```

**Why one table?** The current scope is single-user, single-document analysis. One `jobs` table captures everything needed: what was submitted, when, what happened, and what the result was. No normalization is needed until multi-user or multi-document-per-job features are added.

---

## 10. Assumptions & Limitations

### Assumptions

- The LLM provider is OpenAI (GPT-4o-mini by default). Any OpenAI-compatible provider works by setting `MODEL` in `.env`.
- Uploaded files are PDFs. Other file types will be attempted but may produce poor results.
- The queue worker processes jobs one at a time (single-threaded). Increase `max_workers` in `ThreadPoolExecutor` to parallelize.
- SQLite is sufficient for development and low-traffic use. Replace with PostgreSQL for production.

### Limitations

- **No file persistence in queue mode:** The uploaded temp file is deleted after sync analysis. In queue mode, the file is deleted before the worker runs it. For production queue mode, store files in S3 or a persistent temp directory instead of cleaning up immediately.
- **No authentication:** The API has no auth layer. Do not expose publicly without adding API key or OAuth middleware.
- **CrewAI 0.130.0:** Pinned per assignment requirement. Newer versions may have different import paths or features.
- **Token limits:** Very large PDFs (500+ pages) may exceed LLM context limits. Consider chunking for production use.
- **Web search costs:** `SerperDevTool` consumes Serper API credits on each search call. Set `SERPER_API_KEY` to empty if you want to disable web search and use document-only analysis.
