import re,sys
KW={'and','break','do','else','elseif','end','false','for','function','if','in','local','nil','not','or','repeat','return','then','true','until','while','continue'}
OPS=['...','..=','//=','==','~=','<=','>=','//','..','+=','-=','*=','/=','%=','^=','::','->','+','-','*','/','%','^','#','<','>','=','(',')','{','}','[',']',';',':',',','.','&','|','~']
def tokenize(s):
    i=0;n=len(s);out=[]
    while i<n:
        c=s[i]
        if c in ' \t\r\n': i+=1;continue
        if s.startswith('--',i):
            m=re.match(r'--\[(=*)\[',s[i:])
            if m:
                e=s.find(']'+m.group(1)+']',i); i=e+len(m.group(1))+2
            else:
                e=s.find('\n',i); i=n if e<0 else e
            continue
        if c.isalpha() or c=='_':
            m=re.match(r'[A-Za-z_][A-Za-z0-9_]*',s[i:]); w=m.group(0)
            out.append(('kw' if w in KW else 'name',w)); i+=len(w); continue
        if c.isdigit() or (c=='.' and i+1<n and s[i+1].isdigit()):
            m=re.match(r'0[xX][0-9a-fA-F_]+|0[bB][01_]+|[0-9_]*\.?[0-9_]+(?:[eE][+-]?[0-9]+)?',s[i:])
            w=m.group(0); out.append(('num',w)); i+=len(w); continue
        if c in '"\'':
            j=i+1; buf=[]
            while s[j]!=c:
                if s[j]=='\\':
                    j+=1; d=s[j]
                    if d=='x': buf.append(int(s[j+1:j+3],16)); j+=3; continue
                    if d.isdigit():
                        m=re.match(r'\d{1,3}',s[j:]); buf.append(int(m.group(0))); j+=len(m.group(0)); continue
                    mp={'n':10,'t':9,'r':13,'a':7,'b':8,'f':12,'v':11,'\\':92,'"':34,"'":39,'\n':10}
                    if d=='z':
                        j+=1
                        while s[j] in ' \t\r\n': j+=1
                        continue
                    buf.append(mp[d]); j+=1; continue
                buf.extend(s[j].encode('latin1')); j+=1
            out.append(('str',bytes(buf))); i=j+1; continue
        if c=='[' and re.match(r'\[=*\[',s[i:]):
            m=re.match(r'\[(=*)\[',s[i:]); e=s.find(']'+m.group(1)+']',i)
            body=s[i+len(m.group(0)):e]
            if body.startswith('\n'): body=body[1:]
            out.append(('str',body.encode('latin1'))); i=e+len(m.group(1))+2; continue
        for o in OPS:
            if s.startswith(o,i): out.append(('op',o)); i+=len(o); break
        else: raise Exception('bad char %r at %d'%(c,i))
    return out
def numval(w):
    w=w.replace('_','')
    if w[:2].lower()=='0x': return int(w,16)
    if w[:2].lower()=='0b': return int(w[2:],2)
    v=float(w); return int(v) if v.is_integer() and '.' not in w and 'e' not in w.lower() else v
