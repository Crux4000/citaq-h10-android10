#!/usr/bin/env python3
"""phoned - the kiosk's phone daemon (Citaq H10-3 + Fibocom NL668), for Home Assistant over MQTT.

Owns the modem's spare AT port (ttyUSB3; the RIL keeps ttyUSB2 for mobile data) and the call audio.
Calls, texts (PDU mode, long texts and emoji), contacts and the call log live in SQLite here; Home
Assistant gets entities by MQTT discovery and sends commands to kiosk_phone/cmd/<action>.

    python3 phoned.py [config.json]

Setup and the full list of entities, events and commands: docs/PHONE.md in this repo.
"""
import asyncio
import json
import os
import signal
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "vendor"))        # optional bundled paho-mqtt; otherwise pip's copy

from atmodem import Modem, ATError, ModemLost          # noqa: E402
from store import Store, norm_number                    # noqa: E402
import sms_pdu                                          # noqa: E402

VERSION = "0.1.4"
VOICE_OPTIONS = ["My voice", "Assistant (text to speech)", "Assistant (live voice)"]   # the last two: planned
AUDIO_OPTIONS = ["Kiosk speaker + 3.5mm mic", "Kiosk speaker only", "Echo Dot"]
CALL_STATES = {0: "active", 1: "held", 2: "dialing", 3: "alerting", 4: "ringing", 5: "waiting"}
EVENT_TYPES = ["incoming_call", "missed_call", "call_answered", "call_ended", "call_failed",
               "sms_received", "sms_sent", "sms_failed", "modem_online", "modem_offline", "contacts_imported", "error"]

DEFAULTS = {
    "at_port": "/dev/ttyUSB3",
    "db": "/data/citaq/phone/phone.db",
    "log": "/data/citaq/phone/phoned.log",
    "audio_script": "/data/citaq/phone/call-audio.sh",
    "dry_audio": False,
    "mqtt": {"host": "homeassistant.local", "port": 1883, "user": "", "password": "",
             "base": "kiosk_phone", "discovery": "homeassistant"},
    "idle_poll": 1.5,
    "call_poll": 2.0,
    "sms_poll": 20,
    "signal_poll": 60,
    "attr_limit": 14000,
}


# ====================================================================== logging
class Log:
    def __init__(self, path):
        self.path = path

    def __call__(self, msg):
        line = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
        print(line, flush=True)
        if not self.path:
            return
        try:
            if os.path.exists(self.path) and os.path.getsize(self.path) > 1_000_000:
                os.replace(self.path, self.path + ".1")
            with open(self.path, "a") as f:
                f.write(line + "\n")
        except OSError:
            pass


def jdump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def fit(items, limit, wrap):
    """Drop items from the end until wrap(items) serialises under limit bytes."""
    items = list(items)
    while items and len(jdump(wrap(items)).encode()) > limit:
        items = items[:max(0, int(len(items) * 0.9))]
    return wrap(items)


