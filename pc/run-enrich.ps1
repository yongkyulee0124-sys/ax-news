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
    $env:SUMMARY_BACKEND = "codex"
    $env:PYTHONUTF8 = "1"
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "git 명령을 찾을 수 없어요. 'winget install --id Git.Git -e' 후 PowerShell 을 새로 열어 주세요." }
    $py = Get-Command python -ErrorAction SilentlyContinue
    if (-not $py -or $py.Source -like "*WindowsApps*") { throw "python 명령을 찾을 수 없어요. 'winget install --id Python.Python.3.12 -e' 후 PowerShell 을 새로 열어 주세요." }
    if (-not (Get-Command codex -ErrorAction SilentlyContinue)) { throw "codex 명령을 찾을 수 없어요. 'npm i -g @openai/codex' 후 'codex login' 을 해 주세요." }
    for ($try = 1; $try -le 3; $try++) {
        git fetch -q origin main
        git reset -q --hard origin/main
        python -m collector.enrich --days 14
        if ($LASTEXITCODE -ne 0) { throw "collector.enrich 실패 (위 로그 참고)" }
        git add docs
        git diff --cached --quiet
        if ($LASTEXITCODE -eq 0) { Write-Output "바뀐 것 없음"; break }
        git -c user.name="ax-news-bot" -c user.email="ax-news-bot@users.noreply.github.com" commit -q -m ("enrich: " + (Get-Date -Format "yyyy-MM-dd HH:mm") + " (Codex)")
        git push -q origin HEAD:main
        if ($LASTEXITCODE -eq 0) { Write-Output "ax-news 에 올림"; break }
        Write-Output "GitHub 쪽에 새 커밋이 있어 다시 받아서 재시도 ($try/3)"
    }
}
finally {
    Stop-Transcript | Out-Null
}
