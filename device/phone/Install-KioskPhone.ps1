# Kiosk phone - installs the phone daemon on a Citaq H10-3 running the Android 10 port, from a Windows PC.
# See docs/PHONE.md first. From a PowerShell window in this repo's device\phone folder:
#   powershell -ExecutionPolicy Bypass -File .\Install-KioskPhone.ps1 -Kiosk 192.168.1.50 -MqttHost 192.168.1.10
# Optional: -AdbExe C:\path\to\adb.exe (default: adb on PATH), -AdbServer <host> if you use a remote adb server,
#           -NewLogin to type the MQTT login again, -CleanTestFiles to delete call-test.sh recordings.
# Re-run it any time to update: contacts, texts and the call log on the terminal are kept.
param(
  [Parameter(Mandatory = $true)][string]$Kiosk,
  [string]$MqttHost = 'homeassistant.local',
  [string]$AdbExe = 'adb',
  [string]$AdbServer = '',
  [switch]$NewLogin,
  [switch]$CleanTestFiles
)
$ErrorActionPreference = 'Stop'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Remote = '/data/local/tmp/kiosk-phone'
if ($Kiosk -notmatch ':') { $Kiosk = "${Kiosk}:5555" }

function Adb {
  $ErrorActionPreference = 'Continue'      # adb writes progress to stderr; only its exit code counts
  $srv = @(); if ($AdbServer) { $srv = @('-H', $AdbServer, '-P', '5037') }
  $out = & $AdbExe @srv -s $Kiosk @args 2>&1
  if ($LASTEXITCODE -ne 0) { throw "adb $($args -join ' ') failed: $out" }
  return ($out | ForEach-Object { "$_" })
}
function Step($t) { Write-Host ""; Write-Host "== $t" -ForegroundColor Cyan }
# (Windows PowerShell drops double quotes nested inside a native command's argument, so device-side commands
#  below use single quotes only.)

Step "Checking the terminal"
if (-not $AdbServer) { & $AdbExe connect $Kiosk | Out-Null }
$id = Adb shell 'su 0 id'
if (($id -join ' ') -notmatch 'uid=0') { throw "No root on the terminal ($id)" }
Write-Host "terminal reachable, root OK"

if ($CleanTestFiles) {
  Step "Removing call-test recordings from /data/local/tmp (*.wav, *.raw)"
  Adb shell "su 0 sh -c 'cd /data/local/tmp && rm -f *.wav *.raw; df -h /data | tail -1'"
}

Step "MQTT login for the phone daemon"
$cfgPath = Join-Path $env:TEMP 'kiosk-phone-config.json'
$where = Adb shell "su 0 sh -c 'if [ -f $Remote/config.json ]; then echo staged; elif [ -f /data/citaq/phone/config.json ]; then echo installed; else echo none; fi'"
$where = ($where -join ' ').Trim()
if (-not $NewLogin -and $where -ne 'none') {
  Write-Host "using the MQTT login from the last run (run with -NewLogin to change it)"
  $cfgPath = $null
} else {
  Write-Host "A Home Assistant user works (the Mosquitto broker app accepts HA logins). A non-admin user is fine."
  $user = Read-Host "MQTT username"
  $sec = Read-Host "MQTT password" -AsSecureString
  $pass = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
  $cfg = [ordered]@{ mqtt = [ordered]@{ host = $MqttHost; port = 1883; user = $user; password = $pass } }
  [IO.File]::WriteAllText($cfgPath, ($cfg | ConvertTo-Json -Depth 4), (New-Object Text.UTF8Encoding $false))
}

