#!/system/bin/sh
# Install an APK that was pushed to the kiosk, with Android's "verify apps installed over adb" check turned off
# just for this install (it rejects sideloaded APKs with INSTALL_FAILED_VERIFICATION_FAILURE). The two settings
# are put back to what they were afterwards. Run as root:  su 0 sh install-apk.sh /data/local/tmp/x.apk
APK=$1
[ -f "$APK" ] || { echo "no APK at $APK"; exit 1; }
get() { v=$(settings get global $1); [ "$v" = null ] && v=; echo "$v"; }
put() { if [ -z "$2" ]; then settings delete global $1 > /dev/null; else settings put global $1 $2; fi; }
V1=$(get verifier_verify_adb_installs)
V2=$(get package_verifier_enable)
settings put global verifier_verify_adb_installs 0
settings put global package_verifier_enable 0
cp "$APK" /data/local/tmp/kp-install.apk && chmod 644 /data/local/tmp/kp-install.apk
OUT=$(pm install -r -g /data/local/tmp/kp-install.apk 2>&1)
rm -f /data/local/tmp/kp-install.apk "$APK"
put verifier_verify_adb_installs "$V1"
put package_verifier_enable "$V2"
echo "$OUT"
case "$OUT" in *Success*) exit 0 ;; *) exit 1 ;; esac
