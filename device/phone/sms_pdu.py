"""SMS PDU encode/decode (3GPP TS 23.040 / 23.038), stdlib only.

Decodes SMS-DELIVER (incoming texts) and recognises SMS-STATUS-REPORT; encodes SMS-SUBMIT,
splitting long texts into concatenated parts (8-bit reference UDH). GSM 7-bit (with the
extension table) when every character fits, otherwise UCS-2 (UTF-16, so emoji work).
"""
import datetime
import random

GSM7 = ("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
        "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà")
assert len(GSM7) == 128
GSM7_EXT = {0x0A: "\f", 0x14: "^", 0x28: "{", 0x29: "}", 0x2F: "\\", 0x3C: "[", 0x3D: "~",
            0x3E: "]", 0x40: "|", 0x65: "€"}
_ENC = {c: i for i, c in enumerate(GSM7) if i != 0x1B}
_ENC_EXT = {c: i for i, c in GSM7_EXT.items()}


# ---------------------------------------------------------------- GSM 7-bit
def gsm7_septets(text):
    """List of septets for text, or None if a character doesn't fit GSM 7-bit."""
    out = []
    for ch in text:
        if ch in _ENC:
            out.append(_ENC[ch])
        elif ch in _ENC_EXT:
            out += [0x1B, _ENC_EXT[ch]]
        else:
            return None
    return out


def septets_to_text(septets):
    out, esc = [], False
    for s in septets:
        if esc:
            out.append(GSM7_EXT.get(s, " "))
            esc = False
        elif s == 0x1B:
            esc = True
        else:
            out.append(GSM7[s])
    return "".join(out)


def unpack_septets(data, count, bit_offset=0):
    v = int.from_bytes(data, "little")
    return [(v >> (bit_offset + 7 * i)) & 0x7F for i in range(count)]