Step "Copying files to the terminal"
if ($where -eq 'staged' -and -not $cfgPath) {
  Adb shell "su 0 sh -c 'cp $Remote/config.json /data/local/tmp/kp-config.json; chmod 600 /data/local/tmp/kp-config.json'" | Out-Null
}
Adb shell "su 0 rm -rf $Remote" | Out-Null
Adb push $Here $Remote | Out-Null
if ($cfgPath) { Adb push $cfgPath "$Remote/config.json" | Out-Null; Remove-Item $cfgPath }
elseif ($where -eq 'staged') { Adb shell "su 0 mv /data/local/tmp/kp-config.json $Remote/config.json" | Out-Null }
Adb shell "su 0 sh -c 'chmod -R 755 $Remote; chmod 600 $Remote/config.json 2> /dev/null; true'" | Out-Null
Write-Host "pushed"

Step "Termux (gives the terminal Python)"
$hasTermux = (Adb shell 'pm path com.termux; true') -match 'package:'
if (-not $hasTermux) {
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  $rel = Invoke-RestMethod 'https://api.github.com/repos/termux/termux-app/releases/latest' -Headers @{ 'User-Agent' = 'kiosk-phone' }
  $asset = $rel.assets | Where-Object { $_.name -like '*arm64-v8a.apk' } | Select-Object -First 1
  if (-not $asset) { throw "Couldn't find the arm64 Termux APK in release $($rel.tag_name)" }
  $apk = Join-Path $env:TEMP $asset.name
  Write-Host "downloading $($asset.name) ($([math]::Round($asset.size / 1MB, 1)) MB) from github.com/termux/termux-app"
  Invoke-WebRequest $asset.browser_download_url -OutFile $apk -UseBasicParsing
  Write-Host "installing it on the terminal"
  Adb push $apk /data/local/tmp/termux.apk | Out-Null
  Remove-Item $apk
  $res = Adb shell "su 0 sh $Remote/install-apk.sh /data/local/tmp/termux.apk"
  Write-Host "  $(($res -join ' ').Trim())"
} else { Write-Host "Termux already installed" }

$boot = (Adb shell "su 0 sh -c '[ -x /data/data/com.termux/files/usr/bin/bash ] && echo yes || echo no'") -match 'yes'
if (-not $boot) {
  Write-Host "opening Termux once so it unpacks its base files (it shows on the terminal for a minute)"
  Adb shell 'am start -n com.termux/.app.TermuxActivity' | Out-Null
  $t = 0
  while (-not $boot -and $t -lt 180) {
    Start-Sleep 5; $t += 5
    $boot = (Adb shell "su 0 sh -c '[ -x /data/data/com.termux/files/usr/bin/bash ] && echo yes || echo no'") -match 'yes'
  }
  if (-not $boot) { throw "Termux didn't finish unpacking in 3 minutes - look at the terminal's screen, then re-run this" }
  Start-Sleep 5
}

Write-Host "installing Python + paho-mqtt inside Termux (a few minutes the first time)"
Adb shell "su 0 sh $Remote/termux-setup.sh start" | Out-Null
$t = 0; $done = $false; $last = ''
while (-not $done -and $t -lt 1200) {
  Start-Sleep 10; $t += 10
  $log = (Adb shell "cat $Remote/termux-setup.log 2> /dev/null; true") -join "`n"
  $tail = ($log -split "`n" | Where-Object { $_ -match '\S' } | Select-Object -Last 1)
  if ($tail -ne $last) { Write-Host "  $tail"; $last = $tail }
  if ($log -match '(?m)^DONE') { $done = $true }
  elseif ($log -match '(?m)^FAILED') { Write-Host $log; throw "Python install failed (log above)" }
}
if (-not $done) { throw "Python install still running after 20 minutes - check $Remote/termux-setup.log" }
Adb shell 'am start -n io.homeassistant.companion.android/.launch.LaunchActivity; true' | Out-Null

Step "Installing the phone daemon"
Adb shell "su 0 sh $Remote/install.sh"

Step "Storage"
Adb shell "df -h /data | tail -1"

Step "Done"
Write-Host "Home Assistant: Settings > Devices & services > MQTT should now list a 'Kiosk Phone' device. Next steps: docs/PHONE.md"
