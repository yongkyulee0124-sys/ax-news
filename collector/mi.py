"""계측·검사(Metrology·Inspection) 분류: 이미 모은 기사·논문 중 계측·검사와 관련된 것을 골라 표시.

새 출처를 더하지 않고, 수집된 항목의 관심 태그·제목·요약·한국어 정리로만 판단합니다.
- 데일리·주간 목록: '계측·검사' 탭(칩)을 누르면 이 항목만 보임
- 카드뉴스: 해당 카드에 '계측·검사' 표시, 반도체 덱 끝에 '계측·검사 픽'(뉴스·논문 따로)
"""
from __future__ import annotations

import re

LABEL = "계측·검사"
# config/semi.toml 의 관심 태그 중 계측·검사 자체를 뜻하는 것
TAGS = {"CD-SEM", "오버레이", "결함검사", "다크필드", "광학계측", "계측·검사장비", "가상계측", "E-beam", "X-ray"}
_RX = re.compile(
    r"metrolog|wafer inspection|defect (inspection|review|detection)|mask inspection|process control|overlay (error|metrology|measurement)"
    r"|critical dimension|cd-?sem|scatterometr|ellipsometr|\bOCD\b|dark[- ]?field|e-?beam inspection|x-ray (metrology|inspection)"
    r"|virtual metrology|in-?line (measurement|monitoring)"
    r"|\bKLA\b|Onto Innovation|Nova (Ltd|Measuring)|Hitachi High-Tech|Camtek|Park Systems"
    r"|계측|결함 ?검사|웨이퍼 ?검사|패턴 ?검사|외관 ?검사|검사 ?장비|검사장비|오버레이|암시야|가상 ?계측|넥스틴|오로스테크|파크시스템스|히타치 ?하이테크",
    re.I)
# 공정 변화 자체는 계측·검사가 아니지만, 측정 난제를 만드는 신공정 (카드 '우리에게'에서 측정 관점으로 풀어 줌)
NEW_PROCESS = re.compile(r"gate-all-around|\bGAA\b|nanosheet|CFET|backside power|BSPDN|high-?NA|hybrid bonding|하이브리드 ?본딩|3D DRAM|HBM4|"
                         r"glass (core|substrate)|유리 ?기판|\bTSV\b|2 ?nm|1\.4 ?nm|\bA1[46]\b|후면 ?전력", re.I)


def is_mi(it: dict) -> bool:
    if set(it.get("tags") or []) & TAGS:
        return True
    text = " ".join(str(it.get(k) or "") for k in ("title", "summary", "ko_summary"))
    return bool(_RX.search(text))


def new_process(it: dict) -> bool:
    return bool(NEW_PROCESS.search(" ".join(str(it.get(k) or "") for k in ("title", "summary", "ko_summary"))))


# 픽에서 빼는 글: 주가·목표가·시장 보고서 광고
NOISE = re.compile(r"price target|target price|closes .* (higher|lower)|shares|stock|market (to reach|growth|size|report)|"
                   r"특징주|주가|목표가|급등|급락|시장 규모", re.I)


def picks(week: dict, news: int = 6, papers: int = 4) -> tuple[list[dict], list[dict]]:
    """이번 주 계측·검사 뉴스와 논문 (관심 점수·최신 순)."""
    items, seen = [], set()
    for s in week["sections"]:
        for it in s["items"]:
            if it["id"] not in seen and is_mi(it) and not NOISE.search(it["title"]):
                seen.add(it["id"])
                items.append(it)
    items.sort(key=lambda i: (len(set(i.get("tags") or []) & TAGS), i.get("published") or ""), reverse=True)
    from .cards import _same
    ns = []
    for i in items:  # 같은 사건은 한 번만
        if i.get("kind") in ("news", "discussion", "video") and not any(_same(i["title"], o["title"]) for o in ns):
            ns.append(i)
    ns = ns[:news]
    ps = [i for i in items if i.get("kind") in ("paper", "patent")][:papers]
    return ns, ps
