# ax-news: 한국어 정리·카드 편집 (ChatGPT 구독의 Codex 사용). 예약 작업이 부르며, 직접 실행해도 됩니다.
#   powershell -NoProfile -ExecutionPolicy Bypass -File pc\run-enrich.ps1
# 이 저장소 폴더는 자동 실행 전용으로 두세요. 매번 GitHub 최신본으로 맞춘 뒤(reset) 작업합니다.
$ErrorActionPreference = "Continue"
$Repo = Split-Path -Parent $PSScriptRoot
Set-Location $Repo
$LogDir = Join-Path $PSScriptRoot "logs"
New-Item -ItemType Directory -Force $LogDir | Out-Null
$Log = Join-Path $LogDir ("enrich-" + (Get-Date -Format "yyyyMMdd") + ".log")
Start-Transcript -Path $Log -Append | Out-Null
try {
    # 예약 작업에서도 새로 깐 프로그램(agy 등)을 찾도록 PATH 새로 읽기, 한글이 깨지지 않게 UTF-8
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
    $OutputEncoding = [Text.UTF8Encoding]::new($false)
    [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
    $env:SUMMARY_BACKEND = "codex"   # 정리·카드 편집·하이라이트 대본은 Codex. 실패하면 agy(Gemini)로 한 번 더
    # 하이라이트 대표 그림은 agy(Gemini, Nano Banana)로 만듦. 끄려면 $env:FEATURE_IMAGES = "0", agy 를 아예 안 쓰려면 $env:AGY_OFF = "1"
    $env:PYTHONUTF8 = "1"
    $env:PYTHONUNBUFFERED = "1"
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "git 명령을 찾을 수 없어요. 'winget install --id Git.Git -e' 후 PowerShell 을 새로 열어 주세요." }
    $py = Get-Command python -ErrorAction SilentlyContinue
    if (-not $py -or $py.Source -like "*WindowsApps*") { throw "python 명령을 찾을 수 없어요. 'winget install --id Python.Python.3.12 -e' 후 PowerShell 을 새로 열어 주세요." }
    if (-not (Get-Command codex -ErrorAction SilentlyContinue)) { throw "codex 명령을 찾을 수 없어요. 'npm i -g @openai/codex' 후 'codex login' 을 해 주세요." }
    for ($try = 1; $try -le 3; $try++) {
        git fetch -q origin main
        git reset -q --hard origin/main
        # PowerShell 5.1 기록(transcript)에는 프로그램 출력이 그대로 안 남아서, 한 줄씩 넘겨 로그에 남김
        python -u -m collector.enrich --days 14 2>&1 | ForEach-Object { "$(Get-Date -Format 'HH:mm:ss') $_" }
        if ($LASTEXITCODE -ne 0) { throw "collector.enrich 실패 (위 로그 참고)" }
        git add docs
        git diff --cached --quiet
        if ($LASTEXITCODE -eq 0) { Write-Output "바뀐 것 없음"; break }
        git -c user.name="ax-news-bot" -c user.email="ax-news-bot@users.noreply.github.com" commit -q -m ("enrich: " + (Get-Date -Format "yyyy-MM-dd HH:mm") + " (Codex)")
        git push -q origin HEAD:main
        if ($LASTEXITCODE -eq 0) { Write-Output "ax-news 에 올림"; break }
        Write-Output "GitHub 쪽에 새 커밋이 있어 다시 받아서 재시도 ($try/3)"
    }
    # AI 폴더에 주간 결과 쌓기 (하이라이트 모션 페이지·대본, 월요일 브리핑, 카드뉴스 데이터). 바꾸려면 환경 변수 AX_AI_DIR
    $AiDir = if ($env:AX_AI_DIR) { $env:AX_AI_DIR } else { Join-Path $HOME "AI\ax-news-weekly" }
    foreach ($pair in @(@("docs\weekly\feature", "highlight"), @("docs\weekly\brief", "brief"), @("docs\weekly\semi\motion", "semi-motion"),
                        @("docs\weekly\ai\cards", "ai-cards"), @("docs\weekly\semi\cards", "semi-cards"))) {
        $src = Join-Path $Repo $pair[0]
        if (Test-Path $src) {
            $dst = Join-Path $AiDir $pair[1]
            New-Item -ItemType Directory -Force $dst | Out-Null
            Copy-Item -Path (Join-Path $src "*") -Destination $dst -Recurse -Force
        }
    }
    # 이번 주 한눈에 (docs\weekly\index.html, 주차별 페이지, latest.json)
    $land = Join-Path $AiDir "landing"
    New-Item -ItemType Directory -Force $land | Out-Null
    Copy-Item -Path (Join-Path $Repo "docs\weekly\*.html"), (Join-Path $Repo "docs\weekly\*-W*.json"), (Join-Path $Repo "docs\weekly\latest.json") -Destination $land -Force -ErrorAction SilentlyContinue
    if (Test-Path (Join-Path $Repo "docs\weekly\home")) { Copy-Item -Path (Join-Path $Repo "docs\weekly\home") -Destination $land -Recurse -Force }
    Write-Output "AI 폴더에 저장: $AiDir"
}
finally {
    Stop-Transcript | Out-Null
}
