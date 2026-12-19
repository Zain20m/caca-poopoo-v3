#!/usr/bin/env python3
"""Round-trip test battery + sample regenerator for caca poopoo v3.

For every .lua under the given test dirs, this runs the script in the oracle
before and after obfuscation and checks that output + return values + error
behaviour are identical. It prints a per-file result and an overall pass rate.

With --save-samples it also writes the obfuscated form of every sample input
into samples/outputs/ (regenerating them so the samples always match the
current obfuscator). Sample outputs use a fixed seed so they are reproducible.

Usage:
    python3 harness/battery.py [--layers L1,...] [--seed N]
                               [--dirs d1,d2] [--save-samples]
"""
import sys, os, argparse, glob

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "ccpoop"))
sys.path.insert(0, HERE)

import pipeline
import roundtrip as rt

SAMPLE_SEED = 20261218   # fixed so regenerated sample outputs are stable


def verify(path, layers, seed):
    src = open(path, encoding="latin1").read()
    orig = rt.run_oracle(src)
    try:
        obf = pipeline.obfuscate(src, layers=layers, seed=seed)
    except Exception as e:
        return False, "obfuscate-error: %s: %s" % (type(e).__name__, e), None
    res = rt.run_oracle(obf)
    ok, why = rt.compare(orig, res)
    return ok, why, obf


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--layers", default=None)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--dirs", default="tests,samples/inputs")
    ap.add_argument("--save-samples", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    layers = args.layers.split(",") if args.layers else None

    files = []
    for d in args.dirs.split(","):
        files += sorted(glob.glob(os.path.join(ROOT, d, "*.lua")))
    # de-dup by basename (tests and samples/inputs may overlap)
    seen, uniq = set(), []
    for f in files:
        b = os.path.basename(f)
        if b not in seen:
            seen.add(b); uniq.append(f)
    files = uniq

    npass = 0
    for f in files:
        ok, why, obf = verify(f, layers, args.seed)
        tag = "PASS" if ok else "FAIL"
        if ok:
            npass += 1
        if not args.quiet or not ok:
            print("%-5s %s%s" % (tag, os.path.basename(f),
                                 "" if ok else "  - " + why))

    total = len(files)
    rate = (100.0 * npass / total) if total else 0.0
    print("----")
    print("round-trip pass rate: %d/%d  (%.1f%%)" % (npass, total, rate))

    if args.save_samples:
        outdir = os.path.join(ROOT, "samples", "outputs")
        os.makedirs(outdir, exist_ok=True)
        indir = os.path.join(ROOT, "samples", "inputs")
        nwrote = 0
        for f in sorted(glob.glob(os.path.join(indir, "*.lua"))):
            src = open(f, encoding="latin1").read()
            obf = pipeline.obfuscate(src, layers=layers, seed=SAMPLE_SEED)
            dst = os.path.join(outdir,
                               os.path.splitext(os.path.basename(f))[0] + ".ccp.lua")
            open(dst, "w", encoding="latin1").write(obf)
            nwrote += 1
        print("regenerated %d sample output(s) in samples/outputs/ "
              "(seed=%d)" % (nwrote, SAMPLE_SEED))

    return 0 if npass == total else 1


if __name__ == "__main__":
    sys.exit(main())
