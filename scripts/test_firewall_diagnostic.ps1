#requires -Version 5.1
[CmdletBinding()]
param()

# 1. Verify administrator privileges
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Output "ERROR: Not running as Administrator. Exiting."
    exit 5
}

$ErrorActionPreference = 'Stop'
$testRuleName = $null

try {
    Write-Output "=== Administrator confirmed ==="
    Write-Output "PowerShell PID: $PID"
    $psExePath = (Get-Process -Id $PID).Path
    Write-Output "PowerShell executable: $psExePath"

    # Capture current firewall profile states (read-only, no modification)
    $profilesBefore = @(Get-NetFirewallProfile -PolicyStore ActiveStore | Select-Object Name, Enabled)
    Write-Output "Firewall profiles before:"
    $profilesBefore | ForEach-Object { Write-Output "  $($_.Name): Enabled=$($_.Enabled)" }

    # 2. BASELINE CONNECTIVITY TEST - test external connectivity BEFORE creating any rule
    Write-Output "`n=== Baseline Test: External connectivity to 1.1.1.1:443 (must succeed before isolation) ==="
    $baselineResult = 'not run'
    try {
        $socket = New-Object System.Net.Sockets.Socket([System.Net.Sockets.AddressFamily]::InterNetwork, [System.Net.Sockets.SocketType]::Stream, [System.Net.Sockets.ProtocolType]::Tcp)
        $socket.ReceiveTimeout = 3000
        $socket.SendTimeout = 3000
        $iar = $socket.BeginConnect('1.1.1.1', 443, $null, $null)
        $success = $iar.AsyncWaitHandle.WaitOne(3000, $false)
        if (-not $success) {
            $socket.Close()
            $baselineResult = 'blocked: timeout'
        } else {
            $socket.EndConnect($iar)
            $socket.Close()
            $baselineResult = 'connected'
        }
    } catch {
        $baselineResult = "failed: $($_.Exception.GetType().Name): $($_.Exception.Message)"
    }
    Write-Output "Baseline external probe result: $baselineResult"

    if ($baselineResult -ne 'connected') {
        throw "Baseline external connectivity did not succeed ($baselineResult). Cannot proceed with isolation test."
    }
    Write-Output "Baseline connectivity confirmed: external access available before rule creation."

    # 3. Create exactly one uniquely named temporary outbound block rule
    $runId = [Guid]::NewGuid().ToString('N')
    $testRuleName = "DiagTest-Block-$runId"

    Write-Output "`n=== Creating temporary outbound block rule: $testRuleName ==="
    Write-Output "  Program: $psExePath"
    Write-Output "  RemoteAddress: 1.1.1.1"
    Write-Output "  RemotePort: 443"
    Write-Output "  Protocol: TCP"

    New-NetFirewallRule -Name $testRuleName -DisplayName "Diagnostic outbound block test $runId" -Direction Outbound -Action Block -Enabled True -Profile Any -Program $psExePath -RemoteAddress '1.1.1.1' -Protocol TCP -RemotePort 443 -ErrorAction Stop | Out-Null

    # Verify rule exists and properties
    $activeRule = Get-NetFirewallRule -PolicyStore ActiveStore -Name $testRuleName -ErrorAction Stop
    Write-Output "Rule verified: Enabled=$($activeRule.Enabled), Direction=$($activeRule.Direction), Action=$($activeRule.Action), Program=$($activeRule.Program)"

    # 4. Post-rule external connectivity test - two attempts, capture each separately
    $acceptedBlocking = @('TimedOut', 'AccessDenied')

    Write-Output "`n=== Post-Rule Test: External connectivity to 1.1.1.1:443 (attempt 1 of 2, should be blocked) ==="
    $externalResult1 = 'not run'
    $externalSocketError1 = $null
    try {
        $socket = New-Object System.Net.Sockets.Socket([System.Net.Sockets.AddressFamily]::InterNetwork, [System.Net.Sockets.SocketType]::Stream, [System.Net.Sockets.ProtocolType]::Tcp)
        $socket.ReceiveTimeout = 3000
        $socket.SendTimeout = 3000
        $iar = $socket.BeginConnect('1.1.1.1', 443, $null, $null)
        $success = $iar.AsyncWaitHandle.WaitOne(3000, $false)
        if (-not $success) {
            $socket.Close()
            $externalResult1 = 'blocked: timeout'
            $externalSocketError1 = 'TimedOut'
        } else {
            $socket.EndConnect($iar)
            $socket.Close()
            $externalResult1 = 'connected'
        }
    } catch [System.Net.Sockets.SocketException] {
        $externalSocketError1 = $_.Exception.SocketErrorCode.ToString()
        if ($_.Exception.SocketErrorCode -eq 'TimedOut') {
            $externalResult1 = 'blocked: timeout (SocketException.TimedOut)'
        } elseif ($_.Exception.SocketErrorCode -eq 'AccessDenied') {
            $externalResult1 = 'blocked: access denied (SocketException.AccessDenied)'
        } elseif ($_.Exception.SocketErrorCode -eq 'NetworkUnreachable') {
            $externalResult1 = 'inconclusive: network unreachable (SocketException.NetworkUnreachable)'
        } elseif ($_.Exception.SocketErrorCode -eq 'ConnectionRefused') {
            $externalResult1 = 'inconclusive: connection refused (SocketException.ConnectionRefused)'
        } else {
            $externalResult1 = "inconclusive: SocketException.$($_.Exception.SocketErrorCode)"
        }
    } catch {
        $externalResult1 = "failed: $($_.Exception.GetType().Name): $($_.Exception.Message)"
        $externalSocketError1 = $_.Exception.GetType().Name
    }
    Write-Output "External probe attempt 1 result: $externalResult1"
    Write-Output "External probe attempt 1 SocketErrorCode: $externalSocketError1"

    Write-Output "`n=== Post-Rule Test: External connectivity to 1.1.1.1:443 (attempt 2 of 2, should be blocked) ==="
    $externalResult2 = 'not run'
    $externalSocketError2 = $null
    try {
        $socket = New-Object System.Net.Sockets.Socket([System.Net.Sockets.AddressFamily]::InterNetwork, [System.Net.Sockets.SocketType]::Stream, [System.Net.Sockets.ProtocolType]::Tcp)
        $socket.ReceiveTimeout = 3000
        $socket.SendTimeout = 3000
        $iar = $socket.BeginConnect('1.1.1.1', 443, $null, $null)
        $success = $iar.AsyncWaitHandle.WaitOne(3000, $false)
        if (-not $success) {
            $socket.Close()
            $externalResult2 = 'blocked: timeout'
            $externalSocketError2 = 'TimedOut'
        } else {
            $socket.EndConnect($iar)
            $socket.Close()
            $externalResult2 = 'connected'
        }
    } catch [System.Net.Sockets.SocketException] {
        $externalSocketError2 = $_.Exception.SocketErrorCode.ToString()
        if ($_.Exception.SocketErrorCode -eq 'TimedOut') {
            $externalResult2 = 'blocked: timeout (SocketException.TimedOut)'
        } elseif ($_.Exception.SocketErrorCode -eq 'AccessDenied') {
            $externalResult2 = 'blocked: access denied (SocketException.AccessDenied)'
        } elseif ($_.Exception.SocketErrorCode -eq 'NetworkUnreachable') {
            $externalResult2 = 'inconclusive: network unreachable (SocketException.NetworkUnreachable)'
        } elseif ($_.Exception.SocketErrorCode -eq 'ConnectionRefused') {
            $externalResult2 = 'inconclusive: connection refused (SocketException.ConnectionRefused)'
        } else {
            $externalResult2 = "inconclusive: SocketException.$($_.Exception.SocketErrorCode)"
        }
    } catch {
        $externalResult2 = "failed: $($_.Exception.GetType().Name): $($_.Exception.Message)"
        $externalSocketError2 = $_.Exception.GetType().Name
    }
    Write-Output "External probe attempt 2 result: $externalResult2"
    Write-Output "External probe attempt 2 SocketErrorCode: $externalSocketError2"

    # 5. Test Ollama localhost - should return HTTP 200
    Write-Output "`n=== Test: Ollama localhost 127.0.0.1:11434/api/tags (should return HTTP 200) ==="
    $loopbackResult = 'not run'
    try {
        $response = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5
        if ($response.models -and @($response.models).Count -gt 0) {
            $loopbackResult = "http:200 (models available: $(@($response.models).Count))"
        } else {
            $loopbackResult = "http:200"
        }
    } catch {
        $loopbackResult = "failed: $($_.Exception.GetType().Name): $($_.Exception.Message)"
    }
    Write-Output "Loopback probe result: $loopbackResult"

    # 6. Result evaluation
    Write-Output "`n=== Diagnostic Summary ==="
    Write-Output "Baseline external (before rule): $baselineResult"
    Write-Output "External probe attempt 1 (after rule): $externalResult1"
    Write-Output "External probe attempt 2 (after rule): $externalResult2"
    Write-Output "Loopback probe:                 $loopbackResult"

    $attempt1Blocking = $acceptedBlocking -contains $externalSocketError1
    $attempt2Blocking = $acceptedBlocking -contains $externalSocketError2

    Write-Output "Attempt 1 SocketErrorCode: $externalSocketError1 -> accepted blocking: $attempt1Blocking"
    Write-Output "Attempt 2 SocketErrorCode: $externalSocketError2 -> accepted blocking: $attempt2Blocking"

    $enforcementOK = $attempt1Blocking -and $attempt2Blocking
    $loopbackOK = $loopbackResult -like 'http:200*'

    if ($enforcementOK -and $loopbackOK) {
        Write-Output "RESULT: PASS - Firewall enforcement is WORKING. External blocked on both attempts (accepted blocking evidence), loopback accessible."
        exit 0
    } elseif (-not $enforcementOK -and -not $loopbackOK) {
        Write-Output "RESULT: FAIL - Firewall enforcement FAILED or INCONCLUSIVE and loopback inaccessible."
        Write-Output "  Attempt 1: $externalResult1 (SocketErrorCode: $externalSocketError1, accepted: $attempt1Blocking)"
        Write-Output "  Attempt 2: $externalResult2 (SocketErrorCode: $externalSocketError2, accepted: $attempt2Blocking)"
        exit 9
    } elseif (-not $enforcementOK) {
        Write-Output "RESULT: INCONCLUSIVE - Firewall enforcement not confirmed on both post-rule attempts."
        Write-Output "  Attempt 1: $externalResult1 (SocketErrorCode: $externalSocketError1, accepted: $attempt1Blocking)"
        Write-Output "  Attempt 2: $externalResult2 (SocketErrorCode: $externalSocketError2, accepted: $attempt2Blocking)"
        exit 8
    } else {
        Write-Output "RESULT: INCONCLUSIVE - Loopback Ollama not accessible."
        exit 8
    }

}
catch {
    Write-Output "ERROR: $($_.Exception.Message)"
    exit 1
}
finally {
    # 7. Always remove temporary rule in finally, even if test fails
    if ($testRuleName) {
        try {
            $ruleToRemove = Get-NetFirewallRule -Name $testRuleName -ErrorAction SilentlyContinue
            if ($ruleToRemove) {
                Write-Output "`nRemoving temporary rule: $testRuleName"
                Remove-NetFirewallRule -InputObject $ruleToRemove -ErrorAction Stop
                # Verify removal
                $remaining = Get-NetFirewallRule -Name $testRuleName -ErrorAction SilentlyContinue
                if ($remaining) {
                    Write-Output "WARNING: Rule still exists after removal attempt: $testRuleName"
                } else {
                    Write-Output "Rule removed and verified absent."
                }
            } else {
                Write-Output "`nRule was already absent (cleanup verified)."
            }
        } catch {
            Write-Output "CLEANUP ERROR: $($_.Exception.Message)"
        }
    }

    # Report profile states unchanged
    $profilesAfter = @(Get-NetFirewallProfile -PolicyStore ActiveStore | Select-Object Name, Enabled)
    Write-Output "`nFirewall profiles after (should match before):"
    $profilesAfter | ForEach-Object { Write-Output "  $($_.Name): Enabled=$($_.Enabled)" }
}