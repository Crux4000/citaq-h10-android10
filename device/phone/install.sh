#!/system/bin/sh
# Installs (or updates) the kiosk phone daemon from /data/local/tmp/kiosk-phone (a copy of device/phone/,
# pushed by install-from-pc.sh or Install-KioskPhone.ps1). Run as root:
#   su 0 sh /data/local/tmp/kiosk-phone/install.sh
# Keeps the existing phone.db (contacts, texts, call log). Adds boot-hook section 4d ("add-ons") once,
# with a backup of the hook, and checks the edited hook's syntax before keeping it.
SRC=/data/local/tmp/kiosk-phone
D=/data/citaq/phone
A=/data/citaq/addons
HOOK=/data/citaq/ilits
say() { echo "== $*"; }

[ "$(id -u)" = 0 ] || { echo "run as root (su 0 sh $0)"; exit 1; }
[ -f $SRC/phoned.py ] || { echo "no $SRC/phoned.py - push device/phone/ there first"; exit 1; }

say "stopping the old daemon (if any)"
sh $SRC/phone.sh stop      # the NEW stop finds every running copy (the old one could miss one)

say "copying files to $D"
mkdir -p $D $A
for f in phoned.py atmodem.py store.py sms_pdu.py call-audio.sh; do cp $SRC/$f $D/$f; done
[ -d $SRC/vendor ] && { rm -rf $D/vendor; cp -r $SRC/vendor $D/vendor; }      # optional bundled paho-mqtt
if [ -f $SRC/config.json ]; then cp $SRC/config.json $D/config.json; rm -f $SRC/config.json; fi
[ -f $D/config.json ] || { echo "no $D/config.json (MQTT login) - see docs/PHONE.md"; exit 1; }
chmod 600 $D/config.json 2> /dev/null
cp $SRC/phone.sh $A/phone.sh
chmod 755 $A/phone.sh $D/call-audio.sh

if grep -q "^# 4d) Add-ons" $HOOK; then
  say "boot hook already has the add-ons section"
else
  say "adding the add-ons section (4d) to the boot hook"
  B=$HOOK.bak-$(date +%Y%m%d-%H%M%S)
  cp -p $HOOK $B
  awk '
    /^# 5\) Touch daemon/ && !done {
      print "# 4d) Add-ons: each /data/citaq/addons/*.sh is run with \"start\" once Android has booted (kiosk phone"
      print "#     daemon etc.). Remove a file there to drop that add-on."
      print "( for i in $(seq 1 180); do [ \"$(getprop sys.boot_completed)\" = 1 ] && break; sleep 1; done"
      print "  for f in /data/citaq/addons/*.sh; do [ -f \"$f\" ] && sh \"$f\" start; done"
      print ") > /data/citaq/addons.log 2>&1 &"
      done = 1
    }
    { print }' $B > $HOOK.new
  if grep -q "^# 4d) Add-ons" $HOOK.new && sh -n $HOOK.new && [ $(wc -l < $HOOK.new) -eq $(( $(wc -l < $B) + 5 )) ]; then
    cat $HOOK.new > $HOOK          # keep the original file's owner, mode and SELinux label
    rm -f $HOOK.new
    say "hook updated (backup: $B)"
  else
    rm -f $HOOK.new
    say "WARNING: couldn't add the section safely - hook left unchanged. The daemon still starts now, but not at boot."
  fi
fi

say "SELinux: $(getenforce 2> /dev/null)"
[ -c /dev/ttyUSB3 ] && say "modem AT port /dev/ttyUSB3 present" || say "WARNING: /dev/ttyUSB3 missing (modem off or resetting?)"
grep -q "48 kHz HAL mounted" /data/citaq/audio/audio.log 2> /dev/null && say "48 kHz audio fix active" || say "WARNING: 48 kHz audio fix (hook 2d) not active"

rm -f $D/disabled
say "starting"
sh $A/phone.sh start
sleep 12
sh $A/phone.sh status
