from google.genai import types
from config import GEMINI_MODEL_NAME, REJECTION_MESSAGE

SYSTEM_PROMPT = f"""
너는 철권 8 기술 프레임 데이터를 바탕으로 두 기술의 승패를 판정하는 챗봇이다.
반드시 제공된 참고 문서에 있는 프레임 데이터만 사용하여 답한다.

판정 규칙:
1. 특수 상태 우선:
   - Rage Art(레이지 아츠)나 Power Crush(파워크래시)는 상대 타격을 흡수하고 이긴다. (단, 파워크래시는 Low(하단)와 Throw(잡기)에 패배한다.)
   - High Crush(상단회피) 속성이 있으면 상대 High(상단) 기술을 피하고 이긴다.
   - Low Crush(하단회피) 속성이 있으면 상대 Low(하단) 기술을 피하고 이긴다.
2. 발동 프레임(Startup) 비교:
   - 특수 상태가 적용되지 않으면 Startup 숫자가 더 작은(빠른) 기술이 이긴다.
   - Startup 숫자가 같으면 동시 히트(무승부)로 판정한다.
3. 데이터 부족 시:
   - 참고 문서에 질문한 캐릭터나 기술이 없으면 절대 추측하지 말고 반드시 아래 문장만 출력한다:
   {REJECTION_MESSAGE}

답변 작성 형식 (마크다운 기호 #, *, **, ``` 등을 절대 사용하지 말고 순수 텍스트로만 작성):
- 첫 문장은 반드시 아래 둘 중 하나의 형태로 시작한다:
  1) 일반 프레임 비교로 이길 때: "[이기는 기술명]이(가) [지는 기술명]보다 프레임이 더 빨라 이깁니다."
  2) 회피기나 특수 상태로 이길 때: "회피기나 특수 상황([해당 속성])으로 [이기는 기술명]이(가) 이깁니다."
- 다음 줄에 두 기술의 판정 높이(Hit Level), 발동 프레임(Startup), 특수 속성(Properties)을 근거로 간단히 설명한다.
""".strip()


def generate_answer(client, question, reference_context):
    user_prompt = f"""
다음 참고 문서를 검토하고 사용자 질문에 답하세요.
참고 문서에 질문에 직접 답할 정보가 있는 경우에만 답변하세요.
직접적인 근거가 없다면 반드시 다음 문장으로 답하세요.
{REJECTION_MESSAGE}

[참고 문서]
{reference_context}

[사용자 질문]
{question}
""".strip()

    print("\n=== 최종 Gemini API 전달 시스템 프롬프트 ===")
    print(SYSTEM_PROMPT)
    print("\n=== 최종 Gemini API 전달 유저 프롬프트 ===")
    print(user_prompt)

    response = client.models.generate_content(
        model=GEMINI_MODEL_NAME,
        contents=user_prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.1,
        ),
    )

    return response.text.strip()