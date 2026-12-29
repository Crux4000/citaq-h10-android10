#!/bin/bash
# Build a /data for the Android 10 port with the boot hook already inside it, and write it
# from stock 5.1. This is what step 10 needs when you have no JP2 and no USB cable.
#
# Why it works: step 10 wants adb against Android 10, and Android 10 has no network until the
# hook loads the Wi-Fi module, which is what step 10 installs. Stock 5.1 does have network adb,
# and it can reach the whole eMMC through rkio. So the hook goes into userdata from there, and
# Android 10 finds it already in place on the next boot.
#
# Order matters: run this AFTER Android 10 has booted once (step 9), so its own kernel has
# formatted userdata and you can copy that filesystem's exact geometry. Then boot back to
# stock 5.1 to run this.
#
# Needs on the PC: root, f2fs-tools (mkfs.f2fs, sload.f2fs, fsck.f2fs) and adb. Linux, or WSL.
# Needs on the terminal: stock 5.1 with adb root, over USB or over the network, and rkio in
# /data/local/tmp (super_to_citaq.py puts it there). Stock has network adb on already.
#
# WHAT IT DESTROYS: everything in Android 10's /data. On a terminal that is only part-way
# through the install there is nothing in there yet, which is the normal case. Stock 5.1 and
# super are never touched, and if the kernel will not mount what this writes, Android 10
# reformats userdata by itself and you are back where you started.
#
#   ./data_with_hook.sh <hook-dir> [adb-target] [--yes]
#
# <adb-target> is whatever you would pass to "adb -s". Over Wi-Fi that is an address, which is
# the whole point of this script: the H10-1 in #11 was installed end to end over Wi-Fi, with
# the case shut and nothing plugged in.
#
#   adb connect 192.168.1.50:5555
#   ./data_with_hook.sh ./install 192.168.1.50:5555
#
# <hook-dir> is the same folder install_data.py takes: citaq-boot.sh, ilits.bin, bcmdhd.ko,
# blshim, volshim, propset, thermalstub.jar. They go in as /data/citaq, with citaq-boot.sh
# renamed to "ilits" and the executables chmod 755, exactly as install_data.py would leave them.
# Leave bt_vendor.conf and the .hcd out: install_data.py handles Bluetooth separately.
set -e
set -o pipefail            # or tail would hide an mkfs/sload failure

HOOK=${1:?usage: data_with_hook.sh <hook-dir> [adb-target] [--yes]}
SERIAL=""              # an address like 192.168.1.50:5555 works here, same as adb -s
ASSUME_YES=0
for a in "${@:2}"; do
  case "$a" in
    --yes|-y) ASSUME_YES=1 ;;
    *) SERIAL=$a ;;
  esac
done
ADB="adb"
[ -n "$SERIAL" ] && ADB="adb -s $SERIAL"

PART=/dev/block/mmcblk0p16
RKIO=/data/local/tmp/rkio
USERDATA_OFF=4548          # MiB into p16, same as super_to_citaq.py's "zero"
PIECE=128                  # MiB: metadata plus the hook all fit in the first piece

die() { echo "ERROR: $*" >&2; exit 1; }

echo "=== 0. checks ==="
[ "$(id -u)" = 0 ] || die "run this as root: mkfs/sload set ownership, and the check mounts nothing but still needs it"
for t in mkfs.f2fs sload.f2fs fsck.f2fs adb python3; do
  command -v "$t" >/dev/null || die "$t not found (f2fs-tools, adb, python3)"
done
for f in citaq-boot.sh ilits.bin blshim volshim propset thermalstub.jar bcmdhd.ko; do
  [ -f "$HOOK/$f" ] || die "missing from $HOOK: $f"
done
$ADB shell "[ -x $RKIO ] && echo yes" 2>/dev/null | tr -d '\r' | grep -q yes \
  || die "$RKIO is not on the terminal. super_to_citaq.py puts it there; run step 7 first,
       or push tools/rkio yourself and chmod 755 it."
REL=$($ADB shell 'getprop ro.build.version.release' 2>/dev/null | tr -d '\r')
case "$REL" in
  5.1*) ;;
  *) die "the terminal reports Android '$REL'. Run this from stock 5.1, not from the port." ;;
esac
echo "  root, tools, hook files, rkio and stock 5.1: ok"

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

echo
echo "=== 1. read the geometry Android 10 chose for its own userdata ==="
# Copied from the live filesystem rather than assumed, so this adapts to a terminal whose
# p16 differs. Taken into a variable first: a failure inside $( ) does not trip set -e.
$ADB shell "$RKIO r $PART $USERDATA_OFF 1 > /data/local/tmp/sb.bin" >/dev/null
$ADB pull /data/local/tmp/sb.bin "$WORK/sb.bin" >/dev/null
$ADB shell "rm -f /data/local/tmp/sb.bin" >/dev/null

GEOM=$(python3 - "$WORK/sb.bin" <<'PY'
import struct, sys
sb = open(sys.argv[1], 'rb').read()[1024:]
if sb[:4] != b'\x10\x20\xf5\xf2':
    sys.stderr.write('no f2fs superblock at that offset.\n'
                     'Has Android 10 booted once yet? That first boot (step 9) is what formats\n'
                     'userdata, and this copies the geometry from it.\n')
    sys.exit(1)
u32 = lambda o: struct.unpack('<I', sb[o:o+4])[0]
print(struct.unpack('<Q', sb[36:44])[0], u32(2180), u32(24), u32(28))
PY
) || die "could not read the superblock, nothing written"

