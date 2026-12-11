"""SQLite store for contacts, messages, calls, SMS fragments and settings. Plus AU number
normalising and vCard (.vcf) import."""
import quopri
import re
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (id INTEGER PRIMARY KEY, name TEXT NOT NULL, number TEXT NOT NULL,
  label TEXT DEFAULT '', fav INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, number TEXT NOT NULL, dir TEXT NOT NULL,
  body TEXT NOT NULL, ts INTEGER NOT NULL, read INTEGER DEFAULT 0, status TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS messages_number ON messages(number, ts);
CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, number TEXT NOT NULL, dir TEXT NOT NULL,
  status TEXT NOT NULL, ts INTEGER NOT NULL, dur INTEGER DEFAULT 0, seen INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS fragments (sender TEXT, ref INTEGER, total INTEGER, seq INTEGER, body TEXT,
  ts INTEGER, PRIMARY KEY (sender, ref, total, seq));
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
"""


def norm_number(n):
    """Australian-friendly E.164 normalising. Short codes and alphanumeric senders are kept as is."""
    if n is None:
        return ""
    s = str(n).strip()
    if any(c.isalpha() for c in s):
        return s
    plus = s.startswith("+")
    d = re.sub(r"[^0-9*#]", "", s)
    if plus:
        return "+" + d
    if d.startswith("0011"):
        return "+" + d[4:]
    if re.fullmatch(r"0[2-478]\d{8}", d):
        return "+61" + d[1:]
    if re.fullmatch(r"61[2-478]\d{8}", d):
        return "+" + d
    return d


def pretty_number(n):
    """+61412345678 -> 0412 345 678 for display."""
    m = re.fullmatch(r"\+614(\d{2})(\d{3})(\d{3})", n or "")
    if m:
        return "04%s %s %s" % m.groups()
    m = re.fullmatch(r"\+61([2378])(\d{4})(\d{4})", n or "")
    if m:
        return "(0%s) %s %s" % m.groups()
    return n or ""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()
        self._names = None

    # ---- settings
    def get(self, key, default=None):
        r = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r[0] if r else default

    def set(self, key, value):
        self.db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, str(value)))
        self.db.commit()

    # ---- contacts
    def _name_map(self):
        if self._names is None:
            self._names = {}
            for r in self.db.execute("SELECT name, number FROM contacts ORDER BY fav DESC, id"):
                self._names.setdefault(r["number"], r["name"])
        return self._names

    def name_for(self, number):
        return self._name_map().get(norm_number(number), "")

    def contacts(self):
        return [dict(r) for r in self.db.execute(
            "SELECT id, name, number, label, fav FROM contacts ORDER BY fav DESC, name COLLATE NOCASE")]

    def contact_save(self, name, number, label="", fav=0, cid=None):
        name, number = (name or "").strip(), norm_number(number)
        if not name or not number:
            raise ValueError("a contact needs a name and a number")
        if cid:
            self.db.execute("UPDATE contacts SET name=?, number=?, label=?, fav=? WHERE id=?",
                            (name, number, label or "", int(bool(fav)), int(cid)))
        else:
            self.db.execute("INSERT INTO contacts (name, number, label, fav) VALUES (?,?,?,?)",
                            (name, number, label or "", int(bool(fav))))
        self.db.commit()
        self._names = None

    def contact_delete(self, cid):
        self.db.execute("DELETE FROM contacts WHERE id=?", (int(cid),))
        self.db.commit()
        self._names = None

    def import_vcf(self, text):
        added = skipped = 0
        have = {(r["name"], r["number"]) for r in self.db.execute("SELECT name, number FROM contacts")}
        for name, number, label in parse_vcf(text):
            number = norm_number(number)
            if not number or (name, number) in have:
                skipped += 1
                continue
            self.db.execute("INSERT INTO contacts (name, number, label) VALUES (?,?,?)", (name, number, label))
            have.add((name, number))
            added += 1
        self.db.commit()
        self._names = None
        return added, skipped

    # ---- messages
    def add_message(self, number, direction, body, ts=None, read=0, status=""):
        cur = self.db.execute("INSERT INTO messages (number, dir, body, ts, read, status) VALUES (?,?,?,?,?,?)",
                              (norm_number(number), direction, body, int(ts or time.time()), read, status))
        self.db.commit()
        return cur.lastrowid

    def set_message_status(self, mid, status):
        self.db.execute("UPDATE messages SET status=? WHERE id=?", (status, mid))
        self.db.commit()

    def threads(self, limit=40):
        rows = self.db.execute("""
            SELECT m.number, m.body, m.ts, m.dir, m.status,
                   (SELECT COUNT(*) FROM messages u WHERE u.number=m.number AND u.read=0 AND u.dir='in') AS unread
            FROM messages m
            WHERE m.id = (SELECT id FROM messages x WHERE x.number=m.number ORDER BY ts DESC, id DESC LIMIT 1)
            ORDER BY m.ts DESC LIMIT ?""", (limit,))
        return [dict(r) for r in rows]

    def thread(self, number, limit=100):
        rows = self.db.execute("SELECT id, dir, body, ts, status FROM messages WHERE number=? "
                               "ORDER BY ts DESC, id DESC LIMIT ?", (norm_number(number), limit))
        return [dict(r) for r in rows][::-1]

    def mark_read(self, number):
        self.db.execute("UPDATE messages SET read=1 WHERE number=? AND read=0", (norm_number(number),))
        self.db.commit()

    def delete_thread(self, number):
        self.db.execute("DELETE FROM messages WHERE number=?", (norm_number(number),))
        self.db.commit()

    def unread_count(self):
        return self.db.execute("SELECT COUNT(*) FROM messages WHERE read=0 AND dir='in'").fetchone()[0]

    # ---- fragments of long texts
    def add_fragment(self, sender, ref, total, seq, body, ts):
        self.db.execute("INSERT OR REPLACE INTO fragments VALUES (?,?,?,?,?,?)",
                        (sender, ref, total, seq, body, ts))
        self.db.commit()
        parts = self.db.execute("SELECT seq, body, ts FROM fragments WHERE sender=? AND ref=? AND total=? "
                                "ORDER BY seq", (sender, ref, total)).fetchall()
        if len(parts) == total:
            self.db.execute("DELETE FROM fragments WHERE sender=? AND ref=? AND total=?", (sender, ref, total))
            self.db.commit()
            return "".join(p["body"] for p in parts), min(p["ts"] or 0 for p in parts)
        return None

    def stale_fragments(self, older_than):
        """Long texts still missing parts after a day: deliver what arrived."""
        out = []
        groups = self.db.execute("SELECT sender, ref, total, MIN(ts) AS ts FROM fragments GROUP BY sender, ref, total "
                                 "HAVING MAX(ts) < ?", (older_than,)).fetchall()
        for g in groups:
            parts = {r["seq"]: r["body"] for r in self.db.execute(
                "SELECT seq, body FROM fragments WHERE sender=? AND ref=? AND total=?", (g["sender"], g["ref"], g["total"]))}
            text = "".join(parts.get(i, " [part missing] ") for i in range(1, g["total"] + 1))
            self.db.execute("DELETE FROM fragments WHERE sender=? AND ref=? AND total=?", (g["sender"], g["ref"], g["total"]))
            out.append((g["sender"], text, g["ts"]))
        self.db.commit()
        return out

    # ---- calls
    def add_call(self, number, direction, status, ts, dur):
        self.db.execute("INSERT INTO calls (number, dir, status, ts, dur) VALUES (?,?,?,?,?)",
                        (norm_number(number), direction, status, int(ts), int(dur)))
        self.db.commit()

    def calls(self, limit=50):
        return [dict(r) for r in self.db.execute(
            "SELECT id, number, dir, status, ts, dur, seen FROM calls ORDER BY ts DESC, id DESC LIMIT ?", (limit,))]

    def missed_unseen(self):
        return self.db.execute("SELECT COUNT(*) FROM calls WHERE status='missed' AND seen=0").fetchone()[0]

    def calls_seen(self):
        self.db.execute("UPDATE calls SET seen=1 WHERE seen=0")
        self.db.commit()

    def clear_calls(self):
        self.db.execute("DELETE FROM calls")
        self.db.commit()


# ---------------------------------------------------------------- vCard
def _unfold(text):
    lines = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        elif lines and lines[-1].endswith("=") and "QUOTED-PRINTABLE" in lines[-1].split(":", 1)[0].upper():
            lines[-1] = lines[-1][:-1] + raw              # quoted-printable soft line break
        else:
            lines.append(raw)
    return lines


def _value(params, value):
    p = params.upper()
    if "QUOTED-PRINTABLE" in p:
        cs = "utf-8"
        m = re.search(r"CHARSET=([^;:]+)", params, re.I)
        if m:
            cs = m.group(1)
        try:
            return quopri.decodestring(value.encode("latin-1", errors="replace")).decode(cs, errors="replace")
        except LookupError:
            return quopri.decodestring(value.encode()).decode("utf-8", errors="replace")
    return value.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ")


def parse_vcf(text):
    """Yield (name, number, label) for each phone number in a .vcf export."""
    card = None
    for line in _unfold(text):
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        name, _, params = key.partition(";")
        name = name.upper().split(".")[-1]                # item1.TEL -> TEL
        if name == "BEGIN":
            card = {"fn": "", "n": "", "org": "", "tels": []}
        elif card is None:
            continue
        elif name == "FN":
            card["fn"] = _value(params, value).strip()
        elif name == "N":
            parts = [p.strip() for p in _value(params, value).split(";")]
            card["n"] = " ".join(p for p in (parts[1:2] + parts[0:1]) if p)
        elif name == "ORG":
            card["org"] = _value(params, value).split(";")[0].strip()
        elif name == "TEL":
            label = ""
            for t in ("CELL", "MOBILE", "HOME", "WORK", "MAIN"):
                if t in params.upper():
                    label = {"CELL": "mobile", "MOBILE": "mobile"}.get(t, t.lower())
                    break
            num = value.strip()
            if num.lower().startswith("tel:"):
                num = num[4:]
            card["tels"].append((num, label))
        elif name == "END" and value.strip().upper() == "VCARD":
            nm = card["fn"] or card["n"] or card["org"]
            if nm:
                for num, label in card["tels"]:
                    yield nm, num, label
            card = None
