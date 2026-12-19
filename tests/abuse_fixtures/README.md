Synthetic, INERT fixtures for the abuse scanner.

Each file contains just enough pattern text to trip one abuse rule. None of them
is functioning malware - they do not actually collect, send, or steal anything;
they exist only so `tests/test_abuse_scan.py` can confirm the scanner refuses
the patterns it is supposed to refuse.

These live in a subdirectory on purpose: harness/battery.py globs tests/*.lua
non-recursively, so these are never fed through the obfuscator round-trip.
