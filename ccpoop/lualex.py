"""Luau lexer (static). Handles long strings/comments, '..', \"..\", `..` (no-interp), all Luau escapes.
Tokens: (kind, value, pos). kind in name/kw/num/str/op."""
import re
KW = {'and','break','do','else','elseif','end','false','for','function','if','in','local','nil','not','or',
      'repeat','return','then','true','until','while'}
_OPS = ['...','..=','//=','==','~=','<=','>=','//','..','+=','-=','*=','/=','%=','^=','::','->',
        '+','-','*','/','%','^','#','<','>','=','(',')','{','}','[',']',';',':',',','.','&','|','~','@','?']
_ops_re = '|'.join(re.escape(o) for o in _OPS)
_main = re.compile(r'''(?P<ws>[ \t\r\n\f\v]+)|(?P<lc>--\[(?P<lq>=*)\[)|(?P<c>--[^\n]*)|(?P<name>[A-Za-z_][A-Za-z0-9_]*)|
(?P<num>0[xX][0-9a-fA-F_]+|0[bB][01_]+|(?:[0-9][0-9_]*(?:\.[0-9_]*)?|\.[0-9][0-9_]*)(?:[eE][+-]?[0-9]+)?)|
(?P<ls>\[(?P<sq>=*)\[)|(?P<q>["'`])|(?P<op>'''+_ops_re+')', re.X)
_ESC = {'n':10,'t':9,'r':13,'a':7,'b':8,'f':12,'v':11,'\\':92,'"':34,"'":39,'`':96,'\n':10,'\r':13,'{':123,'}':125}
def _read_quoted(s, i, q):
    # s is str (latin1-decoded). returns (bytes, newpos)
    buf = bytearray(); j = i; n = len(s)
    while True:
        k = j
        while k < n and s[k] != q and s[k] != '\\': k += 1
        buf += s[j:k].encode('latin1')
        if k >= n: raise ValueError('unterminated string at %d' % i)
        if s[k] == q: return bytes(buf), k + 1
        d = s[k+1]; j = k + 2
        if d == 'x': buf.append(int(s[j:j+2], 16)); j += 2
        elif d.isdigit():
            m = re.match(r'\d{1,3}', s[k+1:]); buf.append(int(m.group(0)) & 255); j = k + 1 + len(m.group(0))
        elif d == 'z':
            while j < n and s[j] in ' \t\r\n\f\v': j += 1
        elif d == 'u':
            e = s.index('}', j); cp = int(s[j+1:e], 16); buf += chr(cp).encode('utf-8', 'surrogatepass'); j = e + 1
        elif d == '\r':
            buf.append(10)
            if j < n and s[j] == '\n': j += 1
        else:
            buf.append(_ESC.get(d, ord(d)))
def tokenize(s, keep_pos=True):
    if isinstance(s, (bytes, bytearray)): s = s.decode('latin1')
    out = []; i = 0; n = len(s); m = _main.match
    while i < n:
        mo = m(s, i)
        if not mo: raise ValueError('bad char %r at %d' % (s[i], i))
        g = mo.lastgroup
        if g in ('ws', 'c'): i = mo.end(); continue
        if g in ('lc', 'lq'):
            e = s.index(']' + mo.group('lq') + ']', mo.end()); i = e + len(mo.group('lq')) + 2; continue
        if g in ('ls', 'sq'):
            eq = mo.group('sq'); e = s.index(']' + eq + ']', mo.end()); body = s[mo.end():e]
            if body.startswith('\r\n'): body = body[2:]
            elif body.startswith('\n') or body.startswith('\r'): body = body[1:]
            out.append(('str', body.encode('latin1'), i)); i = e + len(eq) + 2; continue
        if g == 'q':
            v, j = _read_quoted(s, mo.end(), mo.group('q')); out.append(('str', v, i)); i = j; continue
        if g == 'name':
            w = mo.group(0); out.append(('kw' if w in KW else 'name', w, i)); i = mo.end(); continue
        if g == 'num': out.append(('num', mo.group(0), i)); i = mo.end(); continue
        out.append(('op', mo.group(0), i)); i = mo.end()
    return out
def numval(w):
    w = w.replace('_', '')
    if w[:2].lower() == '0x': return int(w, 16)
    if w[:2].lower() == '0b': return int(w[2:], 2)
    if re.fullmatch(r'\d+', w): return int(w)
    v = float(w); return v
def lua_str(b):
    """Render bytes as a Lua string literal."""
    out = ['"']
    for c in b:
        if c == 34: out.append('\\"')
        elif c == 92: out.append('\\\\')
        elif c == 10: out.append('\\n')
        elif c == 13: out.append('\\r')
        elif c == 9: out.append('\\t')
        elif 32 <= c < 127: out.append(chr(c))
        else: out.append('\\%03d' % c)
    out.append('"'); return ''.join(out)
