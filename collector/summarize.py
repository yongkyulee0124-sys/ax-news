"""선택 기능: OpenAI 호환 API가 설정돼 있으면 핵심 항목을 한국어 한 줄로 요약한다.

환경변수 (모두 있어야 동작, 없으면 조용히 건너뜀)
  SUMMARY_API_BASE  예) https://api.openai.com/v1  또는 자체 OpenAI 호환 엔드포인트
  SUMMARY_API_KEY
  SUMMARY_MODEL     예) gpt-4o-mini, glm-5.3 등
"""
from __future__ import annotations

import json
import os
import re

from . import net


def enabled() -> bool:
    return all(os.environ.get(k) for k in ("SUMMARY_API_BASE", "SUMMARY_API_KEY", "SUMMARY_MODEL"))


def _chat(prompt: str, max_tokens: int = 900) -> str:
    body = json.dumps({
        "model": os.environ["SUMMARY_MODEL"],
        "messages": [
            {"role": "system", "content": "너는 반도체 회사 연구원을 위한 기술 동향 편집자다. 사실만, 짧고 정확한 한국어로 쓴다."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
    }).encode()
    raw = net.get(os.environ["SUMMARY_API_BASE"].rstrip("/") + "/chat/completions", data=body,
                  headers={"Authorization": f"Bearer {os.environ['SUMMARY_API_KEY']}",
                           "Content-Type": "application/json"}, method="POST", retries=1)
    return json.loads(raw)["choices"][0]["message"]["content"].strip()


def summarize_items(items: list[dict], cache: dict) -> None:
    """items에 'ko_summary'를 채운다. cache: id -> 요약."""
    todo = [it for it in items if it["id"] not in cache]
    for i in range(0, len(todo), 10):
        batch = todo[i:i + 10]
        lines = [f"{n + 1}. 제목: {it['title']}\n   내용: {it['summary'][:500]}" for n, it in enumerate(batch)]
        prompt = ("아래 각 항목을 한국어 한 문장(60자 이내)으로 요약해. 무엇이 새롭고 왜 중요한지 위주로. "
                  "형식: '번호. 요약' 한 줄씩만.\n\n" + "\n".join(lines))
        try:
            out = _chat(prompt)
        except Exception as e:  # noqa: BLE001
            print(f"  [요약 실패] {e}")
            break
        for line in out.splitlines():
            m = re.match(r"\s*(\d+)[.)]\s*(.+)", line)
            if m and 1 <= int(m.group(1)) <= len(batch):
                cache[batch[int(m.group(1)) - 1]["id"]] = m.group(2).strip()
    for it in items:
        if it["id"] in cache:
            it["ko_summary"] = cache[it["id"]]


def digest(app_title: str, items: list[dict]) -> str | None:
    if not items:
        return None
    lines = "\n".join(f"- {it.get('ko_summary') or it['title']}" for it in items[:15])
    try:
        return _chat(f"다음은 오늘의 '{app_title}' 핵심 항목이다. 리더에게 보고하듯 3줄 이내 한국어로 오늘의 흐름을 정리해. "
                     f"각 줄은 '• '로 시작.\n\n{lines}", max_tokens=400)
    except Exception as e:  # noqa: BLE001
        print(f"  [다이제스트 실패] {e}")
        return None
