"""End-to-end test: phoned + fake modem (pty) + a real Mosquitto broker on port 18830. Linux PC, needs
mosquitto and paho-mqtt (pip install 'paho-mqtt>=2,<3'):

    python3 device/phone/tests/run_scenarios.py
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "vendor"))
sys.path.insert(0, HERE)

import paho.mqtt.client as mqtt  # noqa: E402
import phoned  # noqa: E402
import sms_pdu  # noqa: E402
from fake_modem import FakeModem  # noqa: E402

PORT = 18830
seen = {}          # topic -> last payload
events = []


def on_msg(c, u, m):
    p = m.payload.decode()
    seen[m.topic] = p
    if m.topic == "kiosk_phone/event":
        events.append(json.loads(p))


def state(name):
    return json.loads(seen.get("kiosk_phone/state/" + name, "null"))


async def until(cond, what, t=8.0):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("timed out waiting for: " + what)


def ev(etype):
    return [e for e in events if e["event_type"] == etype]


async def main():
    subprocess.run(["pkill", "-f", "mosquitto -p %d" % PORT])
    broker = subprocess.Popen(["mosquitto", "-p", str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    await asyncio.sleep(0.5)
    tmp = tempfile.mkdtemp()
    fm = FakeModem()
    fm.start()
    cfg = phoned.load_config(None)
    cfg.update({"at_port": fm.path, "db": os.path.join(tmp, "p.db"), "log": os.path.join(tmp, "p.log"),
                "dry_audio": True, "idle_poll": 0.2, "call_poll": 0.2, "sms_poll": 1})
    cfg["mqtt"].update({"host": "127.0.0.1", "port": PORT})
    phone = phoned.Phone(cfg)
    task = asyncio.ensure_future(phone.run())

    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.on_message = on_msg
    c.connect("127.0.0.1", PORT)
    c.subscribe("kiosk_phone/#")
    c.subscribe("homeassistant/#")
    c.loop_start()

    def cmd(action, **p):
        # same route as the card: notify.kiosk_phone_command -> kiosk_phone/cmd/json
        c.publish("kiosk_phone/cmd/json", json.dumps({"action": action, **p}))

    ok = []

    # 1. discovery + modem online + signal
    await until(lambda: seen.get("kiosk_phone/state/modem") == "ON", "modem ON")
    await until(lambda: (state("signal") or {}).get("dbm") == -67, "signal -67 dBm")
    await until(lambda: len([t for t in seen if t.startswith("homeassistant/")]) == 17, "17 discovery configs")
    disc = [t for t in seen if t.startswith("homeassistant/")]
    for t in disc:
        json.loads(seen[t])
    assert state("signal")["operator"] == "Telstra" and state("signal")["reg"] == "home", state("signal")
    ok.append("discovery (%d entities), modem online, signal %s dBm on %s" % (len(disc), state("signal")["dbm"], state("signal")["operator"]))

    # 2. contacts: add one, import a vcf
    cmd("contact_save", name="Mum", number="0412 345 678", fav=1)
    vcf = ("BEGIN:VCARD\r\nVERSION:2.1\r\nN;CHARSET=UTF-8;ENCODING=QUOTED-PRINTABLE:Ren=C3=A9e;Jos=C3=A9;;;\r\n"
           "FN;CHARSET=UTF-8;ENCODING=QUOTED-PRINTABLE:Jos=C3=A9 Ren=C3=A9e\r\nTEL;CELL:+61 400 111 222\r\n"
           "TEL;HOME:02 4999 1234\r\nEND:VCARD\r\nBEGIN:VCARD\r\nVERSION:3.0\r\nFN:Sam\r\n"
           "TEL;TYPE=CELL:0400333444\r\nEND:VCARD\r\n")
    cmd("import_vcf", vcf=vcf)
    await until(lambda: (state("contacts") or {}).get("count") == 4, "4 contacts")
    names = sorted(x[1] for x in state("contacts")["contacts"])
    assert names == ["José Renée", "José Renée", "Mum", "Sam"], names
    assert state("contacts")["contacts"][0][1] == "Mum"          # favourite first
    ok.append("contacts: add + vCard import (quoted-printable, 2 numbers on one card) -> %s" % names)

    # 3. incoming call, answered from HA
    fm.incoming("0412345678")
    await until(lambda: ev("incoming_call"), "incoming_call event")
    assert ev("incoming_call")[0]["name"] == "Mum" and ev("incoming_call")[0]["number"] == "+61412345678"
    assert state("call")["state"] == "ringing"
    cmd("answer")
    await until(lambda: state("call")["state"] == "active", "call active")
    assert ("up", "mic") in phone.audio.history, phone.audio.history
    ata = fm.log.index("ATA")
    assert fm.log.index("AT+CLVL=7") < ata, "CLVL must be set before answering"
    await asyncio.sleep(0.5)
    cmd("dtmf", digits="12#")
    await until(lambda: "AT+VTS=#" in fm.log, "DTMF sent")
    fm.remote_hangup()
    await until(lambda: ev("call_ended"), "call_ended")
    assert ev("call_ended")[0]["status"] == "answered"
    await until(lambda: ("down",) in phone.audio.history, "audio down")
    await until(lambda: state("call")["state"] == "idle", "idle")
    ok.append("incoming call: ringing -> HA answer (audio up + CLVL before ATA) -> DTMF -> remote hang-up -> audio down")

    # 4. missed call
    fm.incoming("+61400333444")
    await until(lambda: len(ev("incoming_call")) == 2, "2nd ring")
    await asyncio.sleep(0.5)
    fm.remote_hangup()
    await until(lambda: ev("missed_call"), "missed_call")
    assert ev("missed_call")[0]["name"] == "Sam"
    await until(lambda: state("calls")["missed"] == 1, "missed badge 1")
    cmd("calls_seen")
    await until(lambda: state("calls")["missed"] == 0, "missed badge cleared")
    ok.append("missed call: event names the contact, missed badge counts and clears")

    # 5. outgoing call, answered by the far end, we hang up
    n_audio = len(phone.audio.history)
    cmd("dial", number="0400 111 222")
    await until(lambda: any(x.startswith("ATD+61400111222;") for x in fm.log), "ATD sent")
    assert ("up", "mic") in phone.audio.history[n_audio:], "audio must go up before ATD"
    await until(lambda: state("call")["state"] in ("dialing", "alerting"), "dialing")
    fm.remote_answer()
    await until(lambda: state("call")["state"] == "active", "outgoing active")
    assert state("call")["name"] == "José Renée"
    cmd("hangup")
    await until(lambda: len(ev("call_ended")) == 2, "outgoing ended")
    assert ev("call_ended")[1]["dir"] == "out" and ev("call_ended")[1]["status"] == "answered"
    ok.append("outgoing call: audio up -> ATD -> active (named) -> HA hang-up -> logged")

    # 6. reject an incoming call
    fm.incoming("0299998888")
    await until(lambda: len(ev("incoming_call")) == 3, "3rd ring")
    cmd("hangup")
    await until(lambda: len(ev("call_ended")) == 3, "rejected logged")
    assert ev("call_ended")[2]["status"] == "rejected"
    calls = state("calls")["calls"]
    assert [x["s"] for x in calls][:4] == ["rejected", "answered", "missed", "answered"], calls
    ok.append("reject: logged as rejected, call log order %s" % [x["s"] for x in calls])

    # 7. incoming texts: plain, alphanumeric sender, a 3-part long text, emoji
    fm.deliver(sms_pdu.make_deliver("+61412345678", "Dinner at 6? {bring} the €5"))
    fm.deliver(sms_pdu.make_deliver("Telstra", "Your recharge was successful"), mem="SM")
    long_txt = "This is a long message that spans several parts. " * 8
    parts = sms_pdu._split_gsm7(long_txt, 153)
    for i, p in enumerate(parts, 1):
        if i == 2:
            continue                                   # part 2 arrives later
        fm.deliver(sms_pdu.make_deliver("0400333444", sms_pdu.septets_to_text(p), concat=(42, len(parts), i)))
    fm.deliver(sms_pdu.make_deliver("0400333444", "Love you 😘"))
    await until(lambda: len(ev("sms_received")) == 3, "3 texts so far")
    fm.deliver(sms_pdu.make_deliver("0400333444", sms_pdu.septets_to_text(parts[1]), concat=(42, len(parts), 2)))
    await until(lambda: len(ev("sms_received")) == 4, "long text assembled")
    texts = {e["text"] for e in ev("sms_received")}
    assert "Dinner at 6? {bring} the €5" in texts and "Love you 😘" in texts, texts
    assert long_txt[:500] in texts, "long text not assembled correctly"
    assert ev("sms_received")[0]["name"] == "Mum"
    assert any(e["number"] == "Telstra" for e in ev("sms_received"))
    assert fm.storage["ME"] == {} and fm.storage["SM"] == {}, "modem storage should be emptied"
    await until(lambda: seen.get("kiosk_phone/state/unread") == "4", "4 unread")
    th = state("threads")["threads"]
    assert th[0]["name"] in ("Sam", "Mum", "") and len(th) == 3, th
    ok.append("incoming texts: GSM7 + €/{}, alphanumeric sender (SIM storage), 4-part text out of order, emoji; modem emptied; unread=4")

    # 8. open a thread -> read, reply (long -> multi part)
    cmd("view", number="+61400333444")
    await until(lambda: (state("view") or {}).get("number") == "+61400333444", "view")
    assert len(state("view")["messages"]) == 2
    await until(lambda: seen.get("kiosk_phone/state/unread") == "2", "unread drops")
    reply = "x" * 200
    cmd("sms", number="0400333444", text=reply)
    await until(lambda: ev("sms_sent"), "sms_sent")
    assert ev("sms_sent")[0]["parts"] == 2 and len(fm.sent) == 2
    assert fm.sent[0][0] == len(fm.sent[0][1]) // 2 - 1, "CMGS length must exclude the SMSC octet"
    await until(lambda: state("view")["messages"][-1]["s"] == "sent", "view shows sent")
    ok.append("thread view marks read (unread 4->2); 200-char reply sent as 2 PDUs with correct CMGS lengths")

    # 9. settings round-trip
    c.publish("kiosk_phone/cmd/set_voice", "Assistant (text to speech)")
    c.publish("kiosk_phone/cmd/set_audio", "Kiosk speaker only")
    c.publish("kiosk_phone/cmd/set_call_volume", "5")
    await until(lambda: (state("settings") or {}).get("call_volume") == 5 and state("settings")["audio"] == "Kiosk speaker only", "settings")
    n_audio = len(phone.audio.history)
    cmd("dial", number="+61400111222")
    await until(lambda: state("call")["state"] in ("dialing", "alerting", "active"), "call 3")
    assert ("up", "speaker") in phone.audio.history[n_audio:]
    assert "AT+CLVL=5" in fm.log
    assert "isn't built yet" in state("call")["note"]
    cmd("hangup")
    await until(lambda: len(ev("call_ended")) == 4, "call 3 ended")
    ok.append("settings: voice/audio/volume persist; speaker-only route + CLVL=5 used on the next call; not-built-yet note shown")

    # 10. modem drops off USB mid-call and comes back
    cmd("dial", number="+61400111222")
    await until(lambda: state("call")["state"] in ("dialing", "alerting"), "call 4")
    fm.remote_answer()
    await until(lambda: state("call")["state"] == "active", "call 4 active")
    n_audio = len(phone.audio.history)
    asyncio.get_running_loop().remove_reader(fm.master)
    os.close(fm.master)                                  # yank the port: reader gets EIO
    await until(lambda: seen.get("kiosk_phone/state/modem") == "OFF", "modem OFF")
    await until(lambda: ("down",) in phone.audio.history[n_audio:], "audio down after drop")
    await until(lambda: state("call")["state"] == "idle", "call cleared after drop")
    fm2 = FakeModem()                                     # the "modem" comes back on a new node
    fm2.start()
    phone.modem.path = fm2.path
    await until(lambda: seen.get("kiosk_phone/state/modem") == "ON", "modem back ON", t=15)
    ok.append("modem lost mid-call: offline, call ended, codec put back; reconnects by itself")

    # 10b. VoLTE: the call doesn't show in CLCC for 14 s after ATD (seen on the real kiosk 11 Dec)
    fm2.clcc_delay = 14
    n_audio = len(phone.audio.history)
    ended = len(ev("call_ended"))
    cmd("dial", number="0410000001")
    await until(lambda: any(x.startswith("ATD+61410000001;") for x in fm2.log), "ATD (slow CLCC)")
    await asyncio.sleep(12)
    assert len(ev("call_ended")) == ended, "call was dropped while VoLTE was still setting it up"
    assert ("down",) not in phone.audio.history[n_audio:], "audio torn down during setup"
    await until(lambda: state("call")["state"] in ("dialing", "alerting"), "call shows after the delay", t=10)
    fm2.remote_answer()
    await until(lambda: state("call")["state"] == "active", "slow call active")
    fm2.remote_hangup()
    await until(lambda: len(ev("call_ended")) == ended + 1, "slow call ended by NO CARRIER")
    # and a busy number ends the call before it ever shows up
    fm2.clcc_delay = 30
    cmd("dial", number="0410000002")
    await until(lambda: any(x.startswith("ATD+61410000002;") for x in fm2.log), "ATD busy")
    await asyncio.sleep(1)
    fm2.calls = []
    fm2.out("\r\nBUSY\r\n")
    await until(lambda: len(ev("call_ended")) == ended + 2, "busy ends the call", t=6)
    fm2.clcc_delay = 0
    ok.append("VoLTE: call invisible in CLCC for 14 s survives (audio kept up), then answered + ended; BUSY ends a call early")

    # 11. unknown command doesn't kill anything, retained commands ignored
    c.publish("kiosk_phone/cmd/self_destruct", "1")
    await asyncio.sleep(0.5)
    phone.ha.c.disconnect()
    phone.ha.c.loop_stop()                               # daemon offline, someone leaves a retained dial
    await asyncio.sleep(0.5)
    c.publish("kiosk_phone/cmd/dial", json.dumps({"number": "0400000000"}), retain=True)
    await asyncio.sleep(0.3)
    phone.ha.start()
    await until(lambda: phone.ha.connected, "daemon MQTT back")
    await asyncio.sleep(1.5)
    assert not any(x.startswith("ATD+61400000000") for x in fm2.log), "acted on a retained command"
    c.publish("kiosk_phone/cmd/dial", b"", retain=True)
    assert seen.get("kiosk_phone/state/modem") == "ON"
    ok.append("unknown command logged; a retained command waiting on the broker is ignored after a reconnect")

    print("\nALL SCENARIOS PASSED")
    for o in ok:
        print("  ✔", o)
    task.cancel()
    c.loop_stop()
    broker.terminate()


try:
    asyncio.run(main())
finally:
    subprocess.run(["pkill", "-f", "mosquitto -p %d" % PORT])
