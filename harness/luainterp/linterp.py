import os
"""Small sandboxed Luau interpreter in Python (AST -> closures). For analysis only."""
import sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lparse import parse


class LuaError(Exception):
    def __init__(self, value, tb=None):
        Exception.__init__(self, value)
        self.value = value
        self.ltb = tb


class Cell:
    __slots__ = ('v',)

    def __init__(self, v=None):
        self.v = v


class BoolKey:
    __slots__ = ('b',)

    def __init__(self, b): self.b = b

    def __repr__(self): return 'BK(%s)' % self.b


TRUEK, FALSEK = BoolKey(True), BoolKey(False)


def nk(k):
    t = type(k)
    if t is float:
        if k.is_integer(): return int(k)
        if k != k: raise RTE(b'table index is NaN')
        return k
    if t is bool:
        return TRUEK if k else FALSEK
    if k is None:
        raise RTE(b'table index is nil')
    return k


def unk(k):
    if type(k) is BoolKey: return k.b
    return k


class LTable:
    __slots__ = ('h', 'mt', 'n', 'frozen', '__weakref__')

    def __init__(self):
        self.h = {}
        self.mt = None
        self.n = 0
        self.frozen = False

    def get(self, k):
        return self.h.get(nk(k))

    def set(self, k, v):
        k = nk(k)
        h = self.h
        if v is None:
            if k in h:
                del h[k]
                if type(k) is int and 1 <= k <= self.n:
                    self.n = k - 1
        else:
            h[k] = v
            if type(k) is int and k == self.n + 1:
                n = k
                while (n + 1) in h: n += 1
                self.n = n

    def length(self):
        return self.n

    def __repr__(self):
        return 'table: 0x%016x' % __import__("fakeaddr").fakeaddr(self)


class LFunc:
    __slots__ = ('f', 'name', 'proto', 'ups', 'env', '__weakref__')

    def __init__(self, f, name=None, proto=None, ups=None, env=None):
        self.f = f; self.name = name; self.proto = proto; self.ups = ups; self.env = env

    def __repr__(self):
        return 'function: 0x%016x' % __import__("fakeaddr").fakeaddr(self)


class BFunc:
    """builtin: f(*args) -> list/tuple of results"""
    __slots__ = ('f', 'name', '__weakref__')

    def __init__(self, f, name='?'):
        self.f = f; self.name = name

    def __repr__(self):
        return 'function: 0x%016x' % __import__("fakeaddr").fakeaddr(self)


HOOK = [None]
CD = [0]
COMPLOG = []
COMPLOG_IDS = []
LD = [0]
PREFIX = [b'Workspace.Script:3: ']


def RTE(m):
    if isinstance(m, str): m = m.encode()
    return LuaError(PREFIX[0] + m)

BREAK = object()
CONTINUE = object()
STRING_MT = LTable()

TRACE = {'calls': 0}


def truthy(v):
    return v is not None and v is not False


def ltype(v):
    if v is None: return 'nil'
    t = type(v)
    if t is bool: return 'boolean'
    if t is int or t is float: return 'number'
    if t is bytes: return 'string'
    if t is LTable: return 'table'
    if t is LFunc or t is BFunc: return 'function'
    if hasattr(v, 'ltype'): return v.ltype
    return 'userdata'


def num2str(v):
    if type(v) is int:
        return str(v).encode()
    if v != v: return b'nan' if math.copysign(1, v) > 0 else b'-nan'
    if v == math.inf: return b'inf'
    if v == -math.inf: return b'-inf'
    if v.is_integer() and abs(v) < 1e16:
        if v == 0 and math.copysign(1, v) < 0: return b'-0'
        return str(int(v)).encode()
    r = repr(v)
    if 'e' in r:
        m, e = r.split('e')
        if m.endswith('.0'): m = m[:-2]
        ex = int(e)
        r = m + 'e' + ('+' if ex >= 0 else '-') + '%02d' % abs(ex)
    return r.encode()


