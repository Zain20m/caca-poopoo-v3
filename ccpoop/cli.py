#!/usr/bin/env python3
"""caca poopoo v3 - Luau obfuscator / protector CLI.

Usage:
    python3 ccpoop/cli.py <input.lua> [-o OUT] [--layers L1,L2,...] [--seed N]

Layers (strongest first; all on by default):
    vm          bytecode virtualization (headline; implies opcode shuffle)
    constarray  pack the whole proto tree into one opaque byte blob
    strings     per-build constant/string encryption (decrypt-on-use)
    rename      opaque identifiers for the runtime glue
    antitamper  fail-closed integrity self-check over the blob
    flatten     control-flow flattening (source fallback path)

Every output file begins with the caca poopoo v3 header line. The tool is
fully self-contained: no network, no key server, no embedded third-party keys.
A fresh --seed produces a different opcode map, encryption key and identifiers.
"""
import sys, os, argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline


def main(argv=None):
    ap = argparse.ArgumentParser(prog="caca-poopoo-v3",
                                 description="Luau obfuscator / protector.")
    ap.add_argument("input", help="input .lua / .luau file")
    ap.add_argument("-o", "--out", default=None,
                    help="output file (default: <input>.ccp.lua)")
    ap.add_argument("--layers", default=None,
                    help="comma list; default = all: " +
                         ",".join(pipeline.ALL_LAYERS))
    ap.add_argument("--seed", type=int, default=None,
                    help="per-build seed (default: random each run)")
    args = ap.parse_args(argv)

    src = open(args.input, encoding="latin1").read()
    layers = args.layers.split(",") if args.layers else None
    seed = args.seed
    if seed is None:
        seed = int.from_bytes(os.urandom(4), "little")
    out = pipeline.obfuscate(src, layers=layers, seed=seed)
    dest = args.out or (os.path.splitext(args.input)[0] + ".ccp.lua")
    open(dest, "w", encoding="latin1").write(out)
    sys.stderr.write("wrote %s  (seed=%d, %d bytes)\n" %
                     (dest, seed, len(out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
