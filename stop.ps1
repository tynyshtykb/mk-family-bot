$listener = Get-NetTCPConnection -LocalPort 8765 -LocalAddress 127.0.0.1 -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
    $interpreter = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if ($process.CommandLine.Contains($interpreter) -and $process.CommandLine.EndsWith(' server.py')) {
        Stop-Process -Id $process.ProcessId
    }
}
