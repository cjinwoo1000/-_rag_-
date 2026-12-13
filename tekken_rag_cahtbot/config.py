from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"

DOC_PATH = DATA_DIR / "tekken8_docs.json"
EMD_PATH = DATA_DIR / "embedding_index.json"
ENV_PATH = BASE_DIR / ".env"

# 챗봇 기본 정보
CHATBOT_NAME = "철권 8 기술 상성 판정 RAG 챗봇"
CHATBOT_DESC = "철권 8 프레임 데이터를 코사인 유사도로 검색하여 두 기술의 승패와 상성을 판정합니다."

# 임베딩 설정 (생성 완료된 data/embedding_index.json과 동일하게 유지)
EMBEDDING_MODEL_NAME = "gemini-embedding-001"
EMBEDDING_DIMENSION = 768
TOP_K = 3

# 최소 유사도 경계치
MIN_SIMILARITY = 0.45

# 생성 모델 설정 (404 오류 나는 gemini-2.5-flash 대신 최신 모델로 변경)
GEMINI_MODEL_NAME = "gemini-3.5-flash-lite"
FALLBACK_MODEL_NAME = "gemini-3.5-flash-lite"
REJECTION_MESSAGE = "제공된 프레임 데이터에서는 확인할 수 없습니다."