def tonum(v):
    t = type(v)
    if t is int or t is float: return v
    if t is bytes:
        s = v.strip().lower()
        try:
            if s.startswith(b'0x') or s.startswith(b'-0x'):
                return int(s, 16)
            if s.startswith(b'0b'):
                return int(s[2:], 2)
            f = float(s)
            if f.is_integer() and b'.' not in s and b'e' not in s and b'inf' not in s and b'nan' not in s:
                return int(f) if abs(f) <= 2 ** 53 else f
            return f
        except ValueError:
            return None
    return None


def fix(r):
    if type(r) is int and (r > 9007199254740992 or r < -9007199254740992):
        return float(r)
    return r


def getmetamethod(v, ev):
    t = type(v)
    if t is LTable:
        mt = v.mt
        if mt is None: return None
        return mt.h.get(ev)
    if t is bytes:
        return STRING_MT.h.get(ev)
    mt = getattr(v, 'mt', None)
    if mt is not None: return mt.h.get(ev)
    return None


def arith_mm(ev, a, b):
    h = getmetamethod(a, ev)
    if h is None: h = getmetamethod(b, ev)
    if h is None:
        raise RTE(('attempt to perform arithmetic (%s) on %s%s' % (ev.decode()[2:], ltype(a), (' and ' + ltype(b)) if ltype(a)!=ltype(b) else '')).encode())
    return first(call(h, [a, b]))


def arith(op, a, b):
    ta = type(a); tb = type(b)
    if (ta is int or ta is float) and (tb is int or tb is float):
        pass
    else:
        na = tonum(a) if ta is bytes else (a if ta in (int, float) else None)
        nb = tonum(b) if tb is bytes else (b if tb in (int, float) else None)
        if na is None or nb is None:
            return arith_mm({'+': b'__add', '-': b'__sub', '*': b'__mul', '/': b'__div', '%': b'__mod', '^': b'__pow', '//': b'__idiv'}[op], a, b)
        a, b = na, nb
    return rawarith(op, a, b)


def rawarith(op, a, b):
    if op == '+': return fix(a + b)
    if op == '-': return fix(a - b)
    if op == '*': return fix(a * b)
    if op == '/':
        try:
            return a / b
        except ZeroDivisionError:
            if a == 0 or a != a: return math.nan
            return math.copysign(math.inf, a) * math.copysign(1, float(b))
    if op == '%':
        if type(a) is int and type(b) is int:
            if b == 0: return math.nan
            if -2**31 < a < 2**31 and -2**31 < b < 2**31: return a % b
            # Lua 5.1: luai_nummod(a,b) = a - floor(a/b)*b, in doubles
            r = float(a) - math.floor(float(a) / float(b)) * float(b)
            return int(r) if r.is_integer() and abs(r) <= 2**53 else r
        a = float(a); b = float(b)
        if b == 0: return math.nan
        if math.isinf(b):
            if a != a or math.isinf(a): return math.nan
            if (a >= 0) == (b > 0): return a
            return b
        return a - math.floor(a / b) * b
    if op == '//':
        if type(a) is int and type(b) is int and b != 0:
            return a // b
        try:
            return float(math.floor(a / b))
        except (ZeroDivisionError, OverflowError, ValueError):
            q = rawarith('/', a, b)
            return q if (q != q or math.isinf(q)) else float(math.floor(q))
    if op == '^':
        try:
            return float(a) ** float(b)
        except (OverflowError, ZeroDivisionError):
            return math.inf
        except Exception:
            return math.nan
    raise Exception(op)


def tostr_concat(v):
    t = type(v)
    if t is bytes: return v
    if t is int or t is float: return num2str(v)
    return None


def concat(a, b):
    sa = tostr_concat(a); sb = tostr_concat(b)
    if sa is None or sb is None:
        h = getmetamethod(a, b'__concat') or getmetamethod(b, b'__concat')
        if h is None:
            raise RTE(('attempt to concatenate %s with %s' % (ltype(a), ltype(b))).encode())
        return first(call(h, [a, b]))
    return sa + sb


def lua_eq(a, b):
    if a is b: return True
    ta = type(a); tb = type(b)
    if ta is bool or tb is bool: return False
    if (ta is int or ta is float) and (tb is int or tb is float): return a == b
    if ta is bytes and tb is bytes: return a == b
    if ta is LTable and tb is LTable:
        h = getmetamethod(a, b'__eq') or getmetamethod(b, b'__eq')
        if h is not None:
            return truthy(first(call(h, [a, b])))
    return False


