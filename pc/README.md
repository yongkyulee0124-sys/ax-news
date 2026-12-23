# PC에서 한국어 정리·카드 편집 돌리기 (ChatGPT 구독, Codex)

GitHub Actions 가 새벽에 뉴스를 모으고, 내 PC가 아침에 **Codex(ChatGPT 구독)** 로 한국어 정리와 카드뉴스 편집을 해서 다시 올립니다.
구독 로그인은 공개 저장소의 Actions 에서 쓰지 않는 게 OpenAI 안내라서, 이 단계만 PC에서 돌립니다.

## 한 번만 준비
1. 필요한 프로그램: Git, Python 3.11 이상, Codex CLI (`codex login` 까지). 없는 것만 설치하고, 설치 뒤엔 PowerShell 을 새로 여세요.
   ```
   winget install --id Git.Git -e
   winget install --id Python.Python.3.12 -e
   npm i -g @openai/codex
   ```
   `python` 을 쳤을 때 Microsoft Store 가 열리면 아직 설치가 안 된 거예요.
2. ax-news 를 **자동 실행 전용 폴더**에 클론하세요. 이 폴더는 매번 GitHub 최신본으로 덮어쓰니 직접 고치지 마세요.
   ```
   git clone https://github.com/yongkyulee0124-sys/ax-news.git C:\Users\<계정>\ax-news-auto
   ```
   저장소가 비공개이거나 처음 올릴 때는 GitHub 로그인 창이 뜹니다. 한 번 로그인하면 Windows 자격 증명에 저장돼 예약 작업도 그대로 씁니다.
   커밋은 `ax-news-bot` 이름으로 올라가서 개인 메일 주소가 공개 기록에 남지 않아요.
3. 한 번 직접 돌려 보세요 (처음엔 밀린 기사가 많아 10~20분 걸릴 수 있어요).
   ```
   cd C:\Users\<계정>\ax-news-auto
   powershell -NoProfile -ExecutionPolicy Bypass -File pc\run-enrich.ps1
   ```
4. 잘 되면 예약 작업을 등록하세요 (매일 09:00, 11:30, 13:30, 꺼져 있었으면 켜진 뒤).
   ```
   powershell -NoProfile -ExecutionPolicy Bypass -File pc\install-task.ps1
   ```

## 무엇을 하나
- `python -m collector.enrich`: 최근 14일 기사 중 한국어 정리가 없는 것만 골라 Codex 로 정리(2~3문장, 핵심 포인트, 핵심 숫자) →
  날짜·주간 페이지, 카드뉴스(카드 제목·왜 볼까·도식·이번 주 흐름)를 다시 만들고 ax-news 에 push.
- 정리 결과는 `docs/*/summary_cache.json`, `docs/weekly/edit_cache.json` 에 저장돼, 이후 GitHub 수집도 그대로 씁니다.
- 하루 Codex 호출은 보통 15~20번 정도예요 (처음 한 번은 밀린 만큼 더 많음).

## 안전장치
- Codex 는 빈 임시 폴더에서 기본(읽기 전용) 샌드박스로 실행합니다.
- 뉴스 글에 섞인 지시문을 대비해, 결과에 경로·키처럼 보이는 문자열이 있으면 버리고 올리지 않습니다.

## agy(Gemini) 함께 쓰기
PC에 agy 가 있으면 (`%LOCALAPPDATA%\agy\bin\agy.exe` 또는 PATH) 자동으로 씁니다. 따로 설정할 건 없어요.
- 주간 하이라이트 대표 그림: 이야기마다 한 장, `agy --model gemini-4-neon-medium --mode auto --output-format json` (Nano Banana).
  그림은 `~\.gemini\antigravity-cli\brain\<대화ID>\` 에서 `docs\weekly\feature\<앱>\img\` 로 복사합니다 (원본은 그대로).
- Codex 가 실패하면 같은 일을 agy(plan 모드)로 한 번 더 시도합니다.
- 결과 JSON 의 status 가 SUCCESS 이고 거절된 동작이 없을 때만 씁니다. `--dangerously-skip-permissions` 는 쓰지 않습니다.
- 끄기: 그림만 `FEATURE_IMAGES=0`, agy 전체 `AGY_OFF=1`. 남은 사용량은 `agy usage`.

## AI 폴더에 쌓기
매 실행 끝에 주간 결과를 `C:\Users\<계정>\AI\ax-news-weekly` 에 복사합니다 (바꾸려면 환경 변수 `AX_AI_DIR`).
- `highlight\` 주간 하이라이트 모션 페이지(`ai`, `semi`)와 장면 대본 JSON
- `brief\` 월요일 브리핑, `semi-motion\` 반도체 카드 모션 시안, `ai-cards\`, `semi-cards\` 카드뉴스
페이지는 인터넷이 되면 브라우저로 바로 열립니다 (글씨체만 인터넷에서 받음).

## 기록과 끄기
- 실행 기록: `pc\logs\enrich-날짜.log`
- 끄기: `Unregister-ScheduledTask -TaskName "ax-news-enrich" -Confirm:$false`
