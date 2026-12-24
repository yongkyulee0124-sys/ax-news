# Windows 예약 작업 등록: 매일 09:00, 11:30, 13:30 에 run-enrich.ps1 실행 (절전 중이면 깨워서 실행, 꺼져 있었으면 켜진 뒤 실행. 로그인해 있어야 돎).
# GitHub 수집이 몇 시간씩 늦을 때가 있어 세 번 겁니다. 새 기사가 없으면 모델을 부르지 않습니다.
#   설치:  powershell -NoProfile -ExecutionPolicy Bypass -File pc\install-task.ps1
#   삭제:  Unregister-ScheduledTask -TaskName "ax-news-enrich" -Confirm:$false
$Script = Join-Path $PSScriptRoot "run-enrich.ps1"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$Script`""
$Triggers = @(
    (New-ScheduledTaskTrigger -Daily -At "09:00"),
    (New-ScheduledTaskTrigger -Daily -At "11:30"),
    (New-ScheduledTaskTrigger -Daily -At "13:30")
)
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName "ax-news-enrich" -Action $Action -Trigger $Triggers -Settings $Settings `
    -Description "ax-news 한국어 정리·카드 편집 (Codex)" -Force | Out-Null
Write-Output "등록했어요: ax-news-enrich (매일 09:00, 11:30, 13:30). 지금 한 번 돌리려면: Start-ScheduledTask -TaskName ax-news-enrich"