# ====================================================================== MQTT / Home Assistant
class HaLink:
    """paho-mqtt in its own thread; commands are handed to the asyncio loop."""

    def __init__(self, cfg, loop, on_command, log):
        import paho.mqtt.client as mqtt
        self.mqtt = mqtt
        self.cfg = cfg
        self.base = cfg["base"]
        self.disc = cfg["discovery"]
        self.loop = loop
        self.on_command = on_command
        self.log = log
        self.connected = False
        self.on_connected = None
        cid = "kiosk-phoned"
        try:
            self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)
        except AttributeError:                       # paho 1.x
            self.c = mqtt.Client(client_id=cid)
        if cfg.get("user"):
            self.c.username_pw_set(cfg["user"], cfg.get("password") or None)
        self.c.will_set(self.t("status"), "offline", qos=1, retain=True)
        self.c.reconnect_delay_set(1, 30)
        self.c.on_connect = self._on_connect
        self.c.on_disconnect = self._on_disconnect
        self.c.on_message = self._on_message

    def t(self, suffix):
        return "%s/%s" % (self.base, suffix)

    def start(self):
        self.c.connect_async(self.cfg["host"], int(self.cfg.get("port", 1883)), keepalive=30)
        self.c.loop_start()

    def stop(self):
        try:
            self.c.publish(self.t("status"), "offline", qos=1, retain=True).wait_for_publish(2)
        except Exception:
            pass
        self.c.loop_stop()
        self.c.disconnect()

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        ok = (rc == 0) if isinstance(rc, int) else not getattr(rc, "is_failure", False)
        if not ok:
            self.log("MQTT connect refused: %s" % rc)
            return
        self.connected = True
        self.log("MQTT connected to %s" % self.cfg["host"])
        client.subscribe(self.t("cmd/#"), qos=1)
        client.subscribe("%s/status" % self.disc, qos=1)
        client.publish(self.t("status"), "online", qos=1, retain=True)
        if self.on_connected:
            self.loop.call_soon_threadsafe(self.on_connected)

    def _on_disconnect(self, client, userdata, *args):
        self.connected = False
        self.log("MQTT disconnected")

    def _on_message(self, client, userdata, msg):
        if msg.retain and msg.topic.startswith(self.t("cmd/")):
            return                                   # never act on a stale retained command
        try:
            payload = msg.payload.decode("utf-8")
        except UnicodeDecodeError:
            return
        if msg.topic == "%s/status" % self.disc:
            if payload == "online" and self.on_connected:
                self.loop.call_soon_threadsafe(self.on_connected)
            return
        action = msg.topic[len(self.t("cmd/")):]
        self.loop.call_soon_threadsafe(self.on_command, action, payload)

    def pub(self, suffix, payload, retain=True):
        if not isinstance(payload, str):
            payload = jdump(payload)
        self.c.publish(self.t(suffix), payload, qos=0, retain=retain)

    # ---------------------------------------------------------------- discovery
    def discovery(self):
        dev = {"identifiers": ["kiosk_phone"], "name": "Kiosk Phone", "manufacturer": "citaq-h10-android10",
               "model": "Citaq H10-3 phone (Fibocom NL668)", "sw_version": VERSION}
        avail = {"availability_topic": self.t("status")}

        def ent(component, obj, cfg):
            c = {"unique_id": "kiosk_phone_" + obj, "device": dev, **avail, **cfg}
            self.c.publish("%s/%s/kiosk_phone/%s/config" % (self.disc, component, obj), jdump(c), qos=1, retain=True)

        def data_sensor(obj, name, icon):
            ent("sensor", obj, {"name": name, "icon": icon, "state_topic": self.t("state/" + obj),
                                "value_template": "{{ value_json.count }}",
                                "json_attributes_topic": self.t("state/" + obj),
                                "entity_category": "diagnostic"})

        ent("binary_sensor", "modem", {"name": "Modem", "device_class": "connectivity",
                                        "state_topic": self.t("state/modem"), "entity_category": "diagnostic"})
        ent("sensor", "call", {"name": "Call", "icon": "mdi:phone", "state_topic": self.t("state/call"),
                               "value_template": "{{ value_json.state }}",
                               "json_attributes_topic": self.t("state/call")})
        ent("sensor", "signal", {"name": "Signal", "device_class": "signal_strength", "unit_of_measurement": "dBm",
                                 "state_class": "measurement", "state_topic": self.t("state/signal"),
                                 "value_template": "{{ value_json.dbm }}",
                                 "json_attributes_topic": self.t("state/signal")})
        ent("sensor", "unread", {"name": "Unread texts", "icon": "mdi:message-badge",
                                 "state_topic": self.t("state/unread"), "state_class": "measurement"})
        ent("sensor", "missed", {"name": "Missed calls", "icon": "mdi:phone-missed",
                                 "state_topic": self.t("state/missed"), "state_class": "measurement"})
        data_sensor("threads", "Threads", "mdi:forum")
        data_sensor("contacts", "Contacts", "mdi:contacts")
        data_sensor("calls", "Calls", "mdi:phone-log")
        data_sensor("view", "View", "mdi:message-text")
        ent("event", "event", {"name": "Event", "state_topic": self.t("event"), "event_types": EVENT_TYPES,
                               "icon": "mdi:phone-message"})
        ent("select", "call_voice", {"name": "Call voice", "icon": "mdi:account-voice", "options": VOICE_OPTIONS,
                                     "command_topic": self.t("cmd/set_voice"), "state_topic": self.t("state/settings"),
                                     "value_template": "{{ value_json.voice }}"})
        ent("select", "call_audio", {"name": "Call audio", "icon": "mdi:speaker-message", "options": AUDIO_OPTIONS,
                                     "command_topic": self.t("cmd/set_audio"), "state_topic": self.t("state/settings"),
                                     "value_template": "{{ value_json.audio }}"})
        ent("number", "call_volume", {"name": "Call volume", "icon": "mdi:volume-high", "min": 1, "max": 7, "step": 1,
                                      "mode": "slider", "command_topic": self.t("cmd/set_call_volume"),
                                      "state_topic": self.t("state/settings"),
                                      "value_template": "{{ value_json.call_volume }}"})
        ent("number", "mic_boost", {"name": "Mic boost", "icon": "mdi:microphone-plus", "min": 0, "max": 8, "step": 1,
                                    "mode": "slider", "command_topic": self.t("cmd/set_mic_boost"),
                                    "state_topic": self.t("state/settings"), "entity_category": "config",
                                    "value_template": "{{ value_json.mic_boost }}"})
        # Commands from the card go through this notify entity: notify.send_message works for non-admin users
        # (the kiosk's HA login), mqtt.publish is admin-only. The message is JSON: {"action": "dial", "number": ...}
        ent("notify", "command", {"name": "Command", "icon": "mdi:console-line", "command_topic": self.t("cmd/json")})
        ent("button", "answer", {"name": "Answer", "icon": "mdi:phone", "command_topic": self.t("cmd/answer")})
        ent("button", "hang_up", {"name": "Hang up", "icon": "mdi:phone-hangup", "command_topic": self.t("cmd/hangup")})


