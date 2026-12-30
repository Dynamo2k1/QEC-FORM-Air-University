#!/usr/bin/env python3
"""
QEC Auto-Filler for Air University

Needs only Python 3.8+ and an installed Chrome / Chromium / Edge / Brave.
No pip packages, no virtualenv, no ChromeDriver, no downloads.

    python3 QEC-FORM.py             fill and submit every pending form
    python3 QEC-FORM.py --dry-run   fill one entry per form, submit nothing
    python3 QEC-FORM.py --forget    delete the remembered sign-in

The portal uses Google sign-in, so a browser window opens and you sign in
there yourself the first time. Later runs reuse that sign-in. This script never
sees your password.
"""

import argparse
import base64
import json
import os
import platform
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from urllib.parse import urlsplit

# ── Settings you may want to change ───────────────────────────────────────────
RATING = "A"  # A: Strongly Agree, B: Agree, C: Disagree, D: Strongly Disagree

# (title, page, comments). Comments go into the text boxes in order; the last
# one is reused if there are more boxes. The portal allows 100 characters each.
FORMS = [
    ("Student Course Evaluation", "p1.aspx", ["Great course overall!"]),
    ("Teacher Evaluation", "p10.aspx", ["Good.", "Excellent teaching!"]),
    ("Online Learning Feedback", "p10a_learning_online_form.aspx",
     ["Smooth online experience!"]),
]

BASE = "https://portals.au.edu.pk"
GOOGLE = "https://accounts.google.com/"
LOGIN_TIMEOUT = 600  # seconds you have to sign in
PAGE_TIMEOUT = 60    # seconds to wait for a slow portal page
SELECT_TIMEOUT = 25  # seconds to wait after picking a subject or teacher
LOAD_TRIES = 8       # the portal drops connections now and then
CHROME_FLAGS = [
    "--no-first-run", "--no-default-browser-check", "--start-maximized",
    # Some networks reset connections that use Encrypted Client Hello, which the
    # portal's DNS records switch on. Without those records Chrome connects normally.
    "--disable-features=UseDnsHttpsSvcb",
]


class QECError(Exception):
    """A problem that is explained to the user without a traceback."""


class ConnectionLost(QECError):
    """The portal could not be reached; loading the page again may help."""


