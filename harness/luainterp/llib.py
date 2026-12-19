import os
import sys, math, struct, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from linterp import *
import linterp

LOG = []


def log(*a):
    LOG.append(a)


def S(v):
    return v if type(v) is bytes else (num2str(v) if type(v) in (int, float) else str(v).encode())


def I(v, d=None):
    if v is None:
        return d
    n = tonum(v)
    if n is None: raise TypeError('number expected')
    if type(n) is float:
        if n != n or math.isinf(n): return 0
        n = int(math.floor(n)) if n >= 0 else int(math.ceil(n)) if False else int(n)
    return n


def mkt(d=None, arr=None):
    t = LTable()
    if arr:
        for i, v in enumerate(arr): t.set(i + 1, v)
    if d:
        for k, v in d.items(): t.set(k.encode() if isinstance(k, str) else k, v)
    return t


def B(name):
    def deco(f):
        return BFunc(f, name)
    return deco


def ret(*a):
    return list(a)

# ---------- tostring --------------

def tostring_(v=None, *rest):
    h = getmetamethod(v, b'__tostring')
    if h is not None:
        return [first(call(h, [v]))]
    n = getmetamethod(v, b'__name')
    t = type(v)
    if v is None: return [b'nil']
    if v is True: return [b'true']
    if v is False: return [b'false']
    if t in (int, float): return [num2str(v)]
    if t is bytes: return [v]
    if hasattr(v, 'ltostring'): return [v.ltostring()]
    return [repr(v).encode()]


# ---------- bit32 ------------------
M32 = 0xFFFFFFFF


def u32(v):
    n = tonum(v)
    if n is None: raise TypeError('bit32 number expected')
    if type(n) is float:
        if n != n or math.isinf(n): return 0
        n = int(math.floor(n)) if False else int(n) if n >= 0 else -int(-n)
        # Luau uses truncation via double->int64 conversion then mod 2^32
    return n & M32


def band(*a):
    r = M32
    for x in a: r &= u32(x)
    return [r]


def bor(*a):
    r = 0
    for x in a: r |= u32(x)
    return [r]


def bxor(*a):
    r = 0
    for x in a: r ^= u32(x)
    return [r]


def bnot(x): return [(~u32(x)) & M32]


def lshift(x, n):
    n = I(n)
    if n >= 32 or n <= -32: return [0]
    if n < 0: return rshift(x, -n)
    return [(u32(x) << n) & M32]


def rshift(x, n):
    n = I(n)
    if n >= 32 or n <= -32: return [0]
    if n < 0: return lshift(x, -n)
    return [u32(x) >> n]


def arshift(x, n):
    n = I(n); v = u32(x)
    if v & 0x80000000: v -= 1 << 32
    if n >= 32: n = 31
    if n < 0: return lshift(x, -n)
    return [(v >> n) & M32]


def lrotate(x, n):
    n = I(n) % 32; v = u32(x)
    return [((v << n) | (v >> (32 - n))) & M32]


def rrotate(x, n):
    n = I(n) % 32; v = u32(x)
    return [((v >> n) | (v << (32 - n))) & M32]


def extract(x, f, w=1):
    f = I(f); w = I(w, 1)
    if f < 0 or w <= 0 or f + w > 32: raise LuaError(b'bit32.extract: trying to access non-existent bits')
    return [(u32(x) >> f) & ((1 << w) - 1)]


def replace(x, v, f, w=1):
    f = I(f); w = I(w, 1)
    if f < 0 or w <= 0 or f + w > 32: raise LuaError(b'bit32.replace: trying to access non-existent bits')
    m = ((1 << w) - 1) << f
    return [(u32(x) & ~m | ((u32(v) << f) & m)) & M32]


def btest(*a): return [band(*a)[0] != 0]


def countlz(x):
    v = u32(x)
    return [32 - v.bit_length()]


