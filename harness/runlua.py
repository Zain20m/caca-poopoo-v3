#!/usr/bin/env python3
"""Oracle runner: execute a Luau file in the vendored Python Luau interpreter and
print a JSON record of what it did (captured print/warn output + return values).

Used by the round-trip test harness to compare a script before and after
obfuscation. Run in an isolated subprocess (python3 -I) so each execution has a
fresh global environment and cannot contaminate another.

    python3 -I harness/runlua.py <file.lua>

Prints one JSON object to stdout:
    {"status": "ok"|"luaerror"|"error", "output": [...lines...],
     "result": [...repr strings...], "error": "..."}
"""
import sys, os, json, threading
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "luainterp"))
sys.setrecursionlimit(200000)
threading.stack_size(256 * 1024 * 1024)

import lenv, linterp
from linterp import LuaError
lenv.VERBOSE[0] = False  # no env trace on stderr
_tostring_ = lenv.tostring_


def _tostr(x):
    # stable textual form of a captured value
    if isinstance(x, (bytes, bytearray)):
        try:
            return x.decode("utf-8")
        except Exception:
            return x.decode("latin1")
    return str(x)


def main():
    path = sys.argv[1]
    out = {"status": "ok", "output": [], "result": [], "error": ""}
    lenv.ACCESS.clear()
    lenv.PYERRS.clear()
    try:
        src = open(path, encoding="latin1").read()
        fn, _comp = lenv.compile_chunk(src, lenv.SENV, "chunk")
        r = linterp.call(fn, [])
        out["result"] = [_tostr(_tostring_(x)[0]) for x in r]
    except LuaError as e:
        out["status"] = "luaerror"
        try:
            out["error"] = _tostr(_tostring_(e.value)[0])
        except Exception:
            out["error"] = _tostr(e.value)
    except Exception as e:
        out["status"] = "error"
        out["error"] = "%s: %s" % (type(e).__name__, e)
    # collect captured print/warn lines, in order
    lines = []
    for rec in lenv.ACCESS:
        if rec and rec[0] in ("print", "warn"):
            parts = rec[1] if len(rec) > 1 else []
            lines.append("\t".join(_tostr(p) for p in parts))
    out["output"] = lines
    sys.stdout.write(json.dumps(out))


if __name__ == "__main__":
    res = {}
    t = threading.Thread(target=main)
    t.start()
    t.join()
