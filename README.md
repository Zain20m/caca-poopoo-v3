# caca poopoo v3

A real Luau obfuscator / protector for Roblox. Not base64-with-sha: it compiles
your script to a custom register bytecode, runs it on a per-build-randomized
virtual machine, and packs everything into an opaque, encrypted, self-verifying
blob. Output is valid Luau that runs **identically** to the input — that round-trip
guarantee is checked by a differential test harness on every build.

Every output file begins with exactly:

```
-- This file was protcted by caca poopoo v3
```

The tool is fully self-contained: **no network, no key server, no embedded
third-party keys**. A fresh `--seed` produces a different opcode map, a different
encryption key, and different identifiers, so two builds of the same script share
no constants an attacker could hardcode against.

## Install / requirements

Pure Python 3 standard library for the obfuscator itself. Nothing to `pip install`.
The round-trip harness uses a vendored Python Luau interpreter (in `harness/`) only
as a reference runtime for before/after testing — the obfuscator never needs it.

## CLI

```
python3 ccpoop/cli.py <input.lua> [-o OUT] [--layers L1,L2,...] [--seed N]
```

- `-o OUT` — output path (default `<input>.ccp.lua`).
- `--seed N` — per-build seed (default: random each run). Same seed = reproducible build.
- `--layers` — comma list; default is all. See below.

Example:

```
python3 ccpoop/cli.py game/MyModule.lua -o MyModule.ccp.lua --seed 1234
```

## Layers (strongest first)

All are on by default and each is independently toggleable with `--layers`.

