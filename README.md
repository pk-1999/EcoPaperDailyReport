# EcoPaperDaily — 科研论文自动化日报 Agent

> A fully automated agent that monitors, filters, summarizes, and publishes daily scientific paper digests across multiple environmental science domains.

## 📋 Overview

**EcoPaperDaily** is an intelligent research assistant built with Python. It continuously monitors newly published papers from academic databases, uses LLMs to intelligently filter relevance, generates structured Chinese-language daily reports, and automatically commits/pushes them to a blog repository via Git. The entire pipeline — from paper discovery to blog publication — runs autonomously.

[examples](https://ecohydrology-lab.com/series/生态水文日报/)

### Workflow

```
┌─────────────┐    ┌──────────────────┐    ┌───────────────────┐
│ Paper Fetch │ -> │  LLM Filtering   │ -> │  Report Generation │
└─────────────┘    └──────────────────┘    └───────────────────┘
       │                   │                        │
       v                   v                        v
 ArXiv             Relevance Scoring        Chinese Daily Digest
 Semantic Scholar      + Ranking                + Historical Analysis
 Elsevier Scopus                             ┌───────────────────┐
 Google PSE                                  │   Git Auto-Publish  │
                                           └───────────────────┘
                                                  │
                                                  v
                                        ┌─────────────────────┐
                                        │ SQLite + ChromaDB    │
                                        │ (SQL DB & Vector DB) │
                                        └─────────────────────┘
```

## 🔬 Monitored Research Domains

| Topic | English | Description |
|-------|---------|-------------|
| 生态水文 | Ecohydrology | Water-carbon coupling, evapotranspiration, SIF, GPP, remote sensing in ecohydrology |
| 海洋化学 | Marine Chemistry | Ocean deoxygenation, marine carbon cycle, trace elements, nutrient cycling |
| 红树林生态系统 | Mangrove Ecosystems | Blue carbon, biomass, restoration, sea-level rise adaptation, coastal protection |
| 北极冻土区河流CQ关系 | Arctic Permafrost River C-Q | Permafrost hydrology, concentration-discharge relationships, solute dynamics |

## ✨ Key Features

### 📡 Multi-Source Paper Fetching
- **ArXiv** — Preprint server for physics, CS, and environmental sciences
- **Semantic Scholar** — AI-powered academic search with rich metadata
- **Elsevier Scopus** — Comprehensive peer-reviewed journal coverage
- **Google PSE** — Web-based research paper discovery (LLM-cleaned)

### 🧠 Intelligent LLM Processing
- Relevance filtering & scoring using local LLM (e.g., Qwen3 via LM Studio)
- Multi-dimensional ranking by topic relevance and importance
- Historical context retrieval from vector database for trend analysis
- Automated Chinese daily digest generation with structured templates

### 📦 Dual Database Architecture
- **SQLite** — Relational storage for paper metadata, summaries, and publication records
- **ChromaDB (Vector DB)** — Semantic similarity search using LM Studio embeddings for historical paper recall

### 💾 Smart Caching & Deduplication
- JSON-based multi-level caching with configurable expiry
- Cross-source deduplication by URL matching against SQLite database
- Auto-cleanup of stale and irrelevant entries to reduce LLM token waste
- Time-windowed filtering (30d → 60d → 90d fallback strategy)

### 🐙 Git-Based Blog Publishing
- Automatic `git pull` before writing to avoid conflicts
- Generates Markdown files with **Hugo/YAML Front Matter** headers
- Atomic batch commit and push of all daily digests

## 📁 Project Structure

```
.
├── main.py                  # Entry point — orchestrates the full pipeline per topic
├── requirements.txt         # Python dependencies
│
├── config/
│   ├── settings.py          # All runtime configuration (env vars + constants)
│   └── topics.py            # Topic definitions: keywords, sub-topics, methods
│
├── modules/
│   ├── fetcher.py           # Paper fetching from all sources
│   ├── llm_processor.py     # LLM filtering, ranking & report generation
│   ├── publisher.py         # Git-based blog publishing (pull → write → push)
│   ├── database.py          # SQLite + ChromaDB dual-database manager
│   └── cache_manager.py    # JSON caching with deduplication logic
│
├── utils/
│   └── logger.py            # Logging configuration
│
└── data/
    ├── papers.db            # SQLite: paper metadata, summaries, tags
    ├── vector_db/           # ChromaDB: semantic embeddings for similarity search
    └── cache/               # JSON caches per topic (papers_生态水文.json, etc.)
```

## 🛠️ Installation & Setup

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd <repo-name>
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

Required packages:
```
openai             # LLM API client (compatible with LM Studio / OpenAI-compatible APIs)
arxiv              # ArXiv paper fetching
requests           # HTTP requests for external APIs
beautifulsoup4     # HTML parsing
chromadb           # Vector database
gitpython          # Git operations for auto-publishing
python-dotenv      # .env file loading
```

### 3. Configure Environment Variables

Create a `.env` file in the project root:

```bash
# .env

# ─── LLM Settings (required) ──────────────────────────────
# Base URL of your local LM Studio or OpenAI-compatible API server
LLM_BASE_URL=http://localhost:11444/v1
LLM_API_KEY=lm-studio
# Model name served by LM Studio (e.g., qwen3-next-80b-a3b-instruct-mlx)
LLM_MODEL_NAME=qwen3-next-80b-a3b-instruct-mlx

# ─── Embedding Settings (required for vector DB) ──────────
EMBEDDING_API_URL=http://localhost:11444/v1
EMBEDDING_MODEL_NAME=text-embedding-qwen3-embedding-8b

# ─── Database Paths ───────────────────────────────────────
DB_PATH=data/papers.db
VECTOR_DB_PATH=data/vector_db

# ─── Academic API Keys (optional but recommended) ─────────
# Get from https://www.semanticscholar.org/product/api
SEMANTIC_SCHOLAR_API_KEY=

# Get from https://dev.elsevier.com/
ELSEVIER_API_KEY=

# Get from https://programmablesearchengine.google.com/
GOOGLE_PSE_API_KEY=
GOOGLE_PSE_CX=

# ─── Blog Publishing (required to enable auto-publish) ─────
BLOG_PUBLISH_ENABLED=true
REPO_PATH=/path/to/your/blog/repo
BLOG_POSTS_DIR=src/content/posts

# ─── Debug Mode ──────────────────────────────────────────
# true = skip DB writes and blog publishing; false = full run
DEBUG=false

# ─── Cache Settings ───────────────────────────────────────
CACHE_DIR=data/cache
CACHE_EXPIRY_DAYS=7        # Days before cache is considered stale
CACHE_MIN_PAPER=4          # Min recent unread papers to avoid triggering a new fetch
CACHE_RETENTION_DAYS=100   # Max age of cached papers (older = removed)
```

### 4. Run the Agent

```bash
# Full run with publishing enabled
python main.py

# Debug mode — no DB writes, no blog push, logs visible
DEBUG=true python main.py
```

## ⚙️ Configuration Details

### Topic Customization

Topics are defined in `config/topics.py`. Each topic consists of:

| Field | Description |
|-------|-------------|
| `subjects` | Core domain terminology (used for search context) |
| `sub_topics` | Sub-domain keywords — combined with methods to generate query variations |
| `methods` | Research methodology keywords |

The fetcher generates **random combinations** of `(sub_topic × method)` at runtime, ensuring diverse coverage across each topic's facets.

### Report Output Format

Each generated daily digest follows this template:

```markdown
## <中文标题：一句话核心发现>

**英文标题**: English Title  
**关键词**: Keywords  
**核心创新点**:  
1. 创新点1；  
2. 创新点2；  
3. 创新点3。  

**主要结论**: 主要结论内容  

[原文链接](https://...)

---

## 每日综述

<结合历史论文的综合分析>
```

### Database Schema (SQLite)

```sql
CREATE TABLE papers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           TEXT,
    url             TEXT UNIQUE,          -- deduplication key
    source          TEXT,                  -- ArXiv / Semantic Scholar / Elsevier / GoogleWeb
    authors         TEXT,
    publish_date    TEXT,                  -- YYYY-MM-DD
    topic           TEXT,                  -- domain category
    summary         TEXT,                  -- generated Chinese digest per paper
    abstract        TEXT,
    keywords        TEXT,
    report_date     TEXT,                  -- date the digest was generated
    verification_status TEXT DEFAULT 'verified',
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## 🔧 Advanced Usage

### Adding a New Research Topic

1. Open `config/topics.py`
2. Add a new entry under `TOPICS`:

```python
"新领域名称": {
    "subjects": ['("My Subject A" OR "My Subject B")'],
    "sub_topics": [
        '("Sub-topic 1" OR "Sub-topic 2")',
        '("Another sub-topic")'
    ],
    "methods": [
        '("Method X" OR "Method Y")'
    ]
}
```

3. The pipeline will automatically process the new topic on next run.

### Using External LLM Providers

The system uses an OpenAI-compatible client, so any of these work:

| Provider | Base URL Example |
|---------|-----------------|
| LM Studio (local) | `http://localhost:1234/v1` |
| Ollama | `http://localhost:11434/v1` |
| vLLM | `http://localhost:8000/v1` |
| OpenAI Cloud | `https://api.openai.com/v1` |

### Tuning Paper Quality

Key parameters in `config/settings.py`:

```python
FETCH_LIMIT = 10        # Number of raw papers fetched per source query
MAX_PAPERS_FINAL = 5    # Final number of papers after LLM filtering
CACHE_MIN_PAPER = 4     # Min unread recent papers to trigger report generation
```

## 📊 Logging & Monitoring

All logs output to stdout with timestamps:

```bash
$ python main.py

2025-07-01 09:00:12 [INFO] >>> 启动科研论文日报 Agent 任务
2025-07-01 09:00:13 [INFO] === 开始处理领域: 生态水文 ===
2025-07-01 09:00:14 [INFO] ArXiv 检索完成，找到 8 篇。
2025-07-01 09:00:18 [INFO] Semantic Scholar 检索完成，找到 12 篇。
...
```

Cached data is stored in `data/cache/` as JSON, useful for debugging.

## 🔒 Notes

- **Privacy**: All paper metadata and summaries are stored locally. No external telemetry.
- **API Rate Limits**: The code includes sleep intervals to respect rate limits on Semantic Scholar (≤1 RPS without API key) and Elsevier APIs.
- **LLM Costs**: Running with a local LM Studio instance eliminates API costs entirely.
- **Duplicate Handling**: Papers are deduplicated by URL across all sources before processing.

## 📄 License

MIT License — feel free to adapt, extend, or integrate into your own research workflows.

---

*Auto-generated with 🐟 Agent*