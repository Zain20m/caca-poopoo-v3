"""Per-build keystream used for constant/string encryption.

A tiny xorshift32 generator keyed per constant index, implemented identically
here (encrypt) and in the generated Luau runtime (decrypt). No multiplies, so
it is bit-exact under Luau doubles + bit32.
"""


def xorshift32(x):
    x &= 0xffffffff
    x ^= (x << 13) & 0xffffffff
    x ^= (x >> 17)
    x ^= (x << 5) & 0xffffffff
    return x & 0xffffffff


def enc_string(b, ci, key):
    """Encrypt bytes `b` for constant index `ci` (1-based) under 32-bit key."""
    st = (key ^ (ci & 0xffffffff)) & 0xffffffff
    st = xorshift32(xorshift32(st))
    out = bytearray()
    for by in b:
        st = xorshift32(st)
        out.append(by ^ (st & 0xff))
    return bytes(out)


# Luau source of the matching generator + decryptor. KEY is substituted in.
def runtime_decrypt(key, names):
    xs = names["xs"]
    dec = names["dec"]
    return (
        "local function %s(x) "
        "x=bit32.bxor(x,bit32.lshift(x,13)) "
        "x=bit32.bxor(x,bit32.rshift(x,17)) "
        "x=bit32.bxor(x,bit32.lshift(x,5)) "
        "return x end\n"
        "local function %s(s,ci) "
        "local st=bit32.bxor(%d,ci) st=%s(%s(st)) "
        "local t={} local bb=string.byte local ch=string.char "
        "for j=1,#s do st=%s(st) t[j]=ch(bit32.bxor(bb(s,j),bit32.band(st,255))) end "
        "return table.concat(t) end\n"
    ) % (xs, dec, key & 0xffffffff, xs, xs, xs)
