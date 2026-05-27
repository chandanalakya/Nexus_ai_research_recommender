# ⬡ NexusAI — AI Research Literature Intelligence System

> *100% Free APIs. No credit card. No paid services.*

---

## 🚀 Quick Start (Ubuntu — one command)

```bash
cd nexusai

# Set ONE free LLM key (optional — works without any key too)
export GROQ_API_KEY=gsk_...        # free at console.groq.com
# OR
export GEMINI_API_KEY=AIza...      # free at aistudio.google.com
# OR install Ollama (fully local, no key at all):
# curl -fsSL https://ollama.com/install.sh | sh && ollama pull llama3

chmod +x run.sh && ./run.sh
```

Open **http://localhost:8000**

---

## 🆓 Free APIs Used

| Component | Free Service | Limit |
|-----------|-------------|-------|
| Paper retrieval | **arXiv API** | Unlimited |
| LLM analysis (option 1) | **Groq** — llama-3.1-70b | 6000 tokens/min free |
| LLM analysis (option 2) | **Google Gemini** — gemini-1.5-flash | 1500 req/day free |
| LLM analysis (option 3) | **Ollama** — llama3/mistral (local) | Unlimited, runs offline |
| LLM analysis (fallback) | **Local rule-based** | Unlimited, no API |
| Embeddings | **SentenceTransformers** — all-MiniLM-L6-v2 (local) | Unlimited |
| Vector DB | **ChromaDB** (local) | Unlimited |
| Streaming | **Apache Kafka** (local) | Unlimited |

**Nothing requires a paid account.**

---

## 🔑 Get Free API Keys

### Option A — Groq (recommended, fastest)
1. Go to https://console.groq.com
2. Sign up free
3. Create an API key
4. `export GROQ_API_KEY=gsk_...`

### Option B — Google Gemini
1. Go to https://aistudio.google.com
2. Sign in with Google
3. Click "Get API Key"
4. `export GEMINI_API_KEY=AIza...`

### Option C — Ollama (fully offline, no account)
```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3        # or: mistral, phi3, gemma2
# That's it — NexusAI detects it automatically
```

### Option D — No key at all
Just run `./run.sh` with no env vars. The system uses local rule-based analysis. Works fine for methodology extraction, gap detection, and paper classification.

---

## 🏗️ Architecture

```
User Topic Input
      ↓
arXiv API (free, unlimited)
      ↓
Data Lake  (data_lake/raw/papers.json)
      ↓
Kafka Producer → topic: research_papers (3 partitions, localhost:9092)
      ↓
Kafka Consumer
      ↓
Spark-style Processing (text clean + methodology extraction)
      ↓
SentenceTransformers  (local, all-MiniLM-L6-v2)
      ↓
ChromaDB  (local persistent vector store)
      ↓
RAG Retrieval (top 25 relevant papers)
      ↓
LLM Analysis: Groq → Gemini → Ollama → Local fallback
      ↓
Research Intelligence Report
```

---

## 📁 Project Structure

```
nexusai/
├── run.sh                        ← One-click launcher (starts Kafka + app)
├── requirements.txt              ← No paid packages
├── backend/
│   ├── main.py
│   └── services/
│       ├── arxiv_service.py      ← arXiv (free)
│       ├── kafka_service.py      ← Real Kafka producer/consumer
│       ├── spark_service.py      ← Text processing
│       ├── embedding_service.py  ← SentenceTransformers + ChromaDB (local)
│       └── llm_service.py        ← Groq / Gemini / Ollama / Local
├── frontend/
│   └── index.html                ← Premium chatbot UI
└── data_lake/
    ├── raw/
    ├── processed/
    └── chroma_db/
```

---

## 🔌 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Frontend UI |
| `/api/analyze` | POST | Run full pipeline |
| `/api/kafka-health` | GET | Kafka broker status |
| `/api/history` | GET | Past queries |
