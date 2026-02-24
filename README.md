# Autonomous AI Research Agent

A production-ready autonomous research agent that accepts a natural language query, breaks it into targeted sub-questions, searches the web, evaluates information quality, and synthesizes a structured research report — all without human intervention.

---

## Architecture Flow

```
User Query
    │
    ▼
┌─────────────┐
│   PLANNER   │  LLM breaks query into 3–5 specific, searchable sub-questions
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   SEARCH    │  Tavily API fetches real-time web results for each sub-question
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  EVALUATOR  │  LLM judges whether collected info is SUFFICIENT or INSUFFICIENT
└──────┬──────┘
       │
   INSUFFICIENT?
       │  Yes → [RETRY] Search for missing information (max 2 retries)
       │  No  ──────────────────────────────────────────────────┐
       │                                                        │
       ▼                                                        ▼
┌─────────────┐                                       ┌──────────────────┐
│   RETRY     │ ─── re-evaluates after each retry ──► │  SYNTHESIZER     │
└─────────────┘                                       │  Final Report    │
                                                      └────────┬─────────┘
                                                               │
                                                               ▼
                                                      ┌──────────────────┐
                                                      │  DATABASE        │
                                                      │  SQLite logging  │
                                                      └──────────────────┘
```

---

## How It Works

| Step | Module | Description |
|------|--------|-------------|
| 1 | `planner.py` | Uses LLM (temperature 0.3) to decompose the query into 3–5 focused sub-questions covering background, current state, examples, challenges, and future outlook |
| 2 | `search_tool.py` | Calls Tavily Search API for each sub-question, returning up to 5 results per query (title, content, URL) |
| 3 | `evaluator.py` | Uses LLM (temperature 0.1) to verdict the collected info as `SUFFICIENT` or `INSUFFICIENT: <what is missing>` |
| 4 | `main.py` | If insufficient, extracts the missing topic and runs a targeted retry search (max 2 retries) |
| 5 | `synthesizer.py` | Uses LLM (temperature 0.4) to write a structured report with Key Findings, Detailed Answer, Contradictions, Final Summary, and a numeric Confidence Score |
| 6 | `database.py` | Persists every completed session to SQLite (`research.db`) with query, plan, answer, confidence, and UTC timestamp |

---

## Tools & Technologies

| Tool | Purpose |
|------|---------|
| **Groq** (`llama-3.3-70b-versatile`) | LLM inference for planning, evaluation, and synthesis |
| **Tavily Search API** | Real-time web search with structured result extraction |
| **SQLite** (`research.db`) | Local session persistence — no external database required |
| **python-dotenv** | Secure API key loading from `.env` |
| **requests** | HTTP client for Tavily API calls |

---

## Hallucination Prevention

The synthesizer is explicitly instructed:

- Use **only** the collected information provided — no external knowledge
- Do **not** introduce facts, statistics, or claims absent from the sources
- Flag any gaps or conflicting data under **Contradictions or Uncertainties**
- The Confidence Score (0–100%) reflects source count, agreement, and coverage — not the LLM's general knowledge

---

## Infinite Loop Protection

- `MAX_RETRIES = 2` hard cap in `main.py` — the loop cannot run more than 2 additional search rounds regardless of evaluator verdict
- After retries are exhausted, the agent proceeds to synthesis with available information and logs a warning
- Each retry targets only the specific missing information identified by the evaluator, preventing redundant searches

---

## Project Structure

```
REASEARCHAGENT/
├── main.py           # Orchestration loop and console output
├── config.py         # Groq client and generate_response()
├── planner.py        # Research plan generation
├── search_tool.py    # Tavily web search
├── evaluator.py      # Information sufficiency evaluation
├── synthesizer.py    # Final report synthesis + confidence scoring
├── database.py       # SQLite session logging
├── research.db       # Auto-created on first run
├── .env              # API keys (not committed)
└── venv/             # Virtual environment
```

---

## Setup & Run Locally

### 1. Clone and create virtual environment

```bash
git clone <repo-url>
cd REASEARCHAGENT
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux
```

### 2. Install dependencies

```bash
pip install groq requests python-dotenv
```

### 3. Configure API keys

Create a `.env` file in the project root:

```
GROQ_API_KEY=your_groq_api_key
TAVILY_API_KEY=your_tavily_api_key
```

- Get a free Groq key: https://console.groq.com
- Get a free Tavily key: https://app.tavily.com

### 4. Run the agent

```bash
python main.py
```

Enter any research question when prompted. The agent will handle the rest.

---

## Sample Output

```
============================================================
        AUTONOMOUS RESEARCH AGENT
============================================================

Enter your research question: What is quantum computing?

[PLANNER] Breaking query into sub-questions...
[SEARCH]  Running initial search round...
[EVALUATOR] Result: SUFFICIENT
[SYNTHESIZER] Generating final research report...

## Key Findings
## Detailed Answer
## Contradictions or Uncertainties
## Final Summary
## Confidence Score: 80%

[DATABASE] Session saved (id=1)
```

---

## Viewing Past Sessions

```python
import sqlite3
conn = sqlite3.connect("research.db")
for row in conn.execute("SELECT id, query, confidence, timestamp FROM sessions"):
    print(row)
conn.close()
```