def countrz(x):
    v = u32(x)
    if v == 0: return [32]
    return [(v & -v).bit_length() - 1]


def byteswap(x):
    v = u32(x)
    return [int.from_bytes(v.to_bytes(4, 'little'), 'big')]


bit32 = mkt({k: BFunc(v, 'bit32.' + k) for k, v in dict(band=band, bor=bor, bxor=bxor, bnot=bnot, lshift=lshift, rshift=rshift, arshift=arshift,
                                                     lrotate=lrotate, rrotate=rrotate, extract=extract, replace=replace, btest=btest,
                                                     countlz=countlz, countrz=countrz, byteswap=byteswap).items()})

# ---------- string ------------------


def s_byte(s, i=None, j=None):
    s = S(s); n = len(s)
    i = I(i, 1); j = I(j, i)
    if i < 0: i = n + i + 1
    if j < 0: j = n + j + 1
    if i < 1: i = 1
    if j > n: j = n
    return list(s[i - 1:j]) if i <= j else []


def s_char(*a):
    try:
        return [bytes(I(x) for x in a)]
    except ValueError:
        raise LuaError(b'invalid value (char)')


def s_sub(s, i=1, j=-1):
    s = S(s); n = len(s)
    i = I(i, 1); j = I(j, -1)
    if i < 0: i = max(n + i + 1, 1)
    elif i == 0: i = 1
    if j < 0: j = n + j + 1
    elif j > n: j = n
    return [s[i - 1:j] if i <= j else b'']


def s_len(s): return [len(S(s))]


def s_rep(s, n, sep=b''):
    n = I(n)
    if n <= 0: return [b'']
    return [S(sep).join([S(s)] * n)]


def s_reverse(s): return [S(s)[::-1]]
def s_lower(s): return [S(s).lower()]
def s_upper(s): return [S(s).upper()]


def s_format(fmt, *args):
    fmt = S(fmt); out = b''; i = 0; ai = 0
    while i < len(fmt):
        c = fmt[i:i + 1]
        if c != b'%':
            out += c; i += 1; continue
        j = i + 1
        while fmt[j:j + 1] in (b'-', b'+', b' ', b'#', b'0'): j += 1
        while fmt[j:j + 1].isdigit() or fmt[j:j + 1] == b'.': j += 1
        spec = fmt[i:j + 1].decode(); conv = spec[-1]
        i = j + 1
        if conv == '%': out += b'%'; continue
        a = args[ai] if ai < len(args) else None; ai += 1
        if conv in 'di': out += ((spec[:-1] + 'd') % I(a)).encode()
        elif conv in 'xXo': out += (spec % (I(a) & 0xFFFFFFFFFFFFFFFF)).encode()
        elif conv in 'fFeEgG': out += (spec % float(tonum(a))).encode()
        elif conv == 'c': out += bytes([I(a)])
        elif conv == 's': out += (spec[:-1].encode() + b's') % tostring_(a)[0] if spec != '%s' else tostring_(a)[0]
        elif conv == 'q': out += b'"' + S(a).replace(b'\\', b'\\\\').replace(b'"', b'\\"').replace(b'\n', b'\\n') + b'"'
        elif conv == '*': out += tostring_(a)[0]
        else: raise LuaError(('format %s' % spec).encode())
    return [out]


import re as _re


