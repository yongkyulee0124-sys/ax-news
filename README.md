# AX 뉴스 (AI · 반도체 데일리·위클리)

매일 아침 공개 출처에서 **AI 최신 동향**과 **반도체(계측·검사 중심) 뉴스·논문·특허**를 모아
정적 웹페이지와 JSON으로 만드는 저장소입니다. 한 주 단위로 묶은 주간 페이지도 함께 만듭니다.

- 공개 출처의 제목·요약·원문 링크만 담습니다. 원문 내용과 저작권은 각 출처에 있습니다.
- 외부 패키지 없음 (Python 3.11+ 표준 라이브러리만), 외부 CDN·폰트 없음

## 페이지

GitHub Pages 주소: `https://yongkyulee0124-sys.github.io/ax-news/`

| 경로 | 내용 |
|---|---|
| `/` | 두 앱 허브 (앱별 오늘의 핵심 5개, 주간 묶음 링크) |
| `/weekly/` | **이번 주 한눈에**: 사내 링크로 여는 주간 페이지. 첫 화면에서 분야를 고르면 `/weekly/home/ai/`(AI·AX: 하이라이트, 이번 주 흐름, 핵심 10, AX 깃허브, 나머지 목록) 또는 `/weekly/home/semi/`(반도체: 하이라이트, 흐름, 핵심 10, 계측·검사 픽, 나머지 목록). 데이터는 각 폴더의 `latest.json` (`collector/landing.py`) |
| `/ai/`, `/semi/` | 오늘 데이터. `?embed=1` 을 붙이면 머리말·하단이 빠진 iframe용 화면 |
| `/weekly/feature/ai/`, `/weekly/feature/semi/` | **주간 하이라이트**: 이번 주 이야기 하나를 한 화면 브리핑으로. 왼쪽에 요약·핵심 숫자·시사점, 오른쪽에서 장면이 근거 줄과 함께 넘어감 (PC의 Codex가 대본 작성) |
| `/weekly/semi/motion/` | 반도체 카드뉴스 모션 시안 (기존 카드와 같은 내용) |
| `/weekly/brief/` | **월요일 브리핑**: AI·반도체 이번 주 핵심을 카드뉴스처럼 한 장씩 넘겨 보기 |
| `/weekly/ai/cards/`, `/weekly/semi/cards/` | 앱별 카드뉴스 (카드마다 원문 링크, 주간 목록 링크) |
| `/weekly/ai/`, `/weekly/semi/` | 최신 주(월~일) 묶음. 주차 선택, 검색, 태그 필터 |
| `/summary.json` | 위젯용 요약 (앱별 건수, 핵심 항목) |
| `/ai/latest.json`, `/semi/latest.json` | 그날 전체 데이터 |
| `/ai/archive/`, `/semi/archive/` | **지난 날짜 모아보기**: 날짜마다 건수와 그날의 핵심 3개, 주별 카드뉴스·목록 링크. 날짜별 페이지에는 이전·다음 날 링크 |
| `/weekly/ai/weeks.json` | 주차 목록 |

## 자동 실행

`.github/workflows/daily.yml` 이 매일 아침 05:17·06:17·07:47 KST에 수집 → 주간 페이지 갱신 → `docs/` 커밋을 합니다.
(GitHub 예약 실행은 몇 시간 늦게 시작될 때가 있습니다.)
Pages는 **Settings → Pages → Deploy from a branch → `main` / `/docs`** 로 켜 두면 커밋마다 자동 배포됩니다.

### 한국어 요약·설명 켜기

**지금 쓰는 방식: PC에서 ChatGPT 구독(Codex)** — `pc/README.md` 참고. 매일 아침 PC가 정리와 카드 편집을 해서 올립니다.

API 키로 GitHub 에서 바로 돌리고 싶을 때 (선택):

Google AI Studio 에서 API 키를 만든 뒤 **Settings → Secrets and variables → Actions** 에:
- Secrets: `SUMMARY_API_KEY` = 발급한 키
- Variables: `SUMMARY_API_BASE` = `https://generativelanguage.googleapis.com/v1beta/openai/`, `SUMMARY_MODEL` = AI Studio 무료 등급의 Flash(-Lite) 모델 이름

OpenAI API 키도 같은 방식으로 됩니다 (`SUMMARY_API_BASE=https://api.openai.com/v1`). 켜지면 모든 항목에 한국어 2~3문장 정리, 핵심 포인트, 카드의 핵심 숫자가 붙습니다.
대표 이미지는 키 없이 수집되며, 끄려면 Variables 에 `CARD_IMAGES=0`.

### 선택 기능 (Settings → Secrets and variables → Actions)

- 특허: `EPO_OPS_KEY`, `EPO_OPS_SECRET` — https://developers.epo.org 무료 키
- 한국어 요약: `SUMMARY_API_BASE`, `SUMMARY_API_KEY`, `SUMMARY_MODEL` — OpenAI 호환 `/chat/completions` 엔드포인트

## 반응·활용 (커뮤니티 반응과 실제 활용처)

주간 페이지의 하이라이트·핵심 10·AX 깃허브, 1분 하이라이트 왼쪽 패널에 붙습니다 (`collector/reactions.py`, 저장 `docs/weekly/reaction_cache.json`).
- Hacker News (Algolia API, 키 없음): 원문 주소나 영어 제목·모델 이름으로 최근 2주 글을 찾아 점수·댓글 수, 상위 댓글
- GitHub: 별·포크·처음 본 뒤 늘어난 별, 최근 30일 댓글 많은 이슈·PR
- Reddit: GitHub 서버에서는 막혀서 PC 실행 때만 (끄기 `REACTIONS_REDDIT=0`)
- YouTube: 검색 API 키(`YOUTUBE_API_KEY`)가 있을 때만
- 요약(좋은 점·아쉬운 점·활용): PC의 Codex 가 모은 댓글만 근거로 씀. 근거가 부족하면 빈칸, 모델이 없으면 숫자와 링크만. 댓글 원문은 저장하지 않음
- 끄기: `REACTIONS_OFF=1`

