import os
import sys, math, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from linterp import *
import linterp
from llib import *
import llib

LOADSTRING_FN = [False]
ACCESS = []  # (kind, path, extra)


def acc(*a):
    ACCESS.append(a)
    if len(ACCESS) < 400 and VERBOSE[0]:
        print('[env]', *a, file=sys.stderr)


VERBOSE = [True]


class Stub:
    ltype = 'userdata'

    def __init__(self, path, typ='Instance'):
        self.path = path
        self.typ = typ
        self.fields = {}

    def lindex(self, k):
        if nk(k) in self.fields:
            return self.fields[nk(k)]
        acc('index', self.path, k)
        s = Stub(self.path + '.' + (k.decode('latin1') if type(k) is bytes else repr(k)))
        return s

    def lsetindex(self, k, v):
        acc('newindex', self.path, k, v)
        self.fields[nk(k)] = v

    def ltostring(self):
        return self.path.split('.')[-1].encode()

    def __repr__(self):
        return '<Stub %s>' % self.path


def _stubcall(f, args):
    if type(f) is Stub:
        acc('call', f.path, [repr(a)[:200] for a in args])
        return [Stub(f.path + '()')]
    raise LuaError(('attempt to call a %s value' % ltype(f)).encode())


_orig_call = linterp.call


def call2(f, args):
    t = type(f)
    if t is LFunc: return f.f(args)
    if t is BFunc: return f.f(*args)
    if t is Stub: return _stubcall(f, args)
    return _orig_call(f, args)


linterp.call = call2
llib.call = call2


def errpos(msg, level=1):
    return msg


def l_error(msg=None, level=1, *r):
    lv = I(level, 1)
    if type(msg) is bytes and lv > 0:
        msg = SRCNAME[0] + b':3: ' + msg
    raise LuaError(msg)


def l_assert(v=None, msg=b'assertion failed!', *r):
    if not truthy(v): raise LuaError(msg)
    return [v, msg] + list(r)


PYERRS = []


def l_pcall(f=None, *args):
    try:
        return [True] + list(call2(f, list(args)))
    except LuaError as e:
        return [False, e.value]
    except RecursionError:
        return [False, b'stack overflow']
    except Exception as e:
        PYERRS.append(traceback.format_exc())
        return [False, ('pyerr: %r' % e).encode()]


def l_xpcall(f, h, *args):
    try:
        return [True] + list(call2(f, list(args)))
    except LuaError as e:
        try:
            return [False] + list(call2(h, [e.value]))
        except LuaError:
            return [False, b'error in error handling']
    except RecursionError:
        return [False] + list(call2(h, [b'stack overflow']))


def l_select(n, *a):
    if n == b'#': return [len(a)]
    n = I(n)
    if n < 0: n = len(a) + n + 1;
    if n < 1: raise LuaError(b"bad argument #1 to 'select' (index out of range)")
    return list(a[n - 1:])


def l_type(v=None, *r): return [linterp.ltype(v).encode()]


def l_typeof(v=None, *r):
    if type(v) is Stub: return [v.typ.encode()]
    return [linterp.ltype(v).encode()]


def l_setmetatable(t, mt=None):
    if type(t) is not LTable: raise LuaError(b'setmetatable: table expected')
    if t.mt is not None and t.mt.h.get(b'__metatable') is not None:
        raise LuaError(b'cannot change a protected metatable')
    t.mt = mt
    mode = mt.h.get(b'__mode') if type(mt) is LTable else None
    if type(mode) is bytes and (b'k' in mode or b'v' in mode):
        import weakdict
        if type(t.h) is not weakdict.WeakDict: t.h = weakdict.WeakDict(mode, t.h)
    return [t]


def l_getmetatable(t=None):
    if type(t) is LTable:
        if t.mt is None: return [None]
        p = t.mt.h.get(b'__metatable')
        return [p if p is not None else t.mt]
    if type(t) is bytes:
        return [linterp.STRING_MT]
    if type(t) is Stub:
        return [b'The metatable is locked']
    return [None]


def l_rawget(t, k): return [t.h.get(nk(k))]


def l_rawset(t, k, v): t.set(k, v); return [t]


