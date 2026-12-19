"""
Emit a Luau file from a compiled Proto tree, with per-build variation.

A Build carries the seed-derived choices: a permutation of the opcode numbers,
a 32-bit constant-encryption key, and randomized identifiers for the runtime
glue and the proto field keys. The interpreter is generated from the same
opcode map used to encode the instructions, so encoder and decoder never drift.

String constants are stored encrypted and fetched through a decrypt-on-use
accessor (KV); the plaintext is never present as a flat table.
"""
import sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from luaprint import fmt_num, fmt_str
import vm
import crypt
import pack as _pack
from vm import OP, OPS

HEADER = "-- This file was protcted by caca poopoo v3"
import re as _re
_IDENT = _re.compile(rb"^[A-Za-z_][A-Za-z0-9_]*$")
_KW = {"and", "break", "do", "else", "elseif", "end", "false", "for",
       "function", "if", "in", "local", "nil", "not", "or", "repeat",
       "return", "then", "true", "until", "while", "continue"}

# --------------------------------------------------------------------------
# Generated-identifier appearance (purely cosmetic).
#
# Every runtime-glue identifier is emitted as one long random alphanumeric
# string so the output reads like heavily obfuscated Lua. Names stay valid Lua
# identifiers: the first character is a letter, the rest are letters or digits.
# All of this is still driven by the per-build seed, so a given --seed keeps
# reproducing byte-identical output and the round-trip stays stable.
#
# Tune the look here:
IDENT_MIN_LEN = 34          # shortest generated identifier
IDENT_MAX_LEN = 74          # longest generated identifier
IDENT_FIRST_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
IDENT_BODY_CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
                    "0123456789")


class Build:
    def __init__(self, seed=0, encrypt=True, shuffle_ops=True, rename_glue=True,
                 pack=True):
        self.seed = seed
        self.rng = random.Random(seed)
        self.encrypt = encrypt
        self.pack = pack
        # opcode permutation
        ids = list(range(1, len(OPS) + 1))
        if shuffle_ops:
            perm = ids[:]
            self.rng.shuffle(perm)
            self.opmap = {OPS[i]: perm[i] for i in range(len(OPS))}
        else:
            self.opmap = dict(OP)
        self.key = self.rng.getrandbits(32) if encrypt else 0
        # identifiers
        self._used = set()
        roles = ["CCP", "exec", "mkcl", "pack", "unpk", "xs", "dec", "KV",
                 "P", "E", "FC", "FK", "FP", "FNP", "FVA", "FU", "FKE",
                 "SUM", "CKV", "LD"]
        self.n = {}
        for r in roles:
            self.n[r] = self._name() if rename_glue else _default_name(r)

    def _name(self):
        # Long random alphanumeric gibberish, seed-driven and reproducible.
        while True:
            length = self.rng.randint(IDENT_MIN_LEN, IDENT_MAX_LEN)
            first = self.rng.choice(IDENT_FIRST_CHARS)
            rest = "".join(self.rng.choice(IDENT_BODY_CHARS)
                           for _ in range(length - 1))
            nm = first + rest
            if nm not in self._used and nm not in _KW:
                self._used.add(nm)
                return nm


_DEFAULTS = {"CCP": "CCP", "exec": "exec", "mkcl": "mkcl", "pack": "pack",
             "unpk": "unpk", "xs": "xs", "dec": "dec", "KV": "KV", "P": "P",
             "E": "E", "FC": "c", "FK": "k", "FP": "p", "FNP": "np",
             "FVA": "va", "FU": "u", "FKE": "ke", "SUM": "sum", "CKV": "kc",
             "LD": "LD"}


def _default_name(r):
    return _DEFAULTS[r]


