#!/usr/bin/env python3
"""caca poopoo v3 - pre-obfuscation abuse scanner.

This is a DEFENSIVE gate. caca poopoo v3 exists to protect *your own* Luau
scripts; it is not meant to help anyone hide an IP logger, a cookie/HWID
stealer, or a keylogger inside an opaque blob. So before the obfuscator touches
an input script, the CLI scans the *plaintext* source for patterns strongly
associated with Roblox/Lua malware and abuse, and REFUSES to protect the file
when it matches (hard fail, clear message, non-zero exit).

The scanner reads text only. It never runs the input and it does not build,
improve, or demonstrate any exfiltration/stealer/evasion capability - it just
looks for telltale strings and refuses.

Default is REFUSE on any match. There is exactly one escape hatch,
`--allow-network-io`, for genuine false positives (e.g. a script that really
does talk to a public HTTP API you control). It still logs exactly what it let
through; it is never the default.

----------------------------------------------------------------------------
TUNING
----------------------------------------------------------------------------
Everything the scanner looks for lives in two clearly-commented tables below:

  * SIGNALS - named groups of case-insensitive regexes (the building blocks).
  * RULES   - what combination of signals constitutes a refusal.

To loosen or tighten detection, edit those tables. A rule with "any" fires if
any one of its signal groups matches (high-confidence, stands on its own). A
rule with "all" fires only when *every* listed group matches somewhere in the
file (used for "sender + sensitive data" combinations, which keeps benign
scripts that merely use HTTP from being refused).
"""
import re

# ---------------------------------------------------------------------------
# SIGNALS: building-block indicators. Each entry is a list of regexes (matched
# case-insensitively against the raw source). Add/remove patterns here to tune.
# A signal on its own means nothing until a RULE references it below.
# ---------------------------------------------------------------------------
SIGNALS = {
    # Discord webhook endpoints (incl. canary/ptb/app variants). Posting to one
    # of these from a Roblox script is almost always data exfiltration.
    "discord_webhook": [
        r"(?:canary\.|ptb\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks",
        r"discord\.com/api/webhooks",
    ],

    # Public IP / geolocation lookup services - the classic "IP grabber".
    "ip_grabber": [
        r"api\.ipify\.org",
        r"\bip-api\.com",
        r"\bipinfo\.io",
        r"ipwho(?:is)?\.(?:is|io|app)",
        r"freegeoip\.(?:app|net)",
        r"geolocation-db\.com",
        r"\bipapi\.co",
    ],

    # Roblox session cookie / credential theft.
    "roblox_cookie": [
        r"\.?ROBLOSECURITY",
        r"\bget_?cookies?\b",
        r"\bCookiesService\b",
    ],

    # Hardware-id collection (only interesting when it leaves the machine; see
    # the combination rule below).
    "hwid": [
        r"\bHWID\b",
        r"\bget_?hwid\b",
        r"\bHardwareId\b",
        r"gethwid",
    ],

    # Outbound senders: ways a script ships bytes off the device. Benign on
    # their own (lots of games call an HTTP API), so these only trigger a
    # refusal when combined with a sensitive-data signal (see RULES).
    "net_send": [
        r"\bHttpPost(?:Async)?\b",
        r"\bPostAsync\b",
        r"\bRequestAsync\b",
        r"\bhttp_?request\b",
        r"\bsyn\s*\.\s*request\b",
        r"\brequest\s*\(",            # exploit-style request({...})
        r"\bWebSocket\b",
        r":\s*Send\s*\(",             # WebSocket:Send(...) and similar
    ],

    # The Roblox HTTP surface itself (referenced by the hook rule).
    "httpservice": [
        r"\bHttpService\b",
        r"\bHttpGet(?:Async)?\b",
        r"\bHttpPost(?:Async)?\b",
    ],

    # Metatable/function hooking aimed at intercepting traffic or credentials.
    "http_hook": [
        r"\bgetrawmetatable\b",
        r"\bhookfunction\b",
        r"\bhookmetamethod\b",
        r"\breplaceclosure\b",
        r"\bnewcclosure\b",
    ],

    # Keystroke capture surface. Benign in isolation (games read input); only
    # refused when combined with a sender (see RULES).
    "keylog_capture": [
        r"\bUserInputService\b",
        r"\bInputBegan\b",
        r"\bInputChanged\b",
        r"\bInputEnded\b",
        r"\bGetKeysPressed\b",
    ],

    # Sensitive user/session data worth stealing. Deliberately kept to strong
    # identifiers so that shipping, say, a plain username to your own analytics
    # endpoint is not refused. Add weaker fields (UserId, Username, ...) here if
    # you want a stricter gate.
    "sensitive_data": [
        r"\.?ROBLOSECURITY",
        r"\bHWID\b",
        r"\bHardwareId\b",
        r"gethwid",
        r"\bget_?cookies?\b",
        r"\bGetMACAddress\b",
    ],
}