def l_rawequal(a, b):
    if type(a) is bool or type(b) is bool: return [a is b]
    return [a is b or (type(a) in (int, float, bytes) and type(a) == type(b) and a == b) or (type(a) in (int, float) and type(b) in (int, float) and a == b)]


def l_rawlen(t): return [len(t) if type(t) is bytes else t.n]


def l_tonumber(v=None, base=None):
    if base is None:
        return [tonum(v)]
    try:
        return [int(S(v).strip(), I(base))]
    except ValueError:
        return [None]


def l_pairs(t):
    h = getmetamethod(t, b'__pairs')
    if h is not None: return list(call2(h, [t]))[:3]
    return [linterp.NEXT, t, None]


def _inext(t, i):
    i = I(i) + 1
    v = index(t, i)
    if v is None: return [None]
    return [i, v]


INEXT = BFunc(_inext, 'ipairs_iter')


def l_ipairs(t): return [INEXT, t, 0]


def l_unpack(*a): return t_unpack(*a)


def l_print(*a):
    acc('print', [tostring_(x)[0] for x in a])
    return []


def l_warn(*a):
    acc('warn', [tostring_(x)[0] for x in a])
    return []


def l_newproxy(mt=None):
    s = Stub('newproxy', 'userdata')
    return [s]


def d_info(*a):
    # debug.info(f, opts) or debug.info(level, opts) or debug.info(thread, level, opts)
    acc('debug.info', [repr(x)[:60] for x in a])
    f = a[0]; opts = a[-1]
    res = []
    if type(f) in (int, float):
        st = GETSTACK()
        lv = int(f)
        if lv < 0: raise LuaError(b"invalid argument #1 to 'info' (level can't be negative)")
        if lv + 1 > len(st): return []
        f = st[-1 - lv]
        for ch in S(opts):
            c = chr(ch)
            if type(f) is BFunc:
                if c == 's': res.append(b'[C]')
                elif c == 'l': res.append(-1)
                elif c == 'n': res.append(f.name.split('.')[-1].encode())
                elif c == 'a': res += [0, True]
                elif c == 'f': res.append(f)
            else:
                if c == 's': res.append(SRCNAME[0])
                elif c == 'l': res.append(LINE[0])
                elif c == 'n': res.append(None)
                elif c == 'a': res += [f.proto['np'], f.proto['vararg']]
                elif c == 'f': res.append(f)
        return res
    for ch in S(opts):
        c = chr(ch)
        if type(f) is BFunc:
            if c == 's': res.append(b'[C]')
            elif c == 'l': res.append(-1)
            elif c == 'n': res.append(f.name.split('.')[-1].encode())
            elif c == 'a': res += [0, True]
            elif c == 'f': res.append(f)
        else:
            if c == 's': res.append(SRCNAME[0])
            elif c == 'l': res.append(LINE[0])
            elif c == 'n': res.append(None)
            elif c == 'a': res += ([f.proto['np'], f.proto['vararg']] if type(f) is LFunc else [0, True])
            elif c == 'f': res.append(f if type(f) is LFunc else None)
    return res


def d_traceback(*a):
    acc('debug.traceback')
    return [b'Script:1\n']


SRCNAME = [b'Workspace.Script']
LINE = [int(__import__('os').environ.get('LUALINE','2'))]
GETSTACK = None
ENV = LTable()
G = ENV


def reg(name, f):
    ENV.set(name.encode(), BFunc(f, name))


for n, f in dict(error=l_error, assert_=l_assert, pcall=l_pcall, xpcall=l_xpcall, select=l_select, type=l_type, typeof=l_typeof,
                 setmetatable=l_setmetatable, getmetatable=l_getmetatable, rawget=l_rawget, rawset=l_rawset, rawequal=l_rawequal,
                 rawlen=l_rawlen, tonumber=l_tonumber, tostring=tostring_, pairs=l_pairs, ipairs=l_ipairs, unpack=l_unpack,
                 print=l_print, warn=l_warn, newproxy=l_newproxy).items():
    reg(n.rstrip('_'), f)
