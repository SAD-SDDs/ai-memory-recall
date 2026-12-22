$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

Set-Location 'D:\大肥鱼工作区\开源\ai-memory-recall'
$patch = 'D:\大肥鱼工作区\开源\ai-memory-recall\实验\headless.patch.yml'
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

# 用法: $env:RUN_GROUP='A'; .\run_calls.ps1   （A/B 两组；C 组走 B 第一轮+修订）
$group = $env:RUN_GROUP
if (-not $group) { $group = 'A' }

$qids = 1..40 | ForEach-Object { "T{0:D2}" -f $_ }
$skip = 0; $done = 0; $fail = 0

foreach ($q in $qids) {
    $out = "实验\out_${group}_${q}.md"
    if ((Test-Path $out) -and ((Get-Item $out).Length -gt 0)) { Write-Output "SKIP ${group}_${q}"; $skip++; continue }
    $prompt = "实验\prompt_${group}_${q}.txt"
    if (-not (Test-Path $prompt)) { Write-Output "MISS ${group}_${q}"; $fail++; continue }
    $err = "实验\log_${group}_${q}.stderr.txt"
    Write-Output ("===== RUN {0}_{1} | {2} =====" -f $group, $q, (Get-Date -Format 'HH:mm:ss'))
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $lines = @(Get-Content $prompt -Raw -Encoding UTF8 |
        & dsh --profile headless --patch $patch --approval-policy never 2> $err)
    $code = $LASTEXITCODE
    $sw.Stop()
    [System.IO.File]::WriteAllLines((Join-Path (Get-Location) $out), [string[]]$lines, $utf8NoBom)
    $size = if (Test-Path $out) { (Get-Item $out).Length } else { 0 }
    if ($code -eq 0 -and $size -gt 0) { $done++ } else { $fail++ }
    Write-Output ("===== DONE {0}_{1} exit={2} elapsed={3:n1}s out={4}B =====" -f $group, $q, $code, $sw.Elapsed.TotalSeconds, $size)
}

Write-Output ("===== GROUP {0} 结束: done={1} skip={2} fail={3} =====" -f $group, $done, $skip, $fail)
