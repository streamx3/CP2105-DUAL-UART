import re
TOK=re.compile(r'\s*(\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+)', re.S)
class Q(str):
    """quoted string atom"""
def parse(s):
    pos=0; stack=[[]]
    for m in TOK.finditer(s):
        t=m.group(1)
        if t=='(':
            stack.append([])
        elif t==')':
            x=stack.pop(); stack[-1].append(x)
        elif t.startswith('"'):
            stack[-1].append(Q(t[1:-1].replace('\\"','"').replace('\\\\','\\')))
        else:
            stack[-1].append(t)
    return stack[0][0]
def q(s): return Q(s)
def fmt_atom(a):
    if isinstance(a,Q): return '"'+a.replace('\\','\\\\').replace('"','\\"')+'"'
    if isinstance(a,float):
        s=('%.4f'%a).rstrip('0').rstrip('.')
        return s if s not in ('-0','') else '0'
    return str(a)
def dump(e,ind=0):
    if not isinstance(e,list): return fmt_atom(e)
    # short lists on one line
    if all(not isinstance(x,list) for x in e) and len(e)<=8:
        return '('+' '.join(fmt_atom(x) for x in e)+')'
    out='('+fmt_atom(e[0])
    rest=e[1:]
    i=0
    # keep leading atoms on same line
    while i<len(rest) and not isinstance(rest[i],list):
        out+=' '+fmt_atom(rest[i]); i+=1
    for x in rest[i:]:
        out+='\n'+'\t'*(ind+1)+dump(x,ind+1)
    out+='\n'+'\t'*ind+')'
    return out
def find(e,key):
    return [x for x in e if isinstance(x,list) and x and x[0]==key]
def find1(e,key):
    r=find(e,key); return r[0] if r else None
def walk(e):
    yield e
    for x in e:
        if isinstance(x,list):
            yield from walk(x)