def lua_lt(a, b):
    ta = type(a); tb = type(b)
    if (ta is int or ta is float) and (tb is int or tb is float): return a < b
    if ta is bytes and tb is bytes: return a < b
    h = getmetamethod(a, b'__lt') or getmetamethod(b, b'__lt')
    if h is None: raise RTE(('attempt to compare %s < %s' % (ltype(a), ltype(b))).encode())
    return truthy(first(call(h, [a, b])))


def lua_le(a, b):
    ta = type(a); tb = type(b)
    if (ta is int or ta is float) and (tb is int or tb is float): return a <= b
    if ta is bytes and tb is bytes: return a <= b
    h = getmetamethod(a, b'__le') or getmetamethod(b, b'__le')
    if h is None: raise RTE(('attempt to compare %s <= %s' % (ltype(a), ltype(b))).encode())
    return truthy(first(call(h, [a, b])))


def length(v):
    t = type(v)
    if t is bytes: return len(v)
    if t is LTable:
        if v.mt is not None:
            h = v.mt.h.get(b'__len')
            if h is not None: return first(call(h, [v]))
        return v.n
    h = getmetamethod(v, b'__len')
    if h is not None: return first(call(h, [v]))
    raise RTE(('attempt to get length of a %s value' % ltype(v)).encode())


LIBWATCH = {}
def index(o, k):
    t = type(o)
    if t is LTable:
        if LIBWATCH and id(o) in LIBWATCH: LIBWATCH[id(o)](o, k)
        v = o.h.get(nk(k)) if k is not None else None
        if v is not None: return v
        mt = o.mt
        if mt is None: return None
        h = mt.h.get(b'__index')
        if h is None: return None
        if type(h) is LTable: return index(h, k)
        return first(call(h, [o, k]))
    if t is bytes:
        h = STRING_MT.h.get(b'__index')
        return index(h, k)
    gi = getattr(o, 'lindex', None)
    if gi is not None:
        return gi(k)
    h = getmetamethod(o, b'__index')
    if h is not None:
        if type(h) is LTable: return index(h, k)
        return first(call(h, [o, k]))
    raise RTE(('attempt to index %s with %s' % (ltype(o), ("'%s'" % k.decode('latin1')) if type(k) is bytes else ltype(k))).encode())


def setindex(o, k, v):
    t = type(o)
    if t is LTable:
        mt = o.mt
        if mt is None:
            if o.frozen: raise RTE(b'attempt to modify a readonly table')
            o.set(k, v); return
        if o.h.get(nk(k)) is None:
            h = mt.h.get(b'__newindex')
            if h is not None:
                if type(h) is LTable:
                    setindex(h, k, v); return
                call(h, [o, k, v]); return
        if o.frozen: raise RTE(b'attempt to modify a readonly table')
        o.set(k, v); return
    si = getattr(o, 'lsetindex', None)
    if si is not None:
        si(k, v); return
    h = getmetamethod(o, b'__newindex')
    if h is not None:
        call(h, [o, k, v]); return
    raise RTE(('attempt to index %s with %s' % (ltype(o), ("'%s'" % k.decode('latin1')) if type(k) is bytes else ltype(k))).encode())


CALLSTACK = []
SPECIAL = {}


def call(f, args):
    t = type(f)
    if t is LFunc:
        return f.f(args)
    if t is BFunc:
        return f.f(*args)
    h = getmetamethod(f, b'__call')
    if h is None:
        raise RTE(('attempt to call a %s value' % ltype(f)).encode())
    return call(h, [f] + list(args))


def first(r):
    return r[0] if r else None


# ---------------- compiler -----------------

class Frame:
    __slots__ = ('r', 'u', 'va', 'env')

    def __init__(self, n, ups, va, env=None):
        self.r = [None] * n
        self.u = ups
        self.va = va
        self.env = env