| Layer | Name | What it does |
|---|---|---|
| 1 | `vm` | **Bytecode virtualization.** Your script is compiled to a ~43-opcode register machine and executed by a generated interpreter. The original statements/expressions no longer exist as Luau; control flow lives in a dispatch loop. Implies per-build opcode-number shuffling, so the opcode map differs every build. |
| 2 | `constarray` | **Packed opaque blob.** The whole proto tree (code, constants, nested functions, upvalue descriptors) is serialized with LEB128 varints into one byte string and rebuilt at load by a deserializer. There is no readable `{op,a,b,c}` table to skim. |
| 3 | `strings` | **Per-build string/constant encryption.** String constants are stored encrypted with a per-build xorshift32 keystream keyed per constant index, and decrypted **on use** through an accessor with a per-proto cache. The plaintext never appears as a flat table. |
| 4 | `rename` | **Opaque identifiers.** Every runtime glue name (the VM, the loader, the decryptor, the field keys) is a random `_xxxxxxx` name, different each build. |
| 5 | `antitamper` | **Fail-closed integrity self-check.** A multiply-free xorshift rolling hash of the packed blob is recomputed at load and compared to a baked checksum; any modification makes the script `error()` instead of running. Verified to fire on a single flipped byte. |
| 6 | `flatten` | Control-flow flattening for the non-virtualized source fallback path (used only when a script can't be virtualized). |

### Why it's faithful

The VM handlers delegate to **native Luau operators** — arithmetic, comparison,
concatenation, indexing, calls, and every metamethod run through real Luau, so
`__index`, `__add`, `__eq`, `__tostring`, operator overloading, varargs,
multiple return values, closures/upvalues, numeric and generic `for`, `break`,
method calls, and `setmetatable` all behave exactly as in the original. Globals
are bound statically at compile time into a private environment table.

## Round-trip harness

```
python3 harness/battery.py [--layers ...] [--seed N] [--save-samples]
```

For every script under `tests/` and `samples/inputs/`, the harness runs the
original and the obfuscated form in the reference interpreter and checks that
**printed output, return values, and error behaviour are identical**, then prints
a pass rate. `--save-samples` also regenerates `samples/outputs/*.ccp.lua` from
`samples/inputs/`, so the shipped samples always match the current build.

Current status: **10/10 scripts pass**, and **56/56 across 8 different seeds**
with all layers enabled (`vm,strings,rename,constarray,antitamper`). Any layer
that broke round-trip would be backed out — correctness is never traded for
strength.

## Samples

- `samples/inputs/` — representative Luau: a `Vector2` class (metatables/operator
  overloading), string utilities (closures, varargs, patterns), and a state
  machine (nested closures, upvalues, both `for` forms).
- `samples/outputs/` — their obfuscated form, regenerated on every build via
  `battery.py --save-samples` (fixed sample seed for reproducibility).

## How hard is it to reverse?

Honest assessment — strong, not magic.

**Against the automated deobfuscators in this repo:** both reject it outright.
`deobf25ms` classifies it `unknown / unsupported family`; `kingmor-deobf` reports
`no packer unit found`. Those tools are signature/family-specific (25ms,
IronBrew, Prometheus, Kingmor), and caca poopoo v3 is a new VM they have no lifter
for, so off-the-shelf automated recovery gets nothing.

**Against a determined human analyst:** because the tool is self-contained,
everything needed to peel it is in the file, so a skilled reverser *can* make
progress — but it is hours-to-days of custom work per target, and some of it is
unrecoverable:

- *String encryption* — the keystream is reproducible from the file, so strings
  can be recovered once the decryptor is understood (the lowest bar; ~tens of
  minutes).
- *Blob format* — the loader fully specifies the serialization; reversing it
  yields the raw `op,a,b,c` stream and constants (hours).
- *Opcode map* — the dispatch is readable, so opcode semantics can be recovered
  per build (hours), but the numbers are shuffled every build, so nothing can be
  hardcoded across files.
- *Devirtualization* — turning the recovered bytecode back into readable,
  structured high-level Luau requires writing a lifter **specific to this VM**
  (the hard, hours-to-days part).
- *Anti-tamper* — removable once located, but it fails closed against casual edits.
- *Renaming is one-way* — original identifier names and comments are gone and
  cannot be recovered by anyone.

Per-build randomization (opcode map, key, identifiers) is what makes this expensive:
a one-off manual peel of a single build does not generalize to the next build.

## Abuse scanner (refusal gate)

caca poopoo v3 is for protecting **your own** scripts, not for hiding malware.
Before it touches an input, the CLI scans the plaintext source and **refuses**
(clear message, non-zero exit, nothing written) when the script matches patterns
associated with Roblox/Lua abuse. It is text-only: it reads the source, flags it,
and stops — it never runs the input.

What it flags today:

- **Discord webhook exfiltration** — `discord.com/api/webhooks` and canary/ptb variants.
- **IP / geolocation grabbers** — `api.ipify.org`, `ip-api.com`, `ipinfo.io`, and similar.
- **Roblox credential / cookie theft** — `.ROBLOSECURITY`, cookie grabbing.
- **Outbound send of sensitive data** — a network sender (`HttpPost`, `request(`,
  `syn.request`, `WebSocket:Send`, …) **combined with** cookie / HWID / MAC data.
- **HWID collection + exfiltration** — a hardware id gathered and sent.
- **HttpService hooking** — `getrawmetatable`/`hookfunction`/`hookmetamethod` aimed
  at the HTTP surface to intercept requests.
- **Keylogging + exfiltration** — `UserInputService`/`InputBegan` capture **combined
  with** a network sender.

The "combined with" rules only fire when both signals are present, so a script
that merely calls an HTTP API is not refused for that alone.

Everything the scanner looks for lives in two clearly-commented, user-editable
tables (`SIGNALS` and `RULES`) in `ccpoop/abuse_scan.py` — tune them there.

Default is refuse. The single, explicit escape hatch for a genuine false
positive is `--allow-network-io`; it still logs exactly which rule(s) it let
through, and is never the default.

```
python3 ccpoop/cli.py suspicious.lua            # refuses, exit 2
python3 ccpoop/cli.py suspicious.lua --allow-network-io   # proceeds, logs what it let through
python3 ccpoop/abuse_scan.py file.lua [...]     # scan only, no obfuscation
```

Tests: `python3 tests/test_abuse_scan.py` checks that every benign script
(`tests/*.lua`, `samples/inputs/*.lua`) scans clean and that the synthetic,
inert fixtures in `tests/abuse_fixtures/` are each refused.

## Limitations

- `goto`/labels are not virtualized (rare in Luau); such scripts fall back to the
  source path.
- The reference interpreter used for testing is not a bit-exact Luau VM (e.g. it
  treats NaN specially and lacks `string.pack`); tests avoid those cases. This is a
  limit of the *test oracle*, not of the obfuscated output, which is ordinary Luau.
- Virtualization adds runtime overhead, as every VM does; use it on code that
  matters, not hot inner loops.
