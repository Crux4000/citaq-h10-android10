#!/system/bin/sh
# Kiosk phone daemon (phoned) - started at boot by the hook's add-on section (4d), restarted if it dies.
#   sh /data/citaq/addons/phone.sh start | stop | restart | status
# To keep it off across reboots: touch /data/citaq/phone/disabled
D=/data/citaq/phone
T=/data/data/com.termux/files
PY=$T/usr/bin/python3
RUN=$D/run
mkdir -p $RUN

# Find processes by command line instead of trusting pid files (11 Dec 2026: an old supervisor survived a
# stop, restarted phoned, and two copies ran side by side).
pids_of() {                       # $1 = what the process's command line starts with
  for p in $(ls /proc 2> /dev/null | grep -E '^[0-9]+$'); do
    [ "$p" = "$$" ] && continue
    c=$(tr '\0' ' ' 2> /dev/null < /proc/$p/cmdline) || continue
    case "$c" in "$1"*) echo $p ;; esac
  done
}
supervisors() { pids_of "sh /data/citaq/addons/phone.sh supervise"; }
daemons() { pids_of "$PY $D/phoned.py"; }

supervise() {
  fails=0
  while [ ! -f $D/disabled ] && [ ! -f $RUN/stopping ]; do
    if [ ! -x $PY ]; then
      echo "$(date '+%F %T') waiting for Termux python ($PY)" >> $D/supervisor.log
      sleep 60; continue
    fi
    t0=$(date +%s)
    env -i HOME=$T/home PREFIX=$T/usr TMPDIR=$T/usr/tmp LD_LIBRARY_PATH=$T/usr/lib LANG=en_US.UTF-8 \
      PATH=/system/bin:/system/xbin:/vendor/bin:$T/usr/bin ANDROID_DATA=/data ANDROID_ROOT=/system \
      $PY $D/phoned.py $D/config.json < /dev/null > /dev/null 2>> $D/stderr.log
    rc=$?
    [ -f $RUN/stopping ] && break
    if [ $rc = 3 ]; then
      echo "$(date '+%F %T') another phoned is already running - this supervisor exits" >> $D/supervisor.log
      break
    fi
    ran=$(( $(date +%s) - t0 ))
    if [ $ran -gt 120 ]; then fails=0; else fails=$((fails + 1)); fi
    delay=$(( fails * fails * 5 )); [ $delay -gt 300 ] && delay=300; [ $delay -lt 3 ] && delay=3
    echo "$(date '+%F %T') phoned exited (rc $rc after ${ran}s), restarting in ${delay}s" >> $D/supervisor.log
    sleep $delay
  done
}

start() {
  [ -n "$(supervisors)" ] && { echo "phoned: already running"; return 0; }
  rm -f $RUN/stopping
  setsid sh /data/citaq/addons/phone.sh supervise < /dev/null > /dev/null 2>&1 &
  sleep 1
  echo "phoned: started"
}

stop() {
  touch $RUN/stopping
  for s in $(supervisors); do kill -9 $s 2> /dev/null; done      # supervisors hold nothing: just remove them
  ds=$(daemons)
  [ -n "$ds" ] && kill $ds 2> /dev/null                          # SIGTERM: phoned hangs up, puts the codec back
  i=0; while [ -n "$(daemons)" ] && [ $i -lt 20 ]; do sleep 1; i=$((i + 1)); done
  ds=$(daemons); [ -n "$ds" ] && kill -9 $ds 2> /dev/null
  rm -f $RUN/supervisor.pid $RUN/phoned.pid
  echo "phoned: stopped"
}

case "$1" in
  start) start ;;
  stop) stop ;;
  restart) stop; sleep 1; start ;;
  supervise) supervise ;;
  status)
    n=$(daemons | wc -l)
    case $n in
      0) echo "phoned: NOT running" ;;
      1) echo "phoned: running (pid $(daemons))" ;;
      *) echo "phoned: WARNING $n copies running ($(daemons | tr '\n' ' ')) - run: sh $0 restart" ;;
    esac
    [ -f $D/disabled ] && echo "(disabled: rm $D/disabled to enable)"
    tail -n 15 $D/phoned.log 2> /dev/null ;;
  *) echo "usage: phone.sh start|stop|restart|status" ;;
esac
