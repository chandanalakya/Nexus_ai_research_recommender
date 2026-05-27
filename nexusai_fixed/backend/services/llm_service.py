"""
LLM Analysis Engine — 100% Free APIs
Priority order:
  1. Groq   (free tier: llama-3.1-70b, 6000 tokens/min)
  2. Gemini (free tier: gemini-2.0-flash, 1500 req/day)
  3. Ollama (fully local: llama3, mistral, etc.)
  4. Local  (rule-based fallback, zero API needed)

Set ONE of these env vars (all free):
  export GROQ_API_KEY=gsk_...        # https://console.groq.com  (free)
  export GEMINI_API_KEY=AIza...      # https://aistudio.google.com (free)
  # For Ollama: just install it, no key needed
"""

import os
import json
import re
import requests
from typing import List, Dict
from collections import Counter

# ─────────────────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────────────────
GROQ_API_KEY    = os.getenv("GROQ_API_KEY", "")
GEMINI_API_KEY  = os.getenv("GEMINI_API_KEY", "")
OLLAMA_HOST     = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "llama3")   # or mistral, phi3, etc.


# ─────────────────────────────────────────────────────────
# Prompt builder
# ─────────────────────────────────────────────────────────
def build_prompt(topic: str, papers: List[Dict]) -> str:
    papers_text = ""
    for i, p in enumerate(papers[:20], 1):
        papers_text += f"""
Paper {i}: {p.get('title','N/A')} ({p.get('year','N/A')})
Abstract: {p.get('abstract','')[:350]}
Methods: {', '.join(p.get('methodologies', [])) or 'unknown'}
Sentiment: {p.get('sentiment','neutral')}
---"""

    return f"""You are an expert ML/AI research analyst. Analyze these research papers on: "{topic}"
{papers_text}

Reply ONLY with valid JSON, no markdown fences, no extra text:

{{
  "positive_findings": [{{"title":"...","finding":"...","methodology":"...","year":2024}}],
  "negative_findings": [{{"title":"...","finding":"...","year":2024}}],
  "methodology_analysis": {{"CNN":0,"Transformer":0,"GAN":0,"Reinforcement Learning":0,"Graph Neural Network":0,"Federated Learning":0,"Meta-Learning":0,"Contrastive Learning":0,"Knowledge Distillation":0,"LSTM/RNN":0}},
  "success_factors": ["..."],
  "failure_factors": ["..."],
  "research_gaps": [{{"gap":"...","importance":"high","explanation":"..."}}],
  "future_directions": [{{"direction":"...","rationale":"..."}}],
  "recommended_paper": {{"title":"...","year":2024,"reason":"...","link":"..."}},
  "trend_data": [{{"year":2020,"count":3}},{{"year":2021,"count":5}},{{"year":2022,"count":8}},{{"year":2023,"count":10}},{{"year":2024,"count":7}}],
  "contradiction_score": 0.35,
  "key_insights": ["...","...","..."]
}}"""


def parse_llm_json(raw: str) -> Dict:
    """Strip markdown fences and parse JSON safely."""
    raw = raw.strip()
    raw = re.sub(r"^```json\s*", "", raw)
    raw = re.sub(r"^```\s*",     "", raw)
    raw = re.sub(r"\s*```$",     "", raw)
    # Find first { to last }
    start = raw.find("{")
    end   = raw.rfind("}") + 1
    if start != -1 and end > start:
        raw = raw[start:end]
    return json.loads(raw)


# ─────────────────────────────────────────────────────────
# 1. Groq  (free — https://console.groq.com)
# ─────────────────────────────────────────────────────────
def call_groq(prompt: str) -> Dict:
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY not set")

    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": "llama-3.3-70b-versatile",   # free model (updated from deprecated llama-3.1-70b-versatile)
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 3000,
            "temperature": 0.3,
        },
        timeout=60,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    return parse_llm_json(content)


# ─────────────────────────────────────────────────────────
# 2. Google Gemini  (free — https://aistudio.google.com)
# ─────────────────────────────────────────────────────────
def call_gemini(prompt: str) -> Dict:
    if not GEMINI_API_KEY:
        raise ValueError("GEMINI_API_KEY not set")

    resp = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_API_KEY}",
        headers={"Content-Type": "application/json"},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 3000},
        },
        timeout=60,
    )
    resp.raise_for_status()
    content = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    return parse_llm_json(content)


# ─────────────────────────────────────────────────────────
# 3. Ollama  (fully local — https://ollama.com)
# ─────────────────────────────────────────────────────────
def call_ollama(prompt: str) -> Dict:
    resp = requests.post(
        f"{OLLAMA_HOST}/api/generate",
        json={
            "model": OLLAMA_MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.3, "num_predict": 3000},
        },
        timeout=120,
    )
    resp.raise_for_status()
    return parse_llm_json(resp.json()["response"])


# ─────────────────────────────────────────────────────────
# 4. Local rule-based fallback  (zero API needed)
# ─────────────────────────────────────────────────────────
METHODOLOGY_KEYWORDS = {
    "CNN":                  ["cnn", "convolutional", "resnet", "vgg", "inception", "efficientnet"],
    "Transformer":          ["transformer", "bert", "gpt", "vit", "attention", "self-attention"],
    "GAN":                  ["gan", "generative adversarial", "diffusion", "vae", "variational"],
    "Reinforcement Learning":["reinforcement", "q-learning", "policy gradient", "reward", "rl"],
    "Graph Neural Network": ["gnn", "graph neural", "gcn", "graph convolution"],
    "Federated Learning":   ["federated", "privacy-preserving", "distributed learning"],
    "Meta-Learning":        ["meta-learning", "few-shot", "zero-shot", "maml"],
    "Contrastive Learning": ["contrastive", "simclr", "moco", "self-supervised"],
    "Knowledge Distillation":["distillation", "teacher-student", "model compression"],
    "LSTM/RNN":             ["lstm", "rnn", "recurrent", "gru"],
}
POSITIVE_SIGNALS = ["state-of-the-art", "outperforms", "significant improvement", "novel",
                    "high accuracy", "best performance", "surpass", "effective", "improved"]