def lpat_to_re(p):
    # minimal Lua pattern -> Python regex (bytes)
    out = b''; i = 0; n = len(p)
    cls = {b'a': rb'[A-Za-z]', b'd': rb'[0-9]', b'l': rb'[a-z]', b's': rb'[ \t\n\r\f\v]', b'u': rb'[A-Z]', b'w': rb'[A-Za-z0-9]', b'x': rb'[A-Fa-f0-9]', b'p': rb'[!-/:-@\[-`{-~]', b'c': rb'[\x00-\x1f\x7f]'}
    clsin = {k: v[1:-1] for k, v in cls.items()}
    while i < n:
        c = p[i:i + 1]
        if c == b'%':
            d = p[i + 1:i + 2]
            if d in cls: out += cls[d]
            elif d.upper() in cls: out += b'[^' + clsin[d.lower()] + b']'
            else: out += _re.escape(d)
            i += 2
        elif c == b'[':
            j = i + 1; body = b''
            if p[j:j + 1] == b'^': body += b'^'; j += 1
            first_ = True
            while j < n and (p[j:j + 1] != b']' or first_):
                first_ = False
                if p[j:j + 1] == b'%':
                    d = p[j + 1:j + 2]
                    body += clsin.get(d, _re.escape(d)); j += 2
                else:
                    ch = p[j:j + 1]
                    body += (b'\\' + ch) if ch in (b'\\', b'[', b']') else ch; j += 1
            out += b'[' + body + b']'; i = j + 1
        elif c == b'-':
            out += b'*?'; i += 1
        elif c in (b'(', b')', b'.', b'*', b'+', b'?', b'^', b'$'):
            out += c; i += 1
        else:
            out += _re.escape(c); i += 1
    return out


def s_find(s, p, init=1, plain=False):
    s = S(s); p = S(p); init = I(init, 1)
    if init < 0: init = max(len(s) + init + 1, 1)
    if init == 0: init = 1
    if truthy(plain) or not any(ch in p for ch in b'^$*+?.([%-'):
        k = s.find(p, init - 1)
        return [k + 1, k + len(p)] if k >= 0 else [None]
    m = _re.compile(lpat_to_re(p), _re.S).search(s, init - 1)
    if not m: return [None]
    return [m.start() + 1, m.end()] + list(m.groups())


def s_match(s, p, init=1):
    s = S(s); p = S(p); init = I(init, 1)
    if init < 0: init = max(len(s) + init + 1, 1)
    m = _re.compile(lpat_to_re(p), _re.S).search(s, init - 1)
    if not m: return [None]
    return list(m.groups()) if m.groups() else [m.group(0)]


def s_gmatch(s, p):
    s = S(s); it = _re.compile(lpat_to_re(S(p)), _re.S).finditer(s)
    def f(*a):
        for m in it:
            return list(m.groups()) if m.groups() else [m.group(0)]
        return [None]
    return [BFunc(f, 'gmatch_iter')]


def s_gsub(s, p, repl, n=None):
    s = S(s); rx = _re.compile(lpat_to_re(S(p)), _re.S); cnt = [0]
    lim = I(n) if n is not None else -1
    def rep(m):
        if lim >= 0 and cnt[0] >= lim: return m.group(0)
        cnt[0] += 1
        caps = list(m.groups()) if m.groups() else [m.group(0)]
        if type(repl) is bytes or type(repl) in (int, float):
            r = S(repl)
            return _re.sub(rb'%([0-9%])', lambda mm: (m.group(0) if mm.group(1) == b'0' else (b'%' if mm.group(1) == b'%' else caps[int(mm.group(1)) - 1])), r)
        if type(repl) is LTable:
            v = index(repl, caps[0])
        else:
            v = first(call(repl, caps))
        if v is None or v is False: return m.group(0)
        return S(v)
    return [rx.sub(rep, s), cnt[0]]


def s_split(s, sep=b','):
    s = S(s); sep = S(sep)
    parts = s.split(sep) if sep else list(bytes([c]) for c in s)
    return [mkt(arr=parts)]


string = mkt({k: BFunc(v, 'string.' + k) for k, v in dict(byte=s_byte, char=s_char, sub=s_sub, len=s_len, rep=s_rep, reverse=s_reverse,
                                                       lower=s_lower, upper=s_upper, format=s_format, find=s_find, match=s_match,
                                                       gmatch=s_gmatch, gsub=s_gsub, split=s_split).items()})
linterp.STRING_MT.set(b'__index', string)