# ---------------------------------------------------------------------------
# RULES: a rule fires (= one reason to refuse) when its signal condition holds.
#   {"any": [groups]} -> fires if ANY one listed group matches. Stands alone.
#   {"all": [groups]} -> fires only if EVERY listed group matches somewhere.
# `id` is a stable short tag; `name`/`why` are shown to the user on refusal.
# ---------------------------------------------------------------------------
RULES = [
    {
        "id": "discord-webhook-exfil",
        "name": "Discord webhook exfiltration",
        "why": "posts data to a Discord webhook (classic exfiltration channel)",
        "match": {"any": ["discord_webhook"]},
    },
    {
        "id": "ip-geo-grabber",
        "name": "IP / geolocation grabber",
        "why": "contacts a public IP/geolocation service to grab the user's location",
        "match": {"any": ["ip_grabber"]},
    },
    {
        "id": "roblox-cookie-theft",
        "name": "Roblox credential / cookie theft",
        "why": "references the .ROBLOSECURITY session cookie or cookie grabbing",
        "match": {"any": ["roblox_cookie"]},
    },
    {
        "id": "data-exfil-over-network",
        "name": "Outbound send of sensitive data",
        "why": "ships sensitive data (cookie / HWID / MAC) off the device over the network",
        "match": {"all": ["net_send", "sensitive_data"]},
    },
    {
        "id": "hwid-collection-and-exfil",
        "name": "HWID collection + exfiltration",
        "why": "collects a hardware id and sends it over the network",
        "match": {"all": ["hwid", "net_send"]},
    },
    {
        "id": "http-hook-intercept",
        "name": "HttpService hooking / request interception",
        "why": "hooks metatables/functions aimed at the HTTP surface to intercept requests",
        "match": {"all": ["http_hook", "httpservice"]},
    },
    {
        "id": "keylogger-with-exfil",
        "name": "Keylogging + exfiltration",
        "why": "captures keyboard input and ships it over the network",
        "match": {"all": ["keylog_capture", "net_send"]},
    },
]

# Compile once.
_COMPILED = {
    name: [re.compile(p, re.IGNORECASE) for p in pats]
    for name, pats in SIGNALS.items()
}


class AbuseRefused(Exception):
    """Raised when a script matches an abuse rule and override is not set."""
    def __init__(self, findings):
        self.findings = findings
        super().__init__("input refused by abuse scanner")


def _line_of(text, offset):
    return text.count("\n", 0, offset) + 1


def _signal_hits(src, group):
    """All (lineno, snippet) matches for a signal group, de-duplicated."""
    hits, seen = [], set()
    for rx in _COMPILED[group]:
        for m in rx.finditer(src):
            ln = _line_of(src, m.start())
            snippet = m.group(0).strip()
            key = (ln, snippet.lower())
            if key not in seen:
                seen.add(key)
                hits.append((ln, snippet))
    hits.sort()
    return hits


def scan(src):
    """Scan Luau source text. Return a list of findings (empty == clean).

    Each finding is a dict:
      {id, name, why, evidence: [{group, line, snippet}, ...]}
    """
    # Cache signal hits so each group is matched once.
    cache = {}

    def hits(group):
        if group not in cache:
            cache[group] = _signal_hits(src, group)
        return cache[group]

    findings = []
    for rule in RULES:
        cond = rule["match"]
        if "any" in cond:
            groups = cond["any"]
            present = [g for g in groups if hits(g)]
            if not present:
                continue
            evidence = []
            for g in present:
                for ln, sn in hits(g):
                    evidence.append({"group": g, "line": ln, "snippet": sn})
        else:  # "all"
            groups = cond["all"]
            if not all(hits(g) for g in groups):
                continue
            # one representative hit per required group
            evidence = []
            for g in groups:
                ln, sn = hits(g)[0]
                evidence.append({"group": g, "line": ln, "snippet": sn})

        findings.append({
            "id": rule["id"],
            "name": rule["name"],
            "why": rule["why"],
            "evidence": evidence,
        })
    return findings


def format_report(findings, path=None):
    """Human-readable report of findings (used by the CLI and tests)."""
    where = (" in %s" % path) if path else ""
    lines = ["abuse scanner flagged %d pattern(s)%s:" % (len(findings), where)]
    for f in findings:
        lines.append("  [%s] %s - %s" % (f["id"], f["name"], f["why"]))
        for ev in f["evidence"]:
            lines.append("      line %d: %s  (%s)"
                         % (ev["line"], ev["snippet"], ev["group"]))
    return "\n".join(lines)


def enforce(src, path=None, allow_network_io=False, stream=None):
    """Gate used by the CLI.

    - No findings: return [] and do nothing.
    - Findings, no override: print the report + a REFUSED line, raise AbuseRefused.
    - Findings, --allow-network-io: print the report + an OVERRIDE line that logs
      exactly what was let through, and return the findings (build proceeds).
    """
    import sys
    stream = stream or sys.stderr
    findings = scan(src)
    if not findings:
        return findings

    stream.write(format_report(findings, path) + "\n")
    if allow_network_io:
        ids = ", ".join(f["id"] for f in findings)
        stream.write("OVERRIDE (--allow-network-io): proceeding despite the "
                     "above. Let through: %s\n" % ids)
        return findings

    stream.write("REFUSED: caca poopoo v3 will not protect this file because it "
                 "matches known abuse patterns (see above). This gate is "
                 "deliberate. If this is a genuine false positive, re-run with "
                 "--allow-network-io.\n")
    raise AbuseRefused(findings)


def main(argv=None):
    """Standalone scanner: `python3 ccpoop/abuse_scan.py file.lua [...]`.

    Exit 0 if all inputs are clean, 2 if any input is flagged.
    """
    import sys
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        sys.stderr.write("usage: abuse_scan.py <file.lua> [more.lua ...]\n")
        return 1
    bad = 0
    for path in argv:
        src = open(path, encoding="latin1").read()
        findings = scan(src)
        if findings:
            bad += 1
            print(format_report(findings, path))
        else:
            print("clean: %s" % path)
    return 2 if bad else 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
