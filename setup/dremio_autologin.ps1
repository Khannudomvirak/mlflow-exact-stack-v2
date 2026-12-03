# Sign in to the Dremio UI automatically, without typing.
#
# Dremio OSS has no URL/token handoff or SSO in this stack, so the only way to
# skip its login screen is to drive the real login form in a browser. This uses
# the Chrome DevTools Protocol against a dedicated demo profile, so it never
# touches the user's normal browser profile.
#
# The profile persists under %LOCALAPPDATA%\LakehouseDemo\browser-profile. Once
# it holds a Dremio session, later runs simply find themselves already logged in.
#
# Failure is never fatal: the launcher falls back to opening the normal login
# page. Tableau is NOT covered; it still asks for the Dremio password once.
param(
    [string]$BaseUrl = "http://localhost:9047",
    [string]$Browser,
    [int]$Port = 9333,
    [string]$ProfileDir,
    [switch]$Headless,
    [switch]$QuitOnSuccess
)

$ErrorActionPreference = "Stop"

function Get-DotEnvValue([string]$name) {
    $file = Join-Path $PSScriptRoot "..\.env"
    if (-not (Test-Path -LiteralPath $file)) { return $null }
    foreach ($line in Get-Content -LiteralPath $file) {
        if ($line -match "^\s*$([regex]::Escape($name))\s*=\s*(.*)$") {
            return $Matches[1].Trim().Trim('"').Trim("'")
        }
    }
    return $null
}

$user = if ($env:DREMIO_USER) { $env:DREMIO_USER } else { Get-DotEnvValue "DREMIO_USER" }
$password = if ($env:DREMIO_PASSWORD) { $env:DREMIO_PASSWORD } else { Get-DotEnvValue "DREMIO_PASSWORD" }
if (-not $user) { $user = "admin123" }
if (-not $password) { $password = "admin123" }

if (-not $ProfileDir) {
    $ProfileDir = Join-Path $env:LOCALAPPDATA "LakehouseDemo\browser-profile"
}
New-Item -ItemType Directory -Force -Path $ProfileDir | Out-Null

