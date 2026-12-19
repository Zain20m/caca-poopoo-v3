"""
caca poopoo v3 - virtualization layer.

Compiles a Luau AST (from luaparse) to bytecode for a small register virtual
machine, and generates a Luau interpreter for that bytecode. The original
source structure (control flow, expressions) becomes data; the interpreter's
handlers delegate each operation to a *native* Luau operator, so arithmetic,
comparison, concatenation, indexing, calls and all metamethods behave exactly
as in the original program.

Public entry: compile_program(ast) -> Proto (main). The emitter/serializer is
in emit.py.

Design notes:
  * Register machine, 1-based registers, Lua-5.1-style register window for
    calls and a `top` pointer for open (multi-value) ranges.
  * Captured locals (referenced by a nested closure) are boxed eagerly in a
    cell table {v=...}; upvalues are those cells shared by reference. This
    removes the need for open-upvalue/CLOSE machinery and keeps closures,
    recursion and per-iteration loop captures correct.
  * Globals are bound statically: the set of global names read by the bytecode
    is known at compile time, so the emitter wires each to the real identifier.
  * Anything the compiler does not support raises Unsupported; the driver then
    falls back to the non-VM layers for that whole program, so output is always
    either a faithful VM or a faithful source transform.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from luaparse import Node

# ---------------------------------------------------------------- opcodes
# Canonical opcode numbers. The emitter may remap these per build; the runtime
# is generated from the same map, so they never drift.
OPS = [
    "MOVE", "LOADK", "LOADBOOL", "LOADNIL", "GETGLOBAL", "SETGLOBAL",
    "GETUPVAL", "SETUPVAL", "NEWTABLE", "GETINDEX", "GETINDEXK", "SETINDEX",
    "SETINDEXK", "SELF", "ADD", "SUB", "MUL", "DIV", "MOD", "POW", "IDIV",
    "CONCAT", "UNM", "NOT", "LEN", "EQ", "NE", "LT", "LE", "JMP", "JMPIF",
    "JMPIFNOT", "CALL", "RETURN", "VARARG", "CLOSURE", "NEWCELL", "GETCELL",
    "SETCELL", "NFORPREP", "NFORLOOP", "GFORCALL", "SETLIST",
]
OP = {name: i + 1 for i, name in enumerate(OPS)}  # 1-based ids


class Unsupported(Exception):
    pass


class Proto:
    __slots__ = ("code", "consts", "protos", "numparams", "is_vararg",
                 "nreg", "upvals", "name")

    def __init__(self):
        self.code = []        # list of [op, a, b, c] (ints); jumps use 1-based pc
        self.consts = []      # list of python values: None/True/False/int/float/bytes
        self.protos = []      # child Protos
        self.numparams = 0
        self.is_vararg = False
        self.nreg = 2         # max registers used (>=2 so a window always exists)
        self.upvals = []      # list of ("local", reg) | ("upval", idx)
        self.name = b"?"


# ---------------------------------------------------------------- resolver
# One pass over the whole program: assign each local binding an id, annotate
# every Name node with its binding id (or None = global), and record which
# bindings are captured by a nested function (so the compiler boxes them).

class _Scope:
    __slots__ = ("vars", "func", "parent")

    def __init__(self, func, parent):
        self.vars = {}
        self.func = func
        self.parent = parent


class Resolver:
    def __init__(self):
        self._bid = 0
        self._fid = 0
        self.ref = {}            # id(Name node) -> bid | None
        self.captured = set()    # bids captured by an inner function
        self.bind_func = {}      # bid -> defining func id
        self.local_bids = {}     # id(Local) -> [bid,...]
        self.localfunc_bid = {}  # id(LocalFunc) -> bid
        self.param_bids = {}     # id(Func) -> [bid,...]
        self.nfor_bid = {}       # id(NFor) -> bid
        self.gfor_bids = {}      # id(GFor) -> [bid,...]

    def run(self, chunk_body):
        self._fid += 1
        top = _Scope(self._fid, None)
        self._block(chunk_body, top, top.func)
        return self

    # -- binding/lookup
    def _new(self, scope, name):
        self._bid += 1
        bid = self._bid
        scope.vars[name] = bid
        self.bind_func[bid] = scope.func
        return bid

    def _lookup(self, scope, name):
        s = scope
        while s is not None:
            if name in s.vars:
                return s.vars[name]
            s = s.parent
        return None

    def _use(self, node, scope, cur_func):
        name = node[0]
        bid = self._lookup(scope, name)
        self.ref[id(node)] = bid
        if bid is not None and self.bind_func[bid] != cur_func:
            self.captured.add(bid)

    # -- walkers
    def _block(self, body, parent, cur_func):
        scope = _Scope(cur_func, parent)
        for st in body:
            self._stat(st, scope, cur_func)
        return scope

    def _stat(self, s, scope, cur_func):
        k = s.k
        if k == "Local":
            names, exprs, _attr = s[0], s[1], s[2]
            for e in exprs:
                self._expr(e, scope, cur_func)
            bids = [self._new(scope, nm) for nm in names]
            self.local_bids[id(s)] = bids
        elif k == "LocalFunc":
            nm, func = s[0], s[1]
            bid = self._new(scope, nm)       # visible inside its own body
            self.localfunc_bid[id(s)] = bid
            self._func(func, scope, cur_func)
        elif k == "FuncStmt":
            tgt, func = s[0], s[1]
            self._expr(tgt, scope, cur_func)
            self._func(func, scope, cur_func)
        elif k == "Assign":
            for e in s[1]:
                self._expr(e, scope, cur_func)
            for t in s[0]:
                self._expr(t, scope, cur_func)
        elif k == "CAssign":
            self._expr(s[1], scope, cur_func)   # target
            self._expr(s[2], scope, cur_func)   # value
        elif k == "CallS":
            self._expr(s[0], scope, cur_func)
        elif k == "Do":
            self._block(s[0], scope, cur_func)
        elif k == "While":
            self._expr(s[0], scope, cur_func)
            self._block(s[1], scope, cur_func)
        elif k == "Repeat":
            # until-condition can see body locals: share one scope
            inner = _Scope(cur_func, scope)
            for st in s[0]:
                self._stat(st, inner, cur_func)
            self._expr(s[1], inner, cur_func)
        elif k == "If":
            for cond, body in s[0]:
                self._expr(cond, scope, cur_func)
                self._block(body, scope, cur_func)
            if s[1] is not None:
                self._block(s[1], scope, cur_func)
        elif k == "NFor":
            self._expr(s[1], scope, cur_func)
            self._expr(s[2], scope, cur_func)
            if s[3] is not None:
                self._expr(s[3], scope, cur_func)
            inner = _Scope(cur_func, scope)
            bid = self._new(inner, s[0])
            self.nfor_bid[id(s)] = bid
            for st in s[4]:
                self._stat(st, inner, cur_func)
        elif k == "GFor":
            for e in s[1]:
                self._expr(e, scope, cur_func)
            inner = _Scope(cur_func, scope)
            bids = [self._new(inner, nm) for nm in s[0]]
            self.gfor_bids[id(s)] = bids
            for st in s[2]:
                self._stat(st, inner, cur_func)
        elif k == "Return":
            for e in s[0]:
                self._expr(e, scope, cur_func)
        elif k in ("Break", "Continue"):
            pass
        elif k in ("Label", "Goto"):
            raise Unsupported("goto/label not supported by VM")
        else:
            raise Unsupported("statement %s" % k)

    def _func(self, func, scope, _cur_func):
        # func: Node('Func', params, va, body, name)
        self._fid += 1
        fid = self._fid
        fscope = _Scope(fid, scope)
        bids = [self._new(fscope, p) for p in func[0]]
        self.param_bids[id(func)] = bids
        body_scope = _Scope(fid, fscope)
        for st in func[2]:
            self._stat(st, body_scope, fid)

    def _expr(self, e, scope, cur_func):
        if not isinstance(e, Node):
            return
        k = e.k
        if k == "Name":
            self._use(e, scope, cur_func)
        elif k == "Index":
            self._expr(e[0], scope, cur_func)
            self._expr(e[1], scope, cur_func)
        elif k == "Call":
            self._expr(e[0], scope, cur_func)
            for a in e[1]:
                self._expr(a, scope, cur_func)
        elif k == "MCall":
            self._expr(e[0], scope, cur_func)
            for a in e[2]:
                self._expr(a, scope, cur_func)
        elif k == "Bin":
            self._expr(e[1], scope, cur_func)
            self._expr(e[2], scope, cur_func)
        elif k == "Un":
            self._expr(e[1], scope, cur_func)
        elif k == "Paren":
            self._expr(e[0], scope, cur_func)
        elif k == "IfE":
            self._expr(e[0], scope, cur_func)
            self._expr(e[1], scope, cur_func)
            self._expr(e[2], scope, cur_func)
        elif k == "Table":
            for it in e[0]:
                if it[0] == "pos":
                    self._expr(it[1], scope, cur_func)
                elif it[0] == "named":
                    self._expr(it[2], scope, cur_func)
                else:  # key
                    self._expr(it[1], scope, cur_func)
                    self._expr(it[2], scope, cur_func)
        elif k == "Func":
            self._func(e, scope, cur_func)
        elif k in ("Nil", "True", "False", "Num", "Str", "Vararg"):
            pass
        else:
            raise Unsupported("expr %s" % k)


# ---------------------------------------------------------------- compiler
class FuncState:
    def __init__(self, comp, parent, proto):
        self.comp = comp
        self.parent = parent
        self.proto = proto
        self.bid2reg = {}       # bid -> register (this function's locals)
        self.celled = set()     # bids stored as cells
        self.upval_map = {}     # bid -> upvalue index in this function
        self.nactive = 0        # registers 1..nactive are active locals
        self.freereg = 1        # next free temp register
        self.actives = []       # list of (bid) in declaration order
        self.loops = []         # loop frames

    # -- registers
    def use(self, r):
        if r > self.proto.nreg:
            self.proto.nreg = r

    def reserve(self, n):
        base = self.freereg
        self.freereg += n
        self.use(self.freereg - 1)
        return base

    def emit(self, op, a=0, b=0, c=0):
        self.proto.code.append([OP[op], a, b, c])
        return len(self.proto.code)  # 1-based pc of this instruction

    def here(self):
        return len(self.proto.code) + 1  # pc of next instruction

    def patch(self, pc, target):
        # pc: 1-based index of a jump instruction; set its b operand to target
        self.proto.code[pc - 1][2] = target

    # -- constants
    def kidx(self, value):
        # distinguish types so 1 != 1.0, True != 1, etc.
        if value is None:
            key = ("nil",)
        elif value is True:
            key = ("t",)
        elif value is False:
            key = ("f",)
        elif isinstance(value, bool):
            key = ("b", value)
        elif isinstance(value, int):
            key = ("i", value)
        elif isinstance(value, float):
            key = ("d", value)
        else:
            key = ("s", bytes(value))
        m = self._kmap
        if key in m:
            return m[key]
        self.proto.consts.append(value)
        idx = len(self.proto.consts)  # 1-based
        m[key] = idx
        return idx

    _kmap = None


class Compiler:
    def __init__(self, resolver):
        self.r = resolver

    def compile_program(self, chunk_body):
        proto = Proto()
        proto.is_vararg = True
        proto.name = b"main"
        fs = FuncState(self, None, proto)
        fs._kmap = {}
        self._block(fs, chunk_body)
        fs.emit("RETURN", 1, 0, 0)  # return no values
        return proto

    # -- helpers to read resolver annotations
    def _is_multi(self, e):
        return isinstance(e, Node) and e.k in ("Call", "MCall", "Vararg")

    # ---- scope management
    def _enter(self, fs):
        return (fs.nactive, len(fs.actives), fs.freereg)

    def _leave(self, fs, saved):
        nactive, nact_list, _freereg = saved
        del fs.actives[nact_list:]
        fs.nactive = nactive
        fs.freereg = nactive + 1

    def _declare_local(self, fs, bid, reg):
        fs.bid2reg[bid] = reg
        fs.actives.append(bid)
        if reg > fs.nactive:
            fs.nactive = reg
        if bid in self.r.captured:
            fs.celled.add(bid)

    # ---- upvalue resolution
    def _upval_index(self, fs, bid):
        if bid in fs.upval_map:
            return fs.upval_map[bid]
        parent = fs.parent
        if parent is None:
            raise Unsupported("upvalue with no parent")
        if bid in parent.bid2reg:
            desc = ("local", parent.bid2reg[bid])
        else:
            pidx = self._upval_index(parent, bid)
            desc = ("upval", pidx)
        fs.proto.upvals.append(desc)
        idx = len(fs.proto.upvals)  # 1-based
        fs.upval_map[bid] = idx
        return idx

    # ---------------------------------------------------------------- blocks
    def _block(self, fs, body):
        saved = self._enter(fs)
        for st in body:
            self._stat(fs, st)
            fs.freereg = fs.nactive + 1
        self._leave(fs, saved)

    # ---------------------------------------------------------------- stmts
    def _stat(self, fs, s):
        k = s.k
        m = getattr(self, "_st_" + k, None)
        if m is None:
            raise Unsupported("statement %s" % k)
        m(fs, s)

    def _st_Local(self, fs, s):
        names, exprs, _attr = s[0], s[1], s[2]
        n = len(names)
        base = fs.freereg
        self._explist_into(fs, exprs, base, n)
        bids = self.r.local_bids[id(s)]
        fs.freereg = base + n
        for i in range(n):
            reg = base + i
            bid = bids[i]
            if bid in self.r.captured:
                fs.emit("NEWCELL", reg, reg)
            self._declare_local(fs, bid, reg)
        fs.nactive = base + n - 1 if n else fs.nactive
        fs.freereg = fs.nactive + 1

    def _st_LocalFunc(self, fs, s):
        func = s[1]
        bid = self.r.localfunc_bid[id(s)]
        reg = fs.freereg
        celled = bid in self.r.captured
        if celled:
            fs.emit("NEWCELL", reg, reg)  # cell{v=nil}
        fs.freereg = reg + 1
        self._declare_local(fs, bid, reg)
        fs.nactive = reg
        fs.freereg = fs.nactive + 1
        if celled:
            treg = fs.reserve(1)
            self._closure(fs, func, treg)
            fs.emit("SETCELL", reg, treg)
            fs.freereg = fs.nactive + 1
        else:
            self._closure(fs, func, reg)
            fs.freereg = fs.nactive + 1

    def _st_FuncStmt(self, fs, s):
        tgt, func = s[0], s[1]
        treg = fs.reserve(1)
        self._closure(fs, func, treg)
        self._store(fs, tgt, treg)

    def _st_Assign(self, fs, s):
        targets, exprs = s[0], s[1]
        n = len(targets)
        # pre-evaluate Index targets' obj/key (left to right)
        pre = []
        for t in targets:
            if t.k == "Index":
                ro = fs.reserve(1)
                self._expr(fs, t[0], ro)
                if t[1].k == "Str":
                    pre.append(("ik", ro, self.kidx_bytes(fs, t[1][0])))
                else:
                    rk = fs.reserve(1)
                    self._expr(fs, t[1], rk)
                    pre.append(("i", ro, rk))
            else:
                pre.append(("n", t))
        base = fs.reserve(n)
        self._explist_into(fs, exprs, base, n)
        for i in range(n):
            vreg = base + i
            p = pre[i]
            if p[0] == "n":
                self._store(fs, p[1], vreg)
            elif p[0] == "ik":
                fs.emit("SETINDEXK", p[1], p[2], vreg)
            else:
                fs.emit("SETINDEX", p[1], p[2], vreg)

    def _st_CAssign(self, fs, s):
        op, tgt, expr = s[0], s[1], s[2]
        opmap = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV", "%": "MOD",
                 "^": "POW", "..": "CONCAT", "//": "IDIV"}
        opc = opmap[op]
        if tgt.k == "Name":
            cur = fs.reserve(1)
            self._expr(fs, tgt, cur)
            val = fs.reserve(1)
            self._expr(fs, expr, val)
            res = fs.reserve(1)
            fs.emit(opc, res, cur, val)
            self._store(fs, tgt, res)
        elif tgt.k == "Index":
            ro = fs.reserve(1)
            self._expr(fs, tgt[0], ro)
            keyconst = tgt[1].k == "Str"
            if keyconst:
                kx = self.kidx_bytes(fs, tgt[1][0])
                cur = fs.reserve(1)
                fs.emit("GETINDEXK", cur, ro, kx)
            else:
                rk = fs.reserve(1)
                self._expr(fs, tgt[1], rk)
                cur = fs.reserve(1)
                fs.emit("GETINDEX", cur, ro, rk)
            val = fs.reserve(1)
            self._expr(fs, expr, val)
            res = fs.reserve(1)
            fs.emit(opc, res, cur, val)
            if keyconst:
                fs.emit("SETINDEXK", ro, kx, res)
            else:
                fs.emit("SETINDEX", ro, rk, res)
        else:
            raise Unsupported("compound-assign target")

    def _st_CallS(self, fs, s):
        base = fs.freereg
        self._call(fs, s[0], base, 0)   # 0 results
        fs.freereg = fs.nactive + 1

    def _st_Do(self, fs, s):
        self._block(fs, s[0])

    def _st_While(self, fs, s):
        top = fs.here()
        tc = fs.reserve(1)
        self._expr(fs, s[0], tc)
        exit_jmp = fs.emit("JMPIFNOT", tc, 0)
        fs.freereg = fs.nactive + 1
        fs.loops.append({"brk": [], "cont": [], "conttgt": top})
        self._block(fs, s[1])
        fs.emit("JMP", 0, top)
        frame = fs.loops.pop()
        end = fs.here()
        self.patch_b(fs, exit_jmp, end)
        for pc in frame["brk"]:
            self.patch_b(fs, pc, end)
        for pc in frame["cont"]:
            self.patch_b(fs, pc, top)

    def _st_Repeat(self, fs, s):
        top = fs.here()
        saved = self._enter(fs)
        fs.loops.append({"brk": [], "cont": [], "conttgt": None})
        # body (no auto block scope - until sees body locals)
        for st in s[0]:
            self._stat(fs, st)
            fs.freereg = fs.nactive + 1
        conttgt = fs.here()
        tc = fs.reserve(1)
        self._expr(fs, s[1], tc)
        fs.emit("JMPIFNOT", tc, top)   # cond false -> loop again
        frame = fs.loops.pop()
        end = fs.here()
        self._leave(fs, saved)
        for pc in frame["brk"]:
            self.patch_b(fs, pc, end)
        for pc in frame["cont"]:
            self.patch_b(fs, pc, conttgt)

    def _st_If(self, fs, s):
        arms, els = s[0], s[1]
        endjumps = []
        for idx, (cond, body) in enumerate(arms):
            tc = fs.reserve(1)
            self._expr(fs, cond, tc)
            nextjmp = fs.emit("JMPIFNOT", tc, 0)
            fs.freereg = fs.nactive + 1
            self._block(fs, body)
            if idx != len(arms) - 1 or els is not None:
                endjumps.append(fs.emit("JMP", 0, 0))
            self.patch_b(fs, nextjmp, fs.here())
        if els is not None:
            self._block(fs, els)
        end = fs.here()
        for pc in endjumps:
            self.patch_b(fs, pc, end)

    def _st_NFor(self, fs, s):
        saved = self._enter(fs)
        base = fs.freereg
        # control regs: base=index, base+1=limit, base+2=step.
        # advance freereg between control exprs so each one's temporaries do
        # not clobber an already-placed control register.
        fs.freereg = base + 1
        self._expr(fs, s[1], base)
        fs.freereg = base + 2
        self._expr(fs, s[2], base + 1)
        fs.freereg = base + 3
        if s[3] is not None:
            self._expr(fs, s[3], base + 2)
        else:
            fs.emit("LOADK", base + 2, fs.kidx(1))
        varreg = base + 3  # external loop variable written by NFORLOOP
        fs.freereg = base + 4
        fs.nactive = base + 3
        bid = self.r.nfor_bid[id(s)]
        celled = bid in self.r.captured
        fs.use(base + 3)
        prep = fs.emit("NFORPREP", base, 0)
        bodystart = fs.here()
        if celled:
            cellreg = fs.reserve(1)
            fs.emit("NEWCELL", cellreg, varreg)
            fs.nactive = cellreg
            fs.freereg = cellreg + 1
            self._declare_local(fs, bid, cellreg)
        else:
            self._declare_local(fs, bid, varreg)
        fs.loops.append({"brk": [], "cont": [], "conttgt": None})
        self._block(fs, s[4])
        check = fs.here()
        fs.emit("NFORLOOP", base, bodystart)
        self.patch_b(fs, prep, check)
        frame = fs.loops.pop()
        end = fs.here()
        self._leave(fs, saved)
        for pc in frame["brk"]:
            self.patch_b(fs, pc, end)
        for pc in frame["cont"]:
            self.patch_b(fs, pc, check)

    def _st_GFor(self, fs, s):
        saved = self._enter(fs)
        base = fs.freereg
        self._explist_into(fs, s[1], base, 3)   # iterator, state, control
        bids = self.r.gfor_bids[id(s)]
        nv = len(bids)
        varbase = base + 3
        fs.freereg = varbase + nv
        fs.nactive = varbase + nv - 1
        fs.use(varbase + nv - 1)
        gotocheck = fs.emit("JMP", 0, 0)
        bodystart = fs.here()
        # fresh cells per iteration for captured loop vars
        cellof = {}
        for i in range(nv):
            bid = bids[i]
            if bid in self.r.captured:
                creg = fs.reserve(1)
                fs.emit("NEWCELL", creg, varbase + i)
                cellof[bid] = creg
        for i in range(nv):
            bid = bids[i]
            if bid in cellof:
                fs.nactive = max(fs.nactive, cellof[bid])
                self._declare_local(fs, bid, cellof[bid])
            else:
                self._declare_local(fs, bid, varbase + i)
        fs.freereg = fs.nactive + 1
        fs.loops.append({"brk": [], "cont": [], "conttgt": None})
        self._block(fs, s[2])
        check = fs.here()
        self.patch_b(fs, gotocheck, check)
        fs.emit("GFORCALL", base, nv, bodystart)
        frame = fs.loops.pop()
        end = fs.here()
        self._leave(fs, saved)
        for pc in frame["brk"]:
            self.patch_b(fs, pc, end)
        for pc in frame["cont"]:
            self.patch_b(fs, pc, check)

    def _st_Return(self, fs, s):
        exprs = s[0]
        if not exprs:
            fs.emit("RETURN", 1, 0)
            return
        base = fs.reserve(len(exprs))
        cnt = self._explist_open(fs, exprs, base)
        fs.emit("RETURN", base, cnt)

    def _st_Break(self, fs, s):
        if not fs.loops:
            raise Unsupported("break outside loop")
        pc = fs.emit("JMP", 0, 0)
        fs.loops[-1]["brk"].append(pc)

    def _st_Continue(self, fs, s):
        if not fs.loops:
            raise Unsupported("continue outside loop")
        pc = fs.emit("JMP", 0, 0)
        fs.loops[-1]["cont"].append(pc)

    # jump patch helper (b operand holds the target)
    def patch_b(self, fs, pc, target):
        fs.proto.code[pc - 1][2] = target

    # ---------------------------------------------------------------- store
    def _store(self, fs, tgt, vreg):
        if tgt.k == "Name":
            bid = self.r.ref.get(id(tgt))
            if bid is None:
                fs.emit("SETGLOBAL", vreg, self.kidx_bytes(fs, tgt[0].encode()))
            elif bid in fs.bid2reg:
                reg = fs.bid2reg[bid]
                if bid in fs.celled:
                    fs.emit("SETCELL", reg, vreg)
                else:
                    if reg != vreg:
                        fs.emit("MOVE", reg, vreg)
            else:
                idx = self._upval_index(fs, bid)
                fs.emit("SETUPVAL", vreg, idx)
        elif tgt.k == "Index":
            ro = fs.reserve(1)
            self._expr(fs, tgt[0], ro)
            if tgt[1].k == "Str":
                fs.emit("SETINDEXK", ro, self.kidx_bytes(fs, tgt[1][0]), vreg)
            else:
                rk = fs.reserve(1)
                self._expr(fs, tgt[1], rk)
                fs.emit("SETINDEX", ro, rk, vreg)
        else:
            raise Unsupported("assignment target %s" % tgt.k)

    def kidx_bytes(self, fs, b):
        return fs.kidx(bytes(b))

    # ---------------------------------------------------------------- exprs
    def _expr(self, fs, e, dest):
        """Emit code so that e's single value lands in register `dest`."""
        k = e.k
        if k == "Nil":
            fs.emit("LOADNIL", dest, 0)
        elif k == "True":
            fs.emit("LOADBOOL", dest, 1)
        elif k == "False":
            fs.emit("LOADBOOL", dest, 0)
        elif k == "Num":
            fs.emit("LOADK", dest, fs.kidx(e[0]))
        elif k == "Str":
            fs.emit("LOADK", dest, fs.kidx(bytes(e[0])))
        elif k == "Vararg":
            fs.emit("VARARG", dest, 1)
        elif k == "Name":
            self._name(fs, e, dest)
        elif k == "Index":
            self._index(fs, e, dest)
        elif k == "Paren":
            self._expr(fs, e[0], dest)
        elif k in ("Call", "MCall"):
            base = fs.reserve(1)
            self._call(fs, e, base, 1)
            if base != dest:
                fs.emit("MOVE", dest, base)
            fs.freereg = dest + 1 if dest >= fs.nactive + 1 else fs.freereg
        elif k == "Bin":
            self._bin(fs, e, dest)
        elif k == "Un":
            self._un(fs, e, dest)
        elif k == "Table":
            self._table(fs, e, dest)
        elif k == "IfE":
            self._ife(fs, e, dest)
        elif k == "Func":
            self._closure(fs, e, dest)
        else:
            raise Unsupported("expr %s" % k)

    def _name(self, fs, e, dest):
        bid = self.r.ref.get(id(e))
        if bid is None:
            fs.emit("GETGLOBAL", dest, self.kidx_bytes(fs, e[0].encode()))
        elif bid in fs.bid2reg:
            reg = fs.bid2reg[bid]
            if bid in fs.celled:
                fs.emit("GETCELL", dest, reg)
            elif reg != dest:
                fs.emit("MOVE", dest, reg)
        else:
            idx = self._upval_index(fs, bid)
            fs.emit("GETUPVAL", dest, idx)

    def _index(self, fs, e, dest):
        obj, key = e[0], e[1]
        ro = fs.reserve(1)
        self._expr(fs, obj, ro)
        if key.k == "Str":
            fs.emit("GETINDEXK", dest, ro, self.kidx_bytes(fs, key[0]))
        else:
            rk = fs.reserve(1)
            self._expr(fs, key, rk)
            fs.emit("GETINDEX", dest, ro, rk)
        fs.freereg = max(fs.nactive + 1, dest + 1)

    def _bin(self, fs, e, dest):
        op, l, r = e[0], e[1], e[2]
        if op == "and" or op == "or":
            self._expr(fs, l, dest)
            if op == "and":
                j = fs.emit("JMPIFNOT", dest, 0)
            else:
                j = fs.emit("JMPIF", dest, 0)
            self._expr(fs, r, dest)
            self.patch_b(fs, j, fs.here())
            return
        arith = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV", "%": "MOD",
                 "^": "POW", "//": "IDIV", "..": "CONCAT"}
        if op in arith:
            rl = fs.reserve(1)
            self._expr(fs, l, rl)
            rr = fs.reserve(1)
            self._expr(fs, r, rr)
            fs.emit(arith[op], dest, rl, rr)
            fs.freereg = max(fs.nactive + 1, dest + 1)
            return
        # comparisons
        if op == "==":
            self._cmp(fs, "EQ", l, r, dest, False)
        elif op == "~=":
            self._cmp(fs, "NE", l, r, dest, False)
        elif op == "<":
            self._cmp(fs, "LT", l, r, dest, False)
        elif op == "<=":
            self._cmp(fs, "LE", l, r, dest, False)
        elif op == ">":
            self._cmp(fs, "LT", l, r, dest, True)
        elif op == ">=":
            self._cmp(fs, "LE", l, r, dest, True)
        else:
            raise Unsupported("binop %s" % op)

    def _cmp(self, fs, opc, l, r, dest, swap):
        rl = fs.reserve(1)
        self._expr(fs, l, rl)
        rr = fs.reserve(1)
        self._expr(fs, r, rr)
        if swap:
            fs.emit(opc, dest, rr, rl)
        else:
            fs.emit(opc, dest, rl, rr)
        fs.freereg = max(fs.nactive + 1, dest + 1)

    def _un(self, fs, e, dest):
        op = e[0]
        rb = fs.reserve(1)
        self._expr(fs, e[1], rb)
        opc = {"-": "UNM", "not": "NOT", "#": "LEN"}[op]
        fs.emit(opc, dest, rb)
        fs.freereg = max(fs.nactive + 1, dest + 1)

    def _ife(self, fs, e, dest):
        tc = fs.reserve(1)
        self._expr(fs, e[0], tc)
        j1 = fs.emit("JMPIFNOT", tc, 0)
        self._expr(fs, e[1], dest)
        j2 = fs.emit("JMP", 0, 0)
        self.patch_b(fs, j1, fs.here())
        self._expr(fs, e[2], dest)
        self.patch_b(fs, j2, fs.here())
        fs.freereg = max(fs.nactive + 1, dest + 1)

    def _table(self, fs, e, dest):
        items = e[0]
        fs.emit("NEWTABLE", dest)
        fs.freereg = max(fs.freereg, dest + 1)  # item temps live above the table
        arr_i = 1
        n = len(items)
        for idx, it in enumerate(items):
            kind = it[0]
            if kind == "pos":
                is_last = idx == n - 1
                if is_last and self._is_multi(it[1]):
                    vbase = fs.reserve(1)
                    cnt = self._multi(fs, it[1], vbase, -1)  # open
                    fs.emit("SETLIST", dest, vbase, arr_i)   # c=startidx, open to top
                    fs.freereg = max(fs.nactive + 1, dest + 1)
                else:
                    v = fs.reserve(1)
                    self._expr(fs, it[1], v)
                    fs.emit("SETINDEXK", dest, fs.kidx(arr_i), v)
                    fs.freereg = max(fs.nactive + 1, dest + 1)
                    arr_i += 1
            elif kind == "named":
                v = fs.reserve(1)
                self._expr(fs, it[2], v)
                fs.emit("SETINDEXK", dest, self.kidx_bytes(fs, it[1].encode()), v)
                fs.freereg = max(fs.nactive + 1, dest + 1)
            else:  # key
                rk = fs.reserve(1)
                self._expr(fs, it[1], rk)
                rv = fs.reserve(1)
                self._expr(fs, it[2], rv)
                fs.emit("SETINDEX", dest, rk, rv)
                fs.freereg = max(fs.nactive + 1, dest + 1)
        fs.freereg = max(fs.nactive + 1, dest + 1)

    # ---------------------------------------------------------------- calls
    def _call(self, fs, e, base, nres):
        """Compile a Call/MCall into window `base`, requesting nres results
        (nres=-1 for open/to-top, 0 for none). Function/results occupy base."""
        if e.k == "Call":
            fs.freereg = base + 1     # function occupies base; temps above
            self._expr(fs, e[0], base)
            args = e[1]
            argstart = base + 1
        else:  # MCall
            fs.freereg = base + 2     # obj at base+1; temps above
            self._expr(fs, e[0], base + 1)   # obj into base+1
            fs.emit("SELF", base, base + 1, self.kidx_bytes(fs, e[1].encode()))
            args = e[2]
            argstart = base + 2
        fs.freereg = argstart
        argc = self._call_args(fs, args, argstart)
        if e.k == "MCall" and argc != -1:
            argc += 1   # self (placed at base+1 by SELF) is the first argument
        fs.emit("CALL", base, argc, nres)
        if nres >= 0:
            fs.freereg = base + nres
        else:
            fs.freereg = base + 1

    def _call_args(self, fs, args, start):
        """Place args at start.. ; return argc (fixed count) or -1 (open/top)."""
        if not args:
            return 0
        n = len(args)
        for i in range(n - 1):
            r = fs.reserve(1)
            self._expr(fs, args[i], r)
        last = args[n - 1]
        if self._is_multi(last):
            r = fs.reserve(1)
            self._multi(fs, last, r, -1)   # open, sets top
            return -1
        else:
            r = fs.reserve(1)
            self._expr(fs, last, r)
            return n

    def _multi(self, fs, e, reg, want):
        """Place `want` values from a multi-expr at reg.. ; want=-1 open (top)."""
        if e.k in ("Call", "MCall"):
            self._call(fs, e, reg, want)
        elif e.k == "Vararg":
            fs.emit("VARARG", reg, want)
        else:
            self._expr(fs, e, reg)
            if want == -1:
                pass
            elif want > 1:
                fs.emit("LOADNIL", reg + 1, want - 2)
        return want

    # ---------------------------------------------------------------- lists
    def _explist_into(self, fs, exprs, base, want):
        """Place exactly `want` values at base..base+want-1."""
        n = len(exprs)
        if n == 0:
            if want > 0:
                fs.emit("LOADNIL", base, want - 1)
            return
        for i in range(n):
            is_last = i == n - 1
            target = base + i
            if not is_last:
                if i < want:
                    self._expr(fs, exprs[i], target)
                else:
                    t = fs.reserve(1)
                    self._expr(fs, exprs[i], t)  # side effect, discard
            else:
                need = want - i
                if need <= 0:
                    t = fs.reserve(1)
                    self._expr(fs, exprs[i], t)
                elif self._is_multi(exprs[i]):
                    self._multi(fs, exprs[i], target, need)
                else:
                    self._expr(fs, exprs[i], target)
                    if need > 1:
                        fs.emit("LOADNIL", target + 1, need - 2)

    def _explist_open(self, fs, exprs, base):
        """Place all values (last expr open) at base.. ; return count or -1."""
        n = len(exprs)
        for i in range(n - 1):
            self._expr(fs, exprs[i], base + i)
        last = exprs[n - 1]
        if self._is_multi(last):
            self._multi(fs, last, base + n - 1, -1)
            return -1
        else:
            self._expr(fs, last, base + n - 1)
            return n

    # ---------------------------------------------------------------- closure
    def _closure(self, fs, func, dest):
        # func: Node('Func', params, va, body, name)
        child = Proto()
        child.numparams = len(func[0])
        child.is_vararg = bool(func[1])
        child.name = (func[3].encode() if isinstance(func[3], str)
                      else (func[3] or b"?"))
        cfs = FuncState(self, fs, child)
        cfs._kmap = {}
        # params -> registers 1..numparams
        pbids = self.r.param_bids[id(func)]
        for i, bid in enumerate(pbids):
            reg = i + 1
            if bid in self.r.captured:
                cfs.emit("NEWCELL", reg, reg)
            self._declare_local(cfs, bid, reg)
        cfs.nactive = len(pbids)
        cfs.freereg = cfs.nactive + 1
        cfs.use(max(2, cfs.nactive))
        self._block(cfs, func[2])
        cfs.emit("RETURN", 1, 0)
        fs.proto.protos.append(child)
        pidx = len(fs.proto.protos)  # 1-based
        fs.emit("CLOSURE", dest, pidx)
        fs.freereg = max(fs.nactive + 1, dest + 1)


def compile_program(chunk_body):
    res = Resolver().run(chunk_body)
    return Compiler(res).compile_program(chunk_body)