# ====================================================================== audio
class Audio:
    def __init__(self, script, dry, log):
        self.script = script
        self.dry = dry
        self.log = log
        self.lock = asyncio.Lock()
        self.is_up = False
        self.history = []                      # for the tests

    async def _run(self, *args):
        self.history.append(args)
        if self.dry:
            await asyncio.sleep(0.05)
            return 0, "dry run"
        # No pipes: the script starts long-running background players, and a pipe they inherit would never
        # close. The script writes its own log (/data/citaq/phone/audio.log); we only need its exit code.
        sh = "/system/bin/sh" if os.path.exists("/system/bin/sh") else "sh"
        p = await asyncio.create_subprocess_exec(sh, self.script, *args, stdin=asyncio.subprocess.DEVNULL,
                                                 stdout=asyncio.subprocess.DEVNULL,
                                                 stderr=asyncio.subprocess.DEVNULL, start_new_session=True)
        try:
            await asyncio.wait_for(p.wait(), 45)
        except asyncio.TimeoutError:
            try:
                p.kill()
            except ProcessLookupError:
                pass
            return -1, "timed out after 45 s"
        return p.returncode, "see audio.log"

    async def up(self, mode, mic_boost):
        async with self.lock:
            if self.is_up:
                return True
            os.environ["MICBOOST"] = str(mic_boost)
            rc, out = await self._run("up", mode)
            self.log("audio up (%s): rc=%s %s" % (mode, rc, out))
            self.is_up = rc == 0
            return self.is_up

    async def down(self):
        async with self.lock:
            if not self.is_up and not os.path.exists("/data/citaq/phone/run/saved"):
                return
            rc, out = await self._run("down")
            self.log("audio down: rc=%s %s" % (rc, out))
            self.is_up = False


