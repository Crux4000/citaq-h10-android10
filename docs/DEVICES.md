# Device list

Every board and stock build reported so far. To add yours, open a
**[device report](https://github.com/Crux4000/citaq-h10-android10/issues/new?template=device-report.yml)**.
Failures and "only ran the checks" reports are just as welcome as successes.

✅ works · ⚠️ partly · ❌ didn't work · ❓ not tried yet

## Reported

| # | Device | Stock build | Sound | Wi-Fi / BT | Result | Report |
|---|---|---|---|---|---|---|
| 1 | Citaq H10-3 (ex-Menulog / Just Eat) | `20220926.JE.H10.5.1.0005` | RT5651 | AP6256 | ✅ Everything in [What works](../README.md#what-works) | @Crux4000 |
| 2 | Citaq H10-3 (shipped with Android 6.0) | `POS_32-userdebug-20211101.1015` | ES8316 | AP6255 | ✅ Works | [#4](https://github.com/Crux4000/citaq-h10-android10/issues/4) |
| 3 | Citaq H10-3 (ex-Menulog, green pre-rebrand) | `20200303.JE.H10.5.1.0004` | RT5651 | AP6255 | ✅ Installed, running Android 10 | [netguycode/citaq#32](https://github.com/netguycode/citaq/issues/32) |
| 4 | **Citaq V8** (portrait screen, on Android 6.0.1) | `POS-userdebug-20211130.1225` | RT5651 | AP6256 | ❓ Checks only. V8 screen option ready to test (`PANEL=v8`); needs 5.1.1 first | [#6](https://github.com/Crux4000/citaq-h10-android10/issues/6) |
| 5 | **Citaq H10-1** (ex-Just Eat) | `20190730.JE.H10.5.1.0003` | RT5651 (not played yet) | **AP6212** | ✅ Installed, Android 10 is the default boot. Bluetooth doesn't work yet | [#11](https://github.com/Crux4000/citaq-h10-android10/issues/11) |

Units 1 to 4 are marked **CTE-RK3368-V1.0** (unit 5's marking hasn't been reported). All five have a 16 GB
eMMC and a `userdebug` stock build, and units 1 and 2 carry byte-for-byte the same stock device tree. Unit 4 is a different model, a Citaq V8,
built on the same board; its device tree differs from the H10-3's only in the screen settings. Citaq fits different sound, Wi-Fi/Bluetooth,
eMMC and 4G modem chips to boards that look identical, and mixes them independently: unit 3 has unit 1's
sound chip and unit 2's Wi-Fi module and 4G modem. The port supports both sound chips and Wi-Fi on all
three modules, and the Fibocom and ME909s modems power up and answer AT commands.

### 1: Citaq H10-3, ex-Menulog / Just Eat

- **Board:** CTE-RK3368-V1.0, eMMC 16 GB.
- **Stock build:** `20220926.JE.H10.5.1.0005`, `userdebug`.
- **Result:** the reference terminal the port was developed on. Everything in
  [What works](../README.md#what-works).
- **Sound:** RT5651. The boot hook's codec detection picks it and sound plays (22 Nov 2026).
- **4G modem:** Fibocom NL668-EAU. With an active SIM it registers on LTE, sends SMS and gives Android
  mobile data through the patched RIL (opt-in `/data/citaq/mobile-data`, 26 Nov 2026), over PPP or over QMI
  (`mobile-data-qmi`). With a voice SIM it also receives SMS and makes and takes calls with audio both ways
  (11 Dec 2026). See [MODEM.md](MODEM.md).

### 2: Citaq H10-3, shipped with Android 6.0

- **Board:** CTE-RK3368-V1.0 20180801, eMMC 16 GB (15,028 MiB; p16 is 18,333,696 sectors, 118 MiB bigger
  than unit 1).
- **Stock build:** flashed back from Android 6.0 to 5.1.1 with Citaq's
  `RK3368-8780-LVDS9-Citaq-20211101.1015` image (Citaq's `RK3368_6.0_H10_20211130` image was also
  available). `POS_32-userdebug-20211101.1015`, `ro.product.device` = `Citaq_32`. Printer removed.
- **Install:** clean install with the current scripts and no hand edits (20 Nov 2026). Android 10 is
  the default boot. The first attempt needed hand fixes for the bigger p16 and for a DTB-script bug with
  newer `dtc`. Both are now fixed in the scripts.
- **Sound:** ES8316, not the RT5651. ES8316 support was added on 21 Nov 2026, and sound is confirmed
  working.
- **Bluetooth:** AP6255 module (BCM4345C0). Works with `BCM4345C0.hcd`, which is now installed alongside
  the AP6256 file (phone paired 21 Nov 2026).
- **Wi-Fi:** the AP6255's default firmware crashed about every 13 minutes. Cypress's firmware for the same
  chip ran overnight without a crash, and the boot hook now uses it (22 Nov 2026).
  After a soft reboot Wi-Fi used to stay off until a full power-off. **Fixed** (23 Nov 2026): the boot hook
  now takes `wlan0` down before every reboot (step 1c), and Wi-Fi came back on every reboot in testing
  ([#4](https://github.com/Crux4000/citaq-h10-android10/issues/4), [#5](https://github.com/Crux4000/citaq-h10-android10/pull/5)).
- **Extra buttons on the RECOVER line:** all six work with `ADC_KEYS=1` (volume up/down, menu, camera,
  back, home in `getevent`, 26 Nov 2026); resistor values have plenty of leeway. See
  [HARDWARE.md](HARDWARE.md#extra-buttons-on-the-recover-line).
- **4G modem:** **Huawei ME909s-120** (revision `11.617.24.00.00`), like unit 3. On Android 10 it powers
  up, answers AT commands on `ttyUSB2`, reads the SIM and registers on LTE with an active SIM, even with
  its antennas removed, and **sends SMS** with `sms-test.sh` (text received, 23 Nov 2026) and **receives SMS**
  (`AT+CMGL`, 26 Nov 2026). **Android mobile data works** with the opt-in RIL patch (PPP on `ttyUSB0`,
  Telstra, Wi-Fi off, 26 Nov 2026); the stock RIL doesn't recognise it (`12d1:15c1`). See
  [MODEM.md](MODEM.md#other-modems).
- **Also:** a second board of the same model failed the write step with unstable RAM/eMMC. That's a
  hardware fault, not the port.

### 3: Citaq H10-3, ex-Menulog (green, before the orange rebrand)

- **Board:** CTE-RK3368-V1.0 20180801. eMMC 16 GB, Toshiba (`016G70`, maker ID `0x11`), with the same
  partition layout as unit 2 (p16 is 18,333,696 sectors).
- **Stock build:** `20200303.JE.H10.5.1.0004` (an older Just Eat build than unit 1's), `userdebug`.
- **Checks on stock 5.1** (23 Nov 2026): `ili2105_ts/2-0041` (Ilitek touch), `rt5651/1-001a`, `rk818/0-001c`,
  `syr82x/0-0040`. This is the first stock 5.1 output from a second terminal, and it confirms the touch
  controller shows up as `2-0041`.
- **Sound:** RT5651, like unit 1. **Wi-Fi/BT:** AP6255 module, like unit 2 (from a photo).
- **4G modem:** **Huawei ME909s-120**, like unit 2 (not the Fibocom NL668 on unit 1). See
  [MODEM.md](MODEM.md#other-modems).
- **Install:** upgraded to Android 10 (reported 23 Nov 2026). The owner hasn't listed what works yet.
- **4G modem on Android 10:** answers AT commands on `ttyUSB2`, firmware revision `11.617.15.00.00` (older
  than unit 2's). No SIM fitted, so the same `+CME ERROR: 10` results as unit 2 without a SIM.
- **Result:** ✅ installed and running Android 10. On stock 5.1 the owner had Wi-Fi crashes.

### 4: Citaq V8, on Android 6.0.1

- **Model:** a **Citaq V8**, not an H10-3. Same main board as the H10-3. The V8 has a smaller screen
  mounted in portrait, with the same 1024x768 resolution.
- **Where the V8 settings live:** in the stock `/system/build.prop` (`ro.product.model=CITAQ V8`,
  `ro.sf.hwrotation=90`). It runs exactly the same Android 6 build as Citaq's `RK3368_6.0_H10_20211130`
  image, but that image (and an H10 running it) says `CITAQ H10` and `180`. The file dates suggest Citaq
  made a V8 version of the same firmware (27 Nov 2026, [#6](https://github.com/Crux4000/citaq-h10-android10/issues/6)).
  The V8's pulled `build.prop` confirms it: same build, and only those two lines differ from the image's.
  `/system/xbin/add-property-tag`, the only stock file that mentions `build.prop`, turned out to be the stock
  Android build tool that appends a tag to `ro.build.fingerprint`, not a Citaq tool for stamping the model,
  so nothing on the unit rewrote it. The port doesn't read `build.prop` (the V8 option goes by the DTB), but
  reflashing replaces it, so **`adb pull /system/build.prop` and keep it with your backup** first.
- **Board:** CTE-RK3368-V1.0. eMMC 16 GB, Toshiba (`016GB0`, maker ID `0x11`). 2 GB RAM (MemTotal
  2,047,980 kB). A 32 GB SD card shows up as `mmcblk1`, which doesn't matter.
- **Stock build:** `POS-userdebug-20211130.1225`, `userdebug`, Android 6.0.1, device `rk3368`. The date
  matches Citaq's `RK3368_6.0_H10_20211130` Android 6.0 image.
- **Stock device tree** (27 Nov 2026): identical to the H10-3's (power, touch, sound, Wi-Fi/Bluetooth,
  backlight, battery, keys, modem power) except the screen: the panel runs at 71 MHz instead of 65 MHz
  and is a 6-bit panel (the H10-3's is 8-bit). It is still described as 1024x768 landscape; stock
  Android rotates it 90° in software (`ro.sf.hwrotation=90`, `wm size` 768x1024, density 160).
- **V8 support (27 Nov 2026, untested):** build the DTB with `PANEL=v8` (71 MHz, 6-bit LVDS, and the
  board is named "Citaq V8"), and the boot hook then rotates Android 90° by itself; touch follows the
  rotation. Fallbacks if it's wrong: `/data/citaq/rotation` (`3` if upside down) and
  `LVDS_BUS_FORMAT=0x1011` if the colours look off. See [INSTALL.md step 5](INSTALL.md#5-build-the-dtb-and-boot-image-linuxwsl).
  Citaq's 5.1.1 image (the route below) is the H10's, so stock 5.1.1 will look wrong on the V8
  (colours, sideways); it only has to boot far enough for adb. No V8 5.1 image is known.
  Citaq's Android 6 image carries the V8's screen settings exactly, and H10 panels also run fine on them.
- **Partition layout:** not the 5.1 one. System is 2 GiB and p16 starts at sector **5,627,904**
  (12,574,720 KB long) instead of 12,443,648, so the install tools stop at their first check. The way
  through is what terminal 2 did: flash Citaq's 5.1.1 image first (see
  [INSTALL.md step 1](INSTALL.md#1-check-the-terminal)). Back up the first **2748 MiB** before that.
- **Checks on stock** (23 Nov 2026): `ili2105_ts/2-0041` (Ilitek touch), `rt5651/1-001a`, `rk818/0-001c`,
  `syr82x/0-0040`. All supported by the port.
- **Wi-Fi/BT:** AP6256, like unit 1 (from a photo). **4G modem:** Huawei ME909s-120 (label
  `ME909s-120p V2`), like units 2 and 3.
- **Result:** not installed yet.

### 5: Citaq H10-1, ex-Just Eat

- **It's an RK3368 with 2 GB of RAM**, not the RK3288 with 1 GB that's usually listed for the H10-1. Every
  check in [INSTALL.md step 1](INSTALL.md#1-check-the-terminal) passed (22 Dec 2026).
- **Stock build:** `20190730.JE.H10.5.1.0003`, `userdebug`, the oldest Just Eat build so far.
- **Board:** marking not reported, and neither is where the board and JP2 sit in an H10-1's case. eMMC 16 GB, Toshiba (`016G70`, maker ID `0x11`), p16 is 18,333,696 sectors,
  like units 2 and 3. MemTotal 2,048,020 kB on stock.
- **Checks on stock:** `ili2105_ts/2-0041` (Ilitek touch), `rt5651/1-001a`, `rk818/0-001c`, `syr82x/0-0040`,
  the same as unit 3.
- **Wi-Fi:** **AP6212** (BCM43438, SDIO ID `02D0:A9A6`), the first one seen. 2.4 GHz only. Works with no changes.
- **Bluetooth:** not working yet. The Raspberry Pi firmware loads, then the chip stops answering; see
  [BLUETOOTH.md](BLUETOOTH.md#ap6212-not-working-yet).
- **4G modem:** Huawei MU709 (`12d1:1c25`), detected but not tried.
- **Working:** GPU, display, touch, Wi-Fi, USB ports, receipt printer. **Not tried yet:** sound, Ethernet, LEDs.
- **Install:** the boot hook went on over Wi-Fi without opening the case
  ([how](INSTALL.md#without-opening-the-case-experimental)).

## Not tried yet

These use the same RK3368 chip, so the PX5 Android 10 build should be able to run on them **in
theory**. None of them has been tried. Each one would need its own device tree, and the
Citaq-only parts of this repo (touch driver, printer, LEDs, backlight and the boot hook) won't apply.
The tools check for the Citaq board and stop on anything else, so treat these as **porting projects,
not installs**. [`firstlight/`](../firstlight) (boot the PX5 kernel to a busybox shell from the recovery
slot) and [Tips for the next person](PORTING-NOTES.md#tips-for-the-next-person) are the place to start.

| Device | Why it's interesting | Status |
|---|---|---|
| **Citaq H10-3 with a different stock build** | The root method needs a `userdebug` build. Citaq's generic `POS_32-userdebug` build and the older Just Eat `…0004` build are `userdebug` too (see above), and so is Citaq's Android 6.0 `POS-userdebug` build, though it uses a different partition layout. Other builds are still unknown. | ⚠️ three more found |
| Other Citaq models | Worth checking `ro.board.platform`. If it says `rk3368`, the port is a DTB away. The V8 (unit 4 above) uses the H10-3's board with a different screen. Watch the name: Citaq kept "H10" for its 10" all-in-one POS across chips, and the name doesn't tell you the chip. The **H10-3** is RK3368 and so is **at least one H10-1** (unit 5 above), but other H10-1 and H10-2 units are reported to be RK3288, and so is the Android 8 "H10" (its firmware won't help this port; [#7](https://github.com/Crux4000/citaq-h10-android10/issues/7)). | ⚠️ V8 and H10-1 reported |
| Beelink i68 / Tronsmart Orion R68 | RK3368 TV boxes from 2015. Rockchip shipped DTBs for the Orion R68 and similar boards | ❓ |
| GeekBox | RK3368 box with a public Android 5.1 SDK and kernel source | ❓ |
| Zidoo X6 Pro, Ugoos UT4, Kingnovel R8, Rikomagic MK68 | RK3368 TV boxes | ❓ |
| RK3368 / RK3368H tablets | Generic 2016–17 tablets. A tablet with a battery makes a good wall panel | ❓ |
| Other RK3368 POS, kiosk and signage terminals | Same idea as the H10-3 | ❓ |

TV boxes are probably the easiest of these. They have no LCD panel or touch controller, just HDMI,
Ethernet and USB.

### Not covered by this repo

- **Other Rockchip chips.** PX6 (RK3399) and PX30 (RK3326) head units have their own Android 10
  builds, so the same approach could work for RK3399 and RK3326 devices. It would need a different
  donor firmware and different patches.
- **Crestron TSW-xx60 panels.** These use an Amlogic S812, not Rockchip.

## What to check before you start

Run these over adb on the **stock** firmware and include the output in your report:

```
adb shell getprop ro.board.platform
adb shell getprop ro.product.model
adb shell getprop ro.product.device
adb shell getprop ro.build.type
adb shell getprop ro.build.display.id
adb shell cat /proc/partitions
adb shell "ls -d /sys/bus/i2c/drivers/*/*-00*"
adb shell "cat /sys/block/mmcblk*/device/name /sys/block/mmcblk*/device/manfid"
adb shell grep MemTotal /proc/meminfo
```

- `ro.board.platform` must be `rk3368`.
- The `i2c` line lists the chips that answered at boot. On stock firmware an H10-3 shows its touch
  controller and sound chip there: `2-0041` is the Ilitek touch controller, `1-001a` an RT5651 and
  `1-0010` an ES8316. Anything else on bus 2, please mention it in your report. (On Android 10 the
  touch controller won't be listed, because its driver runs in user space.)
- The `mmcblk` line gives the eMMC chip's name and maker ID.
- `ro.build.type` must be `userdebug` for the `adb root` method in [INSTALL.md](INSTALL.md). On a
  `user` build you'll need another way in (maskrom dump, UART, an exploit), and that's worth a
  report on its own.
- In `/proc/partitions`, the `mmcblk0` line (in KB) gives the eMMC size.
- `MemTotal` should be about 1,900,000 kB (2 GB). If yours has 1 GB, see
  [INSTALL.md step 5](INSTALL.md#5-build-the-dtb-and-boot-image-linuxwsl).

**Also very useful: your stock device tree.** It shows how your board is wired (sound codec,
Wi-Fi/Bluetooth power and clock pins, panel, touch), which is the first thing to compare when
something works on one terminal and not another. This copies it off read-only, on stock 5.1 or
after installing Android 10 (the install never touches it):

```
python tools/dump_stock_dtb.py adb
```

It writes `stock-dtb/rk-kernel.dtb` (and `rk-kernel.dts` if `dtc` is installed). Attach either to
your report. A device tree contains no serial numbers or MAC addresses.

Please **don't** post serial numbers, IMEIs, MAC addresses or IP addresses. `getprop ro.serialno` and
`/proc/cmdline` both contain the serial, so leave them out.
