param([switch]$CpuOnly)

$ErrorActionPreference = 'Stop'
$cpuPath = Join-Path $PSScriptRoot 'bin\llama-server.exe'
$gpuPath = Join-Path $PSScriptRoot 'vulkan\llama-server.exe'
if (Get-Process -Name llama-server -ErrorAction SilentlyContinue | Where-Object { $_.Path -in $cpuPath, $gpuPath }) {
    return
}

$arguments = @(
    '--model', 'Qwen3-4B-Instruct-2507-Q4_K_M.gguf',
    '--alias', 'mk-family',
    '--host', '127.0.0.1', '--port', '8770',
    '--ctx-size', '4096', '--parallel', '1', '--threads', '6',
    '--reasoning', 'off'
)

function Start-LocalServer($path, $options, $logName) {
    Start-Process -FilePath $path -WorkingDirectory $PSScriptRoot `
        -ArgumentList $options -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$PSScriptRoot\$logName.log" -RedirectStandardError "$PSScriptRoot\$logName-error.log"
}

if (!$CpuOnly -and (Test-Path $gpuPath)) {
    try {
        $gpuServer = Start-LocalServer $gpuPath ($arguments + @('--device', 'Vulkan0', '--n-gpu-layers', '99')) 'vulkan-server'
        if (!$gpuServer.WaitForExit(20000)) {
            return $gpuServer
        }
        Write-Warning "Vulkan server exited with code $($gpuServer.ExitCode). Starting CPU server."
    } catch {
        Write-Warning "Vulkan startup failed. $($_.Exception.Message)"
    }
}

Start-LocalServer $cpuPath $arguments 'server'