# ====================================================================== the phone
class Phone:
    def __init__(self, cfg):
        self.cfg = cfg
        self.log = Log(cfg.get("log"))
        self.store = Store(cfg["db"])
        self.modem = Modem(cfg["at_port"], self._urc, self.log)
        self.audio = Audio(cfg["audio_script"], cfg.get("dry_audio"), self.log)
        self.ha = None
        self.call = None
        self.signal = {"dbm": None, "csq": None, "operator": "", "reg": "", "sim": ""}
        self.view_number = None
        self.view_seq = 0
        self.kick = None
        self.sms_due = 0
        self.timeouts = 0
        self._remote_end = False
        self._clcc_last = ""
        self.tasks = set()

    # ---------------------------------------------------------------- settings
    def setting(self, key):
        d = {"voice": VOICE_OPTIONS[0], "audio": AUDIO_OPTIONS[0], "call_volume": "7", "mic_boost": "2"}
        v = self.store.get(key, d[key])
        if (key == "voice" and v not in VOICE_OPTIONS) or (key == "audio" and v not in AUDIO_OPTIONS):
            v = d[key]                                   # an option renamed in a newer version
        return v

    # ---------------------------------------------------------------- publishing
    def pub(self, suffix, payload, retain=True):
        if self.ha:
            self.ha.pub(suffix, payload, retain)

    def event(self, etype, **data):
        self.log("event %s %s" % (etype, data))
        self.pub("event", {"event_type": etype, **data}, retain=False)

    def pub_call(self):
        c = self.call
        if not c:
            self.pub("state/call", {"state": "idle"})
            return
        note = ""
        if self.setting("voice") != "My voice":
            note = "%s isn't built yet - using my voice" % self.setting("voice")
        if self.setting("audio") == "Echo Dot":
            note = (note + "; " if note else "") + "Echo Dot call audio isn't built yet - using the kiosk"
        self.pub("state/call", {"state": c["state"], "number": c["number"], "name": c["name"], "dir": c["dir"],
                                "started": c["started"], "answered": c.get("answered"), "muted": c.get("muted", False),
                                "note": note})

    def pub_threads(self):
        items = [{"n": t["number"], "name": self.store.name_for(t["number"]), "p": t["body"][:60], "ts": t["ts"],
                  "u": t["unread"], "d": t["dir"], "s": t["status"]} for t in self.store.threads()]
        lim = self.cfg["attr_limit"]
        self.pub("state/threads", fit(items, lim, lambda it: {"count": len(it), "threads": it}))
        self.pub("state/unread", str(self.store.unread_count()))

    def pub_contacts(self):
        items = [[c["id"], c["name"], c["number"], c["label"], c["fav"]] for c in self.store.contacts()]
        total = len(items)
        self.pub("state/contacts", fit(items, self.cfg["attr_limit"],
                                       lambda it: {"count": len(it), "total": total, "contacts": it}))

    def pub_calls(self):
        items = [{"n": c["number"], "name": self.store.name_for(c["number"]), "d": c["dir"], "s": c["status"],
                  "ts": c["ts"], "dur": c["dur"]} for c in self.store.calls()]
        missed = self.store.missed_unseen()
        self.pub("state/calls", fit(items, self.cfg["attr_limit"],
                                    lambda it: {"count": len(it), "missed": missed, "calls": it}))
        self.pub("state/missed", str(missed))

    def pub_view(self):
        if not self.view_number:
            self.pub("state/view", {"count": 0, "seq": self.view_seq, "number": "", "messages": []})
            return
        self.view_seq += 1
        n = self.view_number
        msgs = [{"id": m["id"], "d": m["dir"], "b": m["body"], "ts": m["ts"], "s": m["status"]}
                for m in self.store.thread(n)]
        seq = self.view_seq

        def wrap(it):
            return {"count": len(it), "seq": seq, "number": n, "name": self.store.name_for(n), "messages": it}
        while msgs and len(jdump(wrap(msgs)).encode()) > self.cfg["attr_limit"]:
            msgs = msgs[1:]                          # drop the oldest
        self.pub("state/view", wrap(msgs))

    def pub_settings(self):
        self.pub("state/settings", {"voice": self.setting("voice"), "audio": self.setting("audio"),
                                    "call_volume": int(self.setting("call_volume")),
                                    "mic_boost": int(self.setting("mic_boost"))})

    def pub_signal(self):
        self.pub("state/signal", self.signal)

    def publish_all(self):
        if not self.ha:
            return
        self.ha.discovery()
        self.pub("state/modem", "ON" if self.modem.online else "OFF")
        self.pub_call()
        self.pub_signal()
        self.pub_settings()
        self.pub_threads()
        self.pub_contacts()
        self.pub_calls()
        self.pub_view()

    # ---------------------------------------------------------------- helpers
    def spawn(self, coro):
        t = asyncio.ensure_future(coro)
        self.tasks.add(t)
        t.add_done_callback(self._task_done)
        return t

    def _task_done(self, t):
        self.tasks.discard(t)
        if not t.cancelled() and t.exception():
            e = t.exception()
            self.log("task failed: %s" % "".join(traceback.format_exception(type(e), e, e.__traceback__)))

    def wake(self):
        if self.kick:
            self.kick.set()

    async def at(self, cmd, timeout=5.0, expect=None):
        try:
            r = await self.modem.cmd(cmd, timeout, expect)
            self.timeouts = 0
            return r
        except TimeoutError:
            self.timeouts += 1
            self.log("timeout: %s (%d in a row)" % (cmd, self.timeouts))
            if self.timeouts >= 3:
                self.log("modem stopped answering - reopening the port")
                self.modem.close()
            raise

    def _urc(self, line):
        self.log("urc: %s" % line)
        if line.startswith(("NO CARRIER", "BUSY", "NO ANSWER")):
            self._remote_end = True                      # the network ended the call
            self.wake()
        elif line.startswith(("RING", "+CRING", "+CLIP", "+CCWA")):
            self.wake()
        elif line.startswith(("+CMTI", "+CMT", "+CDSI")):
            self.sms_due = 0
            self.wake()

    # ---------------------------------------------------------------- modem life cycle
    async def modem_loop(self):
        while True:
            try:
                await self.modem.open()
            except (ModemLost, OSError) as e:
                now = time.monotonic()
                if now - getattr(self, "_last_absent_log", 0) > 300:
                    self._last_absent_log = now
                    self.log("modem port not available (%s), retrying every 3 s" % e)
                    self.pub("state/modem", "OFF")
                await asyncio.sleep(3)
                continue
            try:
                devnum = open("/sys/bus/usb/devices/1-1.1/devnum").read().strip()
            except OSError:
                devnum = "?"
            self.log("opened %s (modem USB devnum %s - it goes up by one on every modem reset)" % (self.cfg["at_port"], devnum))
            try:
                await self.init_modem()
                self.pub("state/modem", "ON")
                self.event("modem_online")
                poll = self.spawn(self.poll_loop())
                lost = asyncio.ensure_future(self.modem.wait_lost())
                await asyncio.wait([poll, lost], return_when=asyncio.FIRST_COMPLETED)
                poll.cancel()
                lost.cancel()
            except (ModemLost, ATError, TimeoutError) as e:
                self.log("modem error: %s" % e)
            except Exception as e:
                self.log("modem loop crashed: %s\n%s" % (e, traceback.format_exc()))
            self.modem.close()
            self.pub("state/modem", "OFF")
            self.event("modem_offline")
            if self.call:
                await self.end_call(dropped=True)
            await asyncio.sleep(5)

    async def init_modem(self):
        for c in ("ATE0", "AT+CMEE=2"):
            try:
                await self.at(c)
            except ATError:
                pass
        try:
            sim = await self.at("AT+CPIN?", expect="+CPIN:")
            self.signal["sim"] = sim[0].split(":", 1)[1].strip() if sim else ""
        except ATError as e:
            self.signal["sim"] = str(e)
        for c in ("AT+CMGF=0", "AT+CLIP=1", "AT+CRC=1", "AT+CNMI=2,1,0,0,0", "AT+COPS=3,0"):
            try:
                await self.at(c)
            except ATError as e:
                self.log("%s: %s" % (c, e))
        self.sms_due = 0
        await self.poll_signal()

    async def poll_loop(self):
        self.kick = asyncio.Event()
        next_signal = time.monotonic() + self.cfg["signal_poll"]
        next_house = 0
        while self.modem.online:
            try:
                await self.poll_calls()
                now = time.monotonic()
                if not self.call and now >= self.sms_due:
                    self.sms_due = now + self.cfg["sms_poll"]
                    await self.poll_sms()
                if not self.call and now >= next_signal:
                    next_signal = now + self.cfg["signal_poll"]
                    await self.poll_signal()
                if now >= next_house:
                    next_house = now + 600
                    for sender, text, ts in self.store.stale_fragments(int(time.time()) - 86400):
                        await self.deliver_text(sender, text, ts)
            except (ATError, TimeoutError) as e:
                self.log("poll: %s" % e)
            except ModemLost:
                return
            self.kick.clear()
            try:
                await asyncio.wait_for(self.kick.wait(),
                                       self.cfg["call_poll"] if self.call else self.cfg["idle_poll"])
            except asyncio.TimeoutError:
                pass

    # ---------------------------------------------------------------- calls
    async def poll_calls(self):
        lines = await self.at("AT+CLCC", expect="+CLCC:")
        voice = []
        for ln in lines:
            if not ln.startswith("+CLCC:"):
                continue
            f = [x.strip() for x in ln.split(":", 1)[1].split(",")]
            if len(f) < 5 or f[3] != "0":                # mode 0 = voice (others are the data/IMS sessions)
                continue
            num = f[5].strip('"') if len(f) > 5 else ""
            voice.append({"idx": f[0], "dir": "in" if f[1] == "1" else "out",
                          "state": CALL_STATES.get(int(f[2]), f[2]), "number": num})
        now = time.time()
        c = self.call
        sig = ";".join("%s,%s,%s" % (v["idx"], v["dir"], v["state"]) for v in voice)
        if sig != getattr(self, "_clcc_last", ""):
            self.log("CLCC voice: %s" % (sig or "none"))
            self._clcc_last = sig
        if not voice:
            if c and c.get("pending"):
                return                                   # still setting up audio / ATD not sent yet
            if c and c["dir"] == "out" and not c.get("seen") and not self._remote_end:
                # VoLTE: the modem can take 15+ s after ATD before it lists the call (11 Dec 2026: 14 s).
                # Only give up when the network says so (NO CARRIER/BUSY/...) or after 60 s.
                if now - c.get("dialled_at", now) < 60:
                    return
            if c:
                await self.end_call()
            return
        v = voice[0]
        if c:
            c["seen"] = True
        if not c:
            num = norm_number(v["number"])
            c = self.call = {"dir": v["dir"], "number": num, "name": self.store.name_for(num),
                             "state": v["state"], "started": int(now), "answered": None}
            self.log("call %s %s %s" % (v["dir"], num, v["state"]))
            if v["dir"] == "in":
                self.event("incoming_call", number=num, name=c["name"])
            self.pub_call()
            return
        if c.get("answering") and v["state"] == "ringing":
            return                                       # keep showing "connecting" while we answer
        if v["number"] and not c["number"]:
            c["number"] = norm_number(v["number"])
            c["name"] = self.store.name_for(c["number"])
        if v["state"] != c["state"]:
            c["state"] = v["state"]
            if v["state"] == "active" and not c["answered"]:
                c["answered"] = int(now)
                c.pop("answering", None)
                self.event("call_answered", number=c["number"], name=c["name"], dir=c["dir"])
            self.pub_call()

    async def end_call(self, dropped=False):
        c, self.call = self.call, None
        self._remote_end = False
        if not c:
            return
        now = int(time.time())
        dur = now - c["answered"] if c.get("answered") else 0
        if c.get("cancelled"):
            status = "cancelled"
        elif c["dir"] == "in":
            status = "answered" if c.get("answered") else ("rejected" if c.get("rejected") else "missed")
        else:
            status = "answered" if c.get("answered") else "no answer"
        if c.get("number") or status != "cancelled":
            self.store.add_call(c["number"], c["dir"], status, c["started"], dur)
        self.log("call ended: %s %s %s %ss%s" % (c["dir"], c["number"], status, dur, " (modem dropped)" if dropped else ""))
        if status == "missed":
            self.event("missed_call", number=c["number"], name=c["name"])
        else:
            self.event("call_ended", number=c["number"], name=c["name"], dir=c["dir"], status=status, duration=dur)
        self.pub_call()
        self.pub_calls()
        self.spawn(self.audio.down())

    def audio_mode(self):
        return "speaker" if self.setting("audio") == "Kiosk speaker only" else "mic"

    async def prepare_call_audio(self):
        try:
            await self.at("AT+CLVL=%d" % int(self.setting("call_volume")))
        except (ATError, TimeoutError) as e:
            self.log("CLVL: %s" % e)
        return await self.audio.up(self.audio_mode(), self.setting("mic_boost"))

    async def cmd_dial(self, p):
        number = norm_number(p.get("number") or p.get("value"))
        if not number or not any(ch.isdigit() for ch in number):
            raise ValueError("no number to dial")
        if self.call:
            raise ValueError("already in a call")
        if not self.modem.online:
            raise ValueError("modem is offline")
        c = self.call = {"dir": "out", "number": number, "name": self.store.name_for(number), "state": "connecting",
                         "started": int(time.time()), "answered": None, "pending": True}
        self.pub_call()
        ok = await self.prepare_call_audio()
        if self.call is not c:                            # hung up while the audio was being set up
            await self.audio.down()
            return
        if not ok:
            self.log("audio setup failed - dialling anyway")
        try:
            self.log("dialling %s" % number)
            self._remote_end = False
            c["dialled_at"] = time.time()
            await self.at("ATD%s;" % number, timeout=30)
            c.pop("pending", None)
            c["state"] = "dialing"
            self.pub_call()
        except (ATError, TimeoutError, ModemLost) as e:
            c.pop("pending", None)
            self.call = None
            self.event("call_failed", number=number, error=str(e))
            self.store.add_call(number, "out", "failed", c["started"], 0)
            self.pub_call()
            self.pub_calls()
            await self.audio.down()
        self.wake()

    async def cmd_answer(self, p):
        c = self.call
        if not c or c["dir"] != "in" or c["state"] not in ("ringing", "waiting"):
            raise ValueError("nothing ringing")
        c["answering"] = True
        c["state"] = "connecting"
        self.pub_call()
        await self.prepare_call_audio()
        if self.call is not c:
            await self.audio.down()
            return
        try:
            await self.at("ATA", timeout=15)
        except (ATError, TimeoutError) as e:
            c.pop("answering", None)
            self.event("call_failed", number=c["number"], error=str(e))
        self.wake()

    async def cmd_hangup(self, p):
        c = self.call
        if not c:
            await self.audio.down()                      # belt and braces
            return
        if c.get("pending") and c["dir"] == "out":
            c["cancelled"] = True
            self.call = None
            self.pub_call()
            return
        if c["dir"] == "in" and not c.get("answered"):
            c["rejected"] = True
        c["grace_until"] = 0
        for cmd in ("ATH", "AT+CHUP"):
            try:
                await self.at(cmd, timeout=10)
                break
            except (ATError, TimeoutError) as e:
                self.log("%s: %s" % (cmd, e))
        self.wake()

    async def cmd_dtmf(self, p):
        digits = str(p.get("digits") or p.get("value") or "")
        for d in digits:
            if d in "0123456789*#ABCD":
                await self.at("AT+VTS=%s" % d, timeout=5)

    async def cmd_mute(self, p):
        if not self.call:
            return
        on = str(p.get("on", p.get("value", "1"))).lower() in ("1", "true", "on")
        await self.at("AT+CMUT=%d" % (1 if on else 0))      # EXPERIMENTAL: untested mid-call
        self.call["muted"] = on
        self.pub_call()

    # ---------------------------------------------------------------- SMS
    async def poll_sms(self):
        await self.at("AT+CMGF=0")
        got = False
        for mem in ("ME", "SM"):
            try:
                await self.at('AT+CPMS="%s"' % mem, expect="+CPMS:")
                lines = await self.at("AT+CMGL=4", timeout=20, expect="+CMGL:")
            except ATError:
                continue
            i = 0
            while i < len(lines):
                if lines[i].startswith("+CMGL:") and i + 1 < len(lines) and not lines[i + 1].startswith("+"):
                    idx = lines[i].split(":", 1)[1].split(",")[0].strip()
                    await self.handle_pdu(lines[i + 1])
                    await self.at("AT+CMGD=%s" % idx)          # only after it's safely in the database
                    got = True
                    i += 2
                else:
                    i += 1
        try:
            await self.at('AT+CPMS="ME"', expect="+CPMS:")
        except ATError:
            pass
        if got:
            self.pub_threads()
            if self.view_number:
                self.pub_view()

    async def handle_pdu(self, pdu):
        try:
            d = sms_pdu.decode_pdu(pdu)
        except Exception as e:
            self.log("undecodable PDU %s: %s" % (pdu, e))
            self.store.add_message("unknown", "in", "[a text that couldn't be decoded: %s]" % pdu[:200])
            return
        if d["type"] != "deliver":
            self.log("dropping %s PDU" % d["type"])
            return
        ts = d["ts"] if d["ts"] and abs(d["ts"] - time.time()) < 400 * 86400 else int(time.time())
        if d["concat"]:
            ref, total, seq = d["concat"]
            done = self.store.add_fragment(norm_number(d["sender"]), ref, total, seq, d["text"], ts)
            if done:
                await self.deliver_text(d["sender"], done[0], done[1])
            return
        await self.deliver_text(d["sender"], d["text"], ts)

    async def deliver_text(self, sender, text, ts):
        n = norm_number(sender)
        self.store.add_message(n, "in", text, ts)
        self.event("sms_received", number=n, name=self.store.name_for(n), text=text[:500])

    async def cmd_sms(self, p):
        number = norm_number(p.get("number"))
        text = str(p.get("text") or p.get("message") or "")
        if not number or not text:
            raise ValueError("sms needs a number and text")
        mid = self.store.add_message(number, "out", text, status="sending")
        self.pub_threads()
        if self.view_number == number:
            self.pub_view()
        try:
            await self.at("AT+CMGF=0")
            refs = []
            for hexpdu, length in sms_pdu.encode_submit(number, text):
                r = await self.modem.cmd_payload("AT+CMGS=%d" % length, hexpdu, timeout=60, expect="+CMGS:")
                refs.append(r[0].split(":", 1)[1].strip() if r else "")
            self.store.set_message_status(mid, "sent")
            self.event("sms_sent", number=number, name=self.store.name_for(number), parts=len(refs))
        except (ATError, TimeoutError, ModemLost, ValueError) as e:
            self.store.set_message_status(mid, "failed")
            self.event("sms_failed", number=number, error=str(e))
        self.pub_threads()
        if self.view_number == number:
            self.pub_view()

    async def poll_signal(self):
        try:
            r = await self.at("AT+CSQ", expect="+CSQ:")
            rssi = int(r[0].split(":")[1].split(",")[0])
            self.signal["csq"] = rssi
            self.signal["dbm"] = None if rssi == 99 else -113 + 2 * rssi
        except (ATError, TimeoutError, IndexError, ValueError) as e:
            self.log("CSQ: %s" % e)
        try:
            r = await self.at("AT+COPS?", expect="+COPS:")
            f = r[0].split(":", 1)[1].split(",")
            self.signal["operator"] = f[2].strip().strip('"') if len(f) > 2 else ""
            act = {"7": "4G", "13": "5G", "2": "3G", "0": "2G"}
            self.signal["act"] = act.get(f[3].strip(), f[3].strip()) if len(f) > 3 else ""
        except (ATError, TimeoutError, IndexError) as e:
            self.log("COPS: %s" % e)
        try:
            r = await self.at("AT+CEREG?", expect="+CEREG:")
            st = r[0].split(":", 1)[1].split(",")[1].strip()
            self.signal["reg"] = {"0": "not searching", "1": "home", "2": "searching", "3": "denied",
                                  "5": "roaming"}.get(st, st)
        except (ATError, TimeoutError, IndexError) as e:
            self.log("CEREG: %s" % e)
        self.pub_signal()

    # ---------------------------------------------------------------- commands from HA
    def on_command(self, action, payload):
        try:
            p = json.loads(payload) if payload.strip().startswith("{") else {"value": payload}
        except ValueError:
            p = {"value": payload}
        self.log("cmd %s %s" % (action, payload[:200]))
        self.spawn(self.run_command(action, p))

    async def run_command(self, action, p):
        try:
            await self._run_command(action, p)
        except ModemLost:
            self.event("call_failed" if action in ("dial", "answer") else "sms_failed", error="modem offline")
        except Exception as e:
            self.log("cmd %s failed: %s" % (action, e))
            self.event("error", action=action, error=str(e))

    async def _run_command(self, action, p):
        s = self.store
        if action == "json":                             # from notify.kiosk_phone_command
            action = str(p.pop("action", "") or "")
            p.pop("value", None) if not p.get("value") else None
            if not action or action == "json":
                raise ValueError("command message needs an \"action\"")
            return await self._run_command(action, p)
        if action == "dial":
            await self.cmd_dial(p)
        elif action == "answer":
            await self.cmd_answer(p)
        elif action in ("hangup", "reject"):
            await self.cmd_hangup(p)
        elif action == "dtmf":
            await self.cmd_dtmf(p)
        elif action == "mute":
            await self.cmd_mute(p)
        elif action in ("sms", "send_sms"):
            await self.cmd_sms(p)
        elif action == "view":
            self.view_number = norm_number(p.get("number") or p.get("value")) or None
            if self.view_number:
                s.mark_read(self.view_number)
                self.pub_threads()
            self.pub_view()
        elif action == "read":
            s.mark_read(p.get("number") or p.get("value"))
            self.pub_threads()
        elif action == "delete_thread":
            s.delete_thread(p.get("number") or p.get("value"))
            self.pub_threads()
            self.pub_view()
        elif action == "contact_save":
            s.contact_save(p.get("name"), p.get("number"), p.get("label", ""), p.get("fav", 0), p.get("id"))
            self.pub_contacts()
            self.pub_threads()
            self.pub_calls()
        elif action == "contact_delete":
            s.contact_delete(p.get("id") or p.get("value"))
            self.pub_contacts()
            self.pub_threads()
            self.pub_calls()
        elif action == "import_vcf":
            added, skipped = s.import_vcf(p.get("vcf") or p.get("value") or "")
            self.log("vcf import: %d added, %d skipped" % (added, skipped))
            self.event("contacts_imported", added=added, skipped=skipped)
            self.pub_contacts()
            self.pub_threads()
            self.pub_calls()
        elif action == "calls_seen":
            s.calls_seen()
            self.pub_calls()
        elif action == "clear_calls":
            s.clear_calls()
            self.pub_calls()
        elif action == "set_voice":
            v = p.get("value")
            if v in VOICE_OPTIONS:
                s.set("voice", v)
            self.pub_settings()
            self.pub_call()
        elif action == "set_audio":
            v = p.get("value")
            if v in AUDIO_OPTIONS:
                s.set("audio", v)
            self.pub_settings()
            self.pub_call()
        elif action == "set_call_volume":
            s.set("call_volume", max(1, min(7, int(float(p.get("value", 7))))))
            self.pub_settings()
        elif action == "set_mic_boost":
            s.set("mic_boost", max(0, min(8, int(float(p.get("value", 2))))))
            self.pub_settings()
        elif action == "refresh":
            self.publish_all()
            self.sms_due = 0
            self.wake()
        else:
            raise ValueError("unknown command %r" % action)

    # ---------------------------------------------------------------- main
    async def run(self):
        loop = asyncio.get_running_loop()
        me = asyncio.current_task()
        for sig in (signal.SIGTERM, signal.SIGINT):
            try:
                loop.add_signal_handler(sig, me.cancel)      # so the finally below puts the codec back
            except (NotImplementedError, RuntimeError):
                pass
        self.log("phoned %s starting (port %s, db %s)" % (VERSION, self.cfg["at_port"], self.cfg["db"]))
        await self.audio.down()                          # a crash mid-call left the codec in call mode
        self.ha = HaLink(self.cfg["mqtt"], loop, self.on_command, self.log)
        self.ha.on_connected = self.publish_all
        self.ha.start()
        try:
            await self.modem_loop()
        except asyncio.CancelledError:
            self.log("stopping")
        finally:
            if self.call:
                try:
                    await asyncio.wait_for(self.modem.cmd("ATH", 5), 6)
                except Exception:
                    pass
            await self.audio.down()
            self.ha.stop()
            self.log("stopped")


def load_config(path):
    cfg = json.loads(json.dumps(DEFAULTS))
    if path and os.path.exists(path):
        with open(path) as f:
            user = json.load(f)
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    return cfg


def single_instance(db_path):
    """Only one phoned may run: two fight over the AT port and the MQTT login (11 Dec 2026: two copies
    flapped the MQTT connection every second and re-sent discovery each time). Exit code 3 = already running."""
    import fcntl
    lock = os.path.join(os.path.dirname(os.path.abspath(db_path)), "phoned.lock")
    f = open(lock, "a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("phoned is already running (lock %s held) - exiting" % lock, file=sys.stderr)
        sys.exit(3)
    f.seek(0)
    f.truncate()
    f.write(str(os.getpid()))
    f.flush()
    return f                                             # keep the file open: closing it drops the lock


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "config.json")
    cfg = load_config(path)
    cfg["_lock"] = single_instance(cfg["db"])        # kept open for the life of the process
    phone = Phone(cfg)
    try:
        asyncio.run(phone.run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
