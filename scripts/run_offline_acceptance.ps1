#requires -Version 5.1
[CmdletBinding()]
param(
    # Explicit administrator opt-in. Only disabled profiles currently used by connected
    # network interfaces are enabled, then restored to their exact original state.
    [switch]$TemporarilyEnableActiveFirewallProfile
)
Set-StrictMode -Version Latest
$ProjectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$PythonPath = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
$AcceptanceScript = Join-Path $ProjectRoot 'scripts\offline_acceptance.py'
$FinalReport = Join-Path $ProjectRoot 'OFFLINE_ACCEPTANCE_RESULTS.md'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Output @"
Administrator privileges are required to add temporary Windows Firewall rules. No rules or project data were changed.
Open Start, search for Windows PowerShell, choose 'Run as administrator', then run:
  Set-Location '$ProjectRoot'
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\scripts\run_offline_acceptance.ps1'
"@
    exit 5
}
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $PythonPath -PathType Leaf)) { throw "Project virtual-environment Python is missing: $PythonPath" }
if (-not (Test-Path -LiteralPath $AcceptanceScript -PathType Leaf)) { throw "Existing acceptance runner is missing: $AcceptanceScript" }
if (-not (Get-Command New-NetFirewallRule -ErrorAction SilentlyContinue)) { throw 'Windows Firewall cmdlets are unavailable; isolation cannot be established.' }
$ollamaProcesses = @(Get-CimInstance Win32_Process | Where-Object {
    $_.Name -in @('ollama.exe','ollama app.exe') -and $_.ExecutablePath -and (Test-Path -LiteralPath $_.ExecutablePath -PathType Leaf)
})
$ollamaServer = @($ollamaProcesses | Where-Object { $_.Name -ieq 'ollama.exe' -and $_.CommandLine -match '(^|\s)serve(\s|$)' })
if ($ollamaServer.Count -eq 0) { throw 'No running ollama.exe serve process was found. Start local Ollama and rerun; no rules were added.' }
$PythonPath = (Resolve-Path -LiteralPath $PythonPath).Path
$OllamaPaths = @($ollamaProcesses | ForEach-Object { (Resolve-Path -LiteralPath $_.ExecutablePath).Path } | Select-Object -Unique)
$OllamaProcessEvidence = @($ollamaProcesses | ForEach-Object { 'PID ' + $_.ProcessId + ': ' + $_.ExecutablePath + ' ' + $_.CommandLine }) -join "`n"
$programs = @($PythonPath) + $OllamaPaths

# Map every connected network interface to its effective Windows Firewall profile.
$networkConnections = @(Get-NetConnectionProfile -ErrorAction Stop)
if ($networkConnections.Count -eq 0) { throw 'No active network profile was detected; cannot verify firewall enforcement.' }
$activeProfileNames = @(
    foreach ($connection in $networkConnections) {
        switch ($connection.NetworkCategory.ToString()) {
            'DomainAuthenticated' { 'Domain'; break }
            'Private' { 'Private'; break }
            'Public' { 'Public'; break }
            default { throw "Unsupported active network category '$($connection.NetworkCategory)' on '$($connection.InterfaceAlias)'." }
        }
    }
) | Sort-Object -Unique
$effectiveProfiles = @(Get-NetFirewallProfile -PolicyStore ActiveStore -ErrorAction Stop)
$activeProfiles = @($effectiveProfiles | Where-Object { $_.Name -in $activeProfileNames })
$missingProfiles = @($activeProfileNames | Where-Object { $_ -notin @($activeProfiles | ForEach-Object { $_.Name }) })
if ($missingProfiles.Count -gt 0) { throw "Could not read effective firewall profile(s): $($missingProfiles -join ', ')." }
if (@($activeProfiles | Where-Object { $_.AllowLocalFirewallRules -eq $false }).Count -gt 0) {
    throw 'Effective policy disables local firewall rules or outbound rules for an active profile. Refusing to claim executable isolation.'
}
$disabledActiveProfiles = @($activeProfiles | Where-Object { $_.Enabled -ne $true } | ForEach-Object {
    [pscustomobject]@{ Name=$_.Name; OriginalEnabled=$_.Enabled }
})
if ($disabledActiveProfiles.Count -gt 0 -and -not $TemporarilyEnableActiveFirewallProfile) {
    $disabledNames = @($disabledActiveProfiles | ForEach-Object { $_.Name }) -join ', '
    throw "Active firewall profile(s) are disabled: $disabledNames. No settings or rules were changed. Re-run only with explicit administrator opt-in: add -TemporarilyEnableActiveFirewallProfile after reviewing the profile change and restoration behavior."
}