ENV.set(b'next', linterp.NEXT)
ENV.set(b'string', string); ENV.set(b'bit32', bit32); ENV.set(b'buffer', buffer); ENV.set(b'math', mathlib); ENV.set(b'table', tablelib)
ENV.set(b'_G', LTable())
ENV.set(b'_VERSION', b'Luau')
ENV.set(b'debug', mkt({'info': BFunc(d_info, 'debug.info'), 'traceback': BFunc(d_traceback, 'debug.traceback')}))
CLOCK = [1000.0]


def os_clock():
    CLOCK[0] += 0.0001
    return [CLOCK[0]]


ENV.set(b'os', mkt({'clock': BFunc(os_clock, 'os.clock'), 'time': BFunc(lambda *a: [int(__import__('os').environ.get('OSTIME','1765580000'))], 'os.time'),
                    'date': BFunc(lambda *a: [b'2026-12-12'], 'os.date')}))


def l_getfenv(f=None):
    acc('getfenv', repr(f)[:40])
    return [SENV]


def l_setfenv(f, t):
    acc('setfenv', repr(f)[:40]); return [f]


reg('getfenv', l_getfenv)
reg('setfenv', l_setfenv)

# coroutine stubs (only what's needed is logged)
for nm in ['create', 'resume', 'yield', 'status', 'wrap', 'isyieldable', 'running', 'close']:
    pass

ROBLOX = ['game', 'workspace', 'script', 'Instance', 'task', 'wait', 'spawn', 'delay', 'tick', 'time', 'Vector3', 'Vector2', 'CFrame',
          'Color3', 'UDim2', 'UDim', 'Enum', 'Players', 'shared', 'plugin', 'Ray', 'TweenInfo', 'BrickColor', 'NumberSequence',
          'NumberRange', 'Rect', 'Region3', 'DateTime', 'utf8', 'elapsedtime', 'settings', 'UserSettings', 'version', 'stats',
          'require', 'loadstring', 'gcinfo', 'collectgarbage', 'coroutine', 'Random', 'Axes', 'Faces', 'PhysicalProperties']


class LoggingEnvMT:
    pass


# global accesses to unknown names are logged and stubbed via __index on ENV
ENVCACHE = {}


def env_index(t, k):
    if k in ENVCACHE:
        acc('global', k)
        return [ENVCACHE[k]]
    r = env_index0(t, k)
    ENVCACHE[k] = r[0]
    return r


def env_index0(t, k):
    nm = k.decode('latin1') if type(k) is bytes else repr(k)
    acc('global', nm)
    if nm in ROBLOX or True:
        if nm in ('loadstring', 'require', 'collectgarbage', 'gcinfo', 'tick', 'time', 'elapsedtime', 'wait'):
            def f(*a, _n=nm):
                acc('call', _n, [repr(x)[:300] for x in a])
                if _n in ('tick', 'time', 'elapsedtime'): return [CLOCK[0]]
                if _n in ('gcinfo', 'collectgarbage'): return [int(__import__('os').environ.get('GCINFO','1234'))]
                if _n == 'wait': return [0.03, CLOCK[0]]
                if _n == 'loadstring' and LOADSTRING_FN[0]:
                    def chunk(*b):
                        acc('call', 'loadstring_chunk', [repr(x)[:300] for x in b]); return []
                    return [BFunc(chunk, 'loaded_chunk')]
                return [None, b'blocked in sandbox']
            return [BFunc(f, nm)]
        return [Stub(nm, 'Instance' if nm in ('game', 'workspace', 'script') else 'table')]
    return [None]


ENVMT = mkt({'__index': BFunc(env_index, 'env_index')})
SENV = LTable()
SENV.mt = mkt({'__index': ENV})


def run(path, extra_args=()):
    src = open(path, encoding='latin1').read()
    fn, comp = compile_chunk(src, SENV, 'chunk')
    return fn, comp


# ---- builtin arg errors -> LuaError ----
def call3(f, args):
    t = type(f)
    if t is LFunc: return f.f(args)
    if t is BFunc:
        try:
            return f.f(*args)
        except (LuaError, RecursionError):
            raise
        except (TypeError, AttributeError, ValueError, IndexError, KeyError, OverflowError, struct.error) as e:
            PYERRS.append((f.name, repr(e)))
            raise LuaError(("invalid argument to '%s'" % f.name).encode())
    if t is Stub: return _stubcall(f, args)
    return _orig_call(f, args)


