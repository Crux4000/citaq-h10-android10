#!/system/bin/sh
# Citaq H10-3 call audio for phoned: route the Fibocom NL668's PCM call audio through the RT5651.
# Same recipe as device/modem/call-test.sh (proven 28 Nov 2026), split into "up" and "down" so the
# phone daemon can set the codec up BEFORE it dials or answers, and put it back after the call.
#
#   call-audio.sh up [mic|speaker]   mic     = 3.5 mm headset mic goes down the line (IN1P + MICBIAS1)
#                                    speaker = caller on the kiosk speakers, nothing goes down the line
#   call-audio.sh down
#   call-audio.sh status
#
# Differences from call-test.sh:
# - The playback stream (which keeps the codec's first port clocked, and later can carry an assistant's voice) plays
#   from a FIFO fed with silence, so it never ends: a stream closing mid-call would let the machine driver
#   rewrite the clock dividers and wreck the modem's 8 kHz port.
# - Capture goes to /dev/null (only needed to power the ADC path). Nothing is recorded.
# Run as root. State lives in /data/citaq/phone/run.
RUN=/data/citaq/phone/run
RM=/sys/kernel/debug/regmap/1-001a/registers
FIFO=$RUN/play.fifo
LOG=/data/citaq/phone/audio.log
mkdir -p $RUN
log() { echo "$(date '+%F %T') $*" >> $LOG; echo "$*"; }
rr() { printf %d 0x$(grep "^0$1:" $RM | cut -d' ' -f2); }
wr() { v=$2; i2cset -f -y 1 0x1a $1 $(printf 0x%04x $(( ((v & 255) << 8) | (v >> 8) ))) w; }
REGS="61 62 64 71 73 84"
BASESW="DD MIXL DAC L1 Switch:DD MIXR DAC R2 Switch:Stereo1 ADC MIXL ADC2 Switch:Stereo1 ADC MIXR ADC2 Switch:Stereo DAC MIXL DAC L2 Switch:Stereo DAC MIXR DAC R2 Switch"
MICSW="RECMIXL BST1 Switch:RECMIXR BST1 Switch:Stereo1 ADC MIXL ADC1 Switch:Stereo1 ADC MIXR ADC1 Switch"
setsw() { echo "$1" | tr ':' '\n' | while read c; do [ -n "$c" ] && tinymix "$c" $2 > /dev/null; done; }
alive() { [ -n "$1" ] && kill -0 "$1" 2> /dev/null; }

