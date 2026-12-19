import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tok import tokenize, numval

BINPRI = {'or': (1, 1), 'and': (2, 2),
          '<': (3, 3), '>': (3, 3), '<=': (3, 3), '>=': (3, 3), '~=': (3, 3), '==': (3, 3),
          '..': (9, 8), '+': (10, 10), '-': (10, 10),
          '*': (11, 11), '/': (11, 11), '//': (11, 11), '%': (11, 11),
          '^': (14, 13)}
UNPRI = 12


class P:
    def __init__(self, toks):
        self.t = toks
        self.i = 0

    def peek(self, o=0):
        j = self.i + o
        return self.t[j] if j < len(self.t) else ('eof', None)

    def nxt(self):
        tk = self.peek(); self.i += 1; return tk

    def check(self, k, v=None):
        tk = self.peek()
        return tk[0] == k and (v is None or tk[1] == v)

    def isop(self, v):
        tk = self.peek(); return tk[0] == 'op' and tk[1] == v

    def iskw(self, v):
        tk = self.peek(); return tk[0] == 'kw' and tk[1] == v

    def expect(self, k, v=None):
        tk = self.nxt()
        if tk[0] != k or (v is not None and tk[1] != v):
            raise SyntaxError('expected %s %s got %r at tok %d' % (k, v, tk, self.i - 1))
        return tk

    def name(self):
        tk = self.nxt()
        if tk[0] == 'name' or (tk[0] == 'kw' and tk[1] == 'continue'):
            return tk[1]
        raise SyntaxError('expected name got %r at %d' % (tk, self.i - 1))

    def block_end(self):
        tk = self.peek()
        return tk[0] == 'eof' or (tk[0] == 'kw' and tk[1] in ('end', 'else', 'elseif', 'until'))

    def block(self):
        stats = []
        while not self.block_end():
            if self.isop(';'):
                self.nxt(); continue
            if self.iskw('return'):
                self.nxt()
                if self.block_end() or self.isop(';'):
                    e = []
                else:
                    e = self.exprlist()
                if self.isop(';'): self.nxt()
                stats.append(('Return', e))
                break
            stats.append(self.statement())
        return stats

    def statement(self):
        tk = self.peek()
        if tk[0] == 'kw':
            v = tk[1]
            if v == 'if':
                self.nxt(); conds = []
                c = self.expr(); self.expect('kw', 'then'); b = self.block(); conds.append((c, b))
                els = None
                while True:
                    if self.iskw('elseif'):
                        self.nxt(); c = self.expr(); self.expect('kw', 'then'); b = self.block(); conds.append((c, b))
                    elif self.iskw('else'):
                        self.nxt(); els = self.block(); self.expect('kw', 'end'); break
                    else:
                        self.expect('kw', 'end'); break
                return ('If', conds, els)
            if v == 'while':
                self.nxt(); c = self.expr(); self.expect('kw', 'do'); b = self.block(); self.expect('kw', 'end')
                return ('While', c, b)
            if v == 'do':
                self.nxt(); b = self.block(); self.expect('kw', 'end'); return ('Do', b)
            if v == 'for':
                self.nxt(); n1 = self.name()
                if self.isop('='):
                    self.nxt(); a = self.expr(); self.expect('op', ','); b = self.expr(); c = None
                    if self.isop(','): self.nxt(); c = self.expr()
                    self.expect('kw', 'do'); body = self.block(); self.expect('kw', 'end')
                    return ('NumFor', n1, a, b, c, body)
                names = [n1]
                while self.isop(','): self.nxt(); names.append(self.name())
                self.expect('kw', 'in'); el = self.exprlist(); self.expect('kw', 'do'); body = self.block(); self.expect('kw', 'end')
                return ('GenFor', names, el, body)
            if v == 'repeat':
                self.nxt(); b = self.block(); self.expect('kw', 'until'); c = self.expr(); return ('Repeat', b, c)
            if v == 'function':
                self.nxt(); n = self.name(); target = ('Name', n); method = False
                while self.isop('.'):
                    self.nxt(); k = self.name(); target = ('Index', target, ('Const', k.encode()))
                if self.isop(':'):
                    self.nxt(); k = self.name(); target = ('Index', target, ('Const', k.encode())); method = True
                f = self.funcbody(method)
                return ('Assign', [target], [f])
            if v == 'local':
                self.nxt()
                if self.iskw('function'):
                    self.nxt(); n = self.name(); f = self.funcbody(False); return ('LocalFunction', n, f)
                names = [self.name()]
                while self.isop(','): self.nxt(); names.append(self.name())
                exprs = []
                if self.isop('='): self.nxt(); exprs = self.exprlist()
                return ('Local', names, exprs)
            if v == 'break':
                self.nxt(); return ('Break',)
            if v == 'continue':
                # contextual
                nt = self.peek(1)
                if not (nt[0] == 'op' and nt[1] in ('=', '(', '.', '[', ':', ',', '+=', '-=')):
                    self.nxt(); return ('Continue',)
        e = self.suffixedexpr()
        if self.isop('=') or self.isop(','):
            targets = [e]
            while self.isop(','): self.nxt(); targets.append(self.suffixedexpr())
            self.expect('op', '='); exprs = self.exprlist()
            return ('Assign', targets, exprs)
        tk = self.peek()
        if tk[0] == 'op' and tk[1] in ('+=', '-=', '*=', '/=', '%=', '^=', '..=', '//='):
            self.nxt(); r = self.expr(); return ('Compound', tk[1][:-1], e, r)
        if e[0] not in ('Call', 'Method'):
            raise SyntaxError('bad statement at %d: %r' % (self.i, e))
        return ('ExprStat', e)

    def funcbody(self, method):
        self.expect('op', '(')
        params = ['self'] if method else []
        vararg = False
        if not self.isop(')'):
            while True:
                if self.isop('...'):
                    self.nxt(); vararg = True; break
                params.append(self.name())
                if self.isop(','): self.nxt(); continue
                break
        self.expect('op', ')')
        b = self.block(); self.expect('kw', 'end')
        return ('Function', params, vararg, b)

    def exprlist(self):
        l = [self.expr()]
        while self.isop(','): self.nxt(); l.append(self.expr())
        return l

    def primaryexpr(self):
        tk = self.peek()
        if tk[0] == 'name' or (tk[0] == 'kw' and tk[1] == 'continue'):
            self.nxt(); return ('Name', tk[1])
        if self.isop('('):
            self.nxt(); e = self.expr(); self.expect('op', ')'); return ('Paren', e)
        raise SyntaxError('unexpected %r at %d' % (tk, self.i))

    def suffixedexpr(self):
        e = self.primaryexpr()
        while True:
            tk = self.peek()
            if tk[0] == 'op':
                if tk[1] == '.':
                    self.nxt(); k = self.name(); e = ('Index', e, ('Const', k.encode())); continue
                if tk[1] == '[':
                    self.nxt(); k = self.expr(); self.expect('op', ']'); e = ('Index', e, k); continue
                if tk[1] == ':':
                    self.nxt(); k = self.name(); args = self.callargs(); e = ('Method', e, k.encode(), args); continue
                if tk[1] in ('(', '{'):
                    e = ('Call', e, self.callargs()); continue
            if tk[0] == 'str':
                e = ('Call', e, self.callargs()); continue
            return e

    def callargs(self):
        tk = self.peek()
        if tk[0] == 'str':
            self.nxt(); return [('Const', tk[1])]
        if self.isop('{'):
            return [self.table()]
        self.expect('op', '(')
        if self.isop(')'):
            self.nxt(); return []
        l = self.exprlist(); self.expect('op', ')'); return l

    def table(self):
        self.expect('op', '{')
        arr = []; hashp = []; items = []
        while not self.isop('}'):
            if self.isop('['):
                self.nxt(); k = self.expr(); self.expect('op', ']'); self.expect('op', '='); v = self.expr()
                items.append(('kv', k, v))
            elif (self.peek()[0] == 'name') and self.peek(1) == ('op', '='):
                k = self.name(); self.nxt(); v = self.expr(); items.append(('kv', ('Const', k.encode()), v))
            else:
                items.append(('pos', self.expr()))
            if self.isop(',') or self.isop(';'):
                self.nxt(); continue
            break
        self.expect('op', '}')
        return ('Table', items)

    def simpleexpr(self):
        tk = self.peek()
        if tk[0] == 'num':
            self.nxt(); return ('Const', numval(tk[1]))
        if tk[0] == 'str':
            self.nxt(); return ('Const', tk[1])
        if tk[0] == 'kw':
            if tk[1] == 'nil': self.nxt(); return ('Const', None)
            if tk[1] == 'true': self.nxt(); return ('Const', True)
            if tk[1] == 'false': self.nxt(); return ('Const', False)
            if tk[1] == 'function': self.nxt(); return self.funcbody(False)
            if tk[1] == 'if':
                self.nxt(); conds = []
                c = self.expr(); self.expect('kw', 'then'); v = self.expr(); conds.append((c, v))
                while self.iskw('elseif'):
                    self.nxt(); c = self.expr(); self.expect('kw', 'then'); v = self.expr(); conds.append((c, v))
                self.expect('kw', 'else'); els = self.expr()
                return ('IfExpr', conds, els)
        if self.isop('...'):
            self.nxt(); return ('Vararg',)
        if self.isop('{'):
            return self.table()
        return self.suffixedexpr()

    def expr(self, limit=0):
        tk = self.peek()
        if (tk[0] == 'kw' and tk[1] == 'not') or (tk[0] == 'op' and tk[1] in ('-', '#')):
            self.nxt(); e = self.expr(UNPRI); left = ('Unop', tk[1], e)
        else:
            left = self.simpleexpr()
        while True:
            tk = self.peek()
            op = tk[1] if tk[0] in ('op', 'kw') else None
            if op in BINPRI and BINPRI[op][0] > limit:
                self.nxt(); r = self.expr(BINPRI[op][1]); left = ('Binop', op, left, r)
            else:
                break
        return left


def parse(src):
    p = P(tokenize(src))
    b = p.block()
    if p.peek()[0] != 'eof':
        raise SyntaxError('trailing at %d %r' % (p.i, p.peek()))
    return b


if __name__ == '__main__':
    import time
    t = time.time()
    ast = parse(open(sys.argv[1]).read())
    print('ok', len(ast), time.time() - t)
