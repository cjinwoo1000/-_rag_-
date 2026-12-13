import json
from pathlib import Path

DOC_PATH = Path("data/tekken8_docs.json")
CHECKPOINT_PATH = Path("data/embedding_checkpoint.json")

# 시연에 사용할 핵심 캐릭터 5명 (약 750~850개 수준으로 축소)
TARGET_CHARACTERS = {"Kazuya", "Jin", "Reina", "Paul", "King"}

with open(DOC_PATH, "r", encoding="utf-8") as f:
    docs = json.load(f)

filtered = [
    d for d in docs
    if any(char in d.get("meta", {}).get("character", "") for char in TARGET_CHARACTERS)
]

# ID 번호 재정렬
for idx, d in enumerate(filtered, start=1):
    d["id"] = f"t8_{idx:04d}"

with open(DOC_PATH, "w", encoding="utf-8") as f:
    json.dump(filtered, f, ensure_ascii=False, indent=2)

# 기존 체크포인트가 남아있다면 삭제
if CHECKPOINT_PATH.exists():
    CHECKPOINT_PATH.unlink()

print(f"필터링 완료: {len(docs)}개 -> {len(filtered)}개")