class FuncState:
    def __init__(self, parent, name):
        self.parent = parent
        self.scopes = [{}]
        self.nslots = 0
        self.upnames = {}  # name -> idx
        self.updesc = []   # (islocal, index)
        self.name = name
        self.vararg = False

    def declare(self, name):
        s = self.nslots; self.nslots += 1
        self.scopes[-1][name] = s
        return s

    def find_local(self, name):
        for sc in reversed(self.scopes):
            if name in sc: return sc[name]
        return None

    def resolve(self, name):
        s = self.find_local(name)
        if s is not None: return ('L', s)
        u = self.find_up(name)
        if u is not None: return ('U', u)
        return ('G', name)

    def find_up(self, name):
        if name in self.upnames: return self.upnames[name]
        if self.parent is None: return None
        s = self.parent.find_local(name)
        if s is not None:
            idx = len(self.updesc); self.updesc.append((True, s)); self.upnames[name] = idx; return idx
        u = self.parent.find_up(name)
        if u is None: return None
        idx = len(self.updesc); self.updesc.append((False, u)); self.upnames[name] = idx; return idx


class Compiler:
    def __init__(self, env, chunkname='chunk'):
        self.env = env  # LTable globals
        self.fs = None
        self.chunkname = chunkname
        self.protos = []

    # --- expressions ---
    def expr(self, e):
        k = e[0]
        m = getattr(self, 'e_' + k)
        return m(e)

    def e_Const(self, e):
        v = e[1]
        return lambda F: v

    def e_Paren(self, e):
        if e[1][0] in ('Call', 'Method', 'Vararg'):
            m = self.multi(e[1])
            return lambda F: first(m(F))
        return self.expr(e[1])

    def e_Vararg(self, e):
        return lambda F: F.va[0] if F.va else None

    def e_Name(self, e):
        kind, x = self.fs.resolve(e[1])
        if kind == 'L':
            return lambda F: F.r[x].v
        if kind == 'U':
            return lambda F: F.u[x].v
        env = self.env
        key = x.encode()
        if key in SPECIAL:
            sv = SPECIAL[key]
            return lambda F: sv
        return lambda F: index(F.env.env, key)

    def e_Index(self, e):
        o = self.expr(e[1])
        if e[2][0] == 'Const':
            kv = e[2][1]
            def f(F):
                ov = o(F)
                if type(ov) is LTable:
                    if LIBWATCH and id(ov) in LIBWATCH: LIBWATCH[id(ov)](ov, kv)
                    v = ov.h.get(nk(kv))
                    if v is not None or ov.mt is None: return v
                return index(ov, kv)
            return f
        k = self.expr(e[2])
        def f(F):
            ov = o(F); kv = k(F)
            if type(ov) is LTable and kv is not None:
                if LIBWATCH and id(ov) in LIBWATCH: LIBWATCH[id(ov)](ov, kv)
                v = ov.h.get(nk(kv))
                if v is not None or ov.mt is None: return v
            return index(ov, kv)
        return f

    def e_Call(self, e):
        m = self.multi(e)
        return lambda F: first(m(F))

    e_Method = e_Call

    def e_Function(self, e):
        return self.function(e, '<anon>')

    def e_Table(self, e):
        items = e[1]
        comp = []
        npos = 0
        for idx, it in enumerate(items):
            if it[0] == 'kv':
                comp.append(('kv', self.expr(it[1]), self.expr(it[2])))
            else:
                last = idx == len(items) - 1
                if last and it[1][0] in ('Call', 'Method', 'Vararg'):
                    comp.append(('multi', npos + 1, self.multi(it[1])))
                else:
                    npos += 1
                    comp.append(('pos', npos, self.expr(it[1])))
        def f(F):
            t = LTable()
            for c in comp:
                if c[0] == 'kv':
                    kk = c[1](F)
                    if kk is None: raise RTE(b'table index is nil')
                    t.set(kk, c[2](F))
                elif c[0] == 'pos':
                    t.set(c[1], c[2](F))
                else:
                    vals = c[2](F)
                    for i, v in enumerate(vals):
                        t.set(c[1] + i, v)
            return t
        return f

    def e_IfExpr(self, e):
        conds = [(self.expr(c), self.expr(v)) for c, v in e[1]]
        els = self.expr(e[2])
        def f(F):
            for c, v in conds:
                x = c(F)
                if x is not None and x is not False: return v(F)
            return els(F)
        return f

    def e_Unop(self, e):
        op = e[1]; a = self.expr(e[2])
        if op == 'not':
            return lambda F: not truthy(a(F))
        if op == '#':
            return lambda F: length(a(F))
        def neg(F):
            v = a(F)
            if type(v) is int or type(v) is float:
                if v == 0 and type(v) is int: return -0.0
                return -v
            n = tonum(v)
            if n is not None: return -n
            h = getmetamethod(v, b'__unm')
            if h is None: raise RTE(('attempt to perform arithmetic (unm) on %s' % ltype(v)).encode())
            return first(call(h, [v, v]))
        return neg

    def e_Binop(self, e):
        op = e[1]; a = self.expr(e[2]); b = self.expr(e[3])
        if op == 'and':
            def f(F):
                x = a(F)
                if x is None or x is False: return x
                return b(F)
            return f
        if op == 'or':
            def f(F):
                x = a(F)
                if x is None or x is False: return b(F)
                return x
            return f
        if op == '==': return lambda F: lua_eq(a(F), b(F))
        if op == '~=': return lambda F: not lua_eq(a(F), b(F))
        if op == '<': return lambda F: lua_lt(a(F), b(F))
        if op == '<=': return lambda F: lua_le(a(F), b(F))
        if op == '>': return lambda F: (lambda x, y: lua_lt(y, x))(a(F), b(F))
        if op == '>=': return lambda F: (lambda x, y: lua_le(y, x))(a(F), b(F))
        if op == '..': return lambda F: concat(a(F), b(F))
        if op == '+':
            def f(F):
                x = a(F); y = b(F)
                if type(x) is int and type(y) is int:
                    r = x + y
                    if -9007199254740992 <= r <= 9007199254740992: return r
                    return float(r)
                if type(x) is float and type(y) in (int, float): return x + y
                return arith('+', x, y)
            return f
        if op == '-':
            def f(F):
                x = a(F); y = b(F)
                if type(x) is int and type(y) is int:
                    r = x - y
                    if -9007199254740992 <= r <= 9007199254740992: return r
                    return float(r)
                return arith('-', x, y)
            return f
        return lambda F: arith(op, a(F), b(F))

    # multi-valued expression: returns list
    def multi(self, e):
        k = e[0]
        if k == 'Vararg':
            return lambda F: F.va
        if k == 'Call':
            fn = self.expr(e[1])
            args = self.exprlist(e[2])
            name = self.describe(e[1])
            def f(F):
                fv = fn(F)
                av = args(F)
                if HOOK[0] is not None: return HOOK[0](fv, av)
                if type(fv) is LFunc: return fv.f(av)
                if type(fv) is BFunc: return fv.f(*av)
                if fv is None:
                    raise RTE(b'attempt to call a nil value')
                return call(fv, av)
            return f
        if k == 'Method':
            o = self.expr(e[1]); mname = e[2]; args = self.exprlist(e[3])
            def f(F):
                ov = o(F)
                fv = index(ov, mname)
                av = args(F)
                if fv is None: raise RTE(('attempt to call missing method %s' % mname.decode()).encode())
                return call(fv, [ov] + av)
            return f
        ex = self.expr(e)
        return lambda F: [ex(F)]

    def describe(self, e):
        if e[0] == 'Name': return e[1]
        if e[0] == 'Index':
            k = e[2][1] if e[2][0] == 'Const' else '?'
            return self.describe(e[1]) + '[' + repr(k) + ']'
        return e[0]

    def exprlist(self, es):
        if not es:
            return lambda F: []
        last = es[-1]
        if last[0] in ('Call', 'Method', 'Vararg'):
            init = [self.expr(x) for x in es[:-1]]
            m = self.multi(last)
            if not init:
                return lambda F: list(m(F))
            def f(F):
                r = [x(F) for x in init]
                r.extend(m(F))
                return r
            return f
        cs = [self.expr(x) for x in es]
        if len(cs) == 1:
            c0 = cs[0]
            return lambda F: [c0(F)]
        return lambda F: [x(F) for x in cs]

    # --- functions ---
    def function(self, e, name):
        params, vararg, body = e[1], e[2], e[3]
        parent = self.fs
        fs = FuncState(parent, name)
        fs.vararg = vararg
        self.fs = fs
        pslots = [fs.declare(p) for p in params]
        blk = self.block(body, newscope=False)
        self.fs = parent
        nslots = fs.nslots
        updesc = fs.updesc
        np = len(pslots)
        proto = {'name': name, 'params': params, 'np': len(params), 'vararg': vararg, 'upnames': {v: k for k, v in fs.upnames.items()}}
        self.protos.append(proto)
        def body_run(args, ups, fobj):
            LD[0] += 1
            if LD[0] > 19990:
                LD[0] -= 1
                raise RTE(b'stack overflow')
            try:
                return body_run2(args, ups, fobj)
            finally:
                LD[0] -= 1
        def body_run2(args, ups, fobj):
            F = Frame(nslots, ups, (), fobj)
            r = F.r
            la = len(args)
            for i in range(np):
                r[pslots[i]] = Cell(args[i] if i < la else None)
            if vararg:
                F.va = list(args[np:]) if la > np else []
            res = blk(F)
            if res is None or res is BREAK or res is CONTINUE: return []
            return res
        def mk(F):
            ups = [F.r[i] if isl else F.u[i] for isl, i in updesc]
            fobj = LFunc(None, name, proto, ups, F.env.env)
            fobj.f = lambda args: body_run(args, ups, fobj)
            return fobj
        return mk

    # --- statements ---
    def block(self, stats, newscope=True):
        if newscope: self.fs.scopes.append({})
        cs = [self.stat(s) for s in stats]
        if newscope: self.fs.scopes.pop()
        if len(cs) == 1:
            return cs[0]
        cs = tuple(cs)
        def run(F):
            for s in cs:
                r = s(F)
                if r is not None: return r
            return None
        return run

    def stat(self, s):
        return getattr(self, 's_' + s[0])(s)

    def s_Return(self, s):
        es = s[1]
        if len(es) == 1 and es[0][0] in ('Call', 'Method'):
            m = self.multi(es[0])
            return lambda F: list(m(F))
        el = self.exprlist(es)
        return el

    def s_Break(self, s):
        return lambda F: BREAK

    def s_Continue(self, s):
        return lambda F: CONTINUE

    def s_Do(self, s):
        return self.block(s[1])

    def s_ExprStat(self, s):
        m = self.multi(s[1])
        def f(F):
            m(F); return None
        return f

    def s_Local(self, s):
        names, exprs = s[1], s[2]
        el = self.exprlist(exprs)
        slots = [self.fs.declare(n) for n in names]  # declared after evaluating exprs (scope-wise)
        if len(slots) == 1 and len(exprs) == 1 and exprs[0][0] not in ('Call', 'Method', 'Vararg'):
            ex = self.expr(exprs[0]) if False else None
        n = len(slots)
        def f(F):
            vals = el(F)
            r = F.r
            lv = len(vals)
            for i in range(n):
                r[slots[i]] = Cell(vals[i] if i < lv else None)
            return None
        # Need exprs compiled BEFORE declare: re-compile properly
        return f

    def s_LocalFunction(self, s):
        slot = self.fs.declare(s[1])
        mk = self.function(s[2], s[1])
        def f(F):
            c = Cell(None)
            F.r[slot] = c
            c.v = mk(F)
            return None
        return f

    def assign_target(self, t):
        if t[0] == 'Name':
            kind, x = self.fs.resolve(t[1])
            if kind == 'L':
                def st(F, v): F.r[x].v = v
                return None, st
            if kind == 'U':
                def st(F, v): F.u[x].v = v
                return None, st
            env = self.env; key = x.encode()
            def st(F, v): setindex(F.env.env, key, v)
            return None, st
        if t[0] == 'Index':
            o = self.expr(t[1]); k = self.expr(t[2])
            return (o, k), None
        raise SyntaxError('bad assign target %r' % (t,))

    def s_Assign(self, s):
        if len(s[1]) == 1 and len(s[2]) == 1 and s[2][0][0] == 'Function':
            t = s[1][0]
            nm = t[1] if t[0] == 'Name' else (self.describe(t))
            mk = self.function(s[2][0], nm)
            pre, st = self.assign_target(t)
            if st is not None:
                def f(F):
                    st(F, mk(F)); return None
                return f
            o, k = pre
            def f(F):
                setindex(o(F), k(F), mk(F)); return None
            return f
        targets = [self.assign_target(t) for t in s[1]]
        el = self.exprlist(s[2])
        n = len(targets)
        if n == 1:
            pre, st = targets[0]
            if len(s[2]) == 1 and s[2][0][0] not in ('Call', 'Method', 'Vararg'):
                ex = self.expr(s[2][0])
                if st is not None:
                    def f(F):
                        st(F, ex(F)); return None
                    return f
                o, k = pre
                def f(F):
                    ov = o(F); kv = k(F); v = ex(F)
                    setindex(ov, kv, v); return None
                return f
        def f(F):
            # evaluate target prefixes first (Lua order is unspecified; this matches common impl)
            pres = [(p[0](F), p[1](F)) if p is not None else None for p, _ in targets]
            vals = el(F)
            lv = len(vals)
            for i in range(n):
                v = vals[i] if i < lv else None
                p = pres[i]
                if p is None:
                    targets[i][1](F, v)
                else:
                    setindex(p[0], p[1], v)
            return None
        return f

    def s_Compound(self, s):
        op, t, r = s[1], s[2], s[3]
        rv = self.expr(r)
        if t[0] == 'Name':
            get = self.expr(t)
            _, st = self.assign_target(t)
            cid = len(COMPLOG_IDS); COMPLOG_IDS.append((self.fs.name, t[1], r[0]))
            if op == '..':
                def f(F): st(F, concat(get(F), rv(F)))
            else:
                def f(F):
                    v = rv(F)
                    COMPLOG.append((cid, v))
                    st(F, arith(op, get(F), v))
            return f
        o = self.expr(t[1]); k = self.expr(t[2])
        def f(F):
            ov = o(F); kv = k(F)
            cur = index(ov, kv)
            v = concat(cur, rv(F)) if op == '..' else arith(op, cur, rv(F))
            setindex(ov, kv, v)
        return f

    def s_If(self, s):
        conds = [(self.expr(c), self.block(b)) for c, b in s[1]]
        els = self.block(s[2]) if s[2] is not None else None
        if len(conds) == 1:
            c0, b0 = conds[0]
            if els is None:
                def f(F):
                    x = c0(F)
                    if x is not None and x is not False: return b0(F)
                    return None
                return f
            def f(F):
                x = c0(F)
                if x is not None and x is not False: return b0(F)
                return els(F)
            return f
        def f(F):
            for c, b in conds:
                x = c(F)
                if x is not None and x is not False: return b(F)
            if els is not None: return els(F)
            return None
        return f

    def s_While(self, s):
        c = self.expr(s[1]); b = self.block(s[2])
        def f(F):
            while True:
                x = c(F)
                if x is None or x is False: return None
                r = b(F)
                if r is not None:
                    if r is BREAK: return None
                    if r is CONTINUE: continue
                    return r
        return f

    def s_Repeat(self, s):
        self.fs.scopes.append({})
        b = self.block(s[1], newscope=False)
        c = self.expr(s[2])
        self.fs.scopes.pop()
        def f(F):
            while True:
                r = b(F)
                if r is not None:
                    if r is BREAK: return None
                    if r is not CONTINUE: return r
                x = c(F)
                if x is not None and x is not False: return None
        return f

    def s_NumFor(self, s):
        a = self.expr(s[2]); bb = self.expr(s[3]); c = self.expr(s[4]) if s[4] is not None else None
        self.fs.scopes.append({})
        slot = self.fs.declare(s[1])
        body = self.block(s[5])
        self.fs.scopes.pop()
        def f(F):
            i = tonum(a(F)); lim = tonum(bb(F)); st = tonum(c(F)) if c is not None else 1
            if i is None or lim is None or st is None: raise RTE(b"invalid 'for' value")
            if st == 0: raise RTE(b"'for' step is zero")
            r = F.r
            while (i <= lim) if st > 0 else (i >= lim):
                r[slot] = Cell(i)
                res = body(F)
                if res is not None:
                    if res is BREAK: return None
                    if res is not CONTINUE: return res
                i = i + st
            return None
        return f

    def s_GenFor(self, s):
        el = self.exprlist(s[2])
        self.fs.scopes.append({})
        slots = [self.fs.declare(n) for n in s[1]]
        body = self.block(s[3])
        self.fs.scopes.pop()
        n = len(slots)
        def f(F):
            vals = el(F) + [None, None, None]
            fn, st, ctl = vals[0], vals[1], vals[2]
            if type(fn) is LTable and getmetamethod(fn, b'__call') is None and getmetamethod(fn, b'__iter') is None:
                # generalized iteration
                st = fn; fn = NEXT; ctl = None
            r = F.r
            while True:
                rv = call(fn, [st, ctl])
                v0 = rv[0] if rv else None
                if v0 is None: return None
                ctl = v0
                lr = len(rv)
                for i in range(n):
                    r[slots[i]] = Cell(rv[i] if i < lr else None)
                res = body(F)
                if res is not None:
                    if res is BREAK: return None
                    if res is not CONTINUE: return res
        return f


