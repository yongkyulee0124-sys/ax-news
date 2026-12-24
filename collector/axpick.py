"""AI·AX 주요 뉴스 고르는 기준 (사용자가 정한 세 범주).

1. 새 모델: 주요 AI 회사가 새 모델을 내놓은 소식
2. 대기업 AX: 빅테크·대기업이 AX(업무 AI 전환)를 해서 성과를 낸 사례
3. 반도체 AX: 반도체(팹·공정·계측·검사·설계)에 AI를 적용한 사례

뉴스(그리고 커뮤니티 글)에만 붙입니다. 논문·저장소는 범주를 붙이지 않습니다.
카드 고르기(cards.pick_cards, AI 앱)와 하이라이트 후보(feature.candidates)에서 점수를 더 줍니다.
"""
from __future__ import annotations

import re

LABEL = {"model": "새 모델", "enterprise": "대기업 AX", "semi": "반도체 AX"}
BOOST = {"model": 14, "enterprise": 12, "semi": 13}

_AI_CO = (r"OpenAI|GPT-?\d|ChatGPT|Anthropic|Claude|Google|Gemini|DeepMind|Gemma|Meta\b|Llama|Microsoft|Phi-?\d|xAI|Grok|Mistral|"
          r"DeepSeek|Qwen|Alibaba|알리바바|NVIDIA|Nemotron|Amazon|Nova\b|Apple Intelligence|Cohere|Moonshot|Kimi|Zhipu|GLM|MiniMax|"
          r"오픈AI|앤트로픽|클로드|구글|제미나이|딥마인드|메타|마이크로소프트|딥시크|큐원|엔비디아|아마존|"
          r"네이버|하이퍼클로바|HyperCLOVA|LG\s?AI|엑사원|EXAONE|카카오|업스테이지|솔라|Solar|삼성\s?가우스|Gauss")
_RELEASE = (r"출시|공개|발표|선보|내놓|론칭|업데이트|새 모델|신규 모델|차세대 모델|오픈소스로|"
            r"launch|release|unveil|introduc|announc|debut|rolls? out|open-sources?|new model|now available")
_MODEL = r"모델|model|LLM|\bGPT|Claude\s?\d|Gemini\s?\d|Llama\s?\d|Qwen\s?\d|DeepSeek-?[VR]\d|o\d\b|추론 모델|reasoning"

_BIG = (r"삼성|SK|LG|현대|기아|포스코|롯데|한화|KT\b|CJ|GS|두산|HD현대|신한|KB|하나은행|우리은행|NH|카카오|네이버|쿠팡|"
        r"Microsoft|Google|Amazon|AWS|Meta|Apple|IBM|Salesforce|Walmart|JPMorgan|Goldman|Morgan Stanley|Accenture|Deloitte|"
        r"Siemens|Bosch|Toyota|BMW|Mercedes|Unilever|Nestl|Shopify|Klarna|Duolingo|Coca-Cola|PwC|KPMG|EY\b|Infosys|Wipro|TCS|"
        r"대기업|빅테크|그룹|enterprise|Fortune 500|글로벌 기업")
_ADOPT = (r"도입|적용|전환|자동화|확산|구축|전사|AX|업무 혁신|생산성|절감|효율|단축|성과|사례|"
          r"deploy|adopt|rollout|roll out|automat|productivity|saved|savings|cut .*cost|efficien|transform|case study|in production")
_AI = r"\bAI\b|인공지능|생성형|LLM|에이전트|agent|agentic|머신러닝|machine learning|딥러닝|copilot|코파일럿|GPT|Claude|Gemini"

_SEMI = (r"반도체|팹|\bfab\b|fabs\b|웨이퍼|wafer|semiconductor|chipmak|파운드리|foundry|수율|yield|계측|검사|metrology|inspection|"
         r"공정|process control|EDA|칩 설계|chip design|lithograph|리소|식각|증착|HBM|패키징|TSMC|SK하이닉스|하이닉스|Applied Materials|"
         r"Lam Research|KLA|ASML|Tokyo Electron|Synopsys|Cadence")

RX = {k: re.compile(v, re.I) for k, v in {"ai_co": _AI_CO, "release": _RELEASE, "model": _MODEL, "big": _BIG,
                                          "adopt": _ADOPT, "ai": _AI, "semi": _SEMI}.items()}


def _text(it: dict) -> str:
    return " ".join(str(it.get(k) or "") for k in ("title", "ko_summary", "summary"))[:1200]


def category(it: dict) -> str | None:
    """'model' | 'enterprise' | 'semi' | None. 뉴스·커뮤니티 글만."""
    if it.get("kind") not in ("news", "discussion", None):
        return None
    t = _text(it)
    title = str(it.get("title") or "")
    if re.fullmatch(r"[\w.\-]+\s+v?\d+(\.\d+)+", title.strip()):  # 'llm-anthropic 0.32' 같은 도구 버전 소식은 빼기
        return None
    if RX["semi"].search(t) and RX["ai"].search(t) and RX["adopt"].search(t):
        return "semi"
    if RX["ai_co"].search(title) and RX["release"].search(t) and RX["model"].search(t):
        return "model"
    if RX["big"].search(t) and RX["ai"].search(t) and RX["adopt"].search(t):
        return "enterprise"
    return None


def boost(it: dict) -> int:
    c = category(it)
    return BOOST.get(c, 0) if c else 0


_MK = re.compile(r"(claude|클로드|gpt|chatgpt|gemini|제미나이|gemma|llama|라마|qwen|큐원|deepseek|딥시크|grok|그록|mistral|미스트랄|exaone|엑사원|hyperclova|하이퍼클로바)"
                 r"[\s\-]?(?:[a-z]+[\s\-])?(\d+(?:\.\d+)?)", re.I)
_MK_NORM = {"클로드": "claude", "chatgpt": "gpt", "제미나이": "gemini", "라마": "llama", "큐원": "qwen", "딥시크": "deepseek",
            "그록": "grok", "미스트랄": "mistral", "엑사원": "exaone", "하이퍼클로바": "hyperclova"}


def model_key(title: str) -> str | None:
    """'Claude 5.6', '클로드 5.6' → 'claude5.6' (같은 모델 소식이 한글·영어로 두 번 뽑히지 않게)."""
    m = _MK.search(title or "")
    if not m:
        return None
    name = m.group(1).lower()
    return _MK_NORM.get(name, name) + m.group(2)


_MK_EN = {"claude": "Claude", "gpt": "GPT-", "gemini": "Gemini", "gemma": "Gemma", "llama": "Llama", "qwen": "Qwen", "deepseek": "DeepSeek",
          "grok": "Grok", "mistral": "Mistral", "exaone": "EXAONE", "hyperclova": "HyperCLOVA"}


def query(title: str) -> str | None:
    """커뮤니티 검색어: '클로드 5.6 출시' → 'Claude 5.6'."""
    k = model_key(title)
    if not k:
        return None
    name = re.match(r"[a-z]+", k).group(0)
    num = k[len(name):]
    base = _MK_EN.get(name, name.title())
    return f"{base}{num}" if base.endswith("-") else f"{base} {num}"
