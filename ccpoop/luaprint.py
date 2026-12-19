"""AST -> readable Luau source."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from luaparse import Node, BINPRI, UNPRI
from lualex import KW
_ident = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
def fmt_num(v):
    if isinstance(v, int): return str(v)
    if v != v: return '(0/0)'
    if v in (float('inf'), float('-inf')): return '(1/0)' if v > 0 else '(-1/0)'
    if v.is_integer() and abs(v) < 2**63: return str(int(v))
    r = repr(v); return r
def fmt_str(b):
    if isinstance(b, str): b = b.encode('latin1')
    try:
        s = b.decode('utf-8')
        printable = all((c >= ' ' and c != '\x7f') or c in '\n\t' for c in s)
    except UnicodeDecodeError: printable = False
    q = '"'
    if printable:
        out = s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\t', '\\t')
        return q + out + q
    out = []
    for c in b:
        if c == 34: out.append('\\"')
        elif c == 92: out.append('\\\\')
        elif c == 10: out.append('\\n')
        elif 32 <= c < 127: out.append(chr(c))
        else: out.append('\\x%02x' % c)
    return q + ''.join(out) + q
class Printer:
    def __init__(self, ind='    '): self.ind = ind; self.lines = []
    def emit(self, d, s):
        # a statement that starts with '(' would read as a call on the previous line: separate it
        if s.startswith('('): s = ';' + s
        self.lines.append(self.ind * d + s)
    def block(self, body, d):
        # Lua only allows `return` as the last statement of a block (a label after it is a syntax
        # error), so a return with more statements after it is written as `do return ... end`
        last = len(body) - 1
        while last >= 0 and body[last].k == 'Comment': last -= 1
        for i, s in enumerate(body):
            if s.k == 'Return' and i < last:
                self.emit(d, 'do'); self.stat(s, d + 1); self.emit(d, 'end')
            else: self.stat(s, d)
    def stat(self, s, d):
        k = s.k
        if k == 'Local':
            names = ', '.join(n + ('<%s>' % a if a else '') for n, a in zip(s[0], s[2])) if len(s.a) > 2 else ', '.join(s[0])
            if s[1]: self.emit_assign(d, 'local ' + names, s[1])
            else: self.emit(d, 'local ' + names)
        elif k == 'LocalFunc': self.funcdef(d, 'local function ' + s[0], s[1])
        elif k == 'FuncStmt':
            f = s[1]; nm = self.expr(s[0])
            if f[0] and f[0][0] == 'self' and f[3] and ':' in str(f[3]):
                f = Node('Func', f[0][1:], f[1], f[2], f[3]); nm = re.sub(r'\.(\w+)$', r':\1', nm)
            self.funcdef(d, 'function ' + nm, f)
        elif k == 'Assign': self.emit_assign(d, ', '.join(self.expr(t) for t in s[0]), s[1])
        elif k == 'CAssign': self.emit(d, '%s %s= %s' % (self.expr(s[1]), s[0], self.expr(s[2])))
        elif k == 'CallS': self.emit(d, self.expr(s[0]))
        elif k == 'Do': self.emit(d, 'do'); self.block(s[0], d + 1); self.emit(d, 'end')
        elif k == 'While': self.emit(d, 'while %s do' % self.expr(s[0])); self.block(s[1], d + 1); self.emit(d, 'end')
        elif k == 'Repeat': self.emit(d, 'repeat'); self.block(s[0], d + 1); self.emit(d, 'until %s' % self.expr(s[1]))
        elif k == 'If':
            for i, (c, b) in enumerate(s[0]):
                self.emit(d, ('if %s then' if i == 0 else 'elseif %s then') % self.expr(c)); self.block(b, d + 1)
            if s[1] is not None: self.emit(d, 'else'); self.block(s[1], d + 1)
            self.emit(d, 'end')
        elif k == 'NFor':
            rng = '%s, %s' % (self.expr(s[1]), self.expr(s[2])) + (', ' + self.expr(s[3]) if s[3] is not None else '')
            self.emit(d, 'for %s = %s do' % (s[0], rng)); self.block(s[4], d + 1); self.emit(d, 'end')
        elif k == 'GFor':
            self.emit(d, 'for %s in %s do' % (', '.join(s[0]), ', '.join(self.expr(e) for e in s[1]))); self.block(s[2], d + 1); self.emit(d, 'end')
        elif k == 'Return': self.emit(d, ('return ' + ', '.join(self.expr(e) for e in s[0])).rstrip())
        elif k == 'Break': self.emit(d, 'break')
        elif k == 'Continue': self.emit(d, 'continue')
        elif k == 'Comment': self.emit(d, '-- ' + s[0])
        elif k == 'Goto': self.emit(d, 'goto ' + s[0])
        elif k == 'Label': self.emit(d, '::%s::' % s[0])
        else: self.emit(d, '--[[ unknown stat %s ]]' % k)
    def emit_assign(self, d, lhs, exprs):
        # functions on the RHS get multi-line bodies
        if len(exprs) == 1 and exprs[0].k == 'Func':
            self.funcdef(d, lhs + ' = function', exprs[0], anon=True); return
        self.emit(d, lhs + ' = ' + ', '.join(self.expr(e, d) for e in exprs))
    def funcdef(self, d, head, f, anon=False):
        params = list(f[0]) + (['...'] if f[1] else [])
        self.emit(d, '%s(%s)' % (head, ', '.join(params)))
        self.block(f[2], d + 1); self.emit(d, 'end')
    def func_inline(self, f, d):
        sub = Printer(self.ind); sub.block(f[2], d + 1)
        params = list(f[0]) + (['...'] if f[1] else [])
        if not sub.lines: return 'function(%s) end' % ', '.join(params)
        return 'function(%s)\n%s\n%send' % (', '.join(params), '\n'.join(sub.lines), self.ind * d)
    def expr(self, e, d=0, pri=0):
        k = e.k
        if k == 'Nil': return 'nil'
        if k == 'True': return 'true'
        if k == 'False': return 'false'
        if k == 'Num':
            s = fmt_num(e[0]); return '(%s)' % s if s.startswith('-') and pri > 0 else s
        if k == 'Str': return fmt_str(e[0])
        if k == 'Vararg': return '...'
        if k == 'Func': return self.func_inline(e, d)
        if k == 'Name': return e[0]
        if k == 'Raw': return e[0]
        if k == 'Index':
            o = self.prefix(e[0], d); key = e[1]
            if key.k == 'Str' and isinstance(key[0], bytes) and _ident.match(key[0].decode('latin1')) and key[0].decode('latin1') not in KW:
                return '%s.%s' % (o, key[0].decode())
            return '%s[%s]' % (o, self.expr(key, d))
        if k == 'Call': return '%s(%s)' % (self.prefix(e[0], d), ', '.join(self.expr(a, d) for a in e[1]))
        if k == 'MCall': return '%s:%s(%s)' % (self.prefix(e[0], d), e[1], ', '.join(self.expr(a, d) for a in e[2]))
        if k == 'Paren': return '(%s)' % self.expr(e[0], d)
        if k == 'Bin':
            op = e[0]; lp, rp = BINPRI[op]
            s = '%s %s %s' % (self.expr(e[1], d, lp if op not in ('..', '^') else lp + 1), op, self.expr(e[2], d, rp if op in ('..', '^') else rp + 1))
            return '(%s)' % s if lp < pri else s
        if k == 'Un':
            op = e[0]; inner = self.expr(e[1], d, UNPRI)
            s = ('not ' if op == 'not' else op) + inner
            if op == '-' and inner.startswith('-'): s = '-(' + inner + ')'
            return '(%s)' % s if UNPRI < pri else s
        if k == 'Table':
            if not e[0]: return '{}'
            parts = []
            for it in e[0]:
                if it[0] == 'pos': parts.append(self.expr(it[1], d + 1))
                elif it[0] == 'named': parts.append('%s = %s' % (it[1], self.expr(it[2], d + 1)))
                else:
                    kx = it[1]
                    if kx.k == 'Str' and _ident.match(kx[0].decode('latin1')) and kx[0].decode('latin1') not in KW:
                        parts.append('%s = %s' % (kx[0].decode(), self.expr(it[2], d + 1)))
                    else: parts.append('[%s] = %s' % (self.expr(kx, d + 1), self.expr(it[2], d + 1)))
            one = '{' + ', '.join(parts) + '}'
            if len(one) < 100 and '\n' not in one: return one
            return '{\n' + ',\n'.join(self.ind * (d + 1) + p for p in parts) + '\n' + self.ind * d + '}'
        if k == 'IfE': return '(if %s then %s else %s)' % (self.expr(e[0], d), self.expr(e[1], d), self.expr(e[2], d))
        return '--[[%s]]' % k
    def prefix(self, e, d):
        s = self.expr(e, d)
        if e.k in ('Name', 'Index', 'Call', 'MCall', 'Paren', 'Raw'): return s
        return '(' + s + ')'
def to_source(body):
    p = Printer(); p.block(body, 0); return '\n'.join(p.lines) + '\n'
if __name__ == '__main__':
    from luaparse import parse
    sys.stdout.write(to_source(parse(open(sys.argv[1], 'rb').read())))
