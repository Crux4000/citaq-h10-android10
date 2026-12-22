# A phone for Home Assistant (calls, texts, contacts)

The terminal's 4G modem can make and take VoLTE calls and send and receive SMS (see [MODEM.md](MODEM.md)), but
Android doesn't know about any of it: the ROM's RIL is data-only. `device/phone/` turns it into a phone you use
from Home Assistant:

- **phoned**, a small Python service on the terminal. It owns the modem's spare AT port (`ttyUSB3`; mobile data's
  RIL keeps `ttyUSB2`), places and answers calls, routes the call audio through the RT5651 (the
  [call-test.sh](MODEM.md#testing-calls) recipe), stores texts, contacts and the call log in SQLite, and talks to
  Home Assistant over MQTT (entities appear by MQTT discovery).
- **`ha/kiosk-phone-card.js`**, a Home Assistant card: keypad, recent calls, text conversations grouped by contact,
  contacts (with import from a phone's `.vcf` export), settings, and full-screen incoming-call and in-call
  screens. It works on the terminal's own screen and on any phone or PC running Home Assistant.

**Status (11 Dec 2026):** working on the reference terminal (Fibocom NL668 + RT5651, ALDI Mobile on Telstra):
calls out and in with audio both ways (kiosk speakers + a 4-pole headset mic on the 3.5 mm jack), SMS both ways
including long multi-part texts and emoji, caller ID, missed calls, contacts. Untested anywhere else, so please
report how it goes on your hardware and carrier in an issue.

## What you need

- The Android 10 port with the boot hook, including section `2d` (48 kHz audio, see
  [MODEM.md](MODEM.md#3-androids-sound-runs-at-48-khz-boot-hook-section-2d)). Without it Android's own sound stops
  working after the first call until a reboot.
- An **RT5651** terminal (ES8316 terminals can't do call audio, see [MODEM.md](MODEM.md#2-the-audio-path)) with the
  **Fibocom NL668**, a SIM with voice and SMS, and the modem's **IMS context set up once**
  ([MODEM.md](MODEM.md#1-volte-ims-on-the-modem)). Run `device/modem/call-test.sh` first: if it rings your phone
  and you hear each other, the phone will work.
- Home Assistant with an MQTT broker (the Mosquitto broker app is the usual one) and the MQTT integration. phoned
  logs in with an MQTT user; a normal (non-admin) Home Assistant user works, because the Mosquitto app accepts
  Home Assistant logins.
- Internet on the terminal for the first install (it downloads Termux's Python packages), and about 900 MB free
  in `/data` (Termux with Python is most of it). `adb shell df -h /data`.
- adb over the network to the terminal (the boot hook turns it on, port 5555), from a Windows, Linux or macOS PC.

## Installing

From this repo's `device/phone/` folder. **Windows** (PowerShell):

```powershell
powershell -ExecutionPolicy Bypass -File .\Install-KioskPhone.ps1 -Kiosk <terminal-ip> -MqttHost <home-assistant-ip>
```

**Linux / macOS:**

```sh
./install-from-pc.sh <terminal-ip> <home-assistant-ip>
```

It asks for the MQTT username and password once (they're kept on the terminal in
`/data/citaq/phone/config.json`, readable by root only; `-NewLogin` / `NEW_LOGIN=1` asks again), then:

1. installs **Termux** from its GitHub releases if it isn't there (Android's "verify apps over adb" check rejects
   it, so `install-apk.sh` turns that check off for the install only and puts it back), opens it once so it
   unpacks, and installs `python` and `paho-mqtt` inside it;
2. copies phoned to `/data/citaq/phone/` and its start-up script to `/data/citaq/addons/phone.sh`;
3. adds a section `4d) Add-ons` to the boot hook (`/data/citaq/ilits`) that runs every `/data/citaq/addons/*.sh`
   once Android has booted. It keeps a backup of the hook (`ilits.bak-<date>`), checks the edited hook's syntax,
   and leaves the hook alone if anything looks wrong;
4. starts phoned and shows its status.

Run it again any time to update; contacts, texts and the call log are kept. `-CleanTestFiles` /
`CLEAN_TEST_FILES=1` also deletes the WAV recordings `call-test.sh` leaves in `/data/local/tmp`.

Then in Home Assistant, **Settings > Devices & services > MQTT** lists a **Kiosk Phone** device.

### The card

1. Copy `ha/kiosk-phone-card.js` to `/config/www/kiosk-phone-card.js` (the File editor or Studio Code Server app).
2. **Settings > Dashboards > ⋮ > Resources > Add resource**: URL `/local/kiosk-phone-card.js?v=1`, type
   *JavaScript module*. (Bump `?v=` after updating the file, or the app keeps the old copy.)
3. Add a dashboard (for example "Phone") with one **Panel** view holding the card:

   ```yaml
   type: custom:kiosk-phone-card
   full_height: true
   ```

Commands from the card go through the entity `notify.kiosk_phone_command`, which works for non-admin users like a
kiosk's own login (`mqtt.publish`, the obvious alternative, is admin-only and fails with "Unauthorized").

## In Home Assistant

| Entity | What |
|---|---|
| `sensor.kiosk_phone_call` | `idle`, `connecting`, `dialing`, `alerting`, `ringing`, `active`; attributes `number`, `name`, `dir`, `answered`, `muted` |
| `event.kiosk_phone_event` | `incoming_call`, `missed_call`, `call_answered`, `call_ended`, `call_failed`, `sms_received`, `sms_sent`, `sms_failed`, `modem_online`, `modem_offline`, `contacts_imported`, `error` (with `number`, `name`, `text`, ... as event data) |
| `sensor.kiosk_phone_signal` | dBm; attributes operator, technology, registration, SIM state |
| `sensor.kiosk_phone_unread_texts`, `sensor.kiosk_phone_missed_calls` | counters for badges and notifications |
| `binary_sensor.kiosk_phone_modem` | modem connected (it goes off for ~17 s when the modem restarts) |
| `select.kiosk_phone_call_voice`, `select.kiosk_phone_call_audio`, `number.kiosk_phone_call_volume` (1-7), `number.kiosk_phone_mic_boost` (0-8) | settings (the card's Settings tab) |
| `button.kiosk_phone_answer`, `button.kiosk_phone_hang_up` | for automations and voice assistants |
| `sensor.kiosk_phone_threads`, `_contacts`, `_calls`, `_view` | data for the card (attributes) |

**Sending commands** from scripts and automations: `notify.send_message` to `notify.kiosk_phone_command`, with a
JSON message that names an `action`:

```yaml
action: notify.send_message
target:
  entity_id: notify.kiosk_phone_command
data:
  message: '{"action": "sms", "number": "0400000000", "text": "The washing is done"}'
```

Actions: `dial {number}`, `answer`, `hangup`, `dtmf {digits}`, `mute {on}`, `sms {number, text}`,
`contact_save {id?, name, number, label, fav}`, `contact_delete {id}`, `import_vcf {vcf}`, `calls_seen`,
`clear_calls`, `refresh`. Australian numbers can be written either way (`0400 000 000` or `+61400000000`).

**Ideas for automations:** the terminal has no ringtone of its own, so make one from `incoming_call` (a TTS
announcement with the caller's `name`, or a sound on a speaker); pop the card up full screen on the terminal when
it rings, for example with browser_mod:

```yaml
triggers:
  - trigger: event.received
    target: {entity_id: event.kiosk_phone_event}
    options: {event_type: [incoming_call]}
actions:
  - action: browser_mod.popup
    data:
      browser_id: kiosk            # your terminal's browser_mod id
      tag: phone
      initial_style: fullscreen
      content: {type: custom:kiosk-phone-card, full_height: true}
```

and close it again (`browser_mod.close_popup` with the same `tag`) on `call_ended` / `missed_call`.

## Good to know

- **Echo:** there's no echo cancelling. With a mic near the speakers the caller hears themselves; plugging into
  the 3.5 mm jack mutes the speakers (it's a 4-pole CTIA headset jack: a 3-pole mic-only plug won't work, use a
  4-pole plug or a TRRS adaptor). *Call audio: Kiosk speaker only* sends nothing down the line (listen-only).
- **Carrier voicemail** picks up unanswered calls after about 25 s, and some carriers then send a "you missed a
  call" text.
- **Modem restarts:** the NL668 drops out now and then, around 40 times a day on the reference terminal, with
  mobile data on or off (see [MODEM.md](MODEM.md#mobile-data)). A call or text arriving in those ~18 s can be lost, so
  don't rely on this as your only phone. phoned reconnects by itself.
- **Not built yet** (selectable but they fall back to the normal behaviour, and the call screen says so):
  the *Assistant* call voices and other call-audio routes. A voicemail is planned too.

## Troubleshooting

```sh
adb shell "su 0 sh /data/citaq/addons/phone.sh status"     # running? last log lines
adb shell "su 0 tail -50 /data/citaq/phone/phoned.log"      # calls, texts, modem
adb shell "su 0 tail /data/citaq/phone/audio.log"           # call audio set up / put back
adb shell "su 0 sh /data/citaq/addons/phone.sh restart"
```

`touch /data/citaq/phone/disabled` keeps it from starting at boot. To remove it completely: `phone.sh stop`,
delete `/data/citaq/phone` and `/data/citaq/addons/phone.sh`, and optionally uninstall Termux.

phoned allows only one copy of itself (a lock in `/data/citaq/phone/`); `phone.sh status` warns if it ever finds
more than one.

**Tests** (on a Linux PC, no terminal needed): `device/phone/tests/run_scenarios.py` runs phoned against a pretend
modem and a real Mosquitto broker through calls in and out, texts (long, emoji, alphanumeric senders), contacts,
settings and modem drop-outs. Needs `mosquitto` and `pip install 'paho-mqtt>=2,<3'`.