# ---------- buffer ------------------


class Buf:
    ltype = 'buffer'

    def __init__(self, n):
        self.b = bytearray(n)

    def __repr__(self):
        return 'buffer: 0x%08x' % (__import__("fakeaddr").fakeaddr(self) & 0xffffffff)


def chk(b, off, n):
    if type(b) is not Buf: raise TypeError('buffer expected')
    off = I(off)
    if off < 0 or off + n > len(b.b): raise LuaError(b'buffer access out of bounds')
    return off


def mkrd(fmt, n):
    def r(b, off):
        o = chk(b, off, n)
        v = struct.unpack_from('<' + fmt, b.b, o)[0]
        return [v]
    return r


def mkwr(fmt, n):
    def w(b, off, v):
        o = chk(b, off, n)
        if fmt in 'fd':
            struct.pack_into('<' + fmt, b.b, o, float(tonum(v)))
        else:
            iv = I(v)
            bits = n * 8
            iv &= (1 << bits) - 1
            if fmt.islower() and iv >= 1 << (bits - 1): iv -= 1 << bits
            struct.pack_into('<' + fmt, b.b, o, iv)
        return []
    return w


def b_create(n): return [Buf(I(n))]
def b_fromstring(s): b = Buf(0); b.b = bytearray(S(s)); return [b]
def b_tostring(b): return [bytes(b.b)]
def b_len(b): return [len(b.b)]


def b_readstring(b, off, n):
    n = I(n); o = chk(b, off, n); return [bytes(b.b[o:o + n])]


def b_writestring(b, off, s, n=None):
    s = S(s)
    if n is not None: s = s[:I(n)]
    o = chk(b, off, len(s)); b.b[o:o + len(s)] = s; return []


def b_fill(b, off, v, n=None):
    off = I(off)
    if n is None: n = len(b.b) - off
    n = I(n); o = chk(b, off, n); b.b[o:o + n] = bytes([I(v) & 255]) * n; return []


def b_copy(t, toff, s, soff=0, n=None):
    soff = I(soff, 0)
    if n is None: n = len(s.b) - soff
    n = I(n); so = chk(s, soff, n); to = chk(t, toff, n)
    t.b[to:to + n] = bytes(s.b[so:so + n]); return []