# ── Talking to Chrome (DevTools protocol over a small WebSocket client) ───────
class WebSocket:
    def __init__(self, url):
        parts = urlsplit(url)
        self.sock = socket.create_connection((parts.hostname, parts.port), timeout=10)
        self.buf = b""
        self.message = b""
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((
            f"GET {parts.path} HTTP/1.1\r\nHost: {parts.netloc}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        ).encode())
        while b"\r\n\r\n" not in self.buf:
            self._read()
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise QECError("Chrome refused the control connection.")

    def _read(self):
        data = self.sock.recv(65536)
        if not data:
            raise ConnectionError("browser closed the connection")
        self.buf += data

    def send(self, text, opcode=1):
        data = text.encode() if isinstance(text, str) else text
        size = len(data)
        if size < 126:
            head = bytes([0x80 | opcode, 0x80 | size])
        elif size < 65536:
            head = bytes([0x80 | opcode, 0x80 | 126]) + size.to_bytes(2, "big")
        else:
            head = bytes([0x80 | opcode, 0x80 | 127]) + size.to_bytes(8, "big")
        mask = os.urandom(4)
        body = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.settimeout(10)
        self.sock.sendall(head + mask + body)

    def _frame(self):
        """Take one complete frame off the buffer, or None if not all here yet."""
        buf = self.buf
        if len(buf) < 2:
            return None
        size, pos = buf[1] & 0x7F, 2
        if size >= 126:
            width = 2 if size == 126 else 8
            pos += width
            if len(buf) < pos:
                return None
            size = int.from_bytes(buf[2:pos], "big")
        if len(buf) < pos + size:
            return None
        self.buf = buf[pos + size:]
        return buf[0] & 0x80, buf[0] & 0x0F, buf[pos:pos + size]

    def recv(self, timeout):
        """Return the next text message, or None when the timeout passes."""
        deadline = time.monotonic() + timeout
        while True:
            frame = self._frame()
            if frame is None:
                left = deadline - time.monotonic()
                if left <= 0:
                    return None
                self.sock.settimeout(left)
                try:
                    self._read()
                except socket.timeout:
                    return None
                continue
            final, opcode, data = frame
            if opcode == 8:
                raise ConnectionError("browser closed the connection")
            if opcode == 9:
                self.send(data, opcode=10)
            elif opcode in (0, 1):
                self.message += data
                if final:
                    text, self.message = self.message.decode("utf-8", "replace"), b""
                    return text

    def close(self):
        self.sock.close()


class Tab:
    """One browser tab. JavaScript alerts are accepted and kept in `alerts`."""

    def __init__(self, ws_url):
        self.ws = WebSocket(ws_url)
        self.next_id = 0
        self.alerts = []
        self.call("Page.enable")

    def _send(self, method, params):
        self.next_id += 1
        self.ws.send(json.dumps({"id": self.next_id, "method": method, "params": params}))
        return self.next_id

    def _next(self, timeout):
        text = self.ws.recv(timeout)
        if text is None:
            return None
        msg = json.loads(text)
        if msg.get("method") == "Page.javascriptDialogOpening":
            if msg["params"].get("type") != "beforeunload":
                self.alerts.append(msg["params"].get("message", "").strip())
            self._send("Page.handleJavaScriptDialog", {"accept": True})
        return msg

    def call(self, method, timeout=PAGE_TIMEOUT, **params):
        want = self._send(method, params)
        deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise QECError("The page did not respond in time.")
            msg = self._next(left)
            if msg and msg.get("id") == want:
                if "error" in msg:
                    raise RuntimeError(msg["error"].get("message", "browser error"))
                return msg.get("result", {})

    def pause(self, seconds):
        """Sleep, but keep answering alerts."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self._next(max(0.01, deadline - time.monotonic()))

    def js(self, function, *args):
        """Run a JavaScript function in the page and return its result."""
        expression = f"({function})({', '.join(json.dumps(a) for a in args)})"
        result = self.call("Runtime.evaluate", expression=expression,
                           returnByValue=True, awaitPromise=True, userGesture=True)
        if "exceptionDetails" in result:
            info = result["exceptionDetails"]
            raise RuntimeError(info.get("exception", {}).get("description") or info["text"])
        return result["result"].get("value")

    def wait(self, function, what, timeout=None):
        deadline = time.monotonic() + (timeout or PAGE_TIMEOUT)
        while time.monotonic() < deadline:
            try:
                if self.js(function):
                    return
            except RuntimeError:
                pass  # the page is navigating; look again
            self.pause(0.2)
        raise ConnectionLost(f"Timed out waiting for {what}.")

    def open(self, url):
        self.alerts.clear()
        result = self.call("Page.navigate", url=url)
        if result.get("errorText"):
            raise ConnectionLost(f"Could not open {url} ({result['errorText']}).")
        self.wait("() => document.readyState === 'complete'", "the page to load")
        self.pause(0.3)

    def failed_to_load(self):
        return self.js("() => location.protocol === 'chrome-error:'")

    def close(self):
        self.ws.close()


# ── Starting Chrome ───────────────────────────────────────────────────────────
def find_browser():
    system = platform.system()
    if system == "Windows":
        roots = [os.environ.get(v) for v in
                 ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        tails = [r"Google\Chrome\Application\chrome.exe",
                 r"Microsoft\Edge\Application\msedge.exe",
                 r"BraveSoftware\Brave-Browser\Application\brave.exe",
                 r"Chromium\Application\chrome.exe"]
        paths = [os.path.join(r, t) for t in tails for r in roots if r]
    elif system == "Darwin":
        paths = [f"/Applications/{n}.app/Contents/MacOS/{n}" for n in
                 ("Google Chrome", "Microsoft Edge", "Brave Browser", "Chromium")]
    else:
        paths = [shutil.which(n) for n in
                 ("google-chrome", "google-chrome-stable", "microsoft-edge",
                  "brave-browser", "chromium", "chromium-browser")]
    for path in paths:
        if path and os.path.exists(path):
            return path
    raise QECError("No Chrome, Chromium, Edge or Brave found. Please install one of them.")


def profile_dir():
    """Where our own browser profile (with your sign-in) is kept."""
    home = os.path.expanduser("~")
    system = platform.system()
    if system == "Windows":
        base = os.environ.get("LOCALAPPDATA") or home
    elif system == "Darwin":
        base = os.path.join(home, "Library", "Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
        # Snap browsers may only write to their own folder.
        snap = os.path.join(home, "snap", "chromium", "common")
        if "chromium" in find_browser() and os.path.isdir(snap):
            base = snap
    return os.path.join(base, "qec-autofiller")


def browser_env():
    """The packaged binary changes the library path; Chrome needs the original."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False):
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        env.pop("LD_LIBRARY_PATH", None)
        if original:
            env["LD_LIBRARY_PATH"] = original
    return env


class Browser:
    """A Chrome with its own profile, separate from your everyday one."""

    def __init__(self, url):
        path = find_browser()
        self.profile = profile_dir()
        os.makedirs(self.profile, mode=0o700, exist_ok=True)
        self.proc = None
        self.ws_url = None
        # Port 0 would let Chrome choose, but then Chrome calls itself automated
        # and Google may refuse the sign-in.
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        try:
            self.proc = subprocess.Popen(
                [path, f"--user-data-dir={self.profile}", f"--remote-debugging-port={self.port}",
                 *CHROME_FLAGS, url],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, env=browser_env(),
                start_new_session=(os.name == "posix"))
            self._connect()
        except BaseException:
            self.close()
            raise

    def _get(self, path):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{self.port}{path}", timeout=10) as r:
            return json.load(r)

    def _connect(self):
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                self.ws_url = self._get("/json/version")["webSocketDebuggerUrl"]
                return
            except OSError:
                if self.proc.poll() is not None:
                    break
                time.sleep(0.2)
        raise QECError("Chrome did not start. If a QEC browser window from an earlier "
                       "run is still open, close it and try again.")

    def tabs(self):
        try:
            return [t for t in self._get("/json/list")
                    if t["type"] == "page" and "webSocketDebuggerUrl" in t]
        except OSError:
            raise QECError("The browser window was closed.") from None

    def close(self):
        if self.ws_url:
            try:
                ws = WebSocket(self.ws_url)
                ws.send(json.dumps({"id": 1, "method": "Browser.close"}))
                ws.recv(5)
                ws.close()
            except (OSError, QECError):
                pass
        if self.proc:
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()


# ── Sign-in ───────────────────────────────────────────────────────────────────
JS_LOGGED_IN = """async () => {
    try {
        const r = await fetch('/qec/p1.aspx', {credentials: 'include', cache: 'no-store'});
        const t = await r.text();
        return t.includes('cmb_courses') && !/not logged in/i.test(t);
    } catch (e) { return false; }
}"""

JS_CLICK_QEC_LINK = r"""() => {
    const link = [...document.querySelectorAll('a[href]')].find(a =>
        (a.host === location.host || a.protocol === 'javascript:') &&
        /\bqec\b|quality enhancement/i.test(a.getAttribute('href') + ' ' + a.textContent));
    if (!link) return false;
    setTimeout(() => link.click(), 0);
    return true;
}"""


# On Google's "Choose an account" page: pick the account if there is only one.
JS_PICK_ACCOUNT = """() => {
    const all = [...document.querySelectorAll('[data-identifier]')];
    if (all.length !== 1 || !/@([a-z]+[.])?au[.]edu[.]pk$/i.test(all[0].dataset.identifier))
        return false;
    setTimeout(() => all[0].click(), 0);
    return true;
}"""


def pick_account(info):
    """Continue with the remembered account. True if it was selected."""
    tab = None
    try:
        tab = Tab(info["webSocketDebuggerUrl"])
        picked = bool(tab.js(JS_PICK_ACCOUNT))
        tab.pause(1)
        return picked
    except (RuntimeError, OSError):
        return False
    finally:
        if tab:
            tab.close()


def wait_for_login(browser):
    """Wait for the user to sign in; return a tab that has a QEC session."""
    print("\n  A browser window has opened.")
    print("  >> If it asks, sign in with your Air University Google account.")
    print("     Everything after that is automatic.\n")
    deadline = time.monotonic() + LOGIN_TIMEOUT
    clicked = hinted = False
    portal_since = None
    picked = False
    while time.monotonic() < deadline:
        for info in browser.tabs():
            url = info["url"]
            if url.startswith(GOOGLE) and "/accountchooser" in url and not picked:
                picked = pick_account(info)
                continue
            # Nothing else on Google's pages is touched.
            if not url.startswith(BASE + "/"):
                continue
            tab = None
            try:
                tab = Tab(info["webSocketDebuggerUrl"])
                if tab.failed_to_load():
                    tab.call("Page.navigate", url=url)
                    tab.close()
                    continue
                if "signin" in url.lower():  # Google is just handing over
                    tab.close()
                    continue
                if tab.js(JS_LOGGED_IN):
                    print("  Signed in.")
                    return tab
                portal_since = portal_since or time.monotonic()
                if not clicked:
                    clicked = bool(tab.js(JS_CLICK_QEC_LINK))
                if not hinted and time.monotonic() - portal_since > 10:
                    hinted = True
                    print("  The student portal is open, but QEC is not yet.")
                    print("  >> Please click the QEC / survey link in the portal.\n")
                tab.pause(1)
            except (RuntimeError, OSError):
                pass  # the tab moved on or closed; look again
            if tab:
                tab.close()
        time.sleep(2)
    raise QECError("Gave up waiting for the sign-in.")


# ── Filling the forms ─────────────────────────────────────────────────────────
MAIN = "select[id$=cmb_courses], select[id$=ddlTeacher]"
COURSE = "select[id$=ddlCourse]"

# Real entries of a dropdown as [value, text]; null if there is no such dropdown.
JS_OPTIONS = r"""css => {
    const s = document.querySelector(css);
    return s && [...s.options]
        .filter(o => o.value.trim() && !/^[-\s]*select[-\s]*$/i.test(o.value))
        .map(o => [o.value, o.text.trim()]);
}"""

# Picking an entry or submitting makes the portal reload part of the page or all
# of it. `__qec` is 'wait' until that is over; a full reload removes it.
JS_WATCH = """
    window.__qec = 'wait';
    const prm = window.Sys && Sys.WebForms && Sys.WebForms.PageRequestManager;
    if (prm) {
        const m = prm.getInstance();
        const done = (_, a) => {
            m.remove_endRequest(done);
            window.__qec = a.get_error() ? 'error' : 'done';
        };
        m.add_endRequest(done);
    }"""

JS_CHOOSE = """(css, value) => {
    const s = document.querySelector(css);
""" + JS_WATCH + """
    s.value = value;
    s.dispatchEvent(new Event('change', {bubbles: true}));
}"""
JS_SETTLED = "() => document.readyState === 'complete' && window.__qec !== 'wait'"

# Fill everything, then return the names of fields that are still not valid.
JS_FILL = """(rating, comments) => {
    const radios = [...document.querySelectorAll('input[type=radio]')];
    const bad = [];
    for (const name of new Set(radios.map(r => r.name))) {
        const r = radios.find(r => r.name === name && r.value === rating);
        if (r) r.click();
        if (!r || !r.checked) bad.push(name.split('$').pop());
    }
    document.querySelectorAll('textarea').forEach((t, i) => {
        t.value = comments[Math.min(i, comments.length - 1)].slice(0, 100);
        t.dispatchEvent(new Event('input', {bubbles: true}));
        t.dispatchEvent(new Event('change', {bubbles: true}));
    });
    if (!radios.length) bad.push('no questions on the page');
    if (typeof Page_ClientValidate === 'function' && !Page_ClientValidate())
        for (const v of Page_Validators)
            if (!v.isvalid) bad.push(v.controltovalidate.split('_').pop());
    return [...new Set(bad)];
}"""

JS_SUBMIT = """() => {
    const b = document.querySelector('input[type=submit][id$=btnSave]');
    if (!b) return false;
""" + JS_WATCH + """
    setTimeout(() => b.click(), 0);
    return true;
}"""


def open_form(tab, page):
    tab.open(f"{BASE}/qec/{page}")
    if any("not logged in" in a.lower() for a in tab.alerts):
        raise QECError("The portal says you are not logged in any more. Run the script again.")
    entries = tab.js(JS_OPTIONS, MAIN)
    if entries is None:
        said = f" It said: {' / '.join(tab.alerts)}" if tab.alerts else ""
        raise QECError(f"{page} does not show the expected form.{said}")
    return entries


def choose(tab, css, value):
    tab.js(JS_CHOOSE, css, value)
    # If this request is dropped the page never notices, so do not wait too long.
    tab.wait(JS_SETTLED, "the portal to load the selected entry", SELECT_TIMEOUT)
    if tab.js("() => window.__qec") == "error":
        raise ConnectionLost("The portal reported an error for the selected entry.")
    if tab.failed_to_load():
        raise ConnectionLost("The connection was lost while selecting an entry.")


def next_entry(tab, entries, tried):
    """Select the next entry that was not tried yet; return (key, name) or None.

    Every entry is tried once, even if it stays in the list afterwards, so
    nothing is submitted twice and the loop always ends. An entry listed
    several times (same name, e.g. theory and lab) gets as many tries.
    """
    counts = Counter(value for value, _ in entries)
    for value, text in dict((v, (v, t)) for v, t in entries).values():
        if tried["limit", value] and tried["count", value] >= tried["limit", value]:
            continue
        choose(tab, MAIN, value)
        courses = tab.js(JS_OPTIONS, COURSE)
        if courses is None:  # a form with a single dropdown
            tried["limit", value] = max(tried["limit", value], counts[value])
            tried["count", value] += 1
            return text
        course_counts = Counter(v for v, _ in courses)
        for course, course_text in courses:
            key = (value, course)
            limit = max(tried["limit", key], counts[value], course_counts[course])
            tried["limit", key] = limit
            if tried["count", key] < limit:
                tried["count", key] += 1
                # This dropdown does not reload the page.
                tab.js("""(css, v) => {
                    const s = document.querySelector(css);
                    s.value = v;
                    s.dispatchEvent(new Event('change', {bubbles: true}));
                }""", COURSE, course)
                return f"{text} - {course_text}"
    return None


def load_next(tab, page, tried):
    """Open the form and select the next entry, retrying if the connection drops.

    Nothing is submitted here, so trying again is safe.
    """
    for left in reversed(range(LOAD_TRIES)):
        try:
            entries = open_form(tab, page)
            return entries, next_entry(tab, entries, tried) if entries else None
        except ConnectionLost:
            if not left:
                raise
            tab.pause(2)


def process_form(tab, page, comments, dry_run):
    """Fill every pending entry; return (submitted, names of problem entries)."""
    tried = Counter()
    submitted, problems = 0, []
    while True:
        entries, name = load_next(tab, page, tried)
        if name is None:
            break
        invalid = tab.js(JS_FILL, RATING, comments)
        if invalid:
            print(f"     SKIPPED  {name}  (could not fill: {', '.join(invalid)})")
            problems.append(name)
            continue
        if dry_run:
            print(f"     FILLED   {name}  (not submitted, {len(entries)} pending)")
            ask("     Check the browser window, then press Enter... ")
            return 0, []
        tab.alerts.clear()
        if not tab.js(JS_SUBMIT):
            raise QECError("The Submit button is missing.")
        try:
            tab.wait(JS_SETTLED, "the portal to accept the form")
            tab.pause(0.5)
            lost = tab.failed_to_load()
        except (ConnectionLost, RuntimeError):
            lost = True
        if lost and not tab.alerts:  # an alert means the portal did answer
            # It may or may not have arrived, so it is never sent again here.
            # The list of pending entries below tells which.
            print(f"     UNSURE   {name}  (connection lost while submitting)")
            continue
        submitted += 1
        said = f"  (portal: {' / '.join(tab.alerts)})" if tab.alerts else ""
        print(f"     SENT     {name}{said}")
    for _, text in entries:
        if text not in problems:
            problems.append(text)
            print(f"     CHECK    {text}  is still listed as pending")
    return submitted, problems


# ── Main ──────────────────────────────────────────────────────────────────────
def ask(prompt):
    try:
        input(prompt)
    except EOFError:
        print()


def stop_once(*_):
    """First Ctrl-C stops the run; more are ignored so Chrome is closed properly.

    The packaged binary gets every Ctrl-C twice.
    """
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    raise KeyboardInterrupt


def run(dry_run):
    print("=" * 58)
    print("    QEC Auto-Filler  -  Air University Student Portal")
    print("=" * 58)
    browser = Browser(f"{BASE}/students")
    try:
        tab = wait_for_login(browser)
        ok = True
        for number, (title, page, comments) in enumerate(FORMS, 1):
            print(f"\n  [{number}/{len(FORMS)}] {title}")
            try:
                sent, problems = process_form(tab, page, comments, dry_run)
            except (QECError, RuntimeError) as e:
                print(f"     ERROR    {e}")
                ok = False
                continue
            if problems:
                ok = False
            if not dry_run:
                print(f"     {sent} submitted, {len(problems)} need attention"
                      if sent or problems else "     Nothing pending.")
        print("\n" + "=" * 58)
        if dry_run:
            print("  Dry run finished. Nothing was submitted.")
        elif ok:
            print("  All done. Nothing is pending any more.")
        else:
            print("  Finished, but some entries need your attention (see above).")
        print("=" * 58)
        return 0 if ok else 1
    finally:
        browser.close()


def main():
    parser = argparse.ArgumentParser(description="Fill the Air University QEC forms.")
    parser.add_argument("--dry-run", action="store_true",
                        help="fill one entry per form and submit nothing")
    parser.add_argument("--forget", action="store_true",
                        help="delete the remembered sign-in and exit")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        if args.forget:
            shutil.rmtree(profile_dir(), ignore_errors=True)
            left = os.path.exists(profile_dir())
            print("Could not delete it; close the QEC browser window first." if left
                  else "The remembered sign-in was deleted.")
            sys.exit(1 if left else 0)
        signal.signal(signal.SIGINT, stop_once)
        code = run(args.dry_run)
    except KeyboardInterrupt:
        print("\n\n  Stopped.")
        code = 130
    except (QECError, ConnectionError) as e:
        print(f"\n  ERROR: {e}")
        code = 1
    if sys.stdin and sys.stdin.isatty():
        ask("\n  Press Enter to exit...")
    sys.exit(code)


if __name__ == "__main__":
    main()