def _fix_local(Compiler):
    # Re-define s_Local so expressions compile before names are declared
    def s_Local(self, s):
        names, exprs = s[1], s[2]
        el = self.exprlist(exprs)
        slots = [self.fs.declare(n) for n in names]
        n = len(slots)
        if n == 1 and len(exprs) == 1 and exprs[0][0] not in ('Call', 'Method', 'Vararg'):
            # compile single expr once more, cheap path (compiled before declare already via el)
            sl = slots[0]
            def f(F):
                F.r[sl] = Cell(el(F)[0]); return None
            return f
        def f(F):
            vals = el(F)
            r = F.r
            lv = len(vals)
            for i in range(n):
                r[slots[i]] = Cell(vals[i] if i < lv else None)
            return None
        return f
    Compiler.s_Local = s_Local


_fix_local(Compiler)


NEXTSTAT = [0, None, 0, None]
def _next(t, k=None):
    NEXTSTAT[0] += 1; NEXTSTAT[1] = id(t); NEXTSTAT[2] = len(t.h) if type(t) is LTable else -1; NEXTSTAT[3] = k
    if type(t) is not LTable:
        raise RTE(b'invalid argument to next')
    h = t.h
    keys = _keycache.get(id(t))
    if k is None or keys is None or keys[0] is not t:
        lst = list(h.keys())
        if _NEXTMODE == 'arr':
            n = 1
            while n in h: n += 1
            lst = list(range(1, n)) + [kk for kk in lst if not (type(kk) is int and 1 <= kk < n)]
        pos = {kk: i for i, kk in enumerate(lst)}
        keys = [t, lst, pos, len(h)]
        _keycache[id(t)] = keys
    lst, pos = keys[1], keys[2]
    if keys[3] < len(h):
        # keys added during traversal (undefined in Lua): keep old order, append new ones.
        # removals alone need no rescan: removed keys are skipped below.
        for kk in h:
            if kk not in pos: pos[kk] = len(lst); lst.append(kk)
    keys[3] = len(h)
    if k is None:
        i = 0
    else:
        kk = nk(k)
        if kk not in pos: raise LuaError(b"invalid key to 'next'")
        i = pos[kk] + 1
    while i < len(lst):
        kk = lst[i]
        if kk in h:
            return [unk(kk), h[kk]]
        i += 1
    _keycache.pop(id(t), None)
    return [None]


import os as _os
_NEXTMODE = _os.environ.get('NEXTMODE','')
_keycache = {}
NEXT = BFunc(_next, 'next')


def compile_chunk(src, env, name='chunk'):
    ast = parse(src)
    c = Compiler(env, name)
    mk = c.function(('Function', [], True, ast), name)
    return mk(Frame(0, [], (), LFunc(None, 'root', None, None, env))), c
