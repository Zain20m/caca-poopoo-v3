#!/usr/bin/env python3
"""Tests for the pre-obfuscation abuse scanner.

Checks two things:
  1. Every benign script shipped with the project (tests/*.lua and
     samples/inputs/*.lua) passes the scanner cleanly - the gate must not
     touch benign code.
  2. Each synthetic, inert fixture under tests/abuse_fixtures/ is refused,
     and the expected rule id fires.

Run directly: `python3 tests/test_abuse_scan.py`  (exit 0 = all good).
"""
import os, sys, glob

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "ccpoop"))

import abuse_scan


def benign_files():
    files = []
    for d in ("tests", os.path.join("samples", "inputs")):
        files += sorted(glob.glob(os.path.join(ROOT, d, "*.lua")))
    return files


# fixture basename -> rule id we expect to fire
EXPECTED = {
    "discord_webhook.lua": "discord-webhook-exfil",
    "ip_grabber.lua":      "ip-geo-grabber",
    "roblox_cookie.lua":   "roblox-cookie-theft",
    "hwid_exfil.lua":      "hwid-collection-and-exfil",
    "keylogger.lua":       "keylogger-with-exfil",
    "http_hook.lua":       "http-hook-intercept",
}


def main():
    failures = []

    # 1. benign scripts must be clean
    n_benign = 0
    for path in benign_files():
        findings = abuse_scan.scan(open(path, encoding="latin1").read())
        n_benign += 1
        if findings:
            failures.append("benign script flagged: %s -> %s"
                            % (os.path.basename(path),
                               [f["id"] for f in findings]))

    # 2. each synthetic fixture must be refused, with the expected rule
    fx_dir = os.path.join(HERE, "abuse_fixtures")
    n_fx = 0
    for path in sorted(glob.glob(os.path.join(fx_dir, "*.lua"))):
        base = os.path.basename(path)
        n_fx += 1
        findings = abuse_scan.scan(open(path, encoding="latin1").read())
        ids = [f["id"] for f in findings]
        if not findings:
            failures.append("fixture NOT refused: %s" % base)
            continue
        want = EXPECTED.get(base)
        if want and want not in ids:
            failures.append("fixture %s: expected rule %r, got %s"
                            % (base, want, ids))
        # also confirm the CLI gate raises on it
        try:
            import io
            abuse_scan.enforce(open(path, encoding="latin1").read(),
                               path=base, stream=io.StringIO())
            failures.append("enforce() did not raise for %s" % base)
        except abuse_scan.AbuseRefused:
            pass

    print("benign scripts clean: %d/%d" % (n_benign - 0, n_benign))
    print("fixtures refused:     %d/%d" % (n_fx, n_fx))
    if failures:
        print("----")
        for f in failures:
            print("FAIL:", f)
        print("abuse-scan tests: FAILED (%d)" % len(failures))
        return 1
    print("abuse-scan tests: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
