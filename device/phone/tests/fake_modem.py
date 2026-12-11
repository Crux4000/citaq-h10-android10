"""A pretend Fibocom NL668 on a pty, good enough to drive phoned through calls and texts."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class FakeModem:
    def __init__(self):
        self.master, self.slave = os.openpty()
        self.path = os.ttyname(self.slave)
        self.buf = b""
        self.log = []                 # commands received
        self.calls = []               # dicts idx, dir, stat, number
        self.storage = {"ME": {}, "SM": {}}
        self.mem = "ME"
        self.next_idx = 1
        self.sent = []                # (length, pdu)
        self.cmgs_wait = None
        self.clvl = 4
        self.dead = False
        self.clcc_delay = 0          # seconds after ATD before the call appears in CLCC (VoLTE setup)
        self.dial_time = 0
        self.silent = False

    def start(self):
        asyncio.get_running_loop().add_reader(self.master, self._readable)

    def out(self, text):
        os.write(self.master, text.encode("latin-1"))

    def resp(self, *lines, final="OK"):
        self.out("".join("\r\n%s\r\n" % ln for ln in lines) + ("\r\n%s\r\n" % final if final else ""))

    def _readable(self):
        try:
            data = os.read(self.master, 4096)
        except OSError:
            return
        self.buf += data
        while True:
            if self.cmgs_wait is not None:
                i = self.buf.find(b"\x1a")
                if i < 0:
                    return
                pdu = self.buf[:i].decode().strip()
                self.buf = self.buf[i + 1:]
                self.sent.append((self.cmgs_wait, pdu))
                self.cmgs_wait = None
                self.resp("+CMGS: %d" % len(self.sent))
                continue
            i = self.buf.find(b"\r")
            if i < 0:
                return
            cmd = self.buf[:i].decode("latin-1").strip()
            self.buf = self.buf[i + 1:]
            if cmd:
                self.log.append(cmd)
                if not self.silent:
                    self.handle(cmd)

    # ------------------------------------------------------------ scenario controls
    def incoming(self, number):
        self.calls = [{"idx": 1, "dir": 1, "stat": 4, "number": number}]
        self.out('\r\nRING\r\n\r\n+CLIP: "%s",129\r\n' % number)

    def remote_answer(self):
        for c in self.calls:
            c["stat"] = 0

    def remote_hangup(self):
        if self.calls:
            self.calls = []
            self.out("\r\nNO CARRIER\r\n")

    def deliver(self, pdu, mem="ME"):
        idx = self.next_idx
        self.next_idx += 1
        self.storage[mem][idx] = pdu
        self.out('\r\n+CMTI: "%s",%d\r\n' % (mem, idx))

    # ------------------------------------------------------------ AT
    def handle(self, cmd):
        u = cmd.upper()
        if u in ("AT", "ATE0", "AT+CMEE=2", "AT+CMGF=0", "AT+CLIP=1", "AT+CRC=1", "AT+CNMI=2,1,0,0,0"):
            return self.resp()
        if u == "AT+CPIN?":
            return self.resp("+CPIN: READY")
        if u == "AT+CSQ":
            return self.resp("+CSQ: 23,99")
        if u == "AT+COPS?":
            return self.resp('+COPS: 0,0,"Telstra",7')
        if u == "AT+CEREG?":
            return self.resp("+CEREG: 0,1")
        if u.startswith("AT+CLVL="):
            self.clvl = int(u.split("=")[1])
            return self.resp()
        if u == "AT+CLCC":
            import time as _t
            hidden = self.clcc_delay and _t.time() - self.dial_time < self.clcc_delay
            lines = [] if hidden else ['+CLCC: %d,%d,%d,0,0,"%s",%d' % (c["idx"], c["dir"], c["stat"], c["number"],
                                                      145 if c["number"].startswith("+") else 129)
                     for c in self.calls]
            lines = lines or []
            lines.append('+CLCC: 3,1,0,1,0,"",128')     # the data session line seen on the real modem
            return self.resp(*lines)
        if u.startswith("ATD"):
            import time as _t
            num = cmd[3:].rstrip(";")
            self.calls = [{"idx": 1, "dir": 0, "stat": 2, "number": num}]
            self.dial_time = _t.time()
            return self.resp()
        if u == "ATA":
            for c in self.calls:
                c["stat"] = 0
            return self.resp()
        if u in ("ATH", "AT+CHUP"):
            self.calls = []
            return self.resp()
        if u.startswith("AT+VTS=") or u.startswith("AT+CMUT="):
            return self.resp()
        if u.startswith("AT+CPMS="):
            self.mem = cmd.split("=")[1].split(",")[0].strip('"')
            n = len(self.storage.get(self.mem, {}))
            return self.resp('+CPMS: %d,90,%d,90,%d,90' % (n, n, n))
        if u == "AT+CMGL=4":
            lines = []
            for idx, pdu in sorted(self.storage.get(self.mem, {}).items()):
                lines += ["+CMGL: %d,0,,%d" % (idx, len(pdu) // 2 - 1), pdu]
            return self.resp(*lines)
        if u.startswith("AT+CMGD="):
            idx = int(u.split("=")[1].split(",")[0])
            self.storage[self.mem].pop(idx, None)
            return self.resp()
        if u.startswith("AT+CMGS="):
            self.cmgs_wait = int(u.split("=")[1])
            self.out("\r\n> ")
            return
        return self.resp(final="ERROR")
