$ErrorActionPreference = 'Continue'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

Set-Location 'D:\大肥鱼工作区\开源\ai-memory-recall'
$patch = 'D:\大肥鱼工作区\开源\ai-memory-recall\实验\headless.patch.yml'

$items = @(
    @{ Group = 'A'; Q = 'Q1' },
    @{ Group = 'A'; Q = 'Q2' },
    @{ Group = 'B'; Q = 'Q1' },
    @{ Group = 'B'; Q = 'Q2' }
)

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

foreach ($it in $items) {
    $g = $it.Group
    $q = $it.Q
    $prompt = "实验\prompt_${g}_${q}.txt"
    $out = "实验\out_${g}_${q}.md"
    $err = "实验\log_${g}_${q}.stderr.txt"
    Write-Output ("===== RUN {0}_{1} | {2} =====" -f $g, $q, (Get-Date -Format 'HH:mm:ss'))
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $lines = @(Get-Content $prompt -Raw -Encoding UTF8 |
        & dsh --profile headless --patch $patch --approval-policy never 2> $err)
    $code = $LASTEXITCODE
    $sw.Stop()
    [System.IO.File]::WriteAllLines((Join-Path (Get-Location) $out), [string[]]$lines, $utf8NoBom)
    $size = if (Test-Path $out) { (Get-Item $out).Length } else { 0 }
    $errSize = if (Test-Path $err) { (Get-Item $err).Length } else { 0 }
    Write-Output ("===== DONE {0}_{1} exit={2} elapsed={3:n1}s out={4}B err={5}B =====" -f $g, $q, $code, $sw.Elapsed.TotalSeconds, $size, $errSize)
}
