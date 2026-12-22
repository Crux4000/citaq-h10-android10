# Citaq H10-3 hardware map

Everything below was read from a live terminal (stock 5.1 and the Android 10 port), the stock 3.10
device tree, or the stock POSFactory test app. Board: **CTE-RK3368-V1.0**. On the H10-3 the compute
board sits **behind the screen**, not in the base.

## Getting inside

The compute board sits behind the screen. Everything you need for the port is in its bottom-right corner.

![Citaq H10-3 compute board with the debug UART, RECOVER button, JP2 adb port and backup LiPo marked](img/board-overview.jpg)

**Debug UART close-up.** TX and RX are labelled from the *board's* side, so wire adapter **RX → TP17**,
adapter **TX → TP18** and **GND → TP19**. Thin wires soldered to the pads are much easier than holding
probes during a boot. If nothing shows up in your terminal, swap the TP17/TP18 wires; doing that is
harmless. CN3/CN7 are empty footprints and aren't needed.

![TP17 = TX, TP18 = RX, TP19 = GND next to the RECOVER and RESET buttons](img/board-uart.jpg)

## Overview

| Part | Detail |
|---|---|
| SoC | Rockchip RK3368, 4× + 4× Cortex-A53, PowerVR **G6110** (BVNC 5.9.1.46) |
| RAM | 2 GB DDR3L (2× Samsung K4B8G1646E, 8 Gbit each) on the reference terminal. Other units can differ: unit 3 in [DEVICES.md](DEVICES.md) has 2× SK hynix H5TQ4G63CFR (4 Gbit each), so possibly 1 GB, see [INSTALL.md step 5](INSTALL.md#5-build-the-dtb-and-boot-image-linuxwsl) |
| eMMC | Samsung 16 GB (14,910 MiB), HS200 under 4.19 (stock ran 50 MHz) |
| Display | 10" 1024×768 4:3, **LVDS single-channel 8-bit, JEIDA**, 65 MHz |
| Touch | Ilitek **ILI2105**, I2C2 (`i2c@ff140000`) addr **0x41**, IRQ gpio0 B4 (gpio12, low = data), reset gpio0 B3 (gpio11) |
| PMIC | Rockchip **RK818** on I2C0 @ 0x1c, plus **Silergy SYR827** (vdd_cpu) @ 0x40 |
| Wi-Fi/BT | **AP6256** (BCM4345 rev 9, 2.4 + 5 GHz) on SDIO0, or on some terminals an **AP6255** (BCM43455). The stock DT says AP6212, which is wrong for both, but one H10-1 does have an **AP6212** (BCM43438, 2.4 GHz only). Bluetooth core **BCM4345C5** (AP6256) or **BCM4345C0** (AP6255) on **UART0 → /dev/ttyS0**; the Bluetooth library loads the matching firmware by chip name |
| Audio | **Realtek RT5651** on I2C1 @ 0x1a **or Everest ES8316** @ 0x10 (Citaq fits either; same stock firmware, which lists both - the boot hook detects which and binds the matching sound card, result in `/data/citaq/codec`), i2s-8ch, MCLK = SCLK_I2S_8CH_OUT; speaker amp gpio0 C3 (gpio19), **active high**. The headphone jack and the speaker amp share the headphone output, so the boot hook mutes the amp while the jack is in. The ES8316 has no line out; its speaker amp is the same pin |
| Printer | 80 mm thermal, ESC/POS, **UART1 → /dev/ttyS1, 115200, CTS flow control**, 552 dots wide. Buzzer off: `1F 1B 1F 50 42` (Citaq-specific; `1F 1B 1F 50 40` didn't silence it, so it's probably buzzer on, untested). Answers ESC/POS `DLE EOT 1-4` status queries even when offline; reply bytes in [HOME-ASSISTANT.md](HOME-ASSISTANT.md#when-the-printer-has-a-problem). CTS only drops when its buffer is full, not on lid open or paper out. The printer's self-test page says `DTR/DSR`; that's its own name for the setting. CTS is the only flow-control line wired to this UART, so keep `crtscts` on |
| LEDs | red **gpio124**, blue **gpio106** (1 = on), on the LED-strip header CN5, see [LED header (CN5)](#led-header-cn5) |
| USB | internal GL850G hub (1-1) → 4G modem (1-1.1): Fibocom NL668-EAU, or on some units a Huawei ME909s-120 or MU709 (see [MODEM.md](MODEM.md)); rear hub GL850G (1-1.3) → 3 ports + RTL8152 Ethernet (1-1.3.4) |
| JP2 | internal micro-USB = dwc2 OTG (`usb@ff580000`) = adb port |
| CN13 / CN14 / CN18 | internal USB headers on the compute board (CN18 is the rear I/O board's link), see [Spare internal USB ports](#spare-internal-usb-ports) |
| Debug UART | UART2: **TP17** board TX, **TP18** board RX, **TP19** GND, 3.3 V, 115200 |
| Buttons | power key gpio0 A2 (active low); RECOVER / RESET on the compute board. RECOVER is an ADC line that can carry up to 6 more buttons, see [Extra buttons on the RECOVER line](#extra-buttons-on-the-recover-line) |
| Battery | 1S 3.7 V 1600 mAh LiPo (backup). The board won't run without it |
| Power | 24 V 2.5 A barrel; the back switch cuts DC input (and the printer) |
| Other | DS2411 1-wire silicon serial on gpio3 B4 (unused so far); no camera |

GPIO numbers are Linux numbers: `bank × 32 + letter × 8 + pin` (A=0, B=1, C=2, D=3).

## Spare internal USB ports

Reported in [#4](https://github.com/Crux4000/citaq-h10-android10/issues/4), mapped on a spare board. Not yet
checked on the reference terminal. **Check with a meter on your own board before connecting anything.**

CN13 and CN14 are 5-pin headers on the compute board, each a plain USB 2.0 port. An arrow on the PCB marks pin 1.
Both have the same pinout:

| Pin | Signal |
|---|---|
| 1 | +5 V |
| 2 | D− |
| 3 | D+ |
| 4 | GND |
| 5 | not connected (only goes to a test pad) |

That's two more ports inside the case, for a barcode scanner, SDR dongle or similar.

**Which hub port is which.** The reporter traced the internal GL850G hub's four downstream ports
(DM1/DP1 to DM4/DP4). Linux names a device on hub port *n* `1-1.n`:

| Hub port | Goes to | Linux name |
|---|---|---|
| 1 | 4G modem | `1-1.1` |
| 2 | CN13 | `1-1.2` |
| 3 | CN18, cable to the rear I/O board | `1-1.3` |
| 4 | CN14 | `1-1.4` |

The reporter confirmed all four by plugging devices in, and they match the reference terminal, where
`1-1.3` is the rear GL850G hub (the 3 back ports and the Ethernet chip). CN18 feeds that rear I/O board,
so it's only free if you leave the board out, and then it's a third internal port (you lose the back USB
ports and Ethernet). Check CN18's pinout with a meter first; only CN13 and CN14 are mapped above.
(CN22 is the 3.5 mm jack's connector, not USB.)

## LED header (CN5)

The 9-pin header that the LED strip plugs into carries more than the two LEDs. Traced by the reporter in
[#4](https://github.com/Crux4000/citaq-h10-android10/issues/4) on a spare board, not yet checked on the
reference terminal. A triangle on the PCB marks pin 1.

| Pin | Signal | Notes |
|---|---|---|
| 1 | +5 V | |
| 2 | red LED, gpio124 (gpio3 D4) | 1 = on |
| 3 | blue LED, gpio106 (gpio3 B2) | 1 = on |
| 4 | GND | |
| 5 | gpio27 (gpio0 D3) | 3.3 V; UART4 in the stock device tree (probably RX) |
| 6 | gpio26 (gpio0 D2) | 3.3 V; UART4 in the stock device tree (probably TX) |
| 7 | GND | |
| 8 | gpio118 (gpio3 C6) | 3.3 V; not used by anything in the stock device tree |
| 9 | GND | |

Pins 5 and 6 are a spare serial port. The stock device tree muxes them to UART4 (`serial@ff1c0000`,
`/dev/ttyS4` on stock 5.1) and leaves it enabled; nothing on the reference terminal uses it. The Android
10 DTB turns UART4 off, so using it there needs a DTB change (enable `serial@ff1c0000` with the UART4
pins). On Android 10 all three (pins 5, 6 and 8) work as plain GPIO outputs, the same way as the LEDs.
The boot hook sets them up (outputs, low, writable from Home Assistant) when this file exists:

```sh
adb shell "touch /data/citaq/cn5-gpio"
adb reboot
adb shell "echo 1 > /sys/class/gpio/gpio27/value"     # pin 5 on; gpio26 = pin 6, gpio118 = pin 8
```

(This needs the boot hook from 26 Nov 2026 or later; reinstall it with `install_data.py` if yours is older.)

The reporter uses them to switch an extra RGB strip through three logic-level MOSFETs. Things to know:

- **They go through a TI TXS0104E level shifter** between the SoC and the header, and sit at **3.3 V
  (high)** from power-on until something drives them low. Anything connected turns on during boot.
- The TXS0104E has weak internal pull-ups (about 10 kΩ) and is meant for high-impedance inputs. A MOSFET
  gate is fine. Don't drive an LED or a relay from it directly, and keep any pull-down on the far side at
  100 kΩ or more, or it fights the pull-ups and the low level won't be clean.
- 3.3 V is low gate drive for a MOSFET. Pick one rated at 2.5-3.3 V V<sub>GS</sub> for the current you need.
- As inputs (buttons), sysfs can read them but only by polling. A proper button needs a `gpio-keys` entry
  in the DTB, and Home Assistant reading them over adb is too slow for a momentary button anyway. For
  buttons, [the RECOVER line](#extra-buttons-on-the-recover-line) is the easier route.

## Extra buttons on the RECOVER line

**Works on Android 10** (tested by a tester on unit 2, 26 Nov 2026: all six buttons gave the right key
presses in `getevent`, and the resistor values aren't critical, near enough is good enough). RECOVER (K3) isn't a plain switch: it shorts the SoC's ADC (SARADC channel 1),
which has a 10 kΩ pull-up to 1.8 V. Each extra button pulls that line to ground through its own resistor,
and the ADC tells them apart by voltage. The stock 5.1 device tree reads it as a 6-key ladder:

| Button | Resistor to GND | Voltage | Default key (Android) |
|---|---|---|---|
| 1 | 0 Ω (this is RECOVER itself) | 0 V | volume up |
| 2 | 2 kΩ | 0.30 V | volume down |
| 3 | 5.1 kΩ | 0.61 V | menu |
| 4 | 8.2 kΩ | 0.81 V | camera |
| 5 | 12 kΩ | 0.98 V | back |
| 6 | 27 kΩ | 1.31 V | home |

Wire each button in series with its resistor, all in parallel across the two RECOVER pads. Use 1 %
resistors. Android 10 doesn't read the line by default, so build the DTB with the option on
([INSTALL.md step 5](INSTALL.md#5-build-the-dtb-and-boot-image-linuxwsl)):

```sh
ADC_KEYS=1 COUNTRY=AU sh dtb/make_citaq_a10_dtb.sh px5/px5.dtb citaq-a10.dtb <your serial>
```

`ADC_KEYCODES="115 114 139 212 158 172"` (Linux key codes, buttons 1 to 6) changes what each button sends,
for example `59 60 61 62 63 64` for F1 to F6. Test the new boot image in the recovery slot first. Then:

```sh
adb shell cat /sys/bus/iio/devices/iio:device0/in_voltage1_raw   # about 1023 idle, near 0 with RECOVER held
adb shell getevent -l                                             # press each button: KEY_... DOWN / UP
```

Things to know:

- **Holding button 1 (or RECOVER) while powering on still boots into recovery.** The others might too,
  depending on how U-Boot reads the line. Don't hold any while powering on.
- Android acts on the keys itself (back, home, volume). For a Home Assistant action, pick key codes Android
  doesn't use (e.g. F1 to F6) and something on the terminal has to turn them into an HA call, for example
  Tasker or Automate calling a webhook. The HA app doesn't pass key presses on.
- Only one button can be read at a time. Pressing two at once reads as whichever pulls the line lowest.

## Speaker override

The boot hook mutes the built-in speakers while something is in the headphone jack. To force them, put `on` or
`off` in `/data/citaq/speaker`; it takes effect within a second. Delete the file to go back to automatic:

```sh
adb root
adb shell "echo off > /data/citaq/speaker"
```

## Other GPIOs

| GPIO | Pin | Use |
|---|---|---|
| 29 | gpio0 D5 | LCD reset (release high) |
| 30 | gpio0 D6 | LCD chip select / power (high) |
| 31 | gpio0 D7 | stock init-gpio (high) |
| 81 | gpio2 C1 | stock init-gpio (high) - possibly printer power |
| 114 | gpio3 C2 | LCD enable (high) |
| 100 / 102 | gpio3 A4 / A6 | Wi-Fi WL_REG_ON (via mmc-pwrseq) / host wake |
| 99 / 101 | gpio3 A3 / A5 | Bluetooth power / BT_REG_ON (via rfkill-bt) |
| 98 / 103 | gpio3 A2 / A7 | Bluetooth BT_WAKE / host wake |
| 91 | gpio2 D3 | UART0 RTS (Bluetooth), active low |
| 28 | gpio0 D4 | 4G modem power key (high = released) |
| 109 / 105 | gpio3 B5 / B1 | 4G modem reset / W_DISABLE (high = running, radio on) |
| 15 | gpio0 B7 | headphone-jack detect, active low (0 = plugged in); needs its pull-up on (the DTB does it) |

## Backlight

PWM0 (`pwm@ff680000`, pin GPIO3_B0), period 25 µs, **normal polarity**, duty 0 = off. In the port,
the MTC `pwm-backlight` driver is pointed at the unused PWM3 and `blshim` drives PWM0 through sysfs.

On at least one terminal (issue #4, same stock DTB) the backlight runs the other way round: duty 0 is
full brightness, so Android's brightness came out backwards and "screen off" turned it fully on. Create
`/data/citaq/backlight-invert` and reboot; the boot hook then starts `blshim -i`, which inverts the duty.

## RK818 PMIC

I2C0 address 0x1c (`i2cget -f -y 0 0x1c <reg>`). With no driver, these are the registers that matter.
Stock values are restored by `citaq-boot.sh`. OTP values are what you get after a battery pull.

| Reg | Name | Stock | OTP / notes |
|---|---|---|---|
| 0x20 | CLK32OUT | bit0 = 1, bit1 = 0 (32 kHz out) | 0x02: pin not a clock → Wi-Fi "HT Avail timeout" |
| 0x23 | DCDC_EN | 0x7f | ok |
| 0x24 | LDO_EN | **0xff** | 0x54 (only LDO3/5/7) → blank LCD, dead touch |
| 0x2f | BUCK1 (vdd_logic, GPU) | 0x22 = 1.1375 V | 0x1f = 1.1 V |
| 0x33 | BUCK2 | 0x1f = 1.1 V | — |
| 0x3b | LDO1 | 0x0f = 3.3 V | 0x00 |
| 0x3d | LDO2 (vcc_tp, touch) | 0x0f = 3.3 V | 0x00 |
| 0x45 | LDO6 | 0x02 = 1.0 V | 0x00 = 0.8 V |
| 0x4b | DEVCTRL | write 0x01 = DEV_OFF (power off) | |
| 0xa0 | SUP_STS | bit1 = DC input present (0xbf on DC, 0x8c on battery) | |
| 0xa1 | USB_CTRL | low nibble 0xb = 3 A input limit | 0 = 450 mA |
| 0xa3 | CHRG_CTRL1 | 0x80 = 4.05 V / 1.0 A | 0xb5 = 4.2 V / 2.0 A |

The charger runs on its own once programmed, so charging works without a driver. Only the battery %
reading is missing.

## SYR827 (vdd_cpu)

I2C0 @ 0x40, ID 0x88. VSEL0 = 0xa4 (enabled, 1162.5 mV) at boot, VSEL1 = sleep. Driven in the port by
the `fan53555` driver (`fcs,suspend-voltage-selector = 1`). Up to 1.35 V for the big cluster at 1512 MHz;
the boot hook sets the speed limit (below).

## CPU speed limit

The little cluster (cpu0–3) tops out at 1.2 GHz; the big cluster (cpu4–7) has 1296/1416/1512 MHz as well.
Both share the SYR827 rail, so it runs at whatever the busier cluster needs:

| Limit | cpu0–3 | cpu4–7 | Rail at full speed | Notes |
|---|---|---|---|---|
| 1512 MHz | 1200 MHz | 1512 MHz | 1.35 V | for heatsink/fan mods; see below |
| 1200 MHz | 1200 MHz | 1200 MHz | 1.225 V | fastest sustained on stock cooling; about 40% more CPU heat than 1008 |
| 1008 MHz (default) | 1008 MHz | 1008 MHz | 1.125 V | barely noticeable on a dashboard |
| 816 MHz | 816 MHz | 816 MHz | 1.025 V | coolest; slower boot and app installs |

**Why 1008 is the default.** The stock Android 5.1 firmware allowed 1.2 GHz on the little cluster and
1.5 GHz on the big one, so none of these is beyond what the chip shipped with. But stock throttled on a
temperature reading it could trust, and until 21 Nov 2026 this port's reading was broken (see
[Thermal](#thermal)), so a hot terminal never throttled. With a DTB built after that date throttling
works, but with no heatsink 1008 MHz still runs cooler and is barely slower on a dashboard, so it stays
the default. **1200 and 1512 need a DTB from 21 Nov 2026 or later**, because they rely on throttling.

**1512 on stock cooling** (bench test, case open, 33 °C room): no hangs, but under sustained full load
the 70 °C throttle pulls cpu4–7 back to 1200 MHz or less within 1–2 s. Short single-thread jobs ran 20%
faster than at 1200; ten minutes of all-core load got about 10% more work done, at the same temperature.
With a heatsink or fan it should hold the higher speeds for longer. (Earlier versions dropped these
speeds because 1512 MHz hung the board after 30–70 s of full load on 17 Nov 2026, while the temperature
sensor was broken and nothing throttled.)

The boot hook reads the limit from `/data/citaq/cpu-max-mhz` (`816`, `1008`, `1200` or `1512`; anything
else, or no file, means 1008) and logs what it set to `/data/citaq/cpu.log`.

Set it for every boot (here 1200):

```sh
adb root
adb shell "echo 1200 > /data/citaq/cpu-max-mhz"
```

Apply it now as well, without rebooting:

```sh
adb shell 'for p in /sys/devices/system/cpu/cpufreq/policy*; do echo 1200000 > $p/scaling_max_freq; done'
```

For 1512, cpu0–3 stay at 1200:
`adb shell "echo 1200000 > /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq; echo 1512000 > /sys/devices/system/cpu/cpufreq/policy4/scaling_max_freq"`

Delete the file to go back to the default 1008 MHz. Check with
`adb shell cat /sys/devices/system/cpu/cpufreq/policy0/scaling_max_freq`.

## Thermal

`tsadc@ff280000`, legacy rk3368 driver. Three things it needs on this board:
1. **Its clock.** `sclk_tsadc` comes from `xin32k`. On the PX5, `/xin32k` is a PWM-generated clock; on
   the Citaq the RK818's CLK32KOUT1 feeds the SoC's CLK32K ball directly. Before 21 Nov 2026 the port
   disabled `/xin32k` with the other car-only nodes, which left `sclk_tsadc` an orphan at 0 Hz
   (`/sys/kernel/debug/clk/clk_orphan_summary`). Conversions then never finish in the driver's window and
   it silently keeps returning the last value: readings stuck for hours, occasional garbage spikes to
   119–125 °C, and throttling that never engages. The DTB now declares `/xin32k` as a 32768 Hz
   `fixed-clock`, like the mainline RK3368 boards.
2. **The live CPU voltage.** The driver multiplies the raw code by `tsadc-supply` volts, and with a working
   clock that is correct: the raw code scales as 1/vdd_cpu (code x V about 153 at every speed from 408 to
   1200 MHz with the chip at about 50 °C). So `tsadc-supply` is the SYR827 `vdd_cpu`. Older versions used a
   fixed 1.1625 V reference here, based on readings that turned out to be stale values from the dead clock.
3. **`latency-bound = 0x7fffffff`.** Otherwise it asks the MCU over SCPI for the reading unless a
   low-latency PM QoS request is active, and on this firmware the MCU always answers "25 °C".

Checked on the bench (case open, DS18B20 in thermal putty on the package top):

| Load | Probe on the package | Reported |
|---|---|---|
| Idle, any CPU speed | 47–51 °C | about 52 °C (55 °C at 1200 MHz) |
| 10 min full load, normal governor | up to 59 °C | peak 80 °C, held there by throttling |

At idle it reads within the sensor's ±5 °C spec. Under load it reads 15–20 °C above the top of the
package, which is expected (the die's hot spot is hotter than the package surface, plus some rail droop
under load) and errs on the safe side. Trips: 70/80 °C passive (CPU and GPU cooling), 125 °C critical.
Under full load the big cluster throttles mostly to 408–600 MHz; no critical trip was reached.

In service, back in the case (21–22 Nov 2026, 24–25 °C room, CPU limit 1512, Home Assistant app on screen):

| Period | Probe inside the case | Reported |
|---|---|---|
| Overnight, hourly means | 38–42 °C | 60–66 °C (hourly peaks 75–79 °C) |
| Play Store update, load ~6 | up to 42 °C | peak 80 °C, throttled, back down within the hour |

No freeze in the first 14 hours (or in the month of daily use since, to 23 Dec 2026), no stuck values or spikes, and nothing from the tsadc or thermal code in
`dmesg` after boot. The probe sits in the case air rather than on the chip here, so the gap to the reported
temperature is larger than on the bench.

The raw code moves about 2 codes per 5 °C, so the reported temperature moves in small steps.

## eMMC layout

Rockchip legacy `parameter` layout: offsets in the parameter file are relative to sector **0x2000** (4 MiB).

| What | Where (`/dev/block/mmcblk0`) | Notes |
|---|---|---|
| boot slot | 16 KiB block **3328**, 32 MiB | stock: Rockchip `KRNL`-wrapped ramdisk; port: Android boot image |
| kernel | separate partition | stock kernel, never touched |
| recovery slot | 16 KiB block **5376**, 32 MiB | |
| system | 1.5 GiB | stock 5.1 |
| user (`mmcblk0p16`) | sector 12,443,648 (6076 MiB) to the end, 18,092,032 sectors | |

Android 10 inside p16 (passed to the kernel as `blkdevparts=` from the DTB):

| Partition | Offset (MiB of mmcblk0) | Size |
|---|---|---|
| (stock internal storage, FAT32) | 6076 | 1024 MiB |
| super | 7100 | 3112 MiB |
| metadata | 10212 | 16 MiB |
| misc | 10228 | 4 MiB |
| frp | 10232 | 4 MiB |
| security | 10236 | 4 MiB |
| cache | 10240 | 384 MiB |
| userdata | 10624 | 4286 MiB |

## Bootloader facts

- `U-Boot 2017.02-RK3368-06 (Feb 21 2019)`, `bootcmd=bootrk`, `bootdelay=0`; secure boot off.
- Images are checked with Rockchip's SHA-1 recipe: kernel, size, ramdisk, size, second, size, then
  header bytes 0x20–0x240, stored at 0x240. Each chunk must be a multiple of 4 bytes (the crypto
  engine is fed in words), so pad to 16. See `tools/rkbootimg.py`.
- The kernel is always copied to **0x280000**, so it needs TEXT_OFFSET 0x80000 (kernels ≤ 5.7 as-is).
- The ramdisk goes to 0x05bf0000, and the FDT comes from `rk-kernel.dtb` inside the image's RSCE "second".
- The boot image header cmdline is **ignored**. The DTB's `/chosen/bootargs` is put **in front of** the
  parameter-partition cmdline, so the DTB controls the kernel command line. The cmdline buffer looks
  like 1 KiB.
- Fallback chain: boot/recovery → backup partition → rockusb.
- `adb reboot recovery` sets a one-shot flag in `misc`.