if (-not $Browser) {
    $Browser = @(
        "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
        "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
        "$env:LOCALAPPDATA\Microsoft\Edge\Application\msedge.exe",
        "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
        "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe"
    ) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (-not $Browser) {
    throw "No Edge or Chrome found for Dremio autologin."
}

function Stop-ProfileBrowser {
    $procs = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object {
            $_.Name -in @("chrome.exe", "msedge.exe") -and
            $_.ProcessId -ne $PID -and
            $_.CommandLine -and $_.CommandLine -like "*$ProfileDir*"
        }
    foreach ($p in $procs) {
        Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
    }
}

# Reuse a browser already started with this profile and debug port.
$devtools = $null
try {
    $devtools = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/json" -TimeoutSec 2
} catch { }

if (-not $devtools) {
    $args = @(
        "--remote-debugging-port=$Port",
        "--user-data-dir=`"$ProfileDir`"",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate"
    )
    if ($Headless) { $args = @("--headless=new") + $args }
    $args += "`"$BaseUrl`""
    Start-Process -FilePath $Browser -ArgumentList ($args -join " ") | Out-Null

    $deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 500
        try {
            $devtools = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/json" -TimeoutSec 2
            if ($devtools) { break }
        } catch { }
    }
}
if (-not $devtools) {
    throw "The browser debug endpoint did not start."
}

$target = $devtools | Where-Object { $_.type -eq "page" } | Select-Object -First 1
if (-not $target) {
    throw "The browser has no page target to drive."
}

$script:ws = [System.Net.WebSockets.ClientWebSocket]::new()
$script:ct = [System.Threading.CancellationToken]::None
$script:ws.ConnectAsync([Uri]$target.webSocketDebuggerUrl, $script:ct).GetAwaiter().GetResult() | Out-Null

$script:cdpId = 0
function Invoke-Cdp([string]$method, $params = @{}) {
    $script:cdpId++
    $id = $script:cdpId
    $payload = @{ id = $id; method = $method; params = $params } | ConvertTo-Json -Compress -Depth 10
    $bytes = [Text.Encoding]::UTF8.GetBytes($payload)
    $script:ws.SendAsync(
        [ArraySegment[byte]]::new($bytes),
        [Net.WebSockets.WebSocketMessageType]::Text,
        $true,
        $script:ct
    ).GetAwaiter().GetResult() | Out-Null

    while ($true) {
        $buffer = New-Object byte[] 65536
        $sb = [Text.StringBuilder]::new()
        do {
            $cts = [System.Threading.CancellationTokenSource]::new()
            $cts.CancelAfter(10000)
            try {
                $res = $script:ws.ReceiveAsync(
                    [ArraySegment[byte]]::new($buffer),
                    $cts.Token
                ).GetAwaiter().GetResult()
            } finally {
                $cts.Dispose()
            }
            [void]$sb.Append([Text.Encoding]::UTF8.GetString($buffer, 0, $res.Count))
        } while (-not $res.EndOfMessage)

        $msg = $sb.ToString() | ConvertFrom-Json
        if ($msg.id -eq $id) { return $msg }
    }
}

function Eval([string]$expression) {
    $reply = Invoke-Cdp "Runtime.evaluate" @{
        expression = $expression
        returnByValue = $true
        awaitPromise = $true
    }
    return $reply.result.result.value
}

try {
    Invoke-Cdp "Runtime.enable" | Out-Null
    Invoke-Cdp "Page.enable" | Out-Null
    Invoke-Cdp "Page.navigate" @{ url = $BaseUrl } | Out-Null
    Start-Sleep -Seconds 3

    $hasPassword = '!!document.querySelector("input[type=\"password\"]")'

    # Wait for the login form (or discover that the profile is already signed in).
    $found = $false
    $deadline = (Get-Date).AddSeconds(20)
    while ((Get-Date) -lt $deadline) {
        try {
            if (Eval $hasPassword) { $found = $true; break }
        } catch { }
        Start-Sleep -Milliseconds 700
    }

    if (-not $found) {
        $url = Eval "location.href"
        if ($url -notmatch "login") {
            Write-Host "Dremio is already signed in."
            if ($QuitOnSuccess) { Stop-ProfileBrowser }
            exit 0
        }
        throw "The Dremio login form did not appear."
    }

    $userJson = ConvertTo-Json -InputObject $user -Compress
    $passJson = ConvertTo-Json -InputObject $password -Compress
    $fill = @"
(function(){
  var u=document.querySelector('input[name="userName"],input[name="username"],input[autocomplete="username"],input[type="email"],input[type="text"]');
  var p=document.querySelector('input[type="password"]');
  if(!u||!p) return 'no-form';
  var set=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set;
  set.call(u, $userJson); u.dispatchEvent(new Event('input',{bubbles:true})); u.dispatchEvent(new Event('change',{bubbles:true}));
  set.call(p, $passJson); p.dispatchEvent(new Event('input',{bubbles:true})); p.dispatchEvent(new Event('change',{bubbles:true}));
  var b=document.querySelector('button[type="submit"],form button,button');
  if(b){ b.click(); return 'submitted'; }
  if(u.form){ if(u.form.requestSubmit){ u.form.requestSubmit(); } else { u.form.submit(); } return 'submitted'; }
  return 'no-button';
})()
"@

    $state = Eval $fill
    if ($state -ne "submitted") {
        throw "Could not submit the Dremio login form ($state)."
    }

    $ok = $false
    for ($i = 0; $i -lt 20; $i++) {
        Start-Sleep -Milliseconds 500
        try {
            if (-not (Eval $hasPassword)) { $ok = $true; break }
        } catch { }
    }
    if (-not $ok) { throw "Dremio did not finish signing in." }

    Write-Host "Dremio signed in."
    if ($QuitOnSuccess) { Stop-ProfileBrowser }
    exit 0
} catch {
    Write-Host "Dremio autologin failed: $($_.Exception.Message)"
    Stop-ProfileBrowser
    exit 1
} finally {
    if ($script:ws) {
        try { $script:ws.Dispose() } catch { }
    }
}
