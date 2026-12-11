#!/usr/bin/env bash
# Kiosk phone - installs the phone daemon on a Citaq H10-3 running the Android 10 port, from a Linux/macOS PC.
# See docs/PHONE.md first. Needs adb and curl on the PC; the terminal needs internet (Termux downloads Python).
#   ./install-from-pc.sh <terminal-ip> [mqtt-host]        (mqtt-host default: homeassistant.local)
# Environment: ADB=/path/to/adb, NEW_LOGIN=1 to type the MQTT login again, CLEAN_TEST_FILES=1 to delete
# call-test.sh recordings. Re-run it any time to update: contacts, texts and the call log are kept.
set -euo pipefail
KIOSK=${1:?usage: $0 <terminal-ip> [mqtt-host]}
MQTT_HOST=${2:-homeassistant.local}
[[ $KIOSK == *:* ]] || KIOSK="$KIOSK:5555"
ADB=${ADB:-adb}
HERE=$(cd "$(dirname "$0")" && pwd)
REMOTE=/data/local/tmp/kiosk-phone
adb_() { "$ADB" -s "$KIOSK" "$@"; }
step() { printf '\n== %s\n' "$*"; }

step "Checking the terminal"
"$ADB" connect "$KIOSK" > /dev/null
adb_ shell 'su 0 id' | grep -q 'uid=0' || { echo "no root on the terminal"; exit 1; }
echo "terminal reachable, root OK"

if [ "${CLEAN_TEST_FILES:-}" = 1 ]; then
  step "Removing call-test recordings from /data/local/tmp (*.wav, *.raw)"
  adb_ shell "su 0 sh -c 'cd /data/local/tmp && rm -f *.wav *.raw'"
fi

step "MQTT login for the phone daemon"
where=$(adb_ shell "su 0 sh -c 'if [ -f $REMOTE/config.json ]; then echo staged; elif [ -f /data/citaq/phone/config.json ]; then echo installed; else echo none; fi'" | tr -d '\r')
CFG=
if [ "${NEW_LOGIN:-}" != 1 ] && [ "$where" != none ]; then
  echo "using the MQTT login from the last run (NEW_LOGIN=1 to change it)"
else
  echo "A Home Assistant user works (the Mosquitto broker app accepts HA logins). A non-admin user is fine."
  read -r -p "MQTT username: " MUSER
  read -r -s -p "MQTT password: " MPASS; echo
  CFG=$(mktemp)
  python3 -c 'import json,sys; print(json.dumps({"mqtt": {"host": sys.argv[1], "port": 1883, "user": sys.argv[2], "password": sys.argv[3]}}))' \
    "$MQTT_HOST" "$MUSER" "$MPASS" > "$CFG"
fi

step "Copying files to the terminal"
[ "$where" = staged ] && [ -z "$CFG" ] && adb_ shell "su 0 sh -c 'cp $REMOTE/config.json /data/local/tmp/kp-config.json; chmod 600 /data/local/tmp/kp-config.json'"
adb_ shell "su 0 rm -rf $REMOTE"
adb_ push "$HERE" "$REMOTE" > /dev/null
if [ -n "$CFG" ]; then adb_ push "$CFG" "$REMOTE/config.json" > /dev/null; rm -f "$CFG"
elif [ "$where" = staged ]; then adb_ shell "su 0 mv /data/local/tmp/kp-config.json $REMOTE/config.json"; fi
adb_ shell "su 0 sh -c 'chmod -R 755 $REMOTE; chmod 600 $REMOTE/config.json 2> /dev/null; true'"

step "Termux (gives the terminal Python)"
if ! adb_ shell 'pm path com.termux; true' | grep -q package:; then
  URL=$(curl -fsSL https://api.github.com/repos/termux/termux-app/releases/latest | grep -o '"browser_download_url": *"[^"]*arm64-v8a.apk"' | head -1 | cut -d'"' -f4)
  [ -n "$URL" ] || { echo "couldn't find the arm64 Termux APK"; exit 1; }
  APK=$(mktemp --suffix=.apk 2> /dev/null || mktemp)
  echo "downloading $URL"
  curl -fL -o "$APK" "$URL"
  adb_ push "$APK" /data/local/tmp/termux.apk > /dev/null; rm -f "$APK"
  adb_ shell "su 0 sh $REMOTE/install-apk.sh /data/local/tmp/termux.apk"
else
  echo "Termux already installed"
fi
booted() { adb_ shell "su 0 sh -c '[ -x /data/data/com.termux/files/usr/bin/bash ] && echo yes || echo no'" | grep -q yes; }
if ! booted; then
  echo "opening Termux once so it unpacks its base files (it shows on the terminal for a minute)"
  adb_ shell 'am start -n com.termux/.app.TermuxActivity' > /dev/null
  for _ in $(seq 36); do sleep 5; booted && break; done
  booted || { echo "Termux didn't finish unpacking in 3 minutes - look at the terminal's screen, then re-run"; exit 1; }
  sleep 5
fi
echo "installing Python + paho-mqtt inside Termux (a few minutes the first time)"
adb_ shell "su 0 sh $REMOTE/termux-setup.sh start" > /dev/null
last=
for _ in $(seq 120); do
  sleep 10
  log=$(adb_ shell "cat $REMOTE/termux-setup.log 2> /dev/null; true" | tr -d '\r')
  tail=$(printf '%s\n' "$log" | grep -v '^\s*$' | tail -1)
  [ "$tail" != "$last" ] && { echo "  $tail"; last=$tail; }
  printf '%s\n' "$log" | grep -q '^DONE' && break
  printf '%s\n' "$log" | grep -q '^FAILED' && { printf '%s\n' "$log"; exit 1; }
done
printf '%s\n' "$log" | grep -q '^DONE' || { echo "Python install still running after 20 minutes"; exit 1; }
adb_ shell 'am start -n io.homeassistant.companion.android/.launch.LaunchActivity; true' > /dev/null

step "Installing the phone daemon"
adb_ shell "su 0 sh $REMOTE/install.sh"
step "Storage"
adb_ shell "df -h /data | tail -1"
step "Done"
echo "Home Assistant: Settings > Devices & services > MQTT should now list a 'Kiosk Phone' device. Next steps: docs/PHONE.md"