# 48 kHz stereo 16-bit WAV header with a huge data size (about 3 hours), for the endless FIFO stream.
header() { echo UklGRhQAAIBXQVZFZm10IBAAAAABAAIAgLsAAADuAgAEABAAZGF0YfD//38= | base64 -d; }

up() {
  MODE=${1:-mic}
  [ -f $RUN/up ] && { log "up: already up"; return 0; }
  tinymix 'RT5651 ASRC Switch' > /dev/null 2>&1 || { log "up: no RT5651 codec"; return 1; }
  [ -f $RM ] || { log "up: no $RM (debugfs)"; return 1; }
  grep -q "48 kHz HAL mounted" /data/citaq/audio/audio.log 2>/dev/null || log "up: WARNING 48 kHz HAL fix (hook 2d) not active"
  DACV=$(tinymix | grep -a 'DAC1 Playback Volume' | awk '{print $(NF-1)}'); DACV=${DACV:-127}
  BST=$(tinymix | grep -a 'IN1 Boost' | awk '{print $NF}'); BST=${BST:-0}
  echo "MODE=$MODE DACV=$DACV BST=$BST" > $RUN/saved
  SW=$BASESW; [ $MODE = mic ] && SW="$BASESW:$MICSW"
  setsw "$SW" 1
  tinymix 'IF2 ADC' 'IF1 ADC1' > /dev/null
  tinymix 'ADC IF2 Data Switch' 'left copy to right' > /dev/null
  tinymix 'DAC IF2 Data Switch' 'left copy to right' > /dev/null
  tinymix 'DAC1 Playback Volume' 175 175 > /dev/null
  [ $MODE = mic ] && tinymix 'IN1 Boost' ${MICBOOST:-2} > /dev/null

  tinycap /dev/null -D 0 -d 0 -c 2 -r 48000 -b 16 < /dev/null > /dev/null 2>&1 & echo $! > $RUN/tc.pid
  sleep 1
  touch $RUN/up.wanted
  rm -f $FIFO; mkfifo $FIFO
  # Every background job gets ALL of stdin/stdout/stderr pointed elsewhere, with exec inside the subshell:
  # "( ... ) > file &" makes mksh keep a saved copy of the caller's stdout, and phoned then waits forever for
  # this script's output to close (11 Dec 2026: the first real call never dialled because of it).
  ( exec < /dev/null > $FIFO 2> /dev/null; header; exec cat /dev/zero ) & echo $! > $RUN/feed.pid
  tinyplay $FIFO < /dev/null > $RUN/tinyplay.log 2>&1 & echo $! > $RUN/tp.pid
  sleep 2
  if ! alive $(cat $RUN/tp.pid); then
    # Fallback if this tinyplay can't read a FIFO: loop a silence file (short gaps between plays).
    log "up: WARNING tinyplay won't play the FIFO ($(head -c 200 $RUN/tinyplay.log)); looping a file instead"
    kill $(cat $RUN/feed.pid) 2> /dev/null
    W=$RUN/silence.wav
    [ -s $W ] || { echo UklGRiTcfAFXQVZFZm10IBAAAAABAAIAgLsAAADuAgAEABAAZGF0YQDcfAE= | base64 -d > $W
                   dd if=/dev/zero bs=192000 count=130 >> $W 2> /dev/null; }
    ( exec < /dev/null > /dev/null 2>&1; while [ -f $RUN/up.wanted ]; do tinyplay $W; done ) & echo $! > $RUN/tp.pid
    sleep 1
  fi
  tinymix 'RT5651 ASRC Switch' Enable > /dev/null
  tinymix 'IF2 ASRC Switch' 1 > /dev/null
  a=$(rr 61); b=$(rr 62); c=$(rr 84); d=$(rr 64)
  wr 0x71 32898                    # IF2: slave, PCM mode A, BCLK inverted, 16 bit
  wr 0x61 $((a | 16384))           # I2S2 power
  wr 0x62 $((b | 52224))           # stereo1/2 ADC + stereo2 DAC filters
  wr 0x84 $((c | 18432))           # IF2 ASRC + ADC ASRC mode
  wr 0x73 5636                     # pre-div1 /2, pre-div2 /12 (2.048 MHz for the modem's 8 kHz)
  [ $MODE = mic ] && wr 0x64 $((d | 2048))   # MICBIAS1
  echo $(cat /sys/bus/usb/devices/1-1.1/devnum 2> /dev/null) > $RUN/devnum
  touch $RUN/up
  log "up: $MODE"
}

down() {
  [ -f $RUN/saved ] || { log "down: nothing to do"; rm -f $RUN/up $RUN/up.wanted; return 0; }
  . $RUN/saved
  rm -f $RUN/up.wanted
  for f in tp feed; do p=$(cat $RUN/$f.pid 2> /dev/null); alive "$p" && kill $p 2> /dev/null; done
  pkill -f "tinyplay $FIFO" 2> /dev/null
  sleep 1
  p=$(cat $RUN/tc.pid 2> /dev/null); alive "$p" && { kill -INT $p; sleep 1; alive $p && kill $p; }
  rm -f $FIFO $RUN/*.pid
  SW=$BASESW; [ "$MODE" = mic ] && SW="$BASESW:$MICSW"
  setsw "$SW" 0
  tinymix 'ADC IF2 Data Switch' 'Normal' > /dev/null; tinymix 'DAC IF2 Data Switch' 'Normal' > /dev/null
  tinymix 'IF2 ASRC Switch' 0 > /dev/null; tinymix 'RT5651 ASRC Switch' Disable > /dev/null
  tinymix 'DAC1 Playback Volume' $DACV $DACV > /dev/null
  [ "$MODE" = mic ] && tinymix 'IN1 Boost' $BST > /dev/null
  sleep 5
  for r in $REGS; do wr 0x$r $(rr $r); done                 # chip = driver's copy again
  bad=0; for r in $REGS; do
    [ "$(grep "^0$r:" $RM | cut -d' ' -f2 | cut -c1-2)" = "$(i2cget -f -y 1 0x1a 0x$r | cut -c3-4)" ] || bad=$((bad + 1))
  done
  NEWDEV=$(cat /sys/bus/usb/devices/1-1.1/devnum 2> /dev/null)
  [ "$(cat $RUN/devnum 2> /dev/null)" = "$NEWDEV" ] || log "down: modem RESET during the call (devnum $(cat $RUN/devnum) -> $NEWDEV)"
  rm -f $RUN/saved $RUN/up $RUN/devnum
  log "down: codec restored ($bad register mismatches)"
}

case "$1" in
  up) up "$2" ;;
  down) down ;;
  status) [ -f $RUN/up ] && echo up || echo down ;;
  *) echo "usage: call-audio.sh up [mic|speaker] | down | status"; exit 1 ;;
esac
