"""Interpret a bounded subset of Python. No eval, exec, imports or host access."""
import ast
import operator

LAB=[
 ("Return the strings in words in reverse order.", "words", [(['a','b'],['b','a']),([],[]),(['y','z','x'],['x','z','y'])], "Try a slice with a negative step."),
 ("Return the even integers in nums, preserving their order.", "nums", [([1,2,4],[2,4]),([],[]),([-4,0,3],[-4,0])], "Try a list comprehension with a modulo condition."),
 ("Return the number of distinct values in nums.", "nums", [([1,1,2],2),([],0),([0,3,3,-1],3)], "A set removes repeated values.")
]
OPS={ast.Mod:operator.mod,ast.Add:operator.add,ast.Sub:operator.sub,
     ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Gt:operator.gt,ast.Lt:operator.lt}
FUN={'len':len,'set':set,'sorted':sorted,'sum':sum,'list':list,'reversed':reversed}

def interpret(n,env):
    if n is None: return None
    if isinstance(n,ast.Constant) and type(n.value) in (int,str): return n.value
    if isinstance(n,ast.Name): return env[n.id]
    if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub): return -interpret(n.operand,env)
    if isinstance(n,ast.Subscript): return interpret(n.value,env)[interpret(n.slice,env)]
    if isinstance(n,ast.Slice): return slice(*(interpret(x,env) for x in (n.lower,n.upper,n.step)))
    if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and len(n.args)==1 and not n.keywords:
        return FUN[n.func.id](interpret(n.args[0],env))
    if isinstance(n,ast.BinOp):
        a,b=interpret(n.left,env),interpret(n.right,env)
        if type(a) is int and type(b) is int: return OPS[type(n.op)](a,b)
    if isinstance(n,ast.Compare) and len(n.ops)==1:
        return OPS[type(n.ops[0])](interpret(n.left,env),interpret(n.comparators[0],env))
    if isinstance(n,ast.ListComp) and len(n.generators)==1:
        g=n.generators[0]
        result=[]
        for value in interpret(g.iter,env):
            scope={**env,g.target.id:value}
            if all(interpret(cond,scope) for cond in g.ifs): result.append(interpret(n.elt,scope))
        return result
    raise ValueError

def run_python(code,i):
    _,arg,cases,_=LAB[i]
    try:
        tree=ast.parse(code.strip())
        if len(tree.body)!=1: raise ValueError
        stmt=tree.body[0]
        if isinstance(stmt,ast.FunctionDef):
            if stmt.name!='solve' or len(stmt.body)!=1 or not isinstance(stmt.body[0],ast.Return) or stmt.args.args[0].arg!=arg:
                raise ValueError
            stmt=stmt.body[0]
        if not isinstance(stmt,(ast.Expr,ast.Return)): raise ValueError
        nodes=list(ast.walk(tree))
        if len(nodes)>80 or sum(isinstance(x,ast.ListComp) for x in nodes)>1: raise ValueError
        results=[interpret(stmt.value,{arg:x}) for x,y in cases]
        count=sum(type(r)==type(y) and r==y for r,(_,y) in zip(results,cases))
        return round(count*100/len(cases)),f'{count}/3 tests passed. Example: {cases[0][0]} → {results[0]!r} (expected {cases[0][1]})'[:350]
    except Exception:
        return 0,'Check your syntax. Use one return expression with the supported operations.'
