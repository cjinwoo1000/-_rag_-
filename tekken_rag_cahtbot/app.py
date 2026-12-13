import os
import json
import re
from contextlib import asynccontextmanager

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from google import genai

from config import (
    ENV_PATH,
    DOC_PATH,
    MIN_SIMILARITY,
    REJECTION_MESSAGE,
    STATIC_DIR,
    TOP_K,
)
from embedding_service import load_or_create_doc_index
from llm_service import generate_answer
from retrieval_service import (
    filter_results_by_similarity,
    retrieve_docs_by_embedding,
    split_natural_query,
)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1)


def create_gemini_client():
    load_dotenv(ENV_PATH)
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key is None or api_key.strip() == "":
        raise RuntimeError(".env 파일에서 GEMINI_API_KEY가 없습니다.")
    client = genai.Client(api_key=api_key)
    return client


def build_reference_context(retrieval_results):
    reference_parts = []
    for rank, result in enumerate(retrieval_results, start=1):
        doc = result["document"]
        doc_id = doc["id"]
        title = doc.get("title") or "(제목 없음)"
        source = doc.get("source") or "(출처 없음)"
        content = doc["content"]

        reference_part = (
            f"[참고 문서 {rank}] (유사도: {result['similarity']:.3f})\n"
            f"문서 ID: {doc_id}\n"
            f"제목: {title}\n"
            f"출처: {source}\n"
            f"내용: {content}"
        )
        reference_parts.append(reference_part)

    reference_context = "\n\n".join(reference_parts)
    return reference_context


def extract_move_info(doc):
    if doc.get("meta"):
        return dict(doc["meta"])

    title = doc.get("title", "")
    content = doc.get("content", "")
    character = "기타"
    move_name = title
    command = ""

    match = re.match(r"^(.+?)\s*-\s*(.+?)\s*\(([^()]+)\)$", title)
    if match:
        character = match.group(1).strip()
        move_name = match.group(2).strip()
        command = match.group(3).strip()

    def get_field(label):
        m = re.search(rf"{label}:\s*([^|]+)", content)
        return m.group(1).strip() if m else "-"

    return {
        "character": character,
        "move_name": move_name,
        "command": command or get_field("Command"),
        "hit_level": get_field("Hit Level"),
        "startup": get_field("Startup"),
        "on_block": get_field("On Block"),
        "on_hit": get_field("On Hit"),
        "properties": [],
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("=== RAG 웹 챗봇 초기화 ===")
    gemini_client = create_gemini_client()

    with open(DOC_PATH, "r", encoding="utf-8") as f:
        documents = json.load(f)
    print("불러온 지식 문서 수: ", len(documents))

    doc_index = load_or_create_doc_index(gemini_client, documents)

    app.state.gemini_client = gemini_client
    app.state.doc_index = doc_index
    print("사용할 문서 인덱스 수: ", len(doc_index))
    print("=== RAG 웹 챗봇 초기화 완료 ===")
    yield
    print("=== RAG 웹 챗봇 서버 종료 ===")


app = FastAPI(title="RAG Web Chatbot", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/moves")
def moves_page():
    return FileResponse(STATIC_DIR / "moves.html")


@app.get("/api/moves")
def get_moves():
    doc_index = app.state.doc_index
    grouped = {}

    for item in doc_index:
        info = extract_move_info(item["document"])
        char_name = info.get("character") or "기타"
        grouped.setdefault(char_name, []).append(info)

    return {
        "characters": list(grouped.keys()),
        "moves_by_character": grouped,
        "total_count": len(doc_index),
    }


@app.post("/ask")
def ask(request: QuestionRequest):
    print("\n[서버] POST /ask 요청을 받았습니다.")
    question = request.question.strip()
    if question == "":
        raise HTTPException(status_code=400, detail="질문을 입력하세요")

    gemini_client = app.state.gemini_client
    doc_index = app.state.doc_index

    print("\n==========================")
    print("사용자 질문 : ", question)

    # 1. 자연어 질문에서 두 기술 키워드 분리 후 각각 임베딩 검색
    query_1, query_2 = split_natural_query(question)
    print(f"분리된 검색 키워드: [1] {query_1} / [2] {query_2}")

    if query_1 == query_2:
        retrieval_results = retrieve_docs_by_embedding(
            gemini_client, doc_index, question, top_k=TOP_K
        )
    else:
        res_1 = retrieve_docs_by_embedding(
            gemini_client, doc_index, query_1, top_k=TOP_K
        )
        res_2 = retrieve_docs_by_embedding(
            gemini_client, doc_index, query_2, top_k=TOP_K
        )

        merged = {}
        for item in res_1 + res_2:
            doc_id = item["document"]["id"]
            if doc_id not in merged or item["similarity"] > merged[doc_id]["similarity"]:
                merged[doc_id] = item
        retrieval_results = sorted(
            merged.values(), key=lambda x: x["similarity"], reverse=True
        )

    # 2. 최소 유사도 필터링
    filtered_results = filter_results_by_similarity(retrieval_results, MIN_SIMILARITY)

    if len(filtered_results) == 0:
        print("관련 근거를 찾지 못해 생성 모델을 호출하지 않습니다.")
        return {"answer": REJECTION_MESSAGE}

    # 3. 참고 문맥 구성
    reference_context = build_reference_context(filtered_results)
    print("\n=== 생성 모델에 전달할 참고 문서 ===")
    print(reference_context)

    # 4. Gemini API 호출 (llm_service 내부에서 최종 시스템/유저 프롬프트 콘솔 출력)
    try:
        answer = generate_answer(gemini_client, question, reference_context)
    except RuntimeError as error:
        print("\n답변 생성 오류: ", error)
        raise HTTPException(status_code=503, detail=str(error)) from error

    print("\n=== 생성된 답변 ===")
    print(answer)

    return {"answer": answer}


def main():
    uvicorn.run(app, host="127.0.0.1", port=8010)


if __name__ == "__main__":
    main()