#!/usr/bin/env python3
"""Round-trip tester: run a Luau script before and after obfuscation in the
oracle and compare captured output + return values.

Usage:
    python3 harness/roundtrip.py <file.lua> [--layers=...] [--seed N]

Exit status 0 if behaviour matches, 1 otherwise. Prints a short report.
"""
import sys, os, json, subprocess, tempfile, re, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "ccpoop"))

RUNLUA = os.path.join(HERE, "runlua.py")

# Lua error messages carry a "<source>:<line>:" prefix that any obfuscator
# changes. Normalise that one prefix so we compare behaviour, not line numbers.
_ERRLOC = re.compile(r'^[^\s:]*:\d+:\s*')


def run_oracle(src, timeout=60):
    with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False,
                                     encoding="latin1") as f:
        f.write(src)
        path = f.name
    try:
        p = subprocess.run([sys.executable, "-I", RUNLUA, path],
                           capture_output=True, text=True, timeout=timeout)
        out = p.stdout.strip()
        try:
            return json.loads(out)
        except Exception:
            return {"status": "harness-error",
                    "error": (p.stderr or out)[-500:], "output": [], "result": []}
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "error": "timeout", "output": [], "result": []}
    finally:
        os.unlink(path)


def _norm_err(s):
    return _ERRLOC.sub("", s or "")


def compare(a, b):
    """Return (ok, reason). Behavioural equality."""
    if a["status"] != b["status"]:
        # treat luaerror on both as comparable even if statuses labelled same
        return False, "status %s != %s (%s / %s)" % (
            a["status"], b["status"], a.get("error", ""), b.get("error", ""))
    if a["output"] != b["output"]:
        return False, "output differs"
    if a["result"] != b["result"]:
        return False, "result differs: %r != %r" % (a["result"], b["result"])
    if a["status"] == "luaerror":
        if _norm_err(a.get("error")) != _norm_err(b.get("error")):
            return False, "error differs: %r != %r" % (a.get("error"), b.get("error"))
    return True, "ok"


def obfuscate(src, layers=None, seed=0):
    import pipeline
    return pipeline.obfuscate(src, layers=layers, seed=seed)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--layers", default=None)
    ap.add_argument("--seed", type=int, default=1234)
    ap.add_argument("--save", default=None, help="write obfuscated output here")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()
    src = open(args.file, encoding="latin1").read()
    layers = args.layers.split(",") if args.layers else None
    orig = run_oracle(src)
    try:
        obf = obfuscate(src, layers=layers, seed=args.seed)
    except Exception as e:
        print("OBFUSCATE-ERROR", type(e).__name__, e)
        return 2
    if args.save:
        open(args.save, "w", encoding="latin1").write(obf)
    res = run_oracle(obf)
    ok, why = compare(orig, res)
    if ok:
        if not args.quiet:
            print("PASS", os.path.basename(args.file))
        return 0
    print("FAIL", os.path.basename(args.file), "-", why)
    if not args.quiet:
        print("  orig:", json.dumps(orig)[:400])
        print("  obf :", json.dumps(res)[:400])
    return 1


if __name__ == "__main__":
    sys.exit(main())