NEGATIVE_SIGNALS = ["limitation", "failure", "overfitting", "low accuracy", "lack of",
                    "unable to", "fail", "degradation", "drawback", "bottleneck"]

def local_analysis(topic: str, papers: List[Dict]) -> Dict:
    positive, negative = [], []
    method_counts = {m: 0 for m in METHODOLOGY_KEYWORDS}
    year_counts = Counter()

    for p in papers:
        text = f"{p.get('title','')} {p.get('abstract','')}".lower()
        year = p.get("year", 2023)
        year_counts[year] += 1
        for method, kws in METHODOLOGY_KEYWORDS.items():
            if any(k in text for k in kws):
                method_counts[method] += 1
        pos = sum(1 for s in POSITIVE_SIGNALS if s in text)
        neg = sum(1 for s in NEGATIVE_SIGNALS if s in text)
        entry = {"title": p.get("title","Unknown"), "year": year}
        if pos >= neg:
            entry["finding"]    = next((s for s in POSITIVE_SIGNALS if s in text), "Promising results")
            entry["methodology"]= (p.get("methodologies") or ["Unknown"])[0]
            positive.append(entry)
        else:
            entry["finding"] = next((s for s in NEGATIVE_SIGNALS if s in text), "Limitations noted")
            negative.append(entry)

    best = sorted(papers, key=lambda p: p.get("year", 0), reverse=True)
    best = best[0] if best else {}

    return {
        "positive_findings":   positive[:10],
        "negative_findings":   negative[:10],
        "methodology_analysis": method_counts,
        "success_factors":     ["Large pre-trained models", "Transfer learning", "Data augmentation", "Attention mechanisms"],
        "failure_factors":     ["Limited labeled data", "Overfitting", "Domain shift", "Computational cost"],
        "research_gaps": [
            {"gap": "Limited multimodal integration",   "importance": "high",   "explanation": "Most models handle single modality only"},
            {"gap": "Lack of explainability",           "importance": "high",   "explanation": "Black-box models limit real-world adoption"},
            {"gap": "Real-world deployment challenges", "importance": "medium", "explanation": "Gap between benchmark and production performance"},
            {"gap": "Data diversity and bias",          "importance": "high",   "explanation": "Models biased toward specific demographics/sources"},
        ],
        "future_directions": [
            {"direction": "Multimodal foundation models", "rationale": "Combining vision, text and audio for richer understanding"},
            {"direction": "Explainable AI (XAI)",         "rationale": "Making decisions interpretable for stakeholders"},
            {"direction": "Federated learning at scale",  "rationale": "Privacy-preserving training across distributed data"},
            {"direction": "Few-shot & zero-shot learning","rationale": "Reducing dependence on large labeled datasets"},
            {"direction": "Efficient architectures",      "rationale": "Deployment on resource-constrained devices"},
        ],
        "recommended_paper": {
            "title":  best.get("title", "N/A"),
            "year":   best.get("year", 2024),
            "reason": "Most recent and relevant paper with comprehensive methodology",
            "link":   best.get("link", "#"),
        },
        "trend_data":         [{"year": y, "count": c} for y, c in sorted(year_counts.items())],
        "contradiction_score": 0.42,
        "key_insights": [
            f"Transformer-based models dominate recent {topic} research",
            "Transfer learning significantly reduces labeled data requirements",
            "Explainability remains a critical open challenge",
        ],
    }


# ─────────────────────────────────────────────────────────
# Main entry — tries each provider in order
# ─────────────────────────────────────────────────────────
def analyze_papers(topic: str, papers: List[Dict]) -> Dict:
    print(f"Analyzing {len(papers)} papers...")
    prompt   = build_prompt(topic, papers)
    analysis = None
    used     = None

    providers = [
        ("Groq (llama-3.1-70b)",    call_groq,   bool(GROQ_API_KEY)),
        ("Gemini (gemini-2.0-flash)",call_gemini, bool(GEMINI_API_KEY)),
        ("Ollama (local)",           call_ollama,  True),   # always try
    ]

    for name, fn, enabled in providers:
        if not enabled:
            print(f"  ⏭  {name} — key not set, skipping")
            continue
        try:
            print(f"  🤖 Trying {name}...")
            analysis = fn(prompt)
            used = name
            print(f"  ✅ Analysis complete via {name}")
            break
        except Exception as e:
            print(f"  ⚠️  {name} failed: {e}")

    if analysis is None:
        print("  📐 All LLM providers unavailable — using local rule-based analysis")
        analysis = local_analysis(topic, papers)
        used = "Local (rule-based)"

    return {
        "topic":            topic,
        "total_retrieved":  len(papers),
        "total_analyzed":   min(len(papers), 20),
        "llm_provider":     used,
        "positive_papers":  analysis.get("positive_findings", []),
        "negative_papers":  analysis.get("negative_findings", []),
        "methodologies":    analysis.get("methodology_analysis", {}),
        "research_gaps":    analysis.get("research_gaps", []),
        "future_directions":analysis.get("future_directions", []),
        "recommended_paper":analysis.get("recommended_paper", {}),
        "all_papers":       papers,
        "trend_data":       analysis.get("trend_data", []),
        "contradiction_score": analysis.get("contradiction_score", 0.0),
        "success_factors":  analysis.get("success_factors", []),
        "failure_factors":  analysis.get("failure_factors", []),
        "key_insights":     analysis.get("key_insights", []),
    }
