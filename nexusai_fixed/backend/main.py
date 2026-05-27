from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
import uvicorn
import os

from services.arxiv_service import fetch_arxiv_papers
from services.kafka_service import push_to_kafka, consume_from_kafka
from services.spark_service import process_papers
from services.embedding_service import generate_embeddings, store_in_vector_db, retrieve_relevant_papers
from services.llm_service import analyze_papers
from utils.data_lake import save_raw, save_processed, load_processed

app = FastAPI(title="NexusAI Research Intelligence", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend static files
frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
app.mount("/static", StaticFiles(directory=frontend_path), name="static")


class ResearchRequest(BaseModel):
    topic: str
    num_papers: Optional[int] = 40


class AnalysisResponse(BaseModel):
    topic: str
    total_retrieved: int
    total_analyzed: int
    positive_papers: list
    negative_papers: list
    methodologies: dict
    research_gaps: list
    future_directions: list
    recommended_paper: dict
    all_papers: list
    trend_data: list
    contradiction_score: float


@app.get("/")
async def root():
    return FileResponse(os.path.join(frontend_path, "index.html"))


@app.post("/api/analyze", response_model=AnalysisResponse)
async def analyze_research(request: ResearchRequest):
    try:
        # Step 1: Fetch papers from arXiv
        print(f"[1/7] Fetching papers for: {request.topic}")
        papers = fetch_arxiv_papers(request.topic, request.num_papers)
        if not papers:
            raise HTTPException(status_code=404, detail="No papers found for this topic")

        # Step 2: Save to data lake
        print(f"[2/7] Saving {len(papers)} papers to data lake")
        save_raw(papers)

        # Step 3: Kafka streaming (with graceful fallback if Kafka is unavailable)
        print("[3/7] Streaming through Kafka")
        push_to_kafka(papers)
        streamed_papers = consume_from_kafka()

        # SAFETY GUARD: if Kafka returned empty, use original papers directly
        if not streamed_papers:
            print("⚠️  Kafka stream returned empty — using original papers directly")
            streamed_papers = papers

        # Step 4: Spark processing
        print("[4/7] Processing with Spark")
        processed = process_papers(streamed_papers)
        save_processed(processed)

        # SAFETY GUARD: if processing failed/returned empty, use streamed_papers
        if not processed:
            print("⚠️  Spark processing returned empty — using unprocessed papers")
            processed = streamed_papers

        # Step 5: Generate embeddings & store in vector DB
        print("[5/7] Generating embeddings")
        generate_embeddings(processed, request.topic)
        store_in_vector_db(processed, request.topic)

        # Step 6: RAG retrieval
        print("[6/7] Retrieving relevant papers via RAG")
        relevant_papers = retrieve_relevant_papers(request.topic, top_k=min(30, len(processed)))

        # SAFETY GUARD: if RAG returned empty (vector DB issue), use processed papers directly
        if not relevant_papers:
            print("⚠️  RAG retrieval returned empty — using processed papers directly")
            relevant_papers = processed[:30]

        # Step 7: LLM Analysis
        print("[7/7] Running LLM analysis")
        report = analyze_papers(request.topic, relevant_papers)

        return report

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/kafka-health")
async def kafka_health():
    """Check Kafka broker health"""
    from services.kafka_service import kafka_health
    return kafka_health()


@app.get("/api/health")
async def health():
    """Overall system health check"""
    from services.kafka_service import kafka_health as kh
    kafka = kh()
    return {
        "status": "ok",
        "kafka": kafka.get("status", "unknown"),
        "kafka_note": kafka.get("note", ""),
    }


@app.get("/api/history")
async def get_history():
    """Return list of past queries from data lake"""
    import json, glob
    history = []
    pattern = os.path.join(os.path.dirname(__file__), "..", "data_lake", "raw", "*.json")
    for f in sorted(glob.glob(pattern), reverse=True)[:10]:
        try:
            with open(f) as fp:
                data = json.load(fp)
                if data and isinstance(data, list):
                    history.append({"topic": data[0].get("query", "Unknown"), "count": len(data), "file": os.path.basename(f)})
        except:
            pass
    return history


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
