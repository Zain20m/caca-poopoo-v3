"""
Pack a Proto tree into one opaque byte string (and generate the matching Luau
deserializer). This replaces the readable {op,a,b,c} table literals with a
blob an analyst must first reverse the loader to read at all.

Format (all integers unsigned LEB128, little-endian groups of 7 bits):
  proto := numparams, vararg(1 byte), ncode, code[ncode], nconsts,
           const[nconsts], nprotos, proto[nprotos], nupvals, upval[nupvals]
  code  := op, a+1, b+1, c+1          (operands biased by +1; -1 sentinel -> 0)
  const := tag(1 byte),
             tag 0/1 (int/float): len, decimal-ascii bytes  (tonumber at load)
             tag 2   (string):    len, bytes (encrypted when enabled)
  upval := kind(1 byte: 0 local / 1 upval), index

Numbers are stored as their exact decimal repr and rebuilt with tonumber, so
no multiply/precision tricks are needed on the Luau side. Varints are decoded
with multiply-by-power accumulation (exact for values < 2^53).
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vm import OP, OPS
import crypt


def _wu(buf, n):
    if n < 0:
        raise ValueError("negative varint %d" % n)
    while True:
        b = n & 0x7f
        n >>= 7
        if n:
            buf.append(b | 0x80)
        else:
            buf.append(b)
            break


def pack_tree(proto, opmap, key, encrypt):
    inv = {OP[name]: opmap[name] for name in OPS}
    buf = bytearray()

    def emit(p):
        _wu(buf, p.numparams)
        buf.append(1 if p.is_vararg else 0)
        _wu(buf, len(p.code))
        for ins in p.code:
            _wu(buf, inv[ins[0]])
            _wu(buf, ins[1] + 1)
            _wu(buf, ins[2] + 1)
            _wu(buf, ins[3] + 1)
        _wu(buf, len(p.consts))
        ci = 0
        for c in p.consts:
            ci += 1
            if isinstance(c, (bytes, bytearray)):
                data = crypt.enc_string(bytes(c), ci, key) if encrypt else bytes(c)
                buf.append(2)
                _wu(buf, len(data))
                buf.extend(data)
            elif isinstance(c, bool):
                raise ValueError("unexpected bool constant")
            elif isinstance(c, int):
                s = repr(c).encode("ascii")
                buf.append(0)
                _wu(buf, len(s))
                buf.extend(s)
            else:  # float
                s = repr(c).encode("ascii")
                buf.append(1)
                _wu(buf, len(s))
                buf.extend(s)
        _wu(buf, len(p.protos))
        for s in p.protos:
            emit(s)
        _wu(buf, len(p.upvals))
        for d in p.upvals:
            buf.append(0 if d[0] == "local" else 1)
            _wu(buf, d[1])

    emit(proto)
    return bytes(buf)


def runtime_loader(names):
    """Luau source of the deserializer LD(B) -> proto tree, using field keys
    from `names`. Produces the same table shape exec expects."""
    n = names
    ld = n["LD"]
    return "\n".join([
        "local function %s(B)" % ld,
        "local pos=1 local byte=string.byte local sub=string.sub",
        "local function u() local r=0 local p=1 while true do "
        "local c=byte(B,pos) pos=pos+1 "
        "if c<128 then r=r+c*p break else r=r+(c-128)*p p=p*128 end end return r end",
        "local function dp()",
        "local pr={}",
        "pr.%s=u()" % n["FNP"],
        "pr.%s=(byte(B,pos)~=0) pos=pos+1" % n["FVA"],
        "local nc=u() local cd={} for i=1,nc do cd[i]={u(),u()-1,u()-1,u()-1} end pr.%s=cd" % n["FC"],
        "local nk=u() local K={} local KE={} for i=1,nk do "
        "local tg=byte(B,pos) pos=pos+1 local ln=u() local s=sub(B,pos,pos+ln-1) pos=pos+ln "
        "if tg==2 then K[i]=s KE[i]=1 else K[i]=tonumber(s) KE[i]=0 end end "
        "pr.%s=K pr.%s=KE" % (n["FK"], n["FKE"]),
        "local npr=u() local PR={} for i=1,npr do PR[i]=dp() end pr.%s=PR" % n["FP"],
        "local nu=u() local U={} for i=1,nu do local kd=byte(B,pos) pos=pos+1 U[i]={kd,u()} end pr.%s=U" % n["FU"],
        "return pr end",
        "return dp() end",
    ])