# ------------------------------------------------------------ serialization
def _const_lit(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "nil"
    if isinstance(v, (bytes, bytearray)):
        return fmt_str(bytes(v))
    return fmt_num(v)


def _proto_lit(p, build):
    inv = {OP[name]: build.opmap[name] for name in OPS}
    n = build.n

    def lit(pp):
        code = "{" + ",".join(
            "{%d,%d,%d,%d}" % (inv[ins[0]], ins[1], ins[2], ins[3])
            for ins in pp.code) + "}"
        kparts = []
        keparts = []
        ci = 0
        for c in pp.consts:
            ci += 1
            if build.encrypt and isinstance(c, (bytes, bytearray)):
                enc = crypt.enc_string(bytes(c), ci, build.key)
                kparts.append(fmt_str(enc))
                keparts.append("1")
            else:
                kparts.append(_const_lit(c))
                keparts.append("0")
        consts = "{" + ",".join(kparts) + "}"
        kenc = "{" + ",".join(keparts) + "}"
        subs = "{" + ",".join(lit(s) for s in pp.protos) + "}"
        ups = "{" + ",".join(
            ("{0,%d}" % d[1]) if d[0] == "local" else ("{1,%d}" % d[1])
            for d in pp.upvals) + "}"
        return "{%s=%s,%s=%s,%s=%s,%s=%d,%s=%s,%s=%s,%s=%s}" % (
            n["FC"], code, n["FK"], consts, n["FP"], subs,
            n["FNP"], pp.numparams, n["FVA"],
            "true" if pp.is_vararg else "false",
            n["FU"], ups, n["FKE"], kenc)
    return lit(p)


def collect_globals(p, reads, writes):
    for ins in p.code:
        op, b = ins[0], ins[2]
        if op == OP["GETGLOBAL"]:
            reads.add(bytes(p.consts[b - 1]))
        elif op == OP["SETGLOBAL"]:
            writes.add(bytes(p.consts[b - 1]))
    for s in p.protos:
        collect_globals(s, reads, writes)


def _env_bindings(mainproto, build):
    reads, writes = set(), set()
    collect_globals(mainproto, reads, writes)
    E = build.n["E"]
    lines = []
    for nm in sorted(reads):
        if _IDENT.match(nm) and nm.decode("latin1") not in _KW:
            ident = nm.decode("latin1")
            lines.append('%s[%s]=%s' % (E, fmt_str(nm), ident))
    return lines


# ------------------------------------------------------------ runtime
def build_runtime(build):
    n = build.n
    o = build.opmap

    def num(name):
        return str(o[name])

    R = []
    A = R.append
    if build.encrypt:
        A(crypt.runtime_decrypt(build.key, {"xs": n["xs"], "dec": n["dec"]}))
    A("local function %s(%s,%s)" % (n["CCP"], n["P"], n["E"]))
    A("local unpk=table.unpack or unpack")
    A("local function %s(...) return {n=select('#',...),...} end" % n["pack"])
    # decrypt-on-use constant accessor
    if build.encrypt:
        A("local function %s(pr,i)" % n["KV"])
        A("local cc=pr.%s if not cc then cc={} pr.%s=cc end" % (n["CKV"], n["CKV"]))
        A("local v=cc[i] if v==nil then")
        A("v=pr.%s[i] if pr.%s[i]==1 then v=%s(v,i) end cc[i]=v end" %
          (n["FK"], n["FKE"], n["dec"]))
        A("return v end")
    else:
        A("local function %s(pr,i) return pr.%s[i] end" % (n["KV"], n["FK"]))
    A("local %s" % n["exec"])
    A("local function %s(pr,U) return function(...) return %s(pr,U,...) end end"
      % (n["mkcl"], n["exec"]))
    A("%s=function(pr,U,...)" % n["exec"])
    A("local C=pr.%s local PR=pr.%s local np=pr.%s" % (n["FC"], n["FP"], n["FNP"]))
    A("local R={} local VA")
    A("local na=select('#',...) local ar={...}")
    A("for i=1,np do R[i]=ar[i] end")
    A("if pr.%s then local vn=na-np if vn<0 then vn=0 end VA={n=vn} "
      "for i=1,vn do VA[i]=ar[np+i] end end" % n["FVA"])
    A("local top=1 local pc=1")
    A("while true do")
    A("local ins=C[pc] pc=pc+1")
    A("local op=ins[1] local a=ins[2] local b=ins[3] local c=ins[4]")
    KV = n["KV"]
    chain = []

    def E(cond, body):
        chain.append((cond, body))

    E("op==" + num("MOVE"), "R[a]=R[b]")
    E("op==" + num("LOADK"), "R[a]=%s(pr,b)" % KV)
    E("op==" + num("LOADBOOL"), "R[a]=(b==1)")
    E("op==" + num("LOADNIL"), "for i=a,a+b do R[i]=nil end")
    E("op==" + num("GETGLOBAL"), "R[a]=%s[%s(pr,b)]" % (n["E"], KV))
    E("op==" + num("SETGLOBAL"), "%s[%s(pr,b)]=R[a]" % (n["E"], KV))
    E("op==" + num("GETUPVAL"), "R[a]=U[b].v")
    E("op==" + num("SETUPVAL"), "U[b].v=R[a]")
    E("op==" + num("NEWTABLE"), "R[a]={}")
    E("op==" + num("GETINDEX"), "R[a]=R[b][R[c]]")
    E("op==" + num("GETINDEXK"), "R[a]=R[b][%s(pr,c)]" % KV)
    E("op==" + num("SETINDEX"), "R[a][R[b]]=R[c]")
    E("op==" + num("SETINDEXK"), "R[a][%s(pr,b)]=R[c]" % KV)
    E("op==" + num("SELF"), "local ob=R[b] R[a+1]=ob R[a]=ob[%s(pr,c)]" % KV)
    E("op==" + num("ADD"), "R[a]=R[b]+R[c]")
    E("op==" + num("SUB"), "R[a]=R[b]-R[c]")
    E("op==" + num("MUL"), "R[a]=R[b]*R[c]")
    E("op==" + num("DIV"), "R[a]=R[b]/R[c]")
    E("op==" + num("MOD"), "R[a]=R[b]%R[c]")
    E("op==" + num("POW"), "R[a]=R[b]^R[c]")
    E("op==" + num("IDIV"), "R[a]=R[b]//R[c]")
    E("op==" + num("CONCAT"), "R[a]=R[b]..R[c]")
    E("op==" + num("UNM"), "R[a]=-R[b]")
    E("op==" + num("NOT"), "R[a]=not R[b]")
    E("op==" + num("LEN"), "R[a]=#R[b]")
    E("op==" + num("EQ"), "R[a]=(R[b]==R[c])")
    E("op==" + num("NE"), "R[a]=(R[b]~=R[c])")
    E("op==" + num("LT"), "R[a]=(R[b]<R[c])")
    E("op==" + num("LE"), "R[a]=(R[b]<=R[c])")
    E("op==" + num("JMP"), "pc=b")
    E("op==" + num("JMPIF"), "if R[a] then pc=b end")
    E("op==" + num("JMPIFNOT"), "if not R[a] then pc=b end")
    E("op==" + num("CALL"),
      "local f=R[a] local nn if b==-1 then nn=top-a-1 else nn=b end "
      "local rs=%s(f(unpk(R,a+1,a+nn))) "
      "if c==-1 then local rn=rs.n for i=1,rn do R[a+i-1]=rs[i] end top=a+rn "
      "else for i=1,c do R[a+i-1]=rs[i] end end" % n["pack"])
    E("op==" + num("RETURN"),
      "local nn if b==-1 then nn=top-a else nn=b end "
      "if nn==0 then return end local t={} for i=1,nn do t[i]=R[a+i-1] end "
      "return unpk(t,1,nn)")
    E("op==" + num("VARARG"),
      "if b==-1 then for i=1,VA.n do R[a+i-1]=VA[i] end top=a+VA.n "
      "else for i=1,b do R[a+i-1]=VA[i] end end")
    E("op==" + num("CLOSURE"),
      "local cp=PR[b] local ds=cp.%s local ups={} "
      "for i=1,#ds do local d=ds[i] if d[1]==0 then ups[i]=R[d[2]] else ups[i]=U[d[2]] end end "
      "R[a]=%s(cp,ups)" % (n["FU"], n["mkcl"]))
    E("op==" + num("NEWCELL"), "local cv=R[b] local cl={} cl.v=cv R[a]=cl")
    E("op==" + num("GETCELL"), "R[a]=R[b].v")
    E("op==" + num("SETCELL"), "R[a].v=R[b]")
    E("op==" + num("NFORPREP"),
      "if R[a+2]==0 then error(\"'for' step is zero\") end R[a]=R[a]-R[a+2] pc=b")
    E("op==" + num("NFORLOOP"),
      "local st=R[a+2] R[a]=R[a]+st local idx=R[a] local lim=R[a+1] local go "
      "if st>=0 then go=idx<=lim else go=idx>=lim end "
      "if go then R[a+3]=idx pc=b end")
    E("op==" + num("GFORCALL"),
      "local f=R[a] local rs=%s(f(R[a+1],R[a+2])) local f1=rs[1] "
      "if f1~=nil then R[a+2]=f1 for i=1,b do R[a+3+i-1]=rs[i] end pc=c end" % n["pack"])
    E("op==" + num("SETLIST"),
      "local nn=top-b local tt=R[a] for j=0,nn-1 do tt[c+j]=R[b+j] end")
    build.rng.shuffle(chain)
    first = True
    for cond, body in chain:
        A("%s %s then %s" % ("if" if first else "elseif", cond, body))
        first = False
    A("end")   # end if
    A("end")   # end while
    A("end")   # end exec
    A("return %s(%s,U or {},...)" % (n["exec"], n["P"]))
    A("end")   # end CCP
    return "\n".join(R)


# ------------------------------------------------------------ anti-tamper
def blob_checksum(b, seed=0x811c9dc5):
    """Multiply-free xorshift32 rolling hash; bit-exact under Luau bit32."""
    h = seed & 0xffffffff
    for ch in b:
        h = crypt.xorshift32(h ^ ch)
    return h


# ------------------------------------------------------------ top-level emit
def emit_file(mainproto, build=None, header=True, antitamper=False):
    if build is None:
        build = Build(seed=0)
    n = build.n

    # Everything below is collected as the body of a single top-level wrapper
    # function so the emitted file reads as `return function(...) ... end`.
    body = []
    body.append(build_runtime(build))

    # data section: either an opaque packed blob + loader, or a table literal.
    if build.pack:
        blob = _pack.pack_tree(mainproto, build.opmap, build.key, build.encrypt)
        body.append(_pack.runtime_loader(n))
        bs = build._name()          # the blob string variable
        body.append("local %s=%s" % (bs, fmt_str(blob)))
        body.append("local %s=%s(%s)" % (n["P"], n["LD"], bs))
        checksum_src = blob         # hash the exact blob bytes
        guard_var = bs
    else:
        data = "local %s=%s" % (n["P"], _proto_lit(mainproto, build))
        body.append(data)
        rhs = data.split("=", 1)[1]
        checksum_src = rhs.encode("latin1")
        # embed the literal text a second time as a string for self-check
        guard_var = build._name()
        body.append("local %s=%s" % (guard_var, fmt_str(checksum_src)))

    body.append("local %s={}" % n["E"])
    body.extend(_env_bindings(mainproto, build))

    if antitamper:
        body.append(_antitamper_wrap(build, guard_var, checksum_src))
    else:
        body.append("return %s(%s,%s)" % (n["CCP"], n["P"], n["E"]))

    # Top-level wrapper: an immediately-invoked `function(...) ... end`. This is
    # purely how the file reads; the chunk still runs the script and returns its
    # values exactly as before.
    parts = []
    if header:
        parts.append(HEADER)
    parts.append("return(function(...)")
    parts.append("\n".join(body))
    parts.append("end)(...)")
    return "\n".join(parts) + "\n"


def _antitamper_wrap(build, guard_var, checksum_src):
    # integrity self-check: recompute a multiply-free rolling hash of the data
    # at load and compare to the baked value; fail closed (error) on mismatch.
    n = build.n
    seed = 0x811c9dc5
    cks = blob_checksum(checksum_src, seed)
    h = build._name()
    return "\n".join([
        "local function %s(s) local x=%d for i=1,#s do "
        "x=bit32.bxor(x,string.byte(s,i)) "
        "x=bit32.bxor(x,bit32.lshift(x,13)) "
        "x=bit32.bxor(x,bit32.rshift(x,17)) "
        "x=bit32.bxor(x,bit32.lshift(x,5)) end return x end"
        % (h, seed),
        "if %s(%s)~=%d then return error('integrity check failed') end"
        % (h, guard_var, cks),
        "return %s(%s,%s)" % (n["CCP"], n["P"], n["E"]),
    ])
