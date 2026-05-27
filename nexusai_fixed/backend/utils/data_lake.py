import json
import os
from datetime import datetime
from typing import List, Dict

BASE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data_lake")
RAW_DIR = os.path.join(BASE_DIR, "raw")
PROCESSED_DIR = os.path.join(BASE_DIR, "processed")


def _ensure_dirs():
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(PROCESSED_DIR, exist_ok=True)


def save_raw(papers: List[Dict]) -> str:
    _ensure_dirs()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(RAW_DIR, f"papers_{timestamp}.json")
    with open(path, "w") as f:
        json.dump(papers, f, indent=2)
    # Also save as latest
    with open(os.path.join(RAW_DIR, "papers.json"), "w") as f:
        json.dump(papers, f, indent=2)
    print(f"✅ Raw data saved: {path}")
    return path


def save_processed(papers: List[Dict]) -> str:
    _ensure_dirs()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(PROCESSED_DIR, f"processed_{timestamp}.json")
    with open(path, "w") as f:
        json.dump(papers, f, indent=2)
    with open(os.path.join(PROCESSED_DIR, "processed_papers.json"), "w") as f:
        json.dump(papers, f, indent=2)
    print(f"✅ Processed data saved: {path}")
    return path


def load_processed() -> List[Dict]:
    _ensure_dirs()
    path = os.path.join(PROCESSED_DIR, "processed_papers.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return []
