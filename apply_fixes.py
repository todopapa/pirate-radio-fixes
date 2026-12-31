#!/usr/bin/env python3
"""Apply the Pirate Radio fixes to the existing files, in place.

Safe to run more than once: every fix is skipped if it is already applied.

  python3 apply_fixes.py --check          show what would change (writes nothing)
  sudo python3 apply_fixes.py             apply the fixes
  python3 apply_fixes.py --root DIR ...   work on a mounted SD card (DIR = its root)

Fixes:
  /etc/init.d/vlcd        su -c  ->  runuser   (user pi)
  /etc/init.d/phatbeatd   su -c  ->  runuser   (user root)
  /usr/bin/vlcd           wait for network (replaces "sleep 15"), sleep 3 after it,
                          remove the volnorm audio filter
  /usr/bin/phatbeatd      OFF button: send "stop" instead of "pause" and ignore
                          button events after the first one

Before a file is changed, its syntax is checked; if the check fails the file is
left untouched. The first original is saved as <file>.orig and never overwritten.
"""
import ast
import os
import re
import shutil
import subprocess
import sys

CHECK_ONLY = "--check" in sys.argv


def arg_value(name):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return ""


ROOT = arg_value("--root").rstrip("/")

NET_BLOCK = """# Wait until Wi-Fi/DHCP/DNS is usable (up to 60 s)
for i in $(seq 1 60); do
    if getent hosts www.google.com >/dev/null 2>&1; then
        echo "network ready: attempt ${i}, uptime $(cut -d" " -f1 /proc/uptime)s"
        sleep 3
        break
    fi
    sleep 1
done"""

OFF_PATTERN = re.compile(
    r'(?P<i>[ \t]*)@phatbeat\.on\(phatbeat\.BTN_ONOFF\)\s*'
    r'def perform_shutdown\(pin\):\s*'
    r'log\(vlc\.communicate\("pause"\)\)'
)


# Each fix takes the file text and returns (new_text, status).

def fix_init_vlcd(s):
    if "runuser -u pi --" in s:
        return s, "already applied"
    old = 'su -c "$DAEMON" pi'
    if old in s:
        return s.replace(old, 'runuser -u pi -- "$DAEMON"'), "applied"
    return s, "NOT FOUND (edit by hand)"


def fix_init_phatbeatd(s):
    if "runuser -u root --" in s:
        return s, "already applied"
    old = 'su -c "$DAEMON" root'
    if old in s:
        return s.replace(old, 'runuser -u root -- "$DAEMON"'), "applied"
    return s, "NOT FOUND (edit by hand)"


def fix_netwait(s):
    if "getent hosts" in s:
        return s, "already applied"
    lines = s.split("\n")
    if len(lines) > 1 and lines[1].strip() == "sleep 15":
        del lines[1]
    lines.insert(1, NET_BLOCK)
    return "\n".join(lines), "applied"


def fix_sleep3(s):
    lines = s.split("\n")
    for n, line in enumerate(lines):
        if "network ready" in line:
            nxt = lines[n + 1].strip() if n + 1 < len(lines) else ""
            if nxt == "sleep 3":
                return s, "already applied"
            indent = line[: len(line) - len(line.lstrip())]
            lines.insert(n + 1, indent + "sleep 3")
            return "\n".join(lines), "applied"
    return s, "NOT FOUND (no 'network ready' line)"


def fix_volnorm(s):
    m = re.search(r"(--audio-filter\s+)(\S+)", s)
    if not m:
        return s, "NOT FOUND (no --audio-filter)"
    items = m.group(2).split(",")
    if "volnorm" not in items:
        return s, "already applied"
    items.remove("volnorm")
    if not items:
        return s, "NOT FOUND (volnorm is the only filter, edit by hand)"
    return s[: m.start(2)] + ",".join(items) + s[m.end(2):], "applied"


def fix_off_button(s):
    if "shutdown_started" in s:
        return s, "already applied"
    m = OFF_PATTERN.search(s)
    if not m:
        return s, "NOT FOUND (edit by hand)"
    i = m.group("i")
    new = (
        i + "shutdown_started = [False]\n\n"
        + i + "@phatbeat.on(phatbeat.BTN_ONOFF)\n"
        + i + "def perform_shutdown(pin):\n"
        + i + "    if shutdown_started[0]:\n"
        + i + '        log("OFF button: duplicate event ignored")\n'
        + i + "        return\n"
        + i + "    shutdown_started[0] = True\n"
        + i + '    log("OFF button: shutdown requested")\n'
        + i + '    vlc.send("stop")\n'
        + i + '    log("OFF button: calling shutdown")'
    )
    return s[: m.start()] + new + s[m.end():], "applied"


TARGETS = [
    ("/etc/init.d/vlcd", "sh", [("su -c -> runuser (pi)", fix_init_vlcd)]),
    ("/etc/init.d/phatbeatd", "sh", [("su -c -> runuser (root)", fix_init_phatbeatd)]),
    (
        "/usr/bin/vlcd",
        "bash",
        [
            ("wait for network", fix_netwait),
            ("sleep 3 after network ready", fix_sleep3),
            ("remove volnorm", fix_volnorm),
        ],
    ),
    ("/usr/bin/phatbeatd", "python", [("OFF button", fix_off_button)]),
]


def syntax_ok(kind, path):
    if kind == "python":
        try:
            with open(path, encoding="utf-8") as f:
                ast.parse(f.read())
            return True
        except SyntaxError:
            return False
    shell = "bash" if kind == "bash" else "sh"
    return subprocess.run([shell, "-n", path]).returncode == 0


def main():
    if not CHECK_ONLY and not ROOT and os.geteuid() != 0:
        print("Run with sudo (or add --check to only preview).")
        return 1

    changed_any = False
    problems = 0
    for path, kind, fixes in TARGETS:
        full = ROOT + path
        print(full)
        if not os.path.exists(full):
            print("  - file not found, skipped")
            continue
        with open(full, encoding="utf-8") as f:
            original = f.read()
        text = original
        for name, fn in fixes:
            text, status = fn(text)
            print("  - %s: %s" % (name, status))
            if status.startswith("NOT FOUND"):
                problems += 1
        if text == original:
            continue
        if CHECK_ONLY:
            print("  -> would be changed")
            continue
        tmp = full + ".tmp_fix"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        shutil.copymode(full, tmp)
        if not syntax_ok(kind, tmp):
            os.remove(tmp)
            print("  !! syntax check failed, file left unchanged")
            problems += 1
            continue
        backup = full + ".orig"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        os.replace(tmp, full)
        changed_any = True
        print("  -> changed (backup: %s)" % backup)

    if changed_any and not ROOT:
        subprocess.run(["systemctl", "daemon-reload"])
        print("systemctl daemon-reload done. Reboot to start using the new files.")
    if problems:
        print("%d item(s) need attention (see NOT FOUND / failed above)." % problems)
    return 0


if __name__ == "__main__":
    sys.exit(main())