def b_readbits(b, off, cnt):
    off = I(off); cnt = I(cnt)
    v = 0
    for i in range(cnt):
        bit = off + i
        if bit // 8 >= len(b.b): raise LuaError(b'buffer access out of bounds')
        v |= ((b.b[bit // 8] >> (bit % 8)) & 1) << i
    return [v]


def b_writebits(b, off, cnt, val):
    off = I(off); cnt = I(cnt); val = I(val)
    for i in range(cnt):
        bit = off + i
        if (val >> i) & 1: b.b[bit // 8] |= 1 << (bit % 8)
        else: b.b[bit // 8] &= ~(1 << (bit % 8)) & 255
    return []


bufd = dict(create=b_create, fromstring=b_fromstring, tostring=b_tostring, len=b_len, readstring=b_readstring, writestring=b_writestring,
            fill=b_fill, copy=b_copy, readbits=b_readbits, writebits=b_writebits)
for nm, f, n in [('i8', 'b', 1), ('u8', 'B', 1), ('i16', 'h', 2), ('u16', 'H', 2), ('i32', 'i', 4), ('u32', 'I', 4), ('f32', 'f', 4), ('f64', 'd', 8)]:
    bufd['read' + nm] = mkrd(f, n); bufd['write' + nm] = mkwr(f, n)
buffer = mkt({k: BFunc(v, 'buffer.' + k) for k, v in bufd.items()})

# ---------- math ------------------


def m_floor(x):
    x = tonum(x)
    if type(x) is int: return [x]
    if x != x or math.isinf(x): return [x]
    return [float(math.floor(x))]


def m_ceil(x):
    x = tonum(x)
    if type(x) is int: return [x]
    if x != x or math.isinf(x): return [x]
    return [float(math.ceil(x))]


def m_modf(x):
    x = float(tonum(x))
    if math.isinf(x): return [x, 0.0]
    f, i = math.modf(x)
    return [i, f]


rng = random.Random(12345)


def m_random(m=None, n=None):
    if m is None: return [rng.random()]
    if n is None: return [rng.randint(1, I(m))]
    return [rng.randint(I(m), I(n))]


def m_fmod(a, b):
    a = tonum(a); b = tonum(b)
    try:
        return [math.fmod(a, b)]
    except ValueError:
        return [math.nan]


def m_max(*a):
    r = tonum(a[0])
    for x in a[1:]:
        x = tonum(x)
        if x > r: r = x
    return [r]


def m_min(*a):
    r = tonum(a[0])
    for x in a[1:]:
        x = tonum(x)
        if x < r: r = x
    return [r]


def m_abs(x):
    x = tonum(x); return [abs(x)]


def m_log(x, b=None):
    x = float(tonum(x))
    try:
        if b is None: return [math.log(x)]
        return [math.log(x) / math.log(float(tonum(b)))]
    except ValueError:
        return [-math.inf if x == 0 else math.nan]


def m_round(x):
    x = tonum(x)
    return [float(math.floor(x + 0.5)) if x >= 0 else -float(math.floor(-x + 0.5))]


def m_clamp(x, a, b): return [min(max(tonum(x), tonum(a)), tonum(b))]
def m_sign(x): x = tonum(x); return [1 if x > 0 else (-1 if x < 0 else 0)]


def m_frexp(x):
    m, e = math.frexp(float(tonum(x))); return [m, e]


def m_ldexp(m, e): return [math.ldexp(float(tonum(m)), I(e))]


mathd = dict(floor=m_floor, ceil=m_ceil, modf=m_modf, random=m_random, fmod=m_fmod, max=m_max, min=m_min, abs=m_abs, log=m_log,
             round=m_round, clamp=m_clamp, sign=m_sign, frexp=m_frexp, ldexp=m_ldexp,
             sqrt=lambda x: [math.sqrt(tonum(x))], exp=lambda x: [math.exp(tonum(x))], sin=lambda x: [math.sin(tonum(x))],
             cos=lambda x: [math.cos(tonum(x))], tan=lambda x: [math.tan(tonum(x))], atan=lambda x: [math.atan(tonum(x))],
             atan2=lambda y, x: [math.atan2(tonum(y), tonum(x))], asin=lambda x: [math.asin(tonum(x))], acos=lambda x: [math.acos(tonum(x))],
             pow=lambda a, b: [float(tonum(a)) ** float(tonum(b))], log10=lambda x: [math.log10(tonum(x))],
             randomseed=lambda *a: [], noise=lambda *a: [0.0], sinh=lambda x: [math.sinh(tonum(x))], cosh=lambda x: [math.cosh(tonum(x))],
             tanh=lambda x: [math.tanh(tonum(x))], deg=lambda x: [math.degrees(tonum(x))], rad=lambda x: [math.radians(tonum(x))])
mathlib = mkt({k: BFunc(v, 'math.' + k) for k, v in mathd.items()})
mathlib.set(b'huge', math.inf); mathlib.set(b'pi', math.pi)

# ---------- table ------------------


def t_insert(t, a, b=None, *rest):
    n = length(t)
    if b is None and a is not None and len(rest) == 0 and (b is None):
        # insert(t, v) form: only when called with two args
        pass
    return None


def t_insert_(*args):
    if len(args) == 2:
        t, v = args; t.set(length(t) + 1, v); return []
    t, pos, v = args[0], I(args[1]), args[2]
    n = length(t)
    for i in range(n, pos - 1, -1):
        t.set(i + 1, t.get(i))
    t.set(pos, v); return []


def t_remove(t, pos=None):
    n = length(t)
    if n == 0 and pos is None: return [None]
    pos = n if pos is None else I(pos)
    v = t.get(pos)
    for i in range(pos, n):
        t.set(i, t.get(i + 1))
    if pos <= n: t.set(n, None)
    return [v]


def t_concat(t, sep=b'', i=1, j=None):
    i = I(i, 1); j = length(t) if j is None else I(j)
    return [S(sep).join(S(t.get(k)) for k in range(i, j + 1))]


def t_unpack(t, i=1, j=None):
    i = I(i, 1); j = length(t) if j is None else I(j)
    if j - i > 8000000: raise LuaError(b'too many results to unpack')
    h = t.h if type(t) is LTable else None
    return [t.get(k) for k in range(i, j + 1)]


def t_pack(*a):
    t = mkt(arr=None)
    for i, v in enumerate(a): t.set(i + 1, v)
    t.set(b'n', len(a)); return [t]


def t_create(n, v=None):
    t = LTable()
    if v is not None:
        for i in range(1, I(n) + 1): t.set(i, v)
    return [t]


def t_find(t, v, init=1):
    for i in range(I(init, 1), length(t) + 1):
        if lua_eq(t.get(i), v): return [i]
    return [None]


def t_clear(t): t.h.clear(); t.n = 0; return []
def t_freeze(t): t.frozen = True; return [t]
def t_isfrozen(t): return [t.frozen]


def t_clone(t):
    c = LTable(); c.h = dict(t.h); c.n = t.n; c.mt = t.mt; return [c]


def t_move(a1, f, e, t, a2=None):
    if a2 is None: a2 = a1
    f = I(f); e = I(e); t = I(t)
    if e >= f:
        if t > f and t <= e:
            for i in range(e - f, -1, -1): a2.set(t + i, a1.get(f + i))
        else:
            for i in range(0, e - f + 1): a2.set(t + i, a1.get(f + i))
    return [a2]


def t_sort(t, comp=None):
    import functools
    n = length(t); arr = [t.get(i) for i in range(1, n + 1)]
    if comp is None:
        key = functools.cmp_to_key(lambda x, y: -1 if lua_lt(x, y) else (1 if lua_lt(y, x) else 0))
    else:
        key = functools.cmp_to_key(lambda x, y: -1 if truthy(first(call(comp, [x, y]))) else (1 if truthy(first(call(comp, [y, x]))) else 0))
    arr.sort(key=key)
    for i, v in enumerate(arr): t.set(i + 1, v)
    return []


def t_maxn(t):
    m = 0
    for k in t.h:
        if type(k) in (int, float) and k > m: m = k
    return [m]


tabled = dict(insert=t_insert_, remove=t_remove, concat=t_concat, unpack=t_unpack, pack=t_pack, create=t_create, find=t_find,
              clear=t_clear, freeze=t_freeze, isfrozen=t_isfrozen, clone=t_clone, move=t_move, sort=t_sort, maxn=t_maxn,
              getn=lambda t: [length(t)], foreach=lambda *a: [], foreachi=lambda *a: [])
tablelib = mkt({k: BFunc(v, 'table.' + k) for k, v in tabled.items()})


def _wrap_arg1(tbl, pred, skip=()):
    for k, v in list(tbl.h.items()):
        if type(v) is BFunc and k not in skip:
            f0 = v.f
            def g(*a, _f=f0):
                if not a or not pred(a[0]): raise TypeError('arg1')
                return _f(*a)
            v.f = g


_wrap_arg1(tablelib, lambda x: type(x) is LTable, skip=(b'pack', b'create'))
_wrap_arg1(string, lambda x: type(x) in (bytes, int, float), skip=(b'char',))
_wrap_arg1(buffer, lambda x: type(x) is Buf, skip=(b'create', b'fromstring'))
