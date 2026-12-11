#!/system/bin/sh
# Installs Python into Termux for phoned. Run as root; it re-launches itself in the background so a slow
# download doesn't tie up adb. Progress: /data/local/tmp/kiosk-phone/termux-setup.log (ends DONE or FAILED).
#   su 0 sh /data/local/tmp/kiosk-phone/termux-setup.sh start
LOG=/data/local/tmp/kiosk-phone/termux-setup.log
T=/data/data/com.termux/files
case "$1" in
  start) : > $LOG; chmod 666 $LOG; setsid sh $0 run < /dev/null >> $LOG 2>&1 & echo "termux-setup: started"; exit 0 ;;
  run) ;;
  *) echo "usage: termux-setup.sh start"; exit 1 ;;
esac
echo "$(date '+%F %T') termux-setup"
if [ ! -x $T/usr/bin/bash ]; then
  echo "FAILED: Termux hasn't installed its base files yet (open the Termux app once and wait for the prompt)"
  exit 1
fi
U=$(stat -c %u /data/data/com.termux)
echo "Termux app uid $U"
mkdir -p $T/usr/tmp
cat > $T/usr/tmp/kp-setup.sh << EOF
export PREFIX=$T/usr HOME=$T/home TMPDIR=$T/usr/tmp PATH=$T/usr/bin LD_LIBRARY_PATH=$T/usr/lib LANG=en_US.UTF-8
export DEBIAN_FRONTEND=noninteractive
set -e
if [ -x $T/usr/bin/python3 ]; then echo "python already installed: \$(python3 --version)"
else
  apt-get update
  apt-get -y -o Dpkg::Options::=--force-confnew install python
fi
python3 -c 'import paho.mqtt' 2> /dev/null || python3 -m pip install --disable-pip-version-check 'paho-mqtt>=2,<3'
python3 -c 'import sqlite3, asyncio, termios, json, paho.mqtt; print("python ok:", __import__("sys").version.split()[0])'
EOF
chown $U:$U $T/usr/tmp/kp-setup.sh
chmod 644 $T/usr/tmp/kp-setup.sh
# Run apt as the Termux app's own user, so Termux's files keep the right owner.
if su $U $T/usr/bin/bash $T/usr/tmp/kp-setup.sh; then
  echo "DONE"
else
  echo "FAILED (see above)"
fi
rm -f $T/usr/tmp/kp-setup.sh