import struct
linterp.call = call3
llib.call = call3

# ---- coroutines via threads ----
import threading
_cur = threading.local()


class Coro:
    ltype = 'thread'

    def __init__(self, fn):
        self.fn = fn; self.status = 'suspended'
        self.inbox = None; self.outbox = None
        self.ev_in = threading.Semaphore(0); self.ev_out = threading.Semaphore(0)
        self.thread = None; self.prev = None

    def __repr__(self): return 'thread: 0x%016x' % __import__("fakeaddr").fakeaddr(self)

    def _body(self):
        _cur.co = self
        self.base = linterp.CD[0]
        try:
            r = call3(self.fn, self.inbox)
            self.outbox = ('ret', list(r))
        except LuaError as e:
            self.outbox = ('err', e.value)
        except RecursionError:
            self.outbox = ('err', b'stack overflow')
        except Exception as e:
            PYERRS.append(traceback.format_exc()); self.outbox = ('err', ('pyerr %r' % e).encode())
        self.status = 'dead'
        self.ev_out.release()

    def resume(self, args):
        if self.status == 'dead': return [False, b'cannot resume dead coroutine']
        if self.status == 'running' or self.status == 'normal': return [False, b'cannot resume non-suspended coroutine']
        prev = getattr(_cur, 'co', None)
        if prev is not None: prev.status = 'normal'
        self.status = 'running'
        self.inbox = list(args)
        saved = linterp.CD[0]
        if self.thread is None:
            self.thread = threading.Thread(target=self._body, daemon=True); self.thread.start()
        else:
            self.ev_in.release()
        self.ev_out.acquire()
        linterp.CD[0] = saved
        _cur.co = prev
        if prev is not None: prev.status = 'running'
        kind, val = self.outbox
        if kind == 'yield':
            self.status = 'suspended'; return [True] + val
        if kind == 'ret': return [True] + val
        return [False, val]

    def yield_(self, vals):
        if linterp.CD[0] > self.base + 1:
            raise LuaError(b'attempt to yield across metamethod/C-call boundary')
        saved = linterp.CD[0]
        self.outbox = ('yield', list(vals))
        self.ev_out.release()
        self.ev_in.acquire()
        _cur.co = self
        linterp.CD[0] = saved
        return self.inbox


def co_create(f): return [Coro(f)]
def co_resume(co, *a):
    if type(co) is not Coro: raise LuaError(b'invalid argument #1 to resume')
    return co.resume(a)
def co_yield(*a):
    co = getattr(_cur, 'co', None)
    if co is None: raise LuaError(b'attempt to yield from outside a coroutine')
    return co.yield_(a)
def co_status(co): return [co.status.encode()]
def co_running():
    co = getattr(_cur, 'co', None)
    return [co, co is None] if co is not None else [MAINCO, True]
def co_isyieldable(): return [getattr(_cur, 'co', None) is not None]
def co_wrap(f):
    co = Coro(f)
    def w(*a):
        r = co.resume(a)
        if r[0] is False: raise LuaError(r[1])
        return r[1:]
    return [BFunc(w, 'wrapped')]
def co_close(co): co.status = 'dead'; return [True]
MAINCO = Coro(None); MAINCO.status = 'running'
ENV.set(b'coroutine', mkt({k: BFunc(v, 'coroutine.' + k) for k, v in dict(create=co_create, resume=co_resume, status=co_status, running=co_running,
       isyieldable=co_isyieldable, wrap=co_wrap, close=co_close).items()}))
index(ENV, b'coroutine').set(b'yield', BFunc(co_yield, 'coroutine.yield'))
_lt = ltype
def ltype2(v):
    if type(v) is Coro: return 'thread'
    return _lt(v)
linterp.ltype = ltype2


def _checkany(name, n=1):
    bf = index(ENV, name.encode()) if '.' not in name else None
    return bf


def _wrap_checkany(tbl, key, n=1):
    v = tbl.h.get(key)
    f0 = v.f
    def g(*a, _f=f0):
        if len(a) < n: raise LuaError(('missing argument #%d' % (len(a) + 1)).encode())
        return _f(*a)
    v.f = g


