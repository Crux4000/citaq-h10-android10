/* kiosk-phone-card - a phone for Home Assistant, driven by the kiosk's phoned daemon (MQTT).
 * Part of citaq-h10-android10 (device/phone/, docs/PHONE.md). Add it as a dashboard resource (JavaScript module).
 *
 *   type: custom:kiosk-phone-card
 *   full_height: true          # fill a panel view (kiosk)
 *   entity_prefix: kiosk_phone # default
 */
const KP_VERSION = "0.1.3";
const OPERATORS = { 50501: "Telstra", 50511: "Telstra", 50571: "Telstra", 50572: "Telstra", 50502: "Optus",
  50590: "Optus", 50503: "Vodafone", 50506: "Vodafone", 50512: "Vodafone" };

const GSM7 = "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà";
const GSM7_EXT = "\f^{}\\[~]|€";
const T9 = { a: 2, b: 2, c: 2, d: 3, e: 3, f: 3, g: 4, h: 4, i: 4, j: 5, k: 5, l: 5, m: 6, n: 6, o: 6,
  p: 7, q: 7, r: 7, s: 7, t: 8, u: 8, v: 8, w: 9, x: 9, y: 9, z: 9 };
const KEYS = [["1", ""], ["2", "ABC"], ["3", "DEF"], ["4", "GHI"], ["5", "JKL"], ["6", "MNO"],
  ["7", "PQRS"], ["8", "TUV"], ["9", "WXYZ"], ["*", ""], ["0", "+"], ["#", ""]];

