"""
Spark Processing Layer - Simulated using Python (pandas + regex)
In production, replace with actual PySpark processing
"""
import re
import json
from typing import List, Dict


METHODOLOGY_KEYWORDS = {
    "CNN": ["cnn", "convolutional neural network", "convnet", "resnet", "vgg", "inception", "efficientnet"],
    "Transformer": ["transformer", "attention mechanism", "bert", "gpt", "vit", "vision transformer", "self-attention"],
    "GAN": ["gan", "generative adversarial", "discriminator", "generator", "diffusion", "vae", "variational autoencoder"],
    "Reinforcement Learning": ["reinforcement learning", "rl", "q-learning", "policy gradient", "reward", "markov decision"],
    "Graph Neural Network": ["gnn", "graph neural", "graph convolution", "gcn", "message passing"],
    "Federated Learning": ["federated learning", "federated", "privacy-preserving", "distributed learning"],
    "Meta-Learning": ["meta-learning", "few-shot", "zero-shot", "maml", "prototypical"],
    "Contrastive Learning": ["contrastive learning", "simclr", "moco", "self-supervised", "contrastive"],
    "Knowledge Distillation": ["knowledge distillation", "teacher-student", "model compression", "pruning"],
    "LSTM/RNN": ["lstm", "rnn", "recurrent neural", "gru", "sequence model"],
}

DATASET_KEYWORDS = [
    "imagenet", "cifar", "mnist", "coco", "pascal voc", "celeba", "nih", "mimic",
    "wikipedia", "bookcorpus", "glue", "squad", "kinetics", "ucf101", "modelnet",
    "shapenet", "places365", "open images"
]

POSITIVE_SIGNALS = [
    "state-of-the-art", "outperforms", "significant improvement", "novel", "superior",
    "high accuracy", "best performance", "achieve", "surpass", "competitive", "effective",
    "robust", "efficient", "improved", "promising", "excellent"
]

NEGATIVE_SIGNALS = [
    "limitation", "failure", "poor performance", "overfitting", "challenging",
    "low accuracy", "insufficient", "lack of", "unable to", "fail", "degradation",
    "constraint", "drawback", "weakness", "bottleneck", "issue"
]


def clean_text(text: str) -> str:
    """Basic text cleaning"""
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s\.\,\!\?\-\%]", " ", text)
    return text.strip().lower()


def extract_methodologies(text: str) -> List[str]:
    """Detect which ML methodologies are mentioned"""
    text_lower = text.lower()
    found = []
    for method, keywords in METHODOLOGY_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            found.append(method)
    return found


def extract_datasets(text: str) -> List[str]:
    """Detect which datasets are mentioned"""
    text_lower = text.lower()
    return [ds for ds in DATASET_KEYWORDS if ds in text_lower]


def classify_sentiment(text: str) -> str:
    """Simple sentiment classification: positive / negative / neutral"""
    text_lower = text.lower()
    pos_count = sum(1 for s in POSITIVE_SIGNALS if s in text_lower)
    neg_count = sum(1 for s in NEGATIVE_SIGNALS if s in text_lower)
    if pos_count > neg_count:
        return "positive"
    elif neg_count > pos_count:
        return "negative"
    return "neutral"


def extract_results_keywords(text: str) -> List[str]:
    """Extract numerical results and key metrics"""
    patterns = [
        r"\d+\.?\d*\s*%",
        r"accuracy of \d+\.?\d*",
        r"\d+\.?\d*\s*(?:f1|ap|map|bleu|rouge)",
    ]
    results = []
    for pat in patterns:
        matches = re.findall(pat, text.lower())
        results.extend(matches[:3])
    return results[:5]


def process_papers(papers: List[Dict]) -> List[Dict]:
    """
    Simulate Spark processing:
    - Text cleaning
    - Methodology extraction
    - Dataset extraction
    - Sentiment classification
    - Results keyword extraction
    """
    processed = []
    
    for paper in papers:
        full_text = f"{paper.get('title', '')} {paper.get('abstract', '')}"
        cleaned = clean_text(full_text)
        
        processed_paper = {
            **paper,
            "cleaned_text": cleaned,
            "methodologies": extract_methodologies(full_text),
            "datasets": extract_datasets(full_text),
            "sentiment": classify_sentiment(full_text),
            "results_keywords": extract_results_keywords(full_text),
            "text_length": len(full_text.split()),
        }
        processed.append(processed_paper)
    
    print(f"✅ Processed {len(processed)} papers via Spark layer")
    return processed


# Real PySpark version (commented out)
"""
from pyspark.sql import SparkSession
from pyspark.sql.functions import udf
from pyspark.sql.types import StringType, ArrayType

def process_papers_spark(papers: List[Dict]) -> List[Dict]:
    spark = SparkSession.builder.appName("NexusAI").getOrCreate()
    df = spark.createDataFrame(papers)
    clean_udf = udf(clean_text, StringType())
    df = df.withColumn("cleaned_text", clean_udf(df["abstract"]))
    results = df.toJSON().map(json.loads).collect()
    spark.stop()
    return results
"""
