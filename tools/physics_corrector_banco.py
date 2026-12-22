# SPDX-License-Identifier: MIT
"""Mide el corrector metiendo errores a propósito en las respuestas de las operaciones de Física.

Uso: ``PYTHONPATH=src python tools/physics_corrector_banco.py [--ejemplos]``. Las respuestas correctas
salen del propio motor: mide la lectura y el diagnóstico, no que el motor calcule bien.
"""
import re, copy, ast, math, random, collections, sys
from academic_core.domain.circuits.physics import correccion_escrita as C, corrector_procedimiento as P, simbolos_nombres as S
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.muestras import MUESTRAS as M
from academic_core.domain.circuits.physics.evaluacion_expresiones import evaluar
from academic_core.domain.circuits.physics.unidades import parse_unidad
OK=(ast.Name,ast.Constant,ast.BinOp,ast.UnaryOp,ast.Call,ast.Load,ast.operator,ast.unaryop,ast.Attribute)
def escribible(a):
    return all(isinstance(n,OK) for n in ast.walk(a)) and all(isinstance(n.func,(ast.Name,ast.Attribute)) and ast.unparse(n.func).rsplit('.',1)[-1] in ("sqrt","sin","cos","tan","asin","acos","atan","exp","log","log10","radians","abs") for n in ast.walk(a) if isinstance(n,ast.Call))
def texto(n):
    if isinstance(n,ast.Name): return n.id
    if isinstance(n,ast.Attribute): return "pi" if n.attr=="pi" else n.attr
    if isinstance(n,ast.Constant): return f"{n.value:.10g}"
    if isinstance(n,ast.UnaryOp): return "-("+texto(n.operand)+")"
    if isinstance(n,ast.BinOp):
        op={ast.Add:"+",ast.Sub:"-",ast.Mult:"*",ast.Div:"/",ast.Pow:"^"}[type(n.op)]
        return f"({texto(n.left)}){op}({texto(n.right)})"
    f=ast.unparse(n.func).rsplit('.',1)[-1]
    return f"{'ln' if f=='log' else f}({', '.join(texto(a) for a in n.args)})"
def casos(op):
    e=copy.deepcopy(M[op]); res=calcular({"operacion":op,"entrada":copy.deepcopy(e)}); ref=P._referencia(op,e)
    pl={f[:-3] for f in C.plantilla_texto(op,copy.deepcopy(M[op])).splitlines()}
    for p in ref:
        nom=S.texto(p["nombre"].split("#")[0])
        if nom not in pl: continue
        v=p["valor"]; amb={**p["ambito"],**{k:x for k,x in p["antes"].items() if k.isidentifier()}}
        # unidad del resultado que coincide
        u=next((res.unidades[k] for k,x in sorted(res.valores.items(), key=lambda kv: kv[0]!=nom.replace(" ","_")) if k in res.unidades and isinstance(x,float) and math.isclose(x,v,rel_tol=1e-9)),"")
        if u and parse_unidad(u) and re.fullmatch(r"(m|s|J|V|N|Pa|W|A|C|T|F|H|Hz)(/[a-zA-Z]+(\^\d)?)*",u):
            yield "unidad_con_prefijo(bien)",f"{nom} = {v/1000:.10g} k{u}",None,"bien"
            yield "unidad_equivocada",f"{nom} = {v:.10g} {'K' if u!='K' else 'J'}",None,"mal"
        yield "correcto",f"{nom} = {v:.10g}",None,"bien"
        try: a=ast.parse(p["expresion"],mode="eval").body
        except SyntaxError: continue
        if not escribible(a): yield "no_escribible",f"{nom} = {v*1.37:.6g}",None,"mal"; continue
        vars_=[n.id for n in ast.walk(a) if isinstance(n,ast.Name) and isinstance(amb.get(n.id),(int,float)) and not S.es_constante(n.id)]
        vars_=sorted(set(vars_))
        yield "correcto_con_formula",f"{nom} = {texto(a)} = {v:.10g}",None,"bien"
        for var in vars_[:3]:
            for etiqueta,f in (("sin_convertir_x100",100),("sin_convertir_x0.001",0.001),("doble(diametro)",2),):
                try: w=float(evaluar(p["expresion"],{**amb,var:amb[var]*f}))
                except Exception: continue
                if math.isfinite(w) and not math.isclose(w,v,rel_tol=0.02): yield etiqueta,f"{nom} = {w:.6g}",var,"mal"
            try:
                w=float(evaluar(p["expresion"],{**amb,var:amb[var]**2}))
                if math.isfinite(w) and not math.isclose(w,v,rel_tol=0.02): yield "cuadrado_de_mas",f"{nom} = {w:.6g}",var,"mal"
            except Exception: pass
        # sustitución mal hecha: la fórmula bien, un número mal
        if vars_:
            var=vars_[0]; malo=amb[var]*3+1
            class Sus(ast.NodeTransformer):
                def __init__(s,vals): s.vals=vals
                def visit_Name(s,n): return ast.Constant(value=s.vals[n.id]) if n.id in s.vals else n
            vals={k:float(amb[k]) for k in {n.id for n in ast.walk(a) if isinstance(n,ast.Name)} if isinstance(amb.get(k),(int,float))}
            try:
                w=float(evaluar(p["expresion"],{**amb,var:malo}))
                if math.isfinite(w) and not math.isclose(w,v,rel_tol=0.02):
                    bad=texto(Sus({**vals,var:malo}).visit(copy.deepcopy(a)))
                    yield "mal_sustituido",f"{nom} = {texto(a)} = {bad} = {w:.6g}",var,"mal"
            except Exception: pass
def evalua(op,linea,var,esperado):
    li=C.corregir_texto(op,copy.deepcopy(M[op]),linea).lineas[0]
    if esperado=="bien": return "ok" if li.marca==C.BIEN else "FALSO_MAL"
    if li.marca==C.BIEN: return "se_le_pasa"
    if li.marca==C.SIN_EVALUAR: return "no_lee"
    if li.marca==C.ARRASTRE: return "arrastre"
    c=li.comentario
    if "no sé" in c: return "solo_marca"
    if var and (S.texto(var) in c or var in c): return "causa_con_variable"
    return "causa_otra"
tot=collections.defaultdict(collections.Counter); ej={}
ops=list(M)
for op in ops:
    try:
        for tipo,linea,var,esp in casos(op):
            if len(linea)>300: continue
            r=evalua(op,linea,var,esp); tot[tipo][r]+=1
            ej.setdefault((tipo,r),(op,linea[:120]))
    except Exception as x: tot["ROTO"][type(x).__name__]+=1; ej.setdefault(("ROTO",""),(op,str(x)[:200]))
for k,v in sorted(tot.items()): print(f"{k:28s}",dict(v))
if "--ejemplos" in sys.argv:
    for k,v in ej.items():
        if k[1] in ("FALSO_MAL","se_le_pasa","no_lee") or k[0]=="ROTO": print(k,v)
