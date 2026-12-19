import lenv, linterp, llib
from linterp import *
CALLLOG=[]
CD=linterp.CD
EXPECT={'buffer':'buffer','string':'string','table':'table','bit32':'number','math':'number','coroutine':'thread'}
ON=[False]
import threading
_tl = threading.local()
ALLSTACKS = {}


def getstack():
    st = getattr(_tl, 'st', None)
    if st is None:
        st = _tl.st = []
        ALLSTACKS[threading.get_ident()] = st
    return st


lenv.GETSTACK = getstack


SAMPLE = [False, []]
def call4(f, args):
    t = type(f)
    if SAMPLE[0] and t is LFunc:
        p = f.proto
        SAMPLE[1].append((f.name, tuple(p['params']) if p else (), args[1] if len(args) > 1 and type(args[1]) in (int, float) else None))
    if t is LFunc:
        st = getstack(); st.append(f)
        try:
            return f.f(args)
        finally:
            st.pop()
    if t is BFunc:
        st = getstack(); st.append(f)
        CD[0] += 1
        try:
            if CD[0] >= 200:
                if CD[0] == 200: raise LuaError(b'C stack overflow')
                raise LuaError(b'error in error handling')
            r = f.f(*args)
        except (LuaError, RecursionError) as e:
            if ON[0]: CALLLOG.append((f.name, [repr(a)[:80] for a in args], 'ERR', getattr(e,'value',None)))
            raise
        except (TypeError, AttributeError, ValueError, IndexError, KeyError, OverflowError) as e:
            lenv.PYERRS.append((f.name, repr(e)))
            if ON[0]: CALLLOG.append((f.name, [repr(a)[:80] for a in args], 'PYERR', repr(e)))
            nm = f.name.split('.')[-1]
            got = linterp.ltype(args[0]) if args else 'no value'
            if not args:
                raise LuaError(("missing argument #1 to '%s' (%s expected)" % (nm, EXPECT.get(f.name.split('.')[0], 'number'))).encode())
            raise LuaError(("invalid argument #1 to '%s' (%s expected, got %s)" % (nm, EXPECT.get(f.name.split('.')[0], 'number'), got)).encode())
        finally:
            CD[0] -= 1
            st.pop()
        if ON[0]: CALLLOG.append((f.name, [repr(a)[:80] for a in args], [repr(x)[:80] for x in r]))
        return r
    if t is lenv.Stub: return lenv._stubcall(f, args)
    return lenv._orig_call(f, args)
linterp.call = call4; llib.call = call4; lenv.call2 = call4; lenv.call3 = call4

linterp.HOOK[0]=call4
