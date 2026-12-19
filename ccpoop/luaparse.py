"""Recursive-descent Luau parser -> lightweight AST (class Node with .k kind and fields).
Covers Lua 5.1 + Luau: compound assignment, continue, if-expressions, attributes (@native), backtick strings
(no interpolation), simple type annotations are not supported (not used by the samples)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lualex import tokenize, numval
sys.setrecursionlimit(100000)

class Node:
    __slots__ = ('k', 'a', 'pos')
    def __init__(self, k, *a, pos=None):
        self.k = k; self.a = list(a); self.pos = pos
    def __getitem__(self, i): return self.a[i]
    def __setitem__(self, i, v): self.a[i] = v
    def __repr__(self): return 'N(%s %s)' % (self.k, ', '.join(repr(x) for x in self.a))

# Expression kinds: Nil, True, False, Num(v), Str(bytes), Vararg, Func(params, is_vararg, body, name),
#   Name(n), Index(obj, key), Call(f, args), MCall(obj, name, args), Bin(op, l, r), Un(op, e), Table(items),
#   Paren(e), IfE(cond, a, b)   table items: ('pos', e) | ('named', name, e) | ('key', k, e)
# Statement kinds: Local(names, exprs, attribs), LocalFunc(name, func), FuncStmt(target_expr, func),
#   Assign(targets, exprs), CAssign(op, target, expr), CallS(callexpr), Do(body), While(cond, body),
#   Repeat(body, cond), If(conds_bodies, else_body), NFor(var, start, stop, step, body), GFor(names, exprs, body),
#   Return(exprs), Break, Continue
BINPRI = {'or': (1, 1), 'and': (2, 2), '<': (3, 3), '>': (3, 3), '<=': (3, 3), '>=': (3, 3), '~=': (3, 3), '==': (3, 3),
          '..': (9, 8), '+': (10, 10), '-': (10, 10), '*': (11, 11), '/': (11, 11), '//': (11, 11), '%': (11, 11),
          '^': (14, 13)}
UNPRI = 12

class Parser:
    def __init__(self, src):
        self.t = tokenize(src); self.i = 0; self.n = len(self.t)
    def peek(self, o=0):
        j = self.i + o
        return self.t[j] if j < self.n else ('eof', None, -1)
    def check(self, v, kind=None):
        k, val, _ = self.peek()
        return val == v and (kind is None or k == kind) and k in ('op', 'kw')
    def accept(self, v):
        if self.check(v): self.i += 1; return True
        return False
    def expect(self, v):
        if not self.check(v):
            k, val, p = self.peek(); raise SyntaxError('expected %r got %r at %d' % (v, val, p))
        self.i += 1
    def name(self):
        k, v, p = self.peek()
        if k != 'name': raise SyntaxError('expected name got %r at %d' % (v, p))
        self.i += 1; return v
    # ---- blocks
    def skip_type(self):
        """Skip a simple Luau type annotation after ':' (T, a.T, T?, T<...>, {..}, (..)->.., A|B)."""
        if not self.check(':'): return
        self.i += 1
        while True:
            k, v, _ = self.peek()
            if v in ('{', '(', '['):
                close = {'{': '}', '(': ')', '[': ']'}[v]; depth = 0
                while True:
                    k2, v2, _ = self.peek(); self.i += 1
                    if v2 == v: depth += 1
                    elif v2 == close:
                        depth -= 1
                        if depth == 0: break
                    if k2 == 'eof': return
            elif k == 'name' or v == 'nil': self.i += 1
            else: return
            while True:
                k, v, _ = self.peek()
                if v == '.': self.i += 2
                elif v == '?': self.i += 1
                elif v == '<':
                    depth = 0
                    while True:
                        k2, v2, _ = self.peek(); self.i += 1
                        if v2 == '<': depth += 1
                        elif v2 == '>':
                            depth -= 1
                            if depth == 0: break
                        if k2 == 'eof': return
                else: break
            k, v, _ = self.peek()
            if v in ('|', '&'): self.i += 1; continue
            if v == '->': self.i += 1; continue
            return
    def block(self, ends):
        body = []
        while True:
            k, v, p = self.peek()
            if k == 'eof' or (k == 'kw' and v in ends): break
            if v == 'return' and k == 'kw':
                self.i += 1; exprs = []
                k2, v2, _ = self.peek()
                if not (k2 == 'eof' or (k2 == 'kw' and v2 in ends) or (k2 == 'op' and v2 == ';')):
                    exprs = self.exprlist()
                self.accept(';'); body.append(Node('Return', exprs, pos=p)); break
            s = self.statement()
            if s is not None: body.append(s)
        return body
    def statement(self):
        k, v, p = self.peek()
        if k == 'op':
            if v == ';': self.i += 1; return None
            if v == '@':   # attribute
                self.i += 1; self.name(); return None
        if k == 'kw':
            if v == 'local':
                self.i += 1
                if self.accept('function'):
                    nm = self.name(); f = self.funcbody(nm); return Node('LocalFunc', nm, f, pos=p)
                names = [self.name()]; attribs = [None]
                if self.check('<'):
                    self.i += 1; attribs[-1] = self.name(); self.expect('>')
                self.skip_type()
                while self.accept(','):
                    names.append(self.name()); attribs.append(None)
                    if self.check('<'): self.i += 1; attribs[-1] = self.name(); self.expect('>')
                    self.skip_type()
                exprs = self.exprlist() if self.accept('=') else []
                return Node('Local', names, exprs, attribs, pos=p)
            if v == 'function':
                self.i += 1; nm = self.name(); tgt = Node('Name', nm); full = nm; is_m = False
                while self.check('.') or self.check(':'):
                    m = self.peek()[1]; self.i += 1; fld = self.name(); full += m + fld
                    tgt = Node('Index', tgt, Node('Str', fld.encode())); 
                    if m == ':': is_m = True; break
                f = self.funcbody(full, method=is_m); return Node('FuncStmt', tgt, f, pos=p)
            if v == 'if':
                self.i += 1; arms = []
                c = self.expr(); self.expect('then'); b = self.block(('elseif', 'else', 'end')); arms.append((c, b))
                els = None
                while True:
                    if self.accept('elseif'):
                        c = self.expr(); self.expect('then'); b = self.block(('elseif', 'else', 'end')); arms.append((c, b))
                    elif self.accept('else'):
                        els = self.block(('end',)); self.expect('end'); break
                    else: self.expect('end'); break
                return Node('If', arms, els, pos=p)
            if v == 'while':
                self.i += 1; c = self.expr(); self.expect('do'); b = self.block(('end',)); self.expect('end')
                return Node('While', c, b, pos=p)
            if v == 'do':
                self.i += 1; b = self.block(('end',)); self.expect('end'); return Node('Do', b, pos=p)
            if v == 'repeat':
                self.i += 1; b = self.block(('until',)); self.expect('until'); c = self.expr()
                return Node('Repeat', b, c, pos=p)
            if v == 'for':
                self.i += 1; n1 = self.name()
                if self.accept('='):
                    a = self.expr(); self.expect(','); b = self.expr(); c = self.expr() if self.accept(',') else None
                    self.expect('do'); body = self.block(('end',)); self.expect('end')
                    return Node('NFor', n1, a, b, c, body, pos=p)
                names = [n1]
                while self.accept(','): names.append(self.name())
                self.expect('in'); ex = self.exprlist(); self.expect('do'); body = self.block(('end',)); self.expect('end')
                return Node('GFor', names, ex, body, pos=p)
            if v == 'break': self.i += 1; return Node('Break', pos=p)
        if k == 'op' and v == '::':   # Lua 5.2 label (only in our own emitted output)
            self.i += 1; nm = self.name(); self.expect('::'); return Node('Label', nm, pos=p)
        if k == 'name' and v == 'goto':
            k2, v2, _ = self.peek(1)
            if k2 == 'name':
                self.i += 2; return Node('Goto', v2, pos=p)
        if k == 'name' and v == 'continue':
            k2, v2, _ = self.peek(1)
            if not (k2 == 'op' and v2 in ('=', '(', '.', '[', ':', ',', '{')) and k2 != 'str':
                self.i += 1; return Node('Continue', pos=p)
        e = self.suffixedexp()
        if self.check('=') or self.check(','):
            tg = [e]
            while self.accept(','): tg.append(self.suffixedexp())
            self.expect('='); ex = self.exprlist(); return Node('Assign', tg, ex, pos=p)
        k2, v2, _ = self.peek()
        if k2 == 'op' and v2 in ('+=', '-=', '*=', '/=', '%=', '^=', '..=', '//='):
            self.i += 1; ex = self.expr(); return Node('CAssign', v2[:-1], e, ex, pos=p)
        if e.k not in ('Call', 'MCall'): raise SyntaxError('syntax error near %d' % p)
        return Node('CallS', e, pos=p)
    def funcbody(self, name=None, method=False):
        self.expect('('); params = ['self'] if method else []; va = False
        if not self.check(')'):
            while True:
                if self.accept('...'): va = True; break
                params.append(self.name())
                if not self.accept(','): break
        self.expect(')'); body = self.block(('end',)); self.expect('end')
        return Node('Func', params, va, body, name)
    def exprlist(self):
        l = [self.expr()]
        while self.accept(','): l.append(self.expr())
        return l
    def primaryexp(self):
        k, v, p = self.peek()
        if k == 'name': self.i += 1; return Node('Name', v, pos=p)
        if self.accept('('):
            e = self.expr(); self.expect(')'); return Node('Paren', e, pos=p)
        raise SyntaxError('unexpected %r at %d' % (v, p))
    def suffixedexp(self):
        e = self.primaryexp()
        while True:
            k, v, p = self.peek()
            if k == 'op' and v == '.':
                self.i += 1; e = Node('Index', e, Node('Str', self.name().encode()), pos=p)
            elif k == 'op' and v == '[':
                self.i += 1; key = self.expr(); self.expect(']'); e = Node('Index', e, key, pos=p)
            elif k == 'op' and v == ':':
                self.i += 1; m = self.name(); e = Node('MCall', e, m, self.callargs(), pos=p)
            elif (k == 'op' and v in ('(', '{')) or k == 'str':
                e = Node('Call', e, self.callargs(), pos=p)
            else: return e
    def callargs(self):
        k, v, p = self.peek()
        if k == 'str': self.i += 1; return [Node('Str', v)]
        if k == 'op' and v == '{': return [self.table()]
        self.expect('(')
        if self.accept(')'): return []
        a = self.exprlist(); self.expect(')'); return a
    def table(self):
        p = self.peek()[2]; self.expect('{'); items = []
        while not self.check('}'):
            if self.check('['):
                self.i += 1; kx = self.expr(); self.expect(']'); self.expect('='); items.append(('key', kx, self.expr()))
            elif self.peek()[0] == 'name' and self.peek(1)[1] == '=' and self.peek(1)[0] == 'op':
                nm = self.name(); self.i += 1; items.append(('named', nm, self.expr()))
            else: items.append(('pos', self.expr()))
            if not (self.accept(',') or self.accept(';')): break
        self.expect('}'); return Node('Table', items, pos=p)
    def simpleexp(self):
        k, v, p = self.peek()
        if k == 'num': self.i += 1; return Node('Num', numval(v), pos=p)
        if k == 'str': self.i += 1; return Node('Str', v, pos=p)
        if k == 'kw':
            if v == 'nil': self.i += 1; return Node('Nil', pos=p)
            if v == 'true': self.i += 1; return Node('True', pos=p)
            if v == 'false': self.i += 1; return Node('False', pos=p)
            if v == 'function': self.i += 1; return self.funcbody()
            if v == 'if':
                self.i += 1; c = self.expr(); self.expect('then'); a = self.expr()
                if self.accept('elseif'):
                    self.i -= 1; self.t[self.i] = ('kw', 'if', self.t[self.i][2]); b = self.simpleexp()
                else:
                    self.expect('else'); b = self.expr()
                return Node('IfE', c, a, b, pos=p)
        if k == 'op':
            if v == '...': self.i += 1; return Node('Vararg', pos=p)
            if v == '{': return self.table()
        return self.suffixedexp()
    def expr(self, limit=0):
        k, v, p = self.peek()
        if (k == 'kw' and v == 'not') or (k == 'op' and v in ('-', '#')):
            self.i += 1; e = Node('Un', v, self.expr(UNPRI), pos=p)
        else: e = self.simpleexp()
        while True:
            k, v, p = self.peek()
            if k in ('op', 'kw') and v in BINPRI and BINPRI[v][0] > limit:
                self.i += 1; r = self.expr(BINPRI[v][1]); e = Node('Bin', v, e, r, pos=p)
            else: return e
def parse(src):
    p = Parser(src); b = p.block(()); 
    if p.peek()[0] != 'eof': raise SyntaxError('trailing tokens at %d' % p.peek()[2])
    return b