const ICON = {
  phone: "M6.62,10.79C8.06,13.62 10.38,15.94 13.21,17.38L15.41,15.18C15.69,14.9 16.08,14.82 16.43,14.93C17.55,15.3 18.75,15.5 20,15.5A1,1 0 0,1 21,16.5V20A1,1 0 0,1 20,21A17,17 0 0,1 3,4A1,1 0 0,1 4,3H7.5A1,1 0 0,1 8.5,4C8.5,5.25 8.7,6.45 9.07,7.57C9.18,7.92 9.1,8.31 8.82,8.59L6.62,10.79Z",
  hangup: "M12,9C10.4,9 8.85,9.25 7.4,9.72V12.82C7.4,13.22 7.17,13.56 6.84,13.72C5.86,14.21 4.97,14.84 4.17,15.57C4,15.75 3.75,15.86 3.5,15.86C3.2,15.86 2.95,15.74 2.77,15.56L0.29,13.08C0.11,12.9 0,12.65 0,12.38C0,12.1 0.11,11.85 0.29,11.67C3.34,8.77 7.46,7 12,7C16.54,7 20.66,8.77 23.71,11.67C23.89,11.85 24,12.1 24,12.38C24,12.65 23.89,12.9 23.71,13.08L21.23,15.56C21.05,15.74 20.8,15.86 20.5,15.86C20.25,15.86 20,15.75 19.82,15.57C19.03,14.84 18.14,14.21 17.16,13.72C16.83,13.56 16.6,13.22 16.6,12.82V9.72C15.15,9.25 13.6,9 12,9Z",
  keypad: "M12,19A2,2 0 0,0 10,21A2,2 0 0,0 12,23A2,2 0 0,0 14,21A2,2 0 0,0 12,19M6,1A2,2 0 0,0 4,3A2,2 0 0,0 6,5A2,2 0 0,0 8,3A2,2 0 0,0 6,1M6,7A2,2 0 0,0 4,9A2,2 0 0,0 6,11A2,2 0 0,0 8,9A2,2 0 0,0 6,7M6,13A2,2 0 0,0 4,15A2,2 0 0,0 6,17A2,2 0 0,0 8,15A2,2 0 0,0 6,13M18,5A2,2 0 0,0 20,3A2,2 0 0,0 18,1A2,2 0 0,0 16,3A2,2 0 0,0 18,5M12,13A2,2 0 0,0 10,15A2,2 0 0,0 12,17A2,2 0 0,0 14,15A2,2 0 0,0 12,13M18,13A2,2 0 0,0 16,15A2,2 0 0,0 18,17A2,2 0 0,0 20,15A2,2 0 0,0 18,13M18,7A2,2 0 0,0 16,9A2,2 0 0,0 18,11A2,2 0 0,0 20,9A2,2 0 0,0 18,7M12,7A2,2 0 0,0 10,9A2,2 0 0,0 12,11A2,2 0 0,0 14,9A2,2 0 0,0 12,7M12,1A2,2 0 0,0 10,3A2,2 0 0,0 12,5A2,2 0 0,0 14,3A2,2 0 0,0 12,1Z",
  recents: "M13.5,8H12V13L16.28,15.54L17,14.33L13.5,12.25V8M13,3A9,9 0 0,0 4,12H1L4.96,16.03L9,12H6A7,7 0 0,1 13,5A7,7 0 0,1 20,12A7,7 0 0,1 13,19C11.07,19 9.32,18.21 8.06,16.94L6.64,18.36C8.27,20 10.5,21 13,21A9,9 0 0,0 22,12A9,9 0 0,0 13,3",
  message: "M20,2H4A2,2 0 0,0 2,4V22L6,18H20A2,2 0 0,0 22,16V4C22,2.89 21.1,2 20,2Z",
  contacts: "M12,4A4,4 0 0,1 16,8A4,4 0 0,1 12,12A4,4 0 0,1 8,8A4,4 0 0,1 12,4M12,14C16.42,14 20,15.79 20,18V20H4V18C4,15.79 7.58,14 12,14Z",
  settings: "M12,15.5A3.5,3.5 0 0,1 8.5,12A3.5,3.5 0 0,1 12,8.5A3.5,3.5 0 0,1 15.5,12A3.5,3.5 0 0,1 12,15.5M19.43,12.97C19.47,12.65 19.5,12.33 19.5,12C19.5,11.67 19.47,11.34 19.43,11L21.54,9.37C21.73,9.22 21.78,8.95 21.66,8.73L19.66,5.27C19.54,5.05 19.27,4.96 19.05,5.05L16.56,6.05C16.04,5.66 15.5,5.32 14.87,5.07L14.5,2.42C14.46,2.18 14.25,2 14,2H10C9.75,2 9.54,2.18 9.5,2.42L9.13,5.07C8.5,5.32 7.96,5.66 7.44,6.05L4.95,5.05C4.73,4.96 4.46,5.05 4.34,5.27L2.34,8.73C2.21,8.95 2.27,9.22 2.46,9.37L4.57,11C4.53,11.34 4.5,11.67 4.5,12C4.5,12.33 4.53,12.65 4.57,12.97L2.46,14.63C2.27,14.78 2.21,15.05 2.34,15.27L4.34,18.73C4.46,18.95 4.73,19.03 4.95,18.95L7.44,17.94C7.96,18.34 8.5,18.68 9.13,18.93L9.5,21.58C9.54,21.82 9.75,22 10,22H14C14.25,22 14.46,21.82 14.5,21.58L14.87,18.93C15.5,18.67 16.04,18.34 16.56,17.94L19.05,18.95C19.27,19.03 19.54,18.95 19.66,18.73L21.66,15.27C21.78,15.05 21.73,14.78 21.54,14.63L19.43,12.97Z",
  back: "M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",
  send: "M2,21L23,12L2,3V10L17,12L2,14V21Z",
  backspace: "M22,3H7C6.31,3 5.77,3.35 5.41,3.88L0,12L5.41,20.11C5.77,20.64 6.31,21 7,21H22A2,2 0 0,0 24,19V5A2,2 0 0,0 22,3M19,15.59L17.59,17L14,13.41L10.41,17L9,15.59L12.59,12L9,8.41L10.41,7L14,10.59L17.59,7L19,8.41L15.41,12",
  mic_off: "M19,11C19,12.19 18.66,13.3 18.1,14.28L16.87,13.05C17.14,12.43 17.3,11.74 17.3,11H19M15,11.16L9,5.18V5A3,3 0 0,1 12,2A3,3 0 0,1 15,5V11L15,11.16M4.27,3L21,19.73L19.73,21L15.54,16.81C14.77,17.27 13.91,17.58 13,17.72V21H11V17.72C7.72,17.23 5,14.41 5,11H6.7C6.7,14 9.24,16.1 12,16.1C12.81,16.1 13.6,15.91 14.31,15.58L12.65,13.92L12,14A3,3 0 0,1 9,11V10.28L3,4.27L4.27,3Z",
  star: "M12,17.27L18.18,21L16.54,13.64L22,8.24L14.81,7.62L12,1L9.19,7.62L2,8.24L7.45,13.64L5.82,21L12,17.27Z",
  plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  del: "M19,4H15.5L14.5,3H9.5L8.5,4H5V6H19M6,19A2,2 0 0,0 8,21H16A2,2 0 0,0 18,19V7H6V19Z",
  edit: "M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z",
  in: "M20,5.41L18.59,4L7,15.59V9H5V19H15V17H8.41L20,5.41Z",
  out: "M9,5V7H15.59L4,18.59L5.41,20L17,8.41V15H19V5H9Z",
  missed: "M23.71,16.67C20.66,13.78 16.54,12 12,12C7.46,12 3.34,13.78 0.29,16.67C0.11,16.85 0,17.1 0,17.38C0,17.66 0.11,17.91 0.29,18.09L2.77,20.57C2.95,20.75 3.2,20.86 3.5,20.86C3.75,20.86 4,20.75 4.18,20.58C4.97,19.84 5.87,19.22 6.84,18.73C7.17,18.57 7.4,18.23 7.4,17.83V14.73C8.85,14.25 10.39,14 12,14C13.6,14 15.15,14.25 16.6,14.72V17.82C16.6,18.21 16.83,18.56 17.16,18.72C18.14,19.21 19.03,19.84 19.83,20.57C20,20.75 20.25,20.85 20.5,20.85C20.8,20.85 21.05,20.74 21.23,20.56L23.71,18.08C23.89,17.9 24,17.65 24,17.37C24,17.09 23.89,16.84 23.71,16.67M6.5,5.5L12,11L19,4L18,3L12,9L7.5,4.5H11V3H5V9H6.5V5.5Z",
};
const svg = (name, size = 24) => `<svg viewBox="0 0 24 24" width="${size}" height="${size}" aria-hidden="true"><path d="${ICON[name]}"/></svg>`;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function normNumber(n) {
  let s = String(n || "").trim();
  if (/[a-z]/i.test(s)) return s;
  const plus = s.startsWith("+");
  const d = s.replace(/[^0-9*#]/g, "");
  if (plus) return "+" + d;
  if (d.startsWith("0011")) return "+" + d.slice(4);
  if (/^0[2-478]\d{8}$/.test(d)) return "+61" + d.slice(1);
  if (/^61[2-478]\d{8}$/.test(d)) return "+" + d;
  return d;
}
function prettyNumber(n) {
  let m = /^\+614(\d{2})(\d{3})(\d{3})$/.exec(n || "");
  if (m) return `04${m[1]} ${m[2]} ${m[3]}`;
  m = /^\+61([2378])(\d{4})(\d{4})$/.exec(n || "");
  if (m) return `(0${m[1]}) ${m[2]} ${m[3]}`;
  return n || "";
}
function smsInfo(text) {
  let septets = 0, gsm = true;
  for (const ch of text) {
    if (GSM7.includes(ch)) septets += 1;
    else if (GSM7_EXT.includes(ch)) septets += 2;
    else { gsm = false; break; }
  }
  if (gsm) return { len: septets, per: septets <= 160 ? 160 : 153, parts: septets <= 160 ? 1 : Math.ceil(septets / 153) };
  let units = 0;
  for (const ch of text) units += ch.length;
  return { len: units, per: units <= 70 ? 70 : 67, parts: units <= 70 ? 1 : Math.ceil(units / 67), ucs2: true };
}
function when(ts, withTime = false) {
  if (!ts) return "";
  const d = new Date(ts * 1000), now = new Date();
  const t = d.toLocaleTimeString("en-AU", { hour: "numeric", minute: "2-digit" });
  const day = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  if (d.getTime() >= day) return t;
  if (d.getTime() >= day - 86400000) return withTime ? `Yesterday ${t}` : "Yesterday";
  if (d.getTime() >= day - 6 * 86400000) return d.toLocaleDateString("en-AU", { weekday: "short" }) + (withTime ? ` ${t}` : "");
  return d.toLocaleDateString("en-AU", { day: "numeric", month: "short" }) + (withTime ? ` ${t}` : "");
}
function dur(s) {
  s = Math.max(0, Math.round(s || 0));
  const m = Math.floor(s / 60), h = Math.floor(m / 60);
  return h ? `${h}:${String(m % 60).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}` : `${m}:${String(s % 60).padStart(2, "0")}`;
}
function initials(name, number) {
  if (!name) return /[a-z]/i.test(number || "") ? number.trim()[0].toUpperCase() : "#";
  const w = name.trim().split(/\s+/);
  return ((w[0] || "")[0] + ((w[1] || "")[0] || "")).toUpperCase();
}
function hue(str) {
  let h = 0;
  for (const c of String(str)) h = (h * 31 + c.charCodeAt(0)) % 360;
  return h;
}
const t9 = (name) => name.toLowerCase().split(/\s+/).map((w) => [...w].map((c) => T9[c] || (/\d/.test(c) ? c : "")).join(""));

class KioskPhoneCard extends HTMLElement {
  setConfig(config) {
    this._cfg = { entity_prefix: "kiosk_phone", topic: "kiosk_phone", full_height: false, ...config };
    this._ui = { tab: "keypad", dial: "", thread: null, newMsg: false, newTo: "", draft: {}, edit: null,
      contact: null, search: "", dtmf: false, dtmfShown: "", toast: null };
    this._sig = "";
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (e) => this._click(e));
      this.shadowRoot.addEventListener("input", (e) => this._input(e));
      this.shadowRoot.addEventListener("keydown", (e) => this._key(e));
      this.shadowRoot.addEventListener("change", (e) => this._change(e));
      this.shadowRoot.addEventListener("pointerdown", (e) => this._press(e, true));
      this.shadowRoot.addEventListener("pointerup", (e) => this._press(e, false));
    }
  }
  getCardSize() { return 10; }
  getGridOptions() { return { columns: "full", rows: 8, min_rows: 6 }; }
  static getStubConfig() { return { full_height: true }; }

  set hass(h) {
    this._hass = h;
    const p = this._cfg.entity_prefix;
    const ids = [`sensor.${p}_call`, `sensor.${p}_signal`, `sensor.${p}_threads`, `sensor.${p}_contacts`,
      `sensor.${p}_calls`, `sensor.${p}_view`, `sensor.${p}_unread_texts`, `sensor.${p}_missed_calls`, `binary_sensor.${p}_modem`,
      `select.${p}_call_voice`, `select.${p}_call_audio`, `number.${p}_call_volume`, `number.${p}_mic_boost`,
      `event.${p}_event`];
    const sig = ids.map((i) => { const s = h.states[i]; return s ? s.last_updated + s.state : "-"; }).join("|");
    if (sig === this._sig) return;
    const evOld = this._sig.split("|")[13];
    this._sig = sig;
    this._onEvent(evOld);
    this._autoRead();
    this._render();
  }

  // ------------------------------------------------------------------ data
  _st(kind, name) { return this._hass?.states[`${kind}.${this._cfg.entity_prefix}_${name}`]; }
  _attr(name) { return this._st("sensor", name)?.attributes || {}; }
  get _call() {
    const e = this._st("sensor", "call");
    if (!e || ["idle", "unknown", "unavailable"].includes(e.state)) return null;
    return { ...e.attributes, state: e.state };
  }
  get _contacts() { return (this._attr("contacts").contacts || []).map(([id, name, number, label, fav]) => ({ id, name, number, label, fav })); }
  _name(number) {
    const n = normNumber(number);
    const c = this._contacts.find((x) => x.number === n);
    return c ? c.name : "";
  }
  _send(action, data = {}) {
    if (!this._hass) return;
    // notify.send_message works for non-admin users (the kiosk's login); mqtt.publish is admin-only.
    const ent = `notify.${this._cfg.entity_prefix}_command`;
    if (!this._hass.states[ent]) { this._toast("Phone service not set up (no " + ent + ")"); return; }
    this._hass.callService("notify", "send_message", { entity_id: ent, message: JSON.stringify({ action, ...data }) })
      .catch((e) => this._toast(`Couldn't send to the phone: ${e.message || e}`));
  }
  _toast(msg) {
    this._ui.toast = msg;
    clearTimeout(this._toastT);
    this._toastT = setTimeout(() => { this._ui.toast = null; this._render(); }, 4000);
    this._render();
  }
  _onEvent(old) {
    const ev = this._st("event", "event");
    if (!ev || !old || old === "-" || old === ev.last_updated + ev.state) return;
    const a = ev.attributes;
    const who = a.name || prettyNumber(a.number);
    if (a.event_type === "error") this._toast(a.error);
    else if (a.event_type === "call_failed") this._toast(`Call failed${a.error ? ": " + a.error : ""}`);
    else if (a.event_type === "sms_failed") this._toast(`Text to ${who} failed`);
    else if (a.event_type === "contacts_imported") this._toast(`Imported ${a.added} contact numbers (${a.skipped} skipped)`);
  }
  _autoRead() {
    const v = this._attr("view");
    if (this._ui.tab !== "messages" || !this._ui.thread || v.number !== this._ui.thread) return;
    const th = (this._attr("threads").threads || []).find((t) => t.n === this._ui.thread);
    if (th && th.u > 0 && this._lastRead !== v.seq) { this._lastRead = v.seq; this._send("read", { number: this._ui.thread }); }
  }

  // ------------------------------------------------------------------ events
  _press(e, down) {
    const k = e.target.closest("[data-key='0']");
    if (!k) return;
    clearTimeout(this._longT);
    if (down) this._longT = setTimeout(() => { this._long = true; this._addDigit("+"); }, 600);
  }
  _addDigit(d) {
    const u = this._ui;
    if (this._call && this._call.state === "active") { u.dtmfShown += d; this._send("dtmf", { digits: d }); this._render(); return; }
    u.dial += d;
    this._render();
  }
  _click(e) {
    const el = e.target.closest("[data-act]");
    if (!el) return;
    const a = el.dataset.act, v = el.dataset.v, u = this._ui;
    switch (a) {
      case "tab":
        u.tab = v; u.thread = null; u.newMsg = false; u.edit = null; u.contact = null;
        if (v === "recents" && Number(this._attr("calls").missed) > 0) this._send("calls_seen");
        break;
      case "key":
        if (this._long) { this._long = false; return; }
        return this._addDigit(v);
      case "bksp": u.dial = u.dial.slice(0, -1); break;
      case "clear": u.dial = ""; break;
      case "call": {
        const n = v || u.dial;
        if (!normNumber(n)) return this._toast("Type a number first");
        this._send("dial", { number: n });
        if (!v) u.dial = "";
        break;
      }
      case "answer": this._send("answer"); break;
      case "hangup": this._send("hangup"); u.dtmf = false; u.dtmfShown = ""; break;
      case "mute": this._send("mute", { on: !this._call?.muted }); break;
      case "dtmfpad": u.dtmf = !u.dtmf; break;
      case "text": this._openThread(v || u.dial); break;
      case "thread": this._openThread(v); break;
      case "back":
        if (u.thread) { u.thread = null; this._send("view", { number: "" }); }
        else if (u.newMsg) u.newMsg = false;
        else if (u.edit) u.edit = null;
        else if (u.contact) u.contact = null;
        break;
      case "newmsg": u.newMsg = true; u.newTo = ""; break;
      case "newto": this._openThread(v || u.newTo); break;
      case "sendsms": return this._sendSms();
      case "retry": this._send("sms", { number: u.thread, text: el.dataset.body }); return;
      case "delthread":
        if (confirm("Delete this whole conversation?")) { this._send("delete_thread", { number: u.thread }); u.thread = null; }
        break;
      case "contact": u.contact = Number(v); break;
      case "addcontact": u.edit = { id: null, name: "", number: v || "", label: "", fav: 0 }; break;
      case "editcontact": { const c = this._contacts.find((x) => x.id === Number(v)); if (c) u.edit = { ...c }; break; }
      case "savecontact": return this._saveContact();
      case "delcontact":
        if (confirm("Delete this contact?")) { this._send("contact_delete", { id: Number(v) }); u.contact = null; }
        break;
      case "import": this.shadowRoot.getElementById("vcf").click(); return;
      case "opt": {
        const [kind, val] = [el.dataset.kind, v];
        this._send(kind === "voice" ? "set_voice" : "set_audio", { value: val });
        return;
      }
      case "refresh": this._send("refresh"); this._toast("Asked the phone to refresh"); return;
      case "clearcalls": if (confirm("Clear the call log?")) this._send("clear_calls"); return;
      default: return;
    }
    this._render();
  }
  _input(e) {
    const t = e.target, u = this._ui;
    if (t.id === "dial") { u.dial = t.value.replace(/[^0-9+*#]/g, ""); this._render(); }
    else if (t.id === "compose") {
      u.draft[u.thread] = t.value;
      const c = this.shadowRoot.getElementById("count");
      if (c) c.textContent = this._countText(t.value);
      t.style.height = "auto"; t.style.height = Math.min(t.scrollHeight, 140) + "px";
    } else if (t.id === "search") { u.search = t.value; this._render(); }
    else if (t.id === "newto") { u.newTo = t.value; this._render(); }
    else if (t.dataset.field && u.edit) u.edit[t.dataset.field] = t.type === "checkbox" ? (t.checked ? 1 : 0) : t.value;
  }
  _change(e) {
    const t = e.target;
    if (t.id === "vcf" && t.files?.[0]) {
      const f = t.files[0];
      if (f.size > 900000) { this._toast("That file is too big (over 900 kB) - export fewer contacts"); return; }
      f.text().then((txt) => { this._send("import_vcf", { vcf: txt }); this._toast("Importing contacts…"); });
      t.value = "";
    } else if (t.dataset.field && this._ui.edit && t.type === "checkbox") this._ui.edit.fav = t.checked ? 1 : 0;
    else if (t.id === "vol" || t.id === "boost") {
      this._hass.callService("number", "set_value", { entity_id: `number.${this._cfg.entity_prefix}_${t.id === "vol" ? "call_volume" : "mic_boost"}`, value: Number(t.value) });
    }
  }
  _key(e) {
    if (e.key !== "Enter") return;
    const t = e.target;
    if (t.id === "dial") { e.preventDefault(); this._click({ target: this.shadowRoot.querySelector("[data-act='call']") }); }
    else if (t.id === "compose" && !e.shiftKey && this._wide()) { e.preventDefault(); this._sendSms(); }
    else if (t.id === "newto") { e.preventDefault(); this._openThread(this._ui.newTo); this._render(); }
  }
  _openThread(number) {
    const n = normNumber(number);
    if (!n) return this._toast("Pick a contact or type a number");
    const u = this._ui;
    u.tab = "messages"; u.thread = n; u.newMsg = false; u.contact = null;
    this._send("view", { number: n });
    this._render();
    setTimeout(() => this.shadowRoot.getElementById("compose")?.focus(), 50);
  }
  _sendSms() {
    const u = this._ui, text = (u.draft[u.thread] || "").trim();
    if (!text) return;
    this._send("sms", { number: u.thread, text });
    u.draft[u.thread] = "";
    this._render();
  }
  _saveContact() {
    const c = this._ui.edit;
    if (!c.name.trim() || !normNumber(c.number)) return this._toast("A contact needs a name and a number");
    this._send("contact_save", { id: c.id, name: c.name.trim(), number: c.number, label: c.label || "", fav: c.fav ? 1 : 0 });
    this._ui.edit = null;
    this._render();
  }
  _countText(text) {
    if (!text) return "";
    const i = smsInfo(text);
    return `${i.len}/${i.parts * i.per}${i.parts > 1 ? ` · ${i.parts} texts` : ""}${i.ucs2 ? " · emoji mode" : ""}`;
  }
  _wide() { return this.getBoundingClientRect().width >= 720; }

  // ------------------------------------------------------------------ render
  _render() {
    if (!this._hass || !this.shadowRoot) return;
    const root = this.shadowRoot;
    const act = root.activeElement;
    const focus = act && act.id ? { id: act.id, s: act.selectionStart, e: act.selectionEnd } : null;
    const scroller = root.querySelector(".scroll");
    const keepScroll = scroller && this._lastView === this._viewKey() ? scroller.scrollTop : null;
    root.innerHTML = `<style>${CSS}</style>
      <ha-card class="${this._cfg.full_height ? "full" : ""} ${this._wide() ? "wide" : ""}">
        ${this._status()}
        <div class="body">${this._nav()}<main>${this._main()}</main></div>
        ${this._overlay()}
        ${this._ui.toast ? `<div class="toast">${esc(this._ui.toast)}</div>` : ""}
        <input type="file" id="vcf" accept=".vcf,text/vcard,text/x-vcard" hidden>
      </ha-card>`;
    if (focus) {
      const el = root.getElementById(focus.id);
      if (el) { el.focus(); try { el.setSelectionRange(focus.s, focus.e); } catch (_) { /* not a text field */ } }
    }
    const sc = root.querySelector(".scroll");
    if (sc) {
      if (keepScroll !== null) sc.scrollTop = keepScroll;
      else if (sc.classList.contains("bottom")) sc.scrollTop = sc.scrollHeight;
    }
    this._lastView = this._viewKey();
    const ta = root.getElementById("compose");
    if (ta) { ta.style.height = "auto"; ta.style.height = Math.min(ta.scrollHeight, 140) + "px"; }
    clearTimeout(this._tick);
    if (this._call && this._call.answered) this._tick = setTimeout(() => this._render(), 1000);
  }
  _viewKey() { const u = this._ui; return [u.tab, u.thread, u.newMsg, u.contact, !!u.edit].join("/"); }

  _status() {
    const modem = this._st("binary_sensor", "modem"), sig = this._attr("signal");
    const online = modem && modem.state === "on";
    const dbm = sig.dbm;
    const bars = dbm == null ? 0 : dbm >= -75 ? 4 : dbm >= -85 ? 3 : dbm >= -95 ? 2 : dbm >= -105 ? 1 : 0;
    const daemon = modem && modem.state !== "unavailable";
    const op = OPERATORS[sig.operator] || sig.operator;
    let label = !daemon ? "Phone service offline" : !online ? "Modem not connected" : `${esc(op || "No network")} ${esc(sig.act || "")}`;
    if (online && sig.reg && !["home", "roaming"].includes(sig.reg)) label += ` · ${esc(sig.reg)}`;
    return `<div class="status ${online ? "" : "warn"}">
      <span class="bars b${bars}" title="${dbm ?? "?"} dBm"><i></i><i></i><i></i><i></i></span>
      <span>${label}</span><span class="grow"></span>
      ${this._cfg.title ? `<span class="title">${esc(this._cfg.title)}</span>` : ""}</div>`;
  }
  _nav() {
    const unread = Number(this._st("sensor", "unread_texts")?.state) || 0;
    const missed = Number(this._st("sensor", "missed_calls")?.state) || 0;
    const tabs = [["keypad", "Keypad", 0], ["recents", "Recents", missed], ["messages", "Messages", unread],
      ["contacts", "Contacts", 0], ["settings", "Settings", 0]];
    return `<nav>${tabs.map(([id, label, badge]) => `<button class="tab ${this._ui.tab === id ? "on" : ""}" data-act="tab" data-v="${id}">
      ${svg(id === "messages" ? "message" : id)}${badge ? `<b class="badge">${badge > 99 ? "99+" : badge}</b>` : ""}<span>${label}</span></button>`).join("")}</nav>`;
  }
  _main() {
    switch (this._ui.tab) {
      case "recents": return this._recents();
      case "messages": return this._messages();
      case "contacts": return this._contactsView();
      case "settings": return this._settings();
      default: return this._keypad();
    }
  }

  _avatar(name, number, cls = "") {
    return `<span class="av ${cls}" style="--h:${hue(name || number)}">${esc(initials(name, number))}</span>`;
  }
  _who(name, number) {
    return name ? `<b>${esc(name)}</b>` : `<b>${esc(prettyNumber(number) || "Unknown")}</b>`;
  }

  _pad(act = "key") {
    return `<div class="pad">${KEYS.map(([k, l]) => `<button class="k" data-act="${act}" data-v="${k}" data-key="${k}">
      <span>${k}</span><small>${l || "&nbsp;"}</small></button>`).join("")}</div>`;
  }
  _keypad() {
    const u = this._ui, d = u.dial;
    let sugg = [];
    if (d.length >= 2) {
      const digits = d.replace(/[^0-9]/g, "");
      sugg = this._contacts.filter((c) => c.number.replace(/^\+61/, "0").includes(digits) || c.number.includes(digits)
        || t9(c.name).some((w) => w.startsWith(digits))).slice(0, 3);
    }
    const name = this._name(d);
    const sub = name ? esc(name)
      : d ? `<button class="link small" data-act="addcontact" data-v="${esc(d)}">${svg("plus", 14)} Add to contacts</button>` : "&nbsp;";
    return `<div class="dialer">
      <div class="dialtop">
        <input id="dial" type="tel" inputmode="tel" autocomplete="off" value="${esc(d)}" placeholder="Enter a number">
        <div class="dialname">${sub}</div>
        ${sugg.length ? `<div class="sugg">${sugg.map((c) => `<button class="chip" data-act="call" data-v="${esc(c.number)}">${svg("phone", 16)} ${esc(c.name)} <small>${esc(prettyNumber(c.number))}</small></button>`).join("")}</div>` : ""}
      </div>
      ${this._pad()}
      <div class="dialrow">
        <button class="round ghost" data-act="text" ${d ? "" : "disabled"} title="Text this number">${svg("message")}</button>
        <button class="round go" data-act="call" title="Call">${svg("phone", 30)}</button>
        <button class="round ghost" data-act="bksp" ${d ? "" : "disabled"} title="Delete">${svg("backspace")}</button>
      </div>
    </div>`;
  }

  _recents() {
    const calls = this._attr("calls").calls || [];
    if (!calls.length) return `<div class="empty">${svg("recents", 48)}<p>No calls yet</p></div>`;
    const icon = { in: "in", out: "out" };
    return `<div class="scroll"><div class="list">${calls.map((c) => {
      const missed = c.s === "missed" || c.s === "rejected";
      const nm = c.name || this._name(c.n);
      const sub = { missed: "Missed", rejected: "Declined", "no answer": "No answer", failed: "Failed", cancelled: "Cancelled" }[c.s]
        || (c.dur ? dur(c.dur) : "");
      return `<div class="row">
        ${this._avatar(nm, c.n)}
        <button class="rowmain" data-act="call" data-v="${esc(c.n)}">
          <span class="${missed ? "miss" : ""}">${this._who(nm, c.n)}</span>
          <small><span class="dir ${missed ? "miss" : ""}">${svg(missed && c.d === "in" ? "missed" : icon[c.d], 14)}</span>${esc(sub)} · ${esc(when(c.ts, true))}</small>
        </button>
        <button class="icon" data-act="text" data-v="${esc(c.n)}" title="Text">${svg("message", 20)}</button>
        <button class="icon go" data-act="call" data-v="${esc(c.n)}" title="Call">${svg("phone", 20)}</button>
      </div>`;
    }).join("")}</div>
    <div class="center"><button class="link small" data-act="clearcalls">Clear call log</button></div></div>`;
  }

  _messages() {
    const u = this._ui;
    if (u.thread) return this._thread();
    if (u.newMsg) {
      const q = u.newTo.toLowerCase();
      const list = q ? this._contacts.filter((c) => c.name.toLowerCase().includes(q) || c.number.includes(q.replace(/^0/, ""))).slice(0, 30) : this._contacts.slice(0, 30);
      return `<div class="head"><button class="icon" data-act="back">${svg("back")}</button><h2>New message</h2></div>
        <div class="newto"><label>To</label><input id="newto" type="text" autocomplete="off" placeholder="Name or number" value="${esc(u.newTo)}">
        <button class="btn" data-act="newto" ${normNumber(u.newTo) && /\d/.test(u.newTo) ? "" : "disabled"}>Next</button></div>
        <div class="scroll"><div class="list">${list.map((c) => `<button class="row rowbtn" data-act="newto" data-v="${esc(c.number)}">
          ${this._avatar(c.name, c.number)}<span class="rowmain">${this._who(c.name)}<small>${esc(c.label || "")} ${esc(prettyNumber(c.number))}</small></span></button>`).join("")}</div></div>`;
    }
    const th = this._attr("threads").threads || [];
    return `<div class="head"><h2>Messages</h2><span class="grow"></span><button class="btn" data-act="newmsg">${svg("plus", 18)} New</button></div>
      ${th.length ? `<div class="scroll"><div class="list">${th.map((t) => {
        const nm = t.name || this._name(t.n);
        return `<button class="row rowbtn ${t.u ? "unread" : ""}" data-act="thread" data-v="${esc(t.n)}">
          ${this._avatar(nm, t.n)}
          <span class="rowmain">${this._who(nm, t.n)}<small>${t.d === "out" ? "You: " : ""}${esc(t.p)}${t.s === "failed" ? ' <em class="miss">· failed</em>' : ""}</small></span>
          <span class="meta"><small>${esc(when(t.ts))}</small>${t.u ? `<b class="badge">${t.u}</b>` : ""}</span></button>`;
      }).join("")}</div></div>` : `<div class="empty">${svg("message", 48)}<p>No messages yet</p></div>`}`;
  }

  _thread() {
    const u = this._ui, v = this._attr("view");
    const n = u.thread, nm = this._name(n);
    const ready = v.number === n;
    const msgs = ready ? v.messages || [] : [];
    let lastDay = "";
    const bubbles = msgs.map((m) => {
      const day = new Date(m.ts * 1000).toDateString();
      const sep = day !== lastDay ? `<div class="day">${esc(new Date(m.ts * 1000).toLocaleDateString("en-AU", { weekday: "long", day: "numeric", month: "long" }))}</div>` : "";
      lastDay = day;
      const st = m.d === "out" ? (m.s === "sending" ? "Sending…" : m.s === "failed" ? "Not sent" : "") : "";
      return `${sep}<div class="bub ${m.d} ${m.s === "failed" ? "failed" : ""}">${esc(m.b).replace(/\n/g, "<br>")}
        <small>${esc(new Date(m.ts * 1000).toLocaleTimeString("en-AU", { hour: "numeric", minute: "2-digit" }))}${st ? " · " + st : ""}</small>
        ${m.s === "failed" ? `<button class="link small" data-act="retry" data-body="${esc(m.b)}">Try again</button>` : ""}</div>`;
    }).join("");
    const draft = u.draft[n] || "";
    const canSend = /^\+?\d/.test(n);
    return `<div class="head"><button class="icon" data-act="back">${svg("back")}</button>
        ${this._avatar(nm, n, "sm")}<div class="htitle">${this._who(nm, n)}${nm ? `<small>${esc(prettyNumber(n))}</small>` : ""}</div>
        <span class="grow"></span>
        ${canSend ? `<button class="icon go" data-act="call" data-v="${esc(n)}" title="Call">${svg("phone")}</button>` : ""}
        ${nm ? "" : canSend ? `<button class="icon" data-act="addcontact" data-v="${esc(n)}" title="Add contact">${svg("plus")}</button>` : ""}
        <button class="icon" data-act="delthread" title="Delete conversation">${svg("del")}</button></div>
      <div class="scroll bottom"><div class="bubbles">${ready ? bubbles || '<div class="empty small">Say hello 👋</div>' : '<div class="empty small">Loading…</div>'}</div></div>
      ${canSend ? `<div class="compose">
        <div class="cbox"><textarea id="compose" rows="1" placeholder="Text message">${esc(draft)}</textarea><small id="count">${esc(this._countText(draft))}</small></div>
        <button class="round go sm" data-act="sendsms" title="Send">${svg("send")}</button></div>`
        : `<div class="compose note">You can't reply to ${esc(n)}</div>`}`;
  }

  _contactsView() {
    const u = this._ui;
    if (u.edit) return this._contactEdit();
    if (u.contact != null) {
      const c = this._contacts.find((x) => x.id === u.contact);
      if (!c) { u.contact = null; return this._contactsView(); }
      return `<div class="head"><button class="icon" data-act="back">${svg("back")}</button><span class="grow"></span>
          <button class="icon" data-act="editcontact" data-v="${c.id}" title="Edit">${svg("edit")}</button>
          <button class="icon" data-act="delcontact" data-v="${c.id}" title="Delete">${svg("del")}</button></div>
        <div class="profile">${this._avatar(c.name, c.number, "lg")}<h2>${esc(c.name)}${c.fav ? ` <span class="star">${svg("star", 20)}</span>` : ""}</h2>
          <p>${esc(c.label)} ${esc(prettyNumber(c.number))}</p>
          <div class="dialrow"><button class="round ghost" data-act="text" data-v="${esc(c.number)}">${svg("message")}</button>
          <button class="round go" data-act="call" data-v="${esc(c.number)}">${svg("phone", 30)}</button></div></div>`;
    }
    const q = u.search.trim().toLowerCase();
    const qd = q.replace(/[^0-9]/g, "");
    let list = this._contacts;
    if (q) list = list.filter((c) => c.name.toLowerCase().includes(q) || (qd && (c.number.includes(qd) || c.number.replace(/^\+61/, "0").includes(qd))));
    const meta = this._attr("contacts");
    let letter = "";
    return `<div class="head"><input id="search" type="search" placeholder="Search ${meta.total || 0} contacts" value="${esc(u.search)}">
        <button class="icon" data-act="addcontact" title="Add contact">${svg("plus")}</button>
        <button class="btn" data-act="import" title="Import a .vcf file exported from your phone">Import</button></div>
      ${meta.total > meta.count ? `<div class="note">Showing ${meta.count} of ${meta.total} (the rest didn't fit in Home Assistant's attribute limit)</div>` : ""}
      ${list.length ? `<div class="scroll"><div class="list">${list.map((c) => {
        let sep = "";
        if (!c.fav && !q) { const l = (c.name[0] || "#").toUpperCase(); if (l !== letter) { letter = l; sep = `<div class="letter">${esc(l)}</div>`; } }
        return `${sep}<div class="row">${this._avatar(c.name, c.number)}
          <button class="rowmain" data-act="contact" data-v="${c.id}"><b>${esc(c.name)}${c.fav ? ` <span class="star">${svg("star", 14)}</span>` : ""}</b><small>${esc(c.label)} ${esc(prettyNumber(c.number))}</small></button>
          <button class="icon" data-act="text" data-v="${esc(c.number)}" title="Text">${svg("message", 20)}</button>
          <button class="icon go" data-act="call" data-v="${esc(c.number)}" title="Call">${svg("phone", 20)}</button></div>`;
      }).join("")}</div></div>` : `<div class="empty">${svg("contacts", 48)}<p>${q ? "No matches" : "No contacts yet. Add one, or Import a .vcf exported from your phone's Contacts app."}</p></div>`}`;
  }
  _contactEdit() {
    const c = this._ui.edit;
    return `<div class="head"><button class="icon" data-act="back">${svg("back")}</button><h2>${c.id ? "Edit contact" : "New contact"}</h2></div>
      <div class="form">
        <label>Name<input data-field="name" id="f_name" type="text" value="${esc(c.name)}" autocomplete="off"></label>
        <label>Number<input data-field="number" id="f_number" type="tel" value="${esc(c.number)}"></label>
        <label>Label<input data-field="label" id="f_label" type="text" value="${esc(c.label)}" placeholder="mobile, home, work…"></label>
        <label class="check"><input data-field="fav" id="f_fav" type="checkbox" ${c.fav ? "checked" : ""}> Favourite (shown first)</label>
        <div class="formbtns"><button class="btn ghost" data-act="back">Cancel</button><button class="btn" data-act="savecontact">Save</button></div>
      </div>`;
  }

  _settings() {
    const voice = this._st("select", "call_voice"), audio = this._st("select", "call_audio");
    const vol = this._st("number", "call_volume"), boost = this._st("number", "mic_boost");
    const sig = this._attr("signal");
    const opts = (ent, kind) => ent ? ent.attributes.options.map((o) => `<button class="chip ${ent.state === o ? "on" : ""}" data-act="opt" data-kind="${kind}" data-v="${esc(o)}">${esc(o)}</button>`).join("") : "<em>not available</em>";
    return `<div class="scroll"><div class="form wide">
      <h3>Call voice</h3><div class="chips">${opts(voice, "voice")}</div>
      <p class="hint">The assistant voices aren't built yet - for now calls use your own voice.</p>
      <h3>Call audio</h3><div class="chips">${opts(audio, "audio")}</div>
      <p class="hint">The Echo Dot route is coming next - for now calls use the kiosk.</p>
      <h3>Call volume <small>${vol ? vol.state : "?"} / 7 · applies from the next call</small></h3>
      <input id="vol" type="range" min="1" max="7" step="1" value="${vol ? Number(vol.state) : 7}">
      <h3>Mic boost <small>${boost ? boost.state : "?"} / 8</small></h3>
      <input id="boost" type="range" min="0" max="8" step="1" value="${boost ? Number(boost.state) : 2}">
      <h3>Modem</h3>
      <table class="kv"><tr><td>Network</td><td>${esc(OPERATORS[sig.operator] || sig.operator || "-")} ${esc(sig.act || "")}</td></tr>
        <tr><td>Signal</td><td>${sig.dbm ?? "-"} dBm</td></tr><tr><td>Registration</td><td>${esc(sig.reg || "-")}</td></tr>
        <tr><td>SIM</td><td>${esc(sig.sim || "-")}</td></tr><tr><td>Card</td><td>v${KP_VERSION}</td></tr></table>
      <button class="btn ghost" data-act="refresh">Refresh</button>
    </div></div>`;
  }

  _overlay() {
    const c = this._call;
    if (!c) return "";
    const nm = c.name || this._name(c.number), u = this._ui;
    if (c.state === "ringing" || c.state === "waiting") {
      return `<div class="overlay ring"><div class="ov">
        <p class="cap">Incoming call</p>${this._avatar(nm, c.number, "xl pulse")}
        <h1>${esc(nm || prettyNumber(c.number) || "Unknown number")}</h1>${nm ? `<p>${esc(prettyNumber(c.number))}</p>` : ""}
        <div class="callbtns"><div><button class="round bad lg" data-act="hangup">${svg("hangup", 34)}</button><span>Decline</span></div>
        <div><button class="round go lg" data-act="answer">${svg("phone", 34)}</button><span>Answer</span></div></div></div></div>`;
    }
    const status = { connecting: c.dir === "in" ? "Connecting…" : "Setting up…", dialing: "Calling…", alerting: "Ringing…",
      held: "On hold", active: c.answered ? dur(Date.now() / 1000 - c.answered) : "Connected" }[c.state] || c.state;
    const mute = `<div><button class="round ghost ${c.muted ? "on" : ""}" data-act="mute" ${c.state === "active" ? "" : "disabled"}>${svg("mic_off")}</button><span>${c.muted ? "Muted" : "Mute"}</span></div>`;
    const pad = `<div><button class="round ghost ${u.dtmf ? "on" : ""}" data-act="dtmfpad" ${c.state === "active" ? "" : "disabled"}>${svg("keypad")}</button><span>Keypad</span></div>`;
    const end = `<div><button class="round bad ${u.dtmf ? "" : "lg"}" data-act="hangup">${svg("hangup", u.dtmf ? 28 : 34)}</button><span>End</span></div>`;
    if (u.dtmf) {
      return `<div class="overlay"><div class="ov compact">
        <h1 class="small">${esc(nm || prettyNumber(c.number))} <span class="timer">${esc(status)}</span></h1>
        <div class="dtmfshown">${esc(u.dtmfShown) || "&nbsp;"}</div>${this._pad()}
        <div class="callbtns">${mute}${pad}${end}</div></div></div>`;
    }
    return `<div class="overlay"><div class="ov">
      ${this._avatar(nm, c.number, "xl")}<h1>${esc(nm || prettyNumber(c.number))}</h1>
      <p class="timer">${esc(status)}</p>${c.note ? `<p class="hint">${esc(c.note)}</p>` : ""}
      <div class="callbtns">${mute}${pad}</div>
      <button class="round bad lg" data-act="hangup">${svg("hangup", 34)}</button></div></div>`;
  }
}

const CSS = `
:host { --go: var(--success-color, #2e9e4f); --bad: var(--error-color, #db4437); --pc: var(--primary-color, #03a9f4);
  --bg: var(--card-background-color, var(--ha-card-background, #fff)); --tx: var(--primary-text-color, #212121);
  --tx2: var(--secondary-text-color, #727272); --dv: var(--divider-color, rgba(127,127,127,.25));
  --soft: color-mix(in srgb, var(--tx) 6%, transparent); }
* { box-sizing: border-box; }
ha-card { position: relative; display: flex; flex-direction: column; height: 640px; overflow: hidden; color: var(--tx); }
ha-card.full { height: calc(100vh - var(--header-height, 56px) - 16px); min-height: 480px; }
button { font: inherit; color: inherit; background: none; border: 0; cursor: pointer; -webkit-tap-highlight-color: transparent; }
button:disabled { opacity: .35; cursor: default; }
svg { fill: currentColor; flex: none; }
input, textarea { font: inherit; color: var(--tx); background: var(--soft); border: 1px solid var(--dv); border-radius: 12px; padding: 10px 12px; outline: none; }
input:focus, textarea:focus { border-color: var(--pc); }
.status { display: flex; align-items: center; gap: 8px; padding: 6px 14px; font-size: 13px; color: var(--tx2); border-bottom: 1px solid var(--dv); }
.status.warn { color: var(--bad); }
.status .title { font-weight: 600; color: var(--tx); }
.grow { flex: 1; }
.bars { display: inline-flex; align-items: flex-end; gap: 2px; height: 14px; }
.bars i { width: 4px; background: var(--dv); border-radius: 1px; }
.bars i:nth-child(1) { height: 25%; } .bars i:nth-child(2) { height: 50%; } .bars i:nth-child(3) { height: 75%; } .bars i:nth-child(4) { height: 100%; }
.b1 i:nth-child(-n+1), .b2 i:nth-child(-n+2), .b3 i:nth-child(-n+3), .b4 i:nth-child(-n+4) { background: currentColor; }
.body { flex: 1; display: flex; flex-direction: column-reverse; min-height: 0; }
.wide .body { flex-direction: row; }
main { flex: 1; display: flex; flex-direction: column; min-height: 0; min-width: 0; }
nav { display: flex; border-top: 1px solid var(--dv); }
.wide nav { flex-direction: column; border-top: 0; border-right: 1px solid var(--dv); width: 92px; padding-top: 6px; }
.tab { flex: 1; position: relative; display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 8px 2px 6px; font-size: 12px; color: var(--tx2); }
.wide .tab { flex: none; padding: 12px 2px; }
.tab.on { color: var(--pc); }
.tab.on svg { background: color-mix(in srgb, var(--pc) 15%, transparent); border-radius: 14px; padding: 2px 12px; width: 48px; }
.badge { min-width: 18px; height: 18px; padding: 0 5px; border-radius: 9px; background: var(--bad); color: #fff; font-size: 11px; line-height: 18px; text-align: center; }
.tab .badge { position: absolute; top: 4px; left: calc(50% + 6px); }
.scroll { flex: 1; overflow-y: auto; min-height: 0; }
.head { display: flex; align-items: center; gap: 8px; padding: 10px 12px; border-bottom: 1px solid var(--dv); }
.head h2 { margin: 0 4px; font-size: 20px; font-weight: 500; }
.head input[type=search] { flex: 1; }
.htitle { display: flex; flex-direction: column; line-height: 1.2; } .htitle small { color: var(--tx2); }
.icon { width: 44px; height: 44px; border-radius: 50%; display: grid; place-items: center; color: var(--tx2); }
.icon:active, .rowbtn:active, .rowmain:active { background: var(--soft); }
.icon.go { color: var(--go); }
.btn { display: inline-flex; align-items: center; gap: 4px; padding: 9px 16px; border-radius: 20px; background: var(--pc); color: var(--text-primary-color, #fff); font-weight: 500; }
.btn.ghost { background: var(--soft); color: var(--tx); }
.link { color: var(--pc); padding: 10px; display: inline-flex; align-items: center; gap: 4px; align-self: center; }
.link.small { font-size: 13px; padding: 6px; }
.center { display: flex; justify-content: center; }
.list { display: flex; flex-direction: column; padding: 4px 0; }
.row { display: flex; align-items: center; gap: 12px; padding: 8px 12px; width: 100%; text-align: left; min-height: 64px; }
.rowmain { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: flex-start; text-align: left; padding: 6px 0; border-radius: 8px; }
.rowmain b, .htitle b { font-weight: 500; font-size: 16px; }
.rowmain small { color: var(--tx2); font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; display: flex; align-items: center; gap: 3px; }
.unread .rowmain b, .unread .rowmain small { font-weight: 700; color: var(--tx); }
.meta { display: flex; flex-direction: column; align-items: flex-end; gap: 4px; color: var(--tx2); }
.miss { color: var(--bad) !important; } em.miss { font-style: normal; }
.dir { display: inline-flex; color: var(--tx2); }
.letter { padding: 10px 16px 2px; font-size: 13px; color: var(--pc); font-weight: 600; }
.av { --h: 200; flex: none; width: 44px; height: 44px; border-radius: 50%; display: grid; place-items: center; font-weight: 600;
  background: hsl(var(--h) 55% 45%); color: #fff; font-size: 16px; }
.av.sm { width: 34px; height: 34px; font-size: 13px; } .av.lg { width: 96px; height: 96px; font-size: 36px; }
.av.xl { width: 120px; height: 120px; font-size: 44px; }
.star { color: #f4b400; display: inline-flex; vertical-align: middle; }
.empty { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; color: var(--tx2); text-align: center; padding: 24px; }
.empty svg { opacity: .35; } .empty.small { padding: 40px 0; font-size: 14px; }
.note { padding: 8px 14px; font-size: 13px; color: var(--tx2); }
.dialer { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: safe center; padding: 8px; gap: 8px; overflow: auto; container-type: size; }
.dialtop { width: 100%; max-width: 380px; text-align: center; }
#dial { width: 100%; font-size: 32px; line-height: 1.2; text-align: center; background: none; border: 0; letter-spacing: 1px; padding: 2px; }
.dialname { color: var(--tx2); min-height: 28px; display: flex; justify-content: center; align-items: center; }
.sugg { display: flex; flex-wrap: wrap; gap: 6px; justify-content: center; margin-top: 2px; }
.chip { display: inline-flex; align-items: center; gap: 6px; padding: 7px 12px; border-radius: 18px; background: var(--soft); border: 1px solid var(--dv); font-size: 14px; }
.chip small { color: var(--tx2); } .chip.on { background: color-mix(in srgb, var(--pc) 18%, transparent); border-color: var(--pc); color: var(--pc); }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.pad { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px 22px; width: 100%; max-width: 330px; }
.k { height: clamp(40px, calc((100cqh - 250px) / 4), 70px); border-radius: 40px; background: var(--soft); display: flex; flex-direction: column; align-items: center; justify-content: center; line-height: 1; user-select: none; }
.k:active { background: color-mix(in srgb, var(--pc) 25%, transparent); }
.k span { font-size: 28px; } .k small { font-size: 10px; letter-spacing: 2px; color: var(--tx2); margin-top: 3px; }
.dialrow { display: flex; align-items: center; justify-content: center; gap: 34px; margin-top: 4px; }
.round { width: 62px; height: 62px; border-radius: 50%; display: grid; place-items: center; }
.round.sm { width: 46px; height: 46px; } .round.lg { width: 74px; height: 74px; }
.round.go { background: var(--go); color: #fff; } .round.bad { background: var(--bad); color: #fff; }
.round.ghost { background: var(--soft); color: var(--tx); } .round.ghost.on { background: var(--tx); color: var(--bg); }
.bubbles { display: flex; flex-direction: column; gap: 6px; padding: 12px; }
.day { align-self: center; font-size: 12px; color: var(--tx2); margin: 10px 0 2px; }
.bub { max-width: 78%; padding: 9px 13px 6px; border-radius: 18px; line-height: 1.35; overflow-wrap: anywhere; font-size: 15px; }
.bub small { display: block; font-size: 11px; opacity: .7; margin-top: 3px; text-align: right; }
.bub.in { align-self: flex-start; background: var(--soft); border-bottom-left-radius: 5px; }
.bub.out { align-self: flex-end; background: var(--pc); color: var(--text-primary-color, #fff); border-bottom-right-radius: 5px; }
.bub.failed { background: color-mix(in srgb, var(--bad) 20%, transparent); color: var(--tx); }
.compose { display: flex; align-items: flex-end; gap: 8px; padding: 8px 10px; border-top: 1px solid var(--dv); }
.compose.note { justify-content: center; }
.cbox { flex: 1; position: relative; }
.cbox textarea { width: 100%; resize: none; border-radius: 22px; padding: 11px 16px; max-height: 140px; display: block; }
.cbox small { position: absolute; right: 14px; bottom: -2px; font-size: 10px; color: var(--tx2); background: var(--bg); padding: 0 4px; border-radius: 6px; }
.newto { display: flex; align-items: center; gap: 8px; padding: 10px 12px; } .newto input { flex: 1; } .newto label { color: var(--tx2); }
.profile { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; padding: 20px; }
.profile h2 { margin: 12px 0 0; font-weight: 500; } .profile p { color: var(--tx2); margin: 0 0 12px; }
.form { display: flex; flex-direction: column; gap: 14px; padding: 16px; max-width: 520px; width: 100%; margin: 0 auto; }
.form label { display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: var(--tx2); }
.form label.check { flex-direction: row; align-items: center; gap: 10px; font-size: 15px; color: var(--tx); }
.form label.check input { width: 22px; height: 22px; }
.form h3 { margin: 8px 0 0; font-size: 15px; font-weight: 600; } .form h3 small { font-weight: 400; color: var(--tx2); }
.form input[type=range] { padding: 0; border: 0; background: none; accent-color: var(--pc); width: 100%; }
.formbtns { display: flex; justify-content: flex-end; gap: 10px; }
.hint { margin: -6px 0 0; font-size: 12px; color: var(--tx2); }
.kv { border-collapse: collapse; font-size: 14px; } .kv td { padding: 4px 16px 4px 0; } .kv td:first-child { color: var(--tx2); }
.overlay { position: absolute; inset: 0; z-index: 5; background: var(--bg); display: flex; }
.overlay.ring { background: linear-gradient(180deg, color-mix(in srgb, var(--go) 22%, var(--bg)), var(--bg) 70%); }
.ov { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: safe center; gap: 6px; padding: 16px; overflow: auto; }
.ov h1 { margin: 14px 0 0; font-size: 30px; font-weight: 400; text-align: center; }
.ov p { margin: 0; color: var(--tx2); } .ov .cap { margin-bottom: 18px; letter-spacing: 1px; text-transform: uppercase; font-size: 13px; }
.ov .timer { font-size: 18px; font-variant-numeric: tabular-nums; margin-bottom: 10px; }
.ov .pad { max-width: 260px; gap: 8px 18px; } .ov .k { height: 52px; } .ov .k span { font-size: 24px; }
.ov.compact { gap: 4px; } .ov.compact .callbtns { margin: 10px 0 0; gap: 34px; }
.ov h1.small { font-size: 22px; margin: 0; } .ov h1.small .timer { font-size: 16px; color: var(--tx2); margin-left: 8px; }
.dtmfshown { font-size: 24px; letter-spacing: 3px; min-height: 30px; }
.callbtns { display: flex; gap: 44px; margin: 18px 0; }
.callbtns > div { display: flex; flex-direction: column; align-items: center; gap: 6px; font-size: 13px; color: var(--tx2); }
.ring .callbtns { gap: 90px; margin-top: 40px; }
.pulse { animation: pulse 1.4s ease-out infinite; }
@keyframes pulse { 0% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--go) 60%, transparent); } 100% { box-shadow: 0 0 0 28px transparent; } }
.toast { position: absolute; left: 50%; bottom: 76px; transform: translateX(-50%); z-index: 9; background: var(--tx); color: var(--bg);
  padding: 10px 16px; border-radius: 10px; font-size: 14px; max-width: 90%; box-shadow: 0 4px 16px rgba(0,0,0,.25); }
@media (prefers-reduced-motion: reduce) { .pulse { animation: none; } }
`;

customElements.define("kiosk-phone-card", KioskPhoneCard);
window.customCards = window.customCards || [];
window.customCards.push({ type: "kiosk-phone-card", name: "Kiosk Phone", description: "Calls, texts and contacts through the kiosk's 4G modem" });
console.info(`%c KIOSK-PHONE-CARD %c v${KP_VERSION} `, "background:#2e9e4f;color:#fff", "");