### 영상 리뷰 (collector/videos.py, 집 PC)
- 대상: 이번 주 AI 페이지의 하이라이트, 새 모델 소식, AX 깃허브 상위 3개. 한 번 실행에 4개까지(`VIDEO_REVIEWS_MAX`), 7일마다 다시.
- agy(Gemini)가 리뷰·시연 영상 1~2편을 찾아 보고 `써 보니 / 장점 / 단점`을 정리. 영상에서 확인 못 한 칸은 비움.
- 돌려받은 주소는 YouTube oEmbed(키 없음)로 실제 영상인지 확인하고, 제목·채널은 oEmbed 값으로 바꿈. 확인 안 되면 버림.
- 자막·영상은 내려받거나 저장하지 않음. 저장소에는 영상 주소·제목·채널·짧은 정리만.
- `YOUTUBE_API_KEY`가 PC 환경변수에 있으면 Data API 검색 결과를 후보로 먼저 넘김(선택). 끄려면 `VIDEO_REVIEWS_OFF=1`.

## 카드뉴스 고르는 기준

`collector/cards.py` 에서 정합니다.
- 같은 사건을 다룬 기사는 제목이 비슷하면 한 장으로 묶고 '관련 보도 N곳'으로 표시 (`SIMILAR`, `WORD_SIMILAR`)
- 점수 = 관심 태그 점수 + 일별 '오늘의 핵심'에 오른 항목 가산 + 여러 곳이 보도한 사건 가산
- 앱마다 10장(`CARDS`), 한 섹션에서 3장(`PER_SECTION`), 논문 4장·오픈소스 2장까지(`KIND_CAP`). 뉴스 카드가 앞에 옴
- 넘기는 법: 손가락으로 밀기, ← → 키, 화면 양옆 버튼. 주소 끝 `#5` 는 5번째 카드
- 카드 편집(PC의 Codex): 카드로 뽑힌 기사의 원문을 잠깐 읽고 제목·본문 3~4문장·핵심·왜 볼까·**우리에게**(계측·검사 팀과
  사내 LLM 업무 자동화 관점의 시사점)·도식을 씁니다. 원문은 저장소에 남기지 않습니다.
- **AX 깃허브 코너**: AI 카드 끝에 이번 주 새로 나온 업무 자동화·에이전트·MCP·RAG·문서 처리 저장소(GitHub 검색, GeekNews 소개글)를
  무엇을 하는지와 팀에서 쓸 만한 곳 한 줄씩 보여 줍니다.
- 이미지: 수집 때 받은 이미지(RSS, 유튜브 썸네일, HF 논문, GitHub 소개 카드) → 원문 공유 이미지(og:image, Google News 링크는 원문 주소로 풀어서)
  → 없으면 자체 도식. 이미지는 복사하지 않고 원래 주소를 걸고 출처를 적습니다.

## 출처와 설정

출처·검색어·관심 태그는 `config/ai.toml`, `config/semi.toml` 에서 고칩니다. 출처 하나가 실패해도 나머지는 계속 수집되고,
페이지 하단 **출처 상태**에 성공·실패가 표시됩니다.

화제 출처: 유튜브 공식 채널 RSS(시간당 조회수 순, `channels` 에 @핸들), Hacker News, GeekNews RSS, (Reddit 은 GitHub 서버에서 막혀 뺌).
X(트위터)·링크드인은 읽기 API가 유료이거나 자동 수집을 금지해서 넣지 않았습니다.

## 로컬 실행

```bash
python -m collector.build            # 데일리 → docs/
python -m collector.weekly           # 주간 묶음·카드뉴스 → docs/weekly/
python -m collector.archive          # 지난 날짜 페이지 다시 그리기 (build 끝에 자동 실행)
python -m tests.offline_run /tmp/out # 네트워크 없이 화면만 확인
```

## 다른 페이지에 붙이기

- 링크: `https://yongkyulee0124-sys.github.io/ax-news/weekly/ai/`
- iframe: `<iframe src="https://yongkyulee0124-sys.github.io/ax-news/semi/?embed=1" style="width:100%;height:800px;border:0"></iframe>`
- 위젯: `summary.json` 을 읽어 앱별 새 항목 수와 핵심 항목 표시

## 모델 벤치마크 (collector/aa.py, Artificial Analysis)
- 무료 Data API(`/api/v2/language/models/free`, 헤더 `x-api-key`)에서 모델별 지능 지수·가격·출시일을 12시간마다 받아 `docs/weekly/aa_models.json`에 저장.
- 키: GitHub 저장소 Secrets `AA_API_KEY` (무료, 하루 100번). 키가 없으면 저장된 표만 씀.
- 쓰는 곳: 새 모델 소식 고를 때 가산점(상위 5위 +6, 15위 +3), 카드·1분 하이라이트 정리 때 모델에 '벤치마크' 근거 줄, 주간 AI 페이지 '모델 순위' 칸과 소식 옆 점수.
- 무료 API 조건에 따라 점수가 보이는 곳마다 Artificial Analysis 출처 링크를 붙임.