def pack_septets(septets, fill_bits=0):
    v = 0
    for i, s in enumerate(septets):
        v |= s << (fill_bits + 7 * i)
    nbits = fill_bits + 7 * len(septets)
    return v.to_bytes((nbits + 7) // 8, "little") if nbits else b""


# ---------------------------------------------------------------- addresses
def _bcd_digits(data, ndigits):
    digits = []
    for b in data:
        for nib in (b & 0x0F, b >> 4):
            if nib == 0x0F:
                continue
            digits.append("0123456789*#abc"[nib] if nib < 15 else "")
    return "".join(digits)[:ndigits]


def decode_address(buf, pos):
    """Address field at buf[pos] (length in semi-octets). Returns (address, new_pos)."""
    ndig = buf[pos]
    toa = buf[pos + 1]
    nbytes = (ndig + 1) // 2
    raw = buf[pos + 2:pos + 2 + nbytes]
    if (toa >> 4) & 0x07 == 0x05:                        # alphanumeric sender ("Telstra")
        addr = septets_to_text(unpack_septets(raw, ndig * 4 // 7))
    else:
        addr = _bcd_digits(raw, ndig)
        if (toa >> 4) & 0x07 == 0x01:                    # international
            addr = "+" + addr
    return addr, pos + 2 + nbytes


def encode_address(number):
    intl = number.startswith("+")
    digits = "".join(c for c in number if c.isdigit())
    if not digits:
        raise ValueError("no digits in number %r" % number)
    d = digits + ("F" if len(digits) % 2 else "")
    swapped = "".join(d[i + 1] + d[i] for i in range(0, len(d), 2))
    return bytes([len(digits), 0x91 if intl else 0x81]) + bytes.fromhex(swapped)


# ---------------------------------------------------------------- timestamps
def _swap(b):
    return (b & 0x0F) * 10 + (b >> 4)


def decode_scts(b):
    try:
        tzq = (b[6] & 0x07) * 10 + (b[6] >> 4)
        if b[6] & 0x08:
            tzq = -tzq
        tz = datetime.timezone(datetime.timedelta(minutes=15 * tzq))
        dt = datetime.datetime(2000 + _swap(b[0]), _swap(b[1]), _swap(b[2]),
                               _swap(b[3]), _swap(b[4]), _swap(b[5]), tzinfo=tz)
        return int(dt.timestamp())
    except (ValueError, IndexError):
        return None


# ---------------------------------------------------------------- decode
def _alphabet(dcs):
    if dcs & 0xC0 == 0x00 or dcs & 0xC0 == 0x40:          # general data coding
        return {0: "gsm7", 1: "8bit", 2: "ucs2"}.get((dcs >> 2) & 3, "gsm7")
    if dcs & 0xF0 == 0xF0:
        return "8bit" if dcs & 0x04 else "gsm7"
    if dcs & 0xF0 == 0xE0:
        return "ucs2"
    return "gsm7"


def decode_pdu(hexstr):
    """Decode a PDU as listed by AT+CMGL in PDU mode (with SMSC prefix).

    Returns dict: type ('deliver' | 'status' | 'other'), sender, text, ts, concat (ref, total, seq) or None.
    """
    buf = bytes.fromhex(hexstr.strip())
    pos = 1 + buf[0]                                     # skip SMSC info
    fo = buf[pos]
    pos += 1
    mti = fo & 0x03
    if mti == 2:
        return {"type": "status"}
    if mti != 0:
        return {"type": "other"}
    sender, pos = decode_address(buf, pos)
    pid, dcs = buf[pos], buf[pos + 1]
    pos += 2
    ts = decode_scts(buf[pos:pos + 7])
    pos += 7
    udl = buf[pos]
    ud = buf[pos + 1:]
    alpha = _alphabet(dcs)
    concat = None
    udh_len = 0
    if fo & 0x40 and ud:                                 # user data header
        udhl = ud[0]
        udh = ud[1:1 + udhl]
        udh_len = udhl + 1
        i = 0
        while i + 1 < len(udh):
            iei, iel = udh[i], udh[i + 1]
            val = udh[i + 2:i + 2 + iel]
            if iei == 0x00 and iel == 3:
                concat = (val[0], val[1], val[2])
            elif iei == 0x08 and iel == 4:
                concat = ((val[0] << 8) | val[1], val[2], val[3])
            i += 2 + iel
    if alpha == "gsm7":
        fill = (7 - (udh_len * 8) % 7) % 7 if udh_len else 0
        nsept = udl - (udh_len * 8 + fill) // 7 if udh_len else udl
        text = septets_to_text(unpack_septets(ud, nsept, udh_len * 8 + fill))
    elif alpha == "ucs2":
        text = ud[udh_len:udl].decode("utf-16-be", errors="replace")
    else:
        text = ud[udh_len:udl].decode("latin-1")
    return {"type": "deliver", "sender": sender, "text": text, "ts": ts, "concat": concat,
            "pid": pid, "dcs": dcs}


# ---------------------------------------------------------------- encode
def _split_gsm7(text, limit):
    parts, cur, n = [], [], 0
    for ch in text:
        s = gsm7_septets(ch)
        if n + len(s) > limit:
            parts.append(cur)
            cur, n = [], 0
        cur += s
        n += len(s)
    parts.append(cur)
    return parts


def _split_ucs2(text, limit_units):
    parts, cur, n = [], "", 0
    for ch in text:
        u = len(ch.encode("utf-16-be")) // 2
        if n + u > limit_units:
            parts.append(cur)
            cur, n = "", 0
        cur += ch
        n += u
    parts.append(cur)
    return parts


def sms_info(text):
    """(encoding, number of parts) for a text - for the 'x/160' counter."""
    s = gsm7_septets(text)
    if s is not None:
        return "gsm7", 1 if len(s) <= 160 else len(_split_gsm7(text, 153))
    units = len(text.encode("utf-16-be")) // 2
    return "ucs2", 1 if units <= 70 else len(_split_ucs2(text, 67))


def encode_submit(number, text, ref=None):
    """SMS-SUBMIT PDUs for AT+CMGS. Returns list of (hex, tpdu_length)."""
    da = encode_address(number)
    septets = gsm7_septets(text)
    if septets is not None:
        chunks = [septets] if len(septets) <= 160 else _split_gsm7(text, 153)
        dcs = 0x00
    else:
        units = len(text.encode("utf-16-be")) // 2
        chunks = [text] if units <= 70 else _split_ucs2(text, 67)
        dcs = 0x08
    total = len(chunks)
    if ref is None:
        ref = random.randint(0, 255)
    out = []
    for seq, chunk in enumerate(chunks, 1):
        udh = bytes([5, 0x00, 3, ref, total, seq]) if total > 1 else b""
        if dcs == 0x00:
            fill = (7 - (len(udh) * 8) % 7) % 7 if udh else 0
            body = pack_septets(chunk, fill)
            udl = (len(udh) * 8 + fill) // 7 + len(chunk) if udh else len(chunk)
            ud = udh + body
        else:
            ud = udh + chunk.encode("utf-16-be")
            udl = len(ud)
        fo = 0x01 | (0x40 if udh else 0)
        tpdu = bytes([fo, 0x00]) + da + bytes([0x00, dcs, udl]) + ud
        out.append(("00" + tpdu.hex().upper(), len(tpdu)))
    return out


def make_deliver(sender, text, ts_octets=b"\x62\x21\x01\x41\x52\x80\x44", concat=None):
    """Build an SMS-DELIVER PDU (with empty SMSC) - used by the tests and the fake modem."""
    if sender.startswith("+") or sender.isdigit():
        oa = encode_address(sender)
    else:
        s = gsm7_septets(sender)
        packed = pack_septets(s)
        oa = bytes([(len(s) * 7 + 3) // 4, 0xD0]) + packed
    septets = gsm7_septets(text)
    udh = b""
    if concat:
        ref, total, seq = concat
        udh = bytes([5, 0x00, 3, ref, total, seq])
    if septets is not None:
        fill = (7 - (len(udh) * 8) % 7) % 7 if udh else 0
        ud = udh + pack_septets(septets, fill)
        udl = (len(udh) * 8 + fill) // 7 + len(septets) if udh else len(septets)
        dcs = 0
    else:
        ud = udh + text.encode("utf-16-be")
        udl = len(ud)
        dcs = 8
    fo = 0x04 | (0x40 if udh else 0)
    tpdu = bytes([fo]) + oa + bytes([0, dcs]) + ts_octets + bytes([udl]) + ud
    return "00" + tpdu.hex().upper()