read -r BLOCKS FEATURE SEGS_PER_SEC SECS_PER_ZONE <<<"$GEOM"
[ -n "$BLOCKS" ] && [ "$BLOCKS" -gt 0 ] 2>/dev/null || die "bad block count from the superblock: '$GEOM'"
SECTORS=$((BLOCKS * 8))
echo "  $BLOCKS blocks ($((BLOCKS / 256)) MiB), feature $(printf '%#x' "$FEATURE"), segs_per_sec $SEGS_PER_SEC, secs_per_zone $SECS_PER_ZONE"

# feature bits -> mkfs flags. 0x481 on the H10-1: encrypt + quota + verity.
FEAT=""
[ $((FEATURE & 0x001)) -ne 0 ] && FEAT="$FEAT,encrypt"
[ $((FEATURE & 0x080)) -ne 0 ] && FEAT="$FEAT,quota"
[ $((FEATURE & 0x400)) -ne 0 ] && FEAT="$FEAT,verity"
FEAT=${FEAT#,}
echo "  mkfs features: ${FEAT:-none}"

if [ "$ASSUME_YES" != 1 ]; then
  echo
  echo "  This REPLACES everything in Android 10's /data on that terminal."
  echo "  Normal mid-install, since nothing is in there yet. Not what you want on one in use."
  printf '  Type yes to go on: '
  read -r ans
  [ "$ans" = yes ] || die "cancelled, nothing written"
fi

echo
echo "=== 2. lay out /citaq the way install_data.py would ==="
mkdir -p "$WORK/root/citaq"
cp "$HOOK/citaq-boot.sh" "$WORK/root/citaq/ilits"
for f in ilits.bin blshim volshim propset thermalstub.jar bcmdhd.ko; do
  cp "$HOOK/$f" "$WORK/root/citaq/"
done
chmod 755 "$WORK/root/citaq" "$WORK/root/citaq/ilits" "$WORK/root/citaq/ilits.bin" \
          "$WORK/root/citaq/blshim" "$WORK/root/citaq/volshim" "$WORK/root/citaq/propset"
chmod 644 "$WORK/root/citaq/thermalstub.jar" "$WORK/root/citaq/bcmdhd.ko"
chown -R 0:0 "$WORK/root"

echo "=== 3. build the filesystem ==="
truncate -s $((SECTORS * 512)) "$WORK/data.img"
mkfs.f2fs -f -l data ${FEAT:+-O "$FEAT"} -s "$SEGS_PER_SEC" -z "$SECS_PER_ZONE" -t 0 \
          "$WORK/data.img" "$SECTORS" | tail -3
sload.f2fs -f "$WORK/root" -t / -P "$WORK/data.img" | tail -2

# mkfs stamps its own tools version in the superblock. The kernel does not check it, but
# matching the one already on the terminal keeps the two indistinguishable.
python3 - "$WORK/sb.bin" "$WORK/data.img" <<'PY' || exit 1
import sys
want = open(sys.argv[1], 'rb').read()[1028:1032]
f = open(sys.argv[2], 'r+b')
for base in (1024, 5120):                      # both superblock copies
    f.seek(base)
    if f.read(4) == b'\x10\x20\xf5\xf2':
        f.seek(base + 4)
        f.write(want)
f.close()
print('  version stamped to match the terminal')
PY

echo "=== 4. check what was built ==="
# fsck instead of mount: not every WSL kernel has f2fs, and this needs no loop device.
fsck.f2fs -d1 "$WORK/data.img" 2>&1 | tail -4
dump.f2fs -i 3 "$WORK/data.img" 2>/dev/null | grep -qi citaq \
  && echo "  /citaq is in the root directory" \
  || echo "  note: could not confirm /citaq with dump.f2fs (not fatal, fsck above is the real check)"

echo
echo "=== 5. write the first $PIECE MiB (everything past it is zeros) ==="
python3 - "$WORK/data.img" "$PIECE" <<'PY' || die "nothing written"
import sys
n = int(sys.argv[2]) << 20
f = open(sys.argv[1], 'rb')
head = f.read(n)
while True:
    b = f.read(8 << 20)
    if not b:
        break
    if any(b):
        sys.stderr.write('there is data past the first piece: raise PIECE and try again\n')
        sys.exit(1)
open(sys.argv[1] + '.piece0', 'wb').write(head)
PY

WANT=$(md5sum "$WORK/data.img.piece0" | cut -d' ' -f1)
$ADB push "$WORK/data.img.piece0" /data/local/tmp/piece0.bin >/dev/null
GOT=$($ADB shell "busybox md5sum /data/local/tmp/piece0.bin" | tr -d '\r' | cut -d' ' -f1)
if [ "$GOT" != "$WANT" ]; then
  $ADB shell "rm -f /data/local/tmp/piece0.bin" >/dev/null
  die "the copy arrived corrupt ($GOT != $WANT), nothing written"
fi

$ADB shell "$RKIO w /data/local/tmp/piece0.bin $PART $USERDATA_OFF"
BACK=$($ADB shell "$RKIO r $PART $USERDATA_OFF $PIECE 2>/dev/null | busybox md5sum" | tr -d '\r' | cut -d' ' -f1)
$ADB shell "rm -f /data/local/tmp/piece0.bin" >/dev/null
[ "$BACK" = "$WANT" ] || die "read-back does not match ($BACK != $WANT)"

echo "  written and verified, md5 $WANT"
echo
echo "Now: adb reboot recovery. Touch, Wi-Fi, sound, brightness and the printer should all"
echo "come up, the same as if step 10 had been run over JP2."
