# Stops the PEWS backend (port 8000) and frontend (port 5173), and closes the console windows that run.bat opened.
$ErrorActionPreference = 'SilentlyContinue'
$ids = @(Get-NetTCPConnection -LocalPort 8000, 5173 -State Listen | Select-Object -ExpandProperty OwningProcess -Unique)
foreach ($id in $ids) {
    $launcher = $null
    $cur = $id
    for ($i = 0; $i -lt 8 -and $cur; $i++) {
        $p = Get-CimInstance Win32_Process -Filter "ProcessId=$cur"
        if (-not $p) { break }
        if ($p.Name -eq 'cmd.exe' -and $p.CommandLine -match 'uvicorn|npm run dev') { $launcher = $p.ProcessId; break }
        $cur = $p.ParentProcessId
    }
    if ($launcher) { & taskkill /PID $launcher /T /F | Out-Null }
    else { & taskkill /PID $id /T /F | Out-Null }
}
Start-Sleep -Milliseconds 500
if (Get-NetTCPConnection -LocalPort 8000, 5173 -State Listen) { exit 1 } else { exit 0 }