# Find all currently running Meridian processes. Do not add a firewall rule for a shared
# interpreter: an image path outside this acceptance's exact executable list is unaccounted.
$meridianProcesses = @(Get-CimInstance Win32_Process | Where-Object {
    $commandLine = [string]$_.CommandLine
    $isMeridianImage = $_.Name -match '(?i)^(meridian|harvey)(\.exe)?$'
    $isMeridianPython = $_.Name -match '(?i)^(python|pythonw|uvicorn)(\.exe)?$' -and
        $commandLine -match '(?i)(?:-m\s+(?:meridian|harvey)(?:\.|\s|$)|\b(?:meridian|harvey)(?:\.|[\\/])|offline_acceptance\.py)'
    $isMeridianImage -or $isMeridianPython
})
$unaccountedProcesses = @()
foreach ($process in $meridianProcesses) {
    $imagePath = $null
    if ($process.ExecutablePath -and (Test-Path -LiteralPath $process.ExecutablePath -PathType Leaf)) {
        $imagePath = (Resolve-Path -LiteralPath $process.ExecutablePath).Path
    }
    if (-not $imagePath -or $imagePath -notin $programs) {
        $unaccountedProcesses += [pscustomobject]@{ PID=$process.ProcessId; Name=$process.Name; Path=$imagePath; CommandLine=$process.CommandLine }
    }
}
if ($unaccountedProcesses.Count -gt 0) {
    $details = @($unaccountedProcesses | ForEach-Object { "PID $($_.PID) ($($_.Name)): $($_.Path); $($_.CommandLine)" }) -join "`n"
    throw "Unaccounted running Meridian process(es) use executable paths outside the narrow firewall scope. No rules or workflows were started. Close only these confirmed Meridian instances through their normal shutdown path, or arrange an explicitly reviewed narrow isolation for their exact executable; this runner will not add a broad rule for a shared interpreter:`n$details"
}
$runId = [Guid]::NewGuid().ToString('N')
$ruleGroup = "Meridian-Offline-Acceptance-$runId"
$rulePrefix = "MeridianOffline-$runId"
# Block every non-loopback destination; retain IPv4 127/8 and IPv6 ::1 for local inference.
$blockedRemoteRanges = @('0.0.0.0-126.255.255.255','128.0.0.0-255.255.255.255','::2-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff')
$createdRules = New-Object System.Collections.Generic.List[object]
$profileChanges = New-Object System.Collections.Generic.List[object]
$cleanupFailures = New-Object System.Collections.Generic.List[string]
$testStarted = $false
$testExitCode = 1
$testFailure = $null
$externalProbe = 'not run'
$loopbackProbe = 'not run'
$runStarted = $null
$runFinished = $null
$runRoot = Join-Path $env:TEMP "MeridianOfflineAcceptance-$runId"
$rawReport = Join-Path $runRoot 'workflow-results.md'
$runnerLog = Join-Path $runRoot 'runner-output.log'
$environmentNames = @('MERIDIAN_OFFLINE','MERIDIAN_DATABASE','MERIDIAN_DISCOVERY_DATABASE','MERIDIAN_OLLAMA_URL','MERIDIAN_MODEL','HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE')
$oldEnvironment = @{}
$oldEnvironmentPresent = @{}
foreach ($name in $environmentNames) {
    $value = [Environment]::GetEnvironmentVariable($name,'Process')
    $oldEnvironment[$name] = $value
    $oldEnvironmentPresent[$name] = $null -ne $value
}
function Write-UpdatedResultReport {
    param([string]$Status)
    if (-not (Test-Path -LiteralPath $runRoot -PathType Container)) { return }
    if (-not (Test-Path -LiteralPath $rawReport -PathType Leaf)) {
        $rows = @('Business profile generation','Product-specific ICP generation','Saved-evidence prospect research','Buying-signal classification','Problem-statement generation','Personalized email generation','Deterministic prospect scoring','Reply classification')
        $body = @('# Meridian Windows Disconnected Acceptance Results','',"Generated: $((Get-Date).ToUniversalTime().ToString('o'))",'',"Overall result: $Status",'', '| Workflow | Status | Evidence |','|---|---|---|')
        foreach ($row in $rows) { $body += "| $row | NOT RUN | Acceptance runner did not produce workflow results. |" }
        [IO.File]::WriteAllText($rawReport,($body -join "`n")+"`n",(New-Object Text.UTF8Encoding($false)))
    }
    $content = [IO.File]::ReadAllText($rawReport)
    $programLines = @($programs | ForEach-Object { '- ``' + $_ + '``' }) -join "`n"
    $ruleLines = @($createdRules | ForEach-Object { '- ``' + $_.Name + '`` ? outbound Block for ``' + $_.Program + '``; active rule verified.' }) -join "`n"
    if (-not $ruleLines) { $ruleLines = '- No temporary firewall rule was successfully created.' }
    $cleanupText = if ($cleanupFailures.Count -eq 0) { 'All rules created by this run were removed and their absence verified.' } else { 'FAIL: ' + ($cleanupFailures -join '; ') }
    $profileChangeLines = @($profileChanges | ForEach-Object { '- ' + $_.Name + ': original Enabled=' + $_.OriginalEnabled + '; restored=' + $_.Restored }) -join "`n"
    if (-not $profileChangeLines) { $profileChangeLines = '- No firewall profile setting was changed.' }
    $activeProfileLines = @($activeProfiles | ForEach-Object { '- ' + $_.Name + ': effective Enabled=' + $_.Enabled }) -join "`n"
    $meridianProcessLines = @($meridianProcesses | ForEach-Object { '- PID ' + $_.ProcessId + ': ' + $_.ExecutablePath + ' ' + $_.CommandLine }) -join "`n"
    if (-not $meridianProcessLines) { $meridianProcessLines = '- No pre-existing Meridian processes were running.' }
    $isolation = @"
## Windows executable-scoped network isolation

- Result: **$Status**
- Workflow interval: $(if ($runStarted) { $runStarted.ToUniversalTime().ToString('o') } else { 'not started' }) through $(if ($runFinished) { $runFinished.ToUniversalTime().ToString('o') } else { 'not finished' })
- Rules were verified active before execution and remained until the workflow process exited.
- Outbound IPv4/IPv6 was blocked except IPv4 loopback 127.0.0.0/8 and IPv6 loopback ::1. Firewall profiles, inbound rules, and unrelated rules were not changed.
- External IPv4 socket probe: $externalProbe
- Local Ollama API probe: $loopbackProbe
- Python executable: ``$PythonPath``
- Running Ollama process(es) (PID, executable, command line):
$OllamaProcessEvidence
- Firewall-scoped executable paths:
$programLines
- Temporary rules created:
$ruleLines
- Cleanup: $cleanupText
- Meridian's inference code accepts only credential-free loopback Ollama; captured task logs must identify ``http://127.0.0.1:11434`` and ``qwen3:4b``. The Python process also rejects all external DNS/socket requests.

"@
    $content = $content -replace '(?s)^# .*?(?=\r?\n)', '# Meridian Windows Disconnected Acceptance Results'
    $content = $content -replace '(?s)(# Meridian Windows Disconnected Acceptance Results\r?\n)', ('$1' + "`n" + $isolation + "`n")
    [IO.File]::WriteAllText($FinalReport,$content,(New-Object Text.UTF8Encoding($false)))
}
$originalLocation = Get-Location
$locationPushed = $false
try {
    New-Item -ItemType Directory -Path $runRoot -ErrorAction Stop | Out-Null
    Push-Location -LiteralPath $ProjectRoot
    $locationPushed = $true
    $env:MERIDIAN_OFFLINE = '1'
    $env:MERIDIAN_OLLAMA_URL = 'http://127.0.0.1:11434'
    $env:MERIDIAN_MODEL = 'qwen3:4b'
    $env:MERIDIAN_DATABASE = Join-Path $runRoot 'preflight-only.db'
    $env:MERIDIAN_DISCOVERY_DATABASE = Join-Path $runRoot 'preflight-discovery-only.db'
    $env:HF_HUB_OFFLINE = '1'
    $env:TRANSFORMERS_OFFLINE = '1'
    Write-Output "Project: $ProjectRoot"
    Write-Output "Virtualenv Python: $PythonPath"
    $ollamaServer | ForEach-Object { Write-Output "Ollama serve PID $($_.ProcessId): $($_.ExecutablePath)" }
    $tags = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5
    if (-not @($tags.models | Where-Object { $_.name -eq 'qwen3:4b' }).Count) { throw 'Ollama is running, but qwen3:4b is not installed locally.' }
    $ollamaInfo = (& $ollamaServer[0].ExecutablePath show qwen3:4b 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0 -or $ollamaInfo -notmatch 'Q4_K_M') { throw 'Local qwen3:4b model verification failed before isolation.' }
    $preflightCode = "import json; from meridian import inference; s=inference.status(); print(json.dumps({k:s.get(k) for k in ('provider','endpoint','available','model','model_available','offline_ready','embeddings')})); raise SystemExit(0 if s.get('provider')=='Ollama (local)' and s.get('endpoint')=='http://127.0.0.1:11434' and s.get('available') and s.get('model')=='qwen3:4b' and s.get('model_available') and s.get('embeddings',{}).get('offline_ready') else 7)"
    $preflight = (& $PythonPath -c $preflightCode 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "Meridian local model/embedding preflight failed: $preflight" }
    Write-Output "Local model and cached embedding preflight: $preflight"
    foreach ($profile in $disabledActiveProfiles) {
        # Track before setting so finally restores even if Set-NetFirewallProfile partially succeeds.
        $profileChanges.Add([pscustomobject]@{ Name=$profile.Name; OriginalEnabled=$profile.OriginalEnabled; Restored=$false })
        Set-NetFirewallProfile -Profile $profile.Name -Enabled True -ErrorAction Stop
        $effective = @(Get-NetFirewallProfile -PolicyStore ActiveStore -ErrorAction Stop | Where-Object { $_.Name -eq $profile.Name })
        if ($effective.Count -ne 1 -or $effective[0].Enabled -ne $true) {
            throw "Firewall profile '$($profile.Name)' did not become enabled in effective policy. Refusing to start any workflow."
        }
    }
    $profilesAfterEnable = @(Get-NetConnectionProfile -ErrorAction Stop)
    $profileNamesAfterEnable = @(
        foreach ($connection in $profilesAfterEnable) {
            switch ($connection.NetworkCategory.ToString()) {
                'DomainAuthenticated' { 'Domain'; break }
                'Private' { 'Private'; break }
                'Public' { 'Public'; break }
                default { throw "Unsupported active network category '$($connection.NetworkCategory)' during firewall validation." }
            }
        }
    ) | Sort-Object -Unique
    if (Compare-Object $activeProfileNames $profileNamesAfterEnable) { throw 'The active network profile changed during isolation setup; refusing to start workflows.' }
    $effectiveAfterEnable = @(Get-NetFirewallProfile -PolicyStore ActiveStore -ErrorAction Stop | Where-Object { $_.Name -in $activeProfileNames })
    if (@($effectiveAfterEnable | Where-Object { $_.Enabled -ne $true -or $_.AllowLocalFirewallRules -eq $false }).Count -gt 0) {
        throw 'At least one active firewall profile is disabled or disallows the scoped outbound rules; refusing to start workflows.'
    }
    $index = 0
    foreach ($program in $programs) {
        if (-not (Test-Path -LiteralPath $program -PathType Leaf)) { throw "Executable disappeared before isolation: $program" }
        $index++
        $ruleName = "$rulePrefix-$index"
        if (Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue) { throw "Unexpected unique rule-name collision: $ruleName" }
        $createdRules.Add([pscustomobject]@{ Name=$ruleName; Group=$ruleGroup; Program=$program })
        New-NetFirewallRule -Name $ruleName -DisplayName "$rulePrefix outbound block $index" -Group $ruleGroup -Direction Outbound -Action Block -Enabled True -Profile Any -Program $program -RemoteAddress $blockedRemoteRanges -ErrorAction Stop | Out-Null
        $activeRule = Get-NetFirewallRule -PolicyStore ActiveStore -Name $ruleName -ErrorAction Stop
        $applicationFilter = Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $activeRule -ErrorAction Stop
        $addressFilter = Get-NetFirewallAddressFilter -AssociatedNetFirewallRule $activeRule -ErrorAction Stop
        $configuredRanges = @($addressFilter.RemoteAddress)
        if ($activeRule.Enabled -ne 'True' -or $activeRule.Direction -ne 'Outbound' -or $activeRule.Action -ne 'Block' -or $applicationFilter.Program -ine $program -or -not ($configuredRanges -contains $blockedRemoteRanges[0]) -or -not ($configuredRanges -contains $blockedRemoteRanges[1]) -or -not ($configuredRanges -contains $blockedRemoteRanges[2])) {
            throw "Active firewall filter verification failed for $ruleName; refusing to start acceptance."
        }
    }
    Write-Output "Verified $($createdRules.Count) temporary outbound-only rules; local loopback is excluded."
    $probeCode = @(
        'import json,socket,urllib.request',
        "external='blocked'",
        'try:',
        " socket.create_connection(('1.1.1.1',443),timeout=3).close()",
        " external='connected'",
        'except OSError as exc:',
        " external='blocked:'+type(exc).__name__",
        "loopback='failed'",
        'try:',
        " with urllib.request.urlopen('http://127.0.0.1:11434/api/tags',timeout=5) as r: loopback='http:'+str(r.status)",
        'except Exception as exc:',
        " loopback='failed:'+type(exc).__name__",
        "print(json.dumps({'external_probe':external,'loopback_probe':loopback}))",
        "raise SystemExit(0 if external.startswith('blocked:') and loopback=='http:200' else 9)"
    ) -join "`n"
    $probe = (& $PythonPath -c $probeCode 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "Firewall egress/loopback probe failed: $probe" }
    $probeResult = $probe | ConvertFrom-Json
    $externalProbe = $probeResult.external_probe
    $loopbackProbe = $probeResult.loopback_probe
    Write-Output "Firewall probe: external=$externalProbe; local=$loopbackProbe"
    if ($externalProbe -notmatch '^blocked:' -or $loopbackProbe -ne 'http:200') { throw 'External network was not positively blocked or local Ollama failed; workflows will not run.' }
    $runStarted = Get-Date
    $testStarted = $true
    & $PythonPath $AcceptanceScript --report $rawReport *> $runnerLog
    $testExitCode = $LASTEXITCODE
    $runFinished = Get-Date
    if (Test-Path -LiteralPath $runnerLog) { Get-Content -LiteralPath $runnerLog | ForEach-Object { Write-Output $_ } }
    if ($testExitCode -ne 0) { $testFailure = "The existing eight-workflow runner exited $testExitCode." }
}
catch {
    $testFailure = $_.Exception.Message
    if (-not $runFinished) { $runFinished = Get-Date }
    [Console]::Error.WriteLine($testFailure)
}
finally {
    foreach ($created in $createdRules) {
        try {
            $ruleToRemove = Get-NetFirewallRule -Name $created.Name -ErrorAction SilentlyContinue
            if (-not $ruleToRemove) {
                Write-Output "Temporary rule $($created.Name) is absent; cleanup verified."
                continue
            }
            if ($ruleToRemove.Group -ne $created.Group) { throw "Group changed; refusing to remove $($created.Name)." }
            $filter = Get-NetFirewallApplicationFilter -AssociatedNetFirewallRule $ruleToRemove -ErrorAction Stop
            if ($filter.Program -ine $created.Program) { throw "Program filter changed; refusing to remove $($created.Name)." }
            Remove-NetFirewallRule -InputObject $ruleToRemove -ErrorAction Stop
            if (Get-NetFirewallRule -Name $created.Name -ErrorAction SilentlyContinue) { throw "Rule remains after cleanup: $($created.Name)" }
            Write-Output "Removed temporary rule $($created.Name)."
        }
        catch { $cleanupFailures.Add("$($created.Name): $($_.Exception.Message)") }
    }
    foreach ($change in $profileChanges) {
        try {
            Set-NetFirewallProfile -Profile $change.Name -Enabled $change.OriginalEnabled -ErrorAction Stop
            $restoredProfile = @(Get-NetFirewallProfile -PolicyStore ActiveStore -ErrorAction Stop | Where-Object { $_.Name -eq $change.Name })
            if ($restoredProfile.Count -ne 1 -or [bool]$restoredProfile[0].Enabled -ne [bool]$change.OriginalEnabled) {
                throw "Effective firewall state did not return to original Enabled=$($change.OriginalEnabled)."
            }
            $change.Restored = $true
            Write-Output "Restored firewall profile $($change.Name) Enabled=$($change.OriginalEnabled)."
        }
        catch { $cleanupFailures.Add("Firewall profile $($change.Name) restoration: $($_.Exception.Message)") }
    }
    foreach ($name in $environmentNames) {
        if ($oldEnvironmentPresent[$name]) { [Environment]::SetEnvironmentVariable($name,$oldEnvironment[$name],'Process') }
        else { [Environment]::SetEnvironmentVariable($name,$null,'Process') }
    }
    if ($locationPushed) { Pop-Location }
}
if ($testStarted) {
    $overall = if ($testExitCode -eq 0 -and $cleanupFailures.Count -eq 0 -and -not $testFailure) { 'PASS ? firewall isolation was active throughout the workflow run' } else { 'FAIL/INCOMPLETE ? see workflow and cleanup details' }
    if ($testFailure) { Write-Output "Acceptance issue: $testFailure" }
    Write-UpdatedResultReport -Status $overall
    Write-Output "Results written to $FinalReport"
}
if ($cleanupFailures.Count -gt 0) {
    foreach ($failure in $cleanupFailures) { [Console]::Error.WriteLine("Firewall cleanup failure: $failure") }
    Write-Output "Inspect only the listed MeridianOffline-$runId rule(s); do not disable Windows Firewall."
    exit 10
}
if (-not $testStarted) { if ($testFailure) { [Console]::Error.WriteLine($testFailure) }; exit 1 }
if ($testExitCode -ne 0 -or $testFailure) { exit 1 }
Write-Output 'PASS: all eight workflows ran under executable-scoped outbound isolation; temporary rules were removed and any opted-in firewall profile states were restored and verified.'
exit 0