for k in (b'tostring', b'type', b'typeof', b'rawget', b'getmetatable', b'select', b'pcall', b'rawlen', b'setmetatable', b'tonumber', b'assert', b'next'):
    _wrap_checkany(ENV, k, 1)
for k in (b'rawequal', b'rawget'):
    _wrap_checkany(ENV, k, 2)
_wrap_checkany(ENV, b'rawset', 3)
_wrap_checkany(ENV, b'xpcall', 2)


for _nm in ROBLOX:
    if _nm == 'coroutine': continue
    _v = env_index0(None, _nm.encode())[0]
    if _nm == 'script':
        SENV.set(b'script', _v)
    else:
        ENV.set(_nm.encode(), _v)
ENV.set(b'shared', LTable())

# Roblox/Luau sandbox: builtin library tables are read-only
for _lib in [b'string', b'table', b'math', b'bit32', b'buffer', b'coroutine', b'os', b'debug', b'utf8']:
    _t = ENV.h.get(_lib)
    if isinstance(_t, LTable): _t.frozen = True

# Luau ignores extra arguments to builtins: truncate to each Python function's arity
import inspect as _insp
def _trim_lib(tbl):
    for k, v in list(tbl.h.items()):
        if type(v) is BFunc:
            try: sig = _insp.signature(v.f)
            except Exception: continue
            ps = list(sig.parameters.values())
            if any(p.kind == p.VAR_POSITIONAL for p in ps): continue
            n = len(ps); f0 = v.f
            v.f = (lambda *a, _f=f0, _n=n: _f(*a[:_n]))
for _lib in [b'math', b'bit32', b'os']:
    _trim_lib(ENV.h.get(_lib))

# real getfenv/setfenv: LFunc.env holds the function's global table (closures inherit it at creation)
def _lvl_target(lv):
    st = GETSTACK()
    if lv < 0: raise LuaError(b"bad argument #1 to 'getfenv' (level must be non-negative)")
    if lv == 0: return None
    if lv + 1 > len(st): raise LuaError(b"bad argument #1 to 'getfenv' (invalid level)")
    return st[-1 - lv]
def l_getfenv2(f=None, *r):
    acc('getfenv', repr(f)[:40])
    if f is None: f = 1
    if type(f) in (int, float):
        t = _lvl_target(int(f))
        if t is None or type(t) is not LFunc: return [SENV]
        return [t.env if t.env is not None else SENV]
    if type(f) is LFunc: return [f.env if f.env is not None else SENV]
    if type(f) is BFunc: return [SENV]
    raise LuaError(b"bad argument #1 to 'getfenv' (number expected, got %s)" % linterp.ltype(f).encode())
def l_setfenv2(f=None, t=None, *r):
    acc('setfenv', repr(f)[:40])
    if type(t) is not LTable: raise LuaError(b"bad argument #2 to 'setfenv' (table expected)")
    if type(f) in (int, float):
        tg = _lvl_target(int(f))
        if tg is None: return []
        f = tg
    if type(f) is LFunc:
        f.env = t; return [f]
    raise LuaError(b"'setfenv' cannot change environment of given object")
reg('getfenv', l_getfenv2)
reg('setfenv', l_setfenv2)

# Roblox: task and utf8 are plain library tables of C functions
def _mk_lib(name, fields):
    t = mkt({k: BFunc((lambda *a, _n=name + '.' + k: (acc('call', _n, [repr(x)[:200] for x in a]), [])[1]), name + '.' + k) for k in fields})
    t.frozen = True
    ENV.set(name.encode(), t)
    return t
_mk_lib('task', ['spawn', 'defer', 'delay', 'wait', 'cancel', 'synchronize', 'desynchronize'])
_utf8 = _mk_lib('utf8', ['char', 'codes', 'codepoint', 'len', 'offset', 'graphemes', 'nfcnormalize', 'nfdnormalize'])
_utf8.frozen = False; _utf8.set(b'charpattern', b'[\x00-\x7F\xC2-\xFD][\x80-\xBF]*'); _utf8.frozen = True
