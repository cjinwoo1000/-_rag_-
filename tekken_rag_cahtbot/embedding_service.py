import json
import time
from google.genai import types
from google.genai.errors import APIError
from config import DATA_DIR, EMBEDDING_DIMENSION, EMBEDDING_MODEL_NAME, EMD_PATH

CHECKPOINT_PATH = DATA_DIR / "embedding_checkpoint.json"
BATCH_SIZE = 80
SLEEP_SECONDS = 62


def prepare_question_for_embedding(question: str) -> str:
    return f"task: question answering | query: {question}"


def prepare_document_for_embedding(document: dict) -> str:
    title = document.get("title", "none")
    content = document["content"]
    return f"title: {title} | text: {content}"


def create_embedding(
    client,
    text: str,
    task_type: str = "RETRIEVAL_QUERY",
    dimension: int | None = None,
) -> list[float]:
    dim = dimension or EMBEDDING_DIMENSION
    result = client.models.embed_content(
        model=EMBEDDING_MODEL_NAME,
        contents=text,
        config=types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=dim,
        ),
    )
    return result.embeddings[0].values


def _embed_batch_with_retry(client, batch_texts: list[str], dim: int) -> list[list[float]]:
    while True:
        try:
            result = client.models.embed_content(
                model=EMBEDDING_MODEL_NAME,
                contents=batch_texts,
                config=types.EmbedContentConfig(
                    task_type="RETRIEVAL_DOCUMENT",
                    output_dimensionality=dim,
                ),
            )
            return [emb.values for emb in result.embeddings]
        except APIError as e:
            err_str = str(e)
            if "PerDay" in err_str:
                raise RuntimeError(
                    "오늘의 무료 임베딩 일일 한도(1,000건)를 모두 사용했습니다. "
                    "현재까지 진행된 내역은 체크포인트에 저장되었습니다."
                ) from e
            if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "503" in err_str:
                print(f"  -> API 한도/혼잡 대기: {SLEEP_SECONDS}초 후 자동으로 이어서 진행합니다...")
                time.sleep(SLEEP_SECONDS)
            else:
                raise


def create_document_index(client, docs: list[dict]) -> list[dict]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    doc_index = []

    if CHECKPOINT_PATH.exists():
        with open(CHECKPOINT_PATH, "r", encoding="utf-8") as f:
            saved = json.load(f)
            if isinstance(saved, list) and 0 < len(saved) < len(docs):
                doc_index = saved
                print(f"[체크포인트 복구] 이전 진행분 {len(doc_index)}/{len(docs)}개부터 이어서 생성합니다.")

    total = len(docs)
    print("\n=== 문서 임베딩 생성 (무료 티어 분당 100건 제한 자동 조절) ===")

    start_idx = len(doc_index)
    while start_idx < total:
        batch_docs = docs[start_idx : start_idx + BATCH_SIZE]
        batch_texts = [prepare_document_for_embedding(d) for d in batch_docs]

        print(f"{start_idx + 1}~{start_idx + len(batch_docs)} / {total} 임베딩 생성 중...")
        vectors = _embed_batch_with_retry(client, batch_texts, EMBEDDING_DIMENSION)

        for doc, vec in zip(batch_docs, vectors):
            doc_index.append({"document": doc, "embedding": vec})

        start_idx = len(doc_index)
        with open(CHECKPOINT_PATH, "w", encoding="utf-8") as f:
            json.dump(doc_index, f, ensure_ascii=False)

        if start_idx < total:
            print(f"  -> 분당 한도 보호를 위해 {SLEEP_SECONDS}초 대기 중...")
            time.sleep(SLEEP_SECONDS)

    print("\n=== 문서 임베딩 생성 완료 ===")
    return doc_index


def save_document_index(doc_index: list[dict]):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    dim = len(doc_index[0]["embedding"]) if doc_index else EMBEDDING_DIMENSION
    index_data = {
        "embedding_model": EMBEDDING_MODEL_NAME,
        "embedding_dimension": dim,
        "item": doc_index,
    }
    with open(EMD_PATH, "w", encoding="utf-8") as f:
        json.dump(index_data, f, ensure_ascii=False)

    if CHECKPOINT_PATH.exists():
        CHECKPOINT_PATH.unlink()

    print("임베딩 인덱스를 저장했습니다.", EMD_PATH)


def load_saved_index() -> dict:
    with open(EMD_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def load_or_create_doc_index(client, docs: list[dict]) -> list[dict]:
    if EMD_PATH.exists():
        print("저장된 임베딩 인덱스를 발견했습니다.")
        index_data = load_saved_index()
        return index_data["item"]
    doc_index = create_document_index(client, docs)
    save_document_index(doc_index)
    return doc_index