import math
import re
from config import MIN_SIMILARITY, TOP_K
from embedding_service import create_embedding, prepare_question_for_embedding


def cosine_similarity(vector_a: list[float], vector_b: list[float]) -> float:
    dot_product = 0.0
    magnitude_a = 0.0
    magnitude_b = 0.0
    for element_a, element_b in zip(vector_a, vector_b):
        dot_product += element_a * element_b
        magnitude_a += element_a * element_a
        magnitude_b += element_b * element_b

    magnitude_a = math.sqrt(magnitude_a)
    magnitude_b = math.sqrt(magnitude_b)
    if magnitude_a == 0.0 or magnitude_b == 0.0:
        return 0.0
    return dot_product / (magnitude_a * magnitude_b)


def retrieve_docs_by_embedding(
    client, doc_index: list[dict], question: str, top_k: int = TOP_K
) -> list[dict]:
    if not doc_index:
        return []
    index_dim = len(doc_index[0]["embedding"])
    question_text = prepare_question_for_embedding(question)
    question_embedding = create_embedding(
        client, question_text, task_type="RETRIEVAL_QUERY", dimension=index_dim
    )

    retrieval_result = []
    for idx_item in doc_index:
        document = idx_item["document"]
        doc_embedding = idx_item["embedding"]
        similarity = cosine_similarity(question_embedding, doc_embedding)
        retrieval_result.append({"similarity": similarity, "document": document})

    retrieval_result.sort(key=lambda result: result["similarity"], reverse=True)
    return retrieval_result[:top_k]


def filter_results_by_similarity(
    retrieval_results: list[dict], min_similarity: float = MIN_SIMILARITY
) -> list[dict]:
    return [res for res in retrieval_results if res["similarity"] >= min_similarity]


def split_natural_query(question: str) -> tuple[str, str]:
    cleaned = re.sub(r"[?？!！]", "", question).strip()
    patterns = [
        r"\s+vs\.?\s+",
        r"\s+대\s+",
        r"(?:이랑|랑|하고|와|과)\s+",
        r"(?:가드\s*후|히트\s*후|막고|맞고)\s+",
    ]
    for pat in patterns:
        parts = re.split(pat, cleaned, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) == 2 and parts[0].strip() and parts[1].strip():
            q1 = parts[0].strip()
            q2 = re.sub(
                r"(동시에|내밀면|쓰면|붙으면|부딪히면|반격하면|누가\s*이겨.*|어떻게\s*돼.*|이길까.*|승패.*)",
                "",
                parts[1],
            ).strip()
            return q1, (q2 if q2 else parts[1].strip())
    return cleaned, cleaned