"""Async AT command port for the Fibocom NL668 (ttyUSB3 - the RIL keeps ttyUSB2).

One command at a time (lock). Lines that arrive while no command is running, or that look like
unsolicited results (RING, +CLIP, +CMTI ...), go to the URC callback. If the port disappears
(modem USB reset) every waiting command fails with ModemLost and the owner reopens it.
"""
import asyncio
import os
import stat
import termios

FINAL_OK = ("OK",)
FINAL_ERR = ("ERROR", "+CME ERROR", "+CMS ERROR", "NO CARRIER", "BUSY", "NO ANSWER", "NO DIALTONE")
URC_PREFIXES = ("RING", "+CRING:", "+CLIP:", "+CMTI:", "+CDSI:", "+CMT:", "+CIEV:", "+CREG:", "+CEREG:",
                "+CGREG:", "^", "+QIND:", "+GTURC", "+CUSD:", "+CCWA:", "+CSSU:", "+CSSI:", "MISSED_CALL")


class ATError(Exception):
    pass


class ModemLost(Exception):
    pass


def fix_port_node(path, log):
    """Gotcha from 27 Nov: a write while the modem was resetting created a regular FILE at /dev/ttyUSB3,
    so the real node couldn't come back. Remove it and recreate the char node from sysfs."""
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return
    if stat.S_ISCHR(st.st_mode):
        return
    dev = "/sys/class/tty/%s/dev" % os.path.basename(path)
    log("WARNING: %s is not a char device - removing it" % path)
    os.remove(path)
    if os.path.exists(dev):
        major, minor = (int(x) for x in open(dev).read().split(":"))
        os.mknod(path, 0o666 | stat.S_IFCHR, os.makedev(major, minor))
        os.system("chown radio:radio %s; chcon u:object_r:tty_device:s0 %s" % (path, path))
        log("recreated %s (%d:%d)" % (path, major, minor))


class Modem:
    def __init__(self, path, on_urc, log):
        self.path = path
        self.on_urc = on_urc
        self.log = log
        self.fd = None
        self.lock = asyncio.Lock()
        self._buf = b""
        self._pending = None          # dict: cmd, lines, fut, prompt
        self._lost = None             # future set when the port goes away

    # ------------------------------------------------------------------ port
    @property
    def online(self):
        return self.fd is not None

    def is_present(self):
        try:
            return stat.S_ISCHR(os.stat(self.path).st_mode)
        except OSError:
            return False

    async def open(self):
        fix_port_node(self.path, self.log)
        if not self.is_present():
            raise ModemLost("%s not present" % self.path)
        fd = os.open(self.path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            a = termios.tcgetattr(fd)
            a[0] = 0                                   # iflag: raw
            a[1] = 0                                   # oflag
            a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
            a[3] = 0                                   # lflag: no echo, non-canonical
            a[4] = a[5] = termios.B115200
            a[6][termios.VMIN] = 1
            a[6][termios.VTIME] = 0
            termios.tcsetattr(fd, termios.TCSANOW, a)
            termios.tcflush(fd, termios.TCIOFLUSH)
        except termios.error:
            pass                                       # ptys in the tests
        self.fd = fd
        self._buf = b""
        loop = asyncio.get_running_loop()
        self._lost = loop.create_future()
        loop.add_reader(fd, self._readable)

    def close(self):
        if self.fd is None:
            return
        try:
            asyncio.get_running_loop().remove_reader(self.fd)
        except Exception:
            pass
        try:
            os.close(self.fd)
        except OSError:
            pass
        self.fd = None
        if self._pending and not self._pending["fut"].done():
            self._pending["fut"].set_exception(ModemLost("port closed"))
        if self._lost and not self._lost.done():
            self._lost.set_result(True)

    async def wait_lost(self):
        if self._lost:
            await asyncio.shield(self._lost)

    def _readable(self):
        try:
            data = os.read(self.fd, 4096)
        except BlockingIOError:
            return
        except OSError as e:
            self.log("port read failed: %s" % e)
            self.close()
            return
        if not data:
            self.log("port EOF")
            self.close()
            return
        self._buf += data
        self._parse()

    def _parse(self):
        p = self._pending
        if p and p["prompt"] is not None and not p["prompt"].done():
            s = self._buf.lstrip(b"\r\n")
            if s.startswith(b">"):
                self._buf = s[1:].lstrip(b" ")
                p["prompt"].set_result(True)
        while True:
            idx = [i for i in (self._buf.find(b"\r"), self._buf.find(b"\n")) if i >= 0]
            if not idx:
                break
            i = min(idx)
            line = self._buf[:i].decode("latin-1").strip()
            self._buf = self._buf[i + 1:]
            if line:
                self._line(line)

    def _line(self, line):
        p = self._pending
        if p is None or p["fut"].done():
            self.on_urc(line)
            return
        if line == p["cmd"]:                           # echo (before ATE0 has taken)
            return
        if line in FINAL_OK:
            p["fut"].set_result(p["lines"])
            return
        if line.startswith(FINAL_ERR):
            if line.startswith(("NO CARRIER", "BUSY", "NO ANSWER")) and not p["cmd"].upper().startswith(("ATD", "ATA")):
                self.on_urc(line)                      # a call ending while we poll something else
                return
            p["fut"].set_exception(ATError(line))
            return
        if line.startswith(URC_PREFIXES) and not (p["expect"] and line.startswith(p["expect"])):
            self.on_urc(line)
            return
        if p["expect"] and line.startswith("+") and not line.startswith(p["expect"]):
            self.on_urc(line)                          # someone else's +XXX: line
            return
        p["lines"].append(line)

    # ------------------------------------------------------------------ commands
    def _write(self, data):
        if self.fd is None:
            raise ModemLost("port not open")
        view = memoryview(data)
        while view:
            try:
                n = os.write(self.fd, view)
                view = view[n:]
            except BlockingIOError:
                import time
                time.sleep(0.01)
            except OSError as e:
                self.close()
                raise ModemLost(str(e))

    async def cmd(self, command, timeout=5.0, expect=None):
        """Send one AT command, return its intermediate lines. Raises ATError / ModemLost / TimeoutError."""
        async with self.lock:
            return await self._cmd(command, timeout, expect)

    async def _cmd(self, command, timeout, expect, payload=None):
        loop = asyncio.get_running_loop()
        fut = loop.create_future()
        self._pending = {"cmd": command, "lines": [], "fut": fut, "expect": expect,
                         "prompt": loop.create_future() if payload is not None else None}
        try:
            self._write((command + "\r").encode("latin-1"))
            if payload is not None:
                await asyncio.wait_for(self._pending["prompt"], 10)
                self._write(payload.encode("latin-1") + b"\x1a")
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            if payload is not None:
                try:
                    self._write(b"\x1b")               # cancel a half-entered message
                except ModemLost:
                    pass
            raise TimeoutError("%s: no answer in %ss" % (command, timeout))
        finally:
            self._pending = None

    async def cmd_payload(self, command, payload, timeout=60.0, expect=None):
        """AT+CMGS style: command, wait for the '> ' prompt, send payload + Ctrl-Z."""
        async with self.lock:
            return await self._cmd(command, timeout, expect, payload=payload)
