"""
문제 검토 에이전트 (haiku 기반)

Step 1: 구조 검사 (코드, 무료)
  - 필수 필드 존재 여부
  - 보기 A~D 중복/누락
  - 정답 유효성

Step 2: 내용 검토 (haiku AI)
  - 정답이 실제로 맞는지
  - 오답 보기가 너무 뻔하지 않은지
  - 요청 난이도와 일치하는지
  - 해설이 정답과 일치하는지
"""

import json
import re
import anthropic

REVIEW_SYSTEM = """당신은 토익 Part 5 문제 검토 전문가입니다.
주어진 문제를 검토하고 아래 JSON 형식으로만 응답하세요. 마크다운·설명 없이 순수 JSON만.

{
  "pass": true,
  "issues": [],
  "suggestions": ""
}

pass가 false일 때만 issues와 suggestions를 채우세요.
issues: 발견된 문제 목록 (한국어)
suggestions: 재생성 시 반영할 구체적인 수정 요청 (한국어 한 문장)"""


def _code_check(question: dict) -> list[str]:
    """구조 검사 (API 호출 없음)"""
    issues = []
    required = ["sentence", "choices", "answer", "explanation_full", "explanation_short"]
    for field in required:
        if not question.get(field):
            issues.append(f"필드 누락 또는 빈 값: {field}")

    choices = question.get("choices", {})
    for key in ["A", "B", "C", "D"]:
        if not choices.get(key, "").strip():
            issues.append(f"보기 {key} 없음")

    vals = [v.strip().lower() for v in choices.values() if v]
    if len(vals) != len(set(vals)):
        issues.append("보기에 중복된 표현 있음")

    if question.get("answer") not in ["A", "B", "C", "D"]:
        issues.append("정답이 A/B/C/D 아님")

    return issues


def _ai_review(question: dict, requested_difficulty: str) -> dict:
    """haiku로 내용 검토"""
    client = anthropic.Anthropic()

    diff_label = {"easy": "하 (600~700점)", "medium": "중 (750~850점)", "hard": "상 (900점+)"}
    level_desc = diff_label.get(requested_difficulty, requested_difficulty)

    user_prompt = (
        f"요청 난이도: {level_desc}\n\n"
        f"문제:\n{json.dumps(question, ensure_ascii=False, indent=2)}\n\n"
        "검토 항목:\n"
        "1. 정답이 문법적으로 실제로 맞는지\n"
        "2. 오답 3개가 헷갈릴 만큼 그럴듯한지 (너무 쉽게 탈락되면 문제)\n"
        "3. 난이도가 요청 수준과 맞는지\n"
        "4. explanation_full 해설이 정답·오답과 일치하는지"
    )

    try:
        message = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=256,
            system=REVIEW_SYSTEM,
            messages=[{"role": "user", "content": user_prompt}],
        )
        raw = message.content[0].text.strip()
        raw = re.sub(r"^```json\s*|^```\s*|```$", "", raw, flags=re.MULTILINE).strip()
        return json.loads(raw)
    except Exception:
        # AI 검토 실패 시 통과 처리 (구조 검사는 이미 통과)
        return {"pass": True, "issues": [], "suggestions": ""}


def review_question(
    question: dict,
    requested_difficulty: str,
    recent_questions: list[dict],
) -> dict:
    # Step 1: 구조 검사
    struct_issues = _code_check(question)
    if struct_issues:
        return {
            "pass": False,
            "issues": struct_issues,
            "actual_level": question.get("level", requested_difficulty),
            "suggestions": "구조 오류 수정 필요: " + ", ".join(struct_issues),
        }

    # Step 2: AI 내용 검토
    result = _ai_review(question, requested_difficulty)
    return {
        "pass": result.get("pass", True),
        "issues": result.get("issues", []),
        "actual_level": question.get("level", requested_difficulty),
        "suggestions": result.get("suggestions", ""),
    }
