"""Triaje por contenido de los ítems de la matriz de Circuitos sin indicio de oráculo por nombre.

Cribado AUTOMÁTICO, no una evaluación: busca, en las funciones de prueba que citan el símbolo
del ítem, referencias a herramientas externas (ngspice, mpmath, scipy, sympy, numpy.linalg),
palabras de oráculo y reimplementaciones en `math`/`np`. Su fiabilidad se midió a mano en una
muestra (docs/labs/CIRCUITS_ORACULOS_TRIAJE.md): sobreestima y subestima. No lo importa ningún
test ni la puerta de la matriz.

Uso: ``PYTHONPATH=src python tests/circuits_matriz_triaje.py [salida.json]``
"""
import ast, re, sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_matriz_logica as L
RAIZ = Path(__file__).resolve().parent
# señales de verificación independiente del código bajo prueba
FUERTE = {
  "ngspice": r"\bngspice\b|NgSpiceBackend",
  "mpmath": r"\bmpmath\b|\bmp\.(mpf|mpc|findroot|quad|odefun)",
  "scipy": r"\bscipy\b",
  "sympy": r"\bsympy\b",
  "numpy.linalg": r"np\.linalg|numpy\.linalg",
  "scipy-alias": r"\b(integrate|optimize|linalg|signal|special|interpolate)\.\w+|\bquad\(|solve_ivp|odeint|fsolve|brentq|expm\(|eigvals",
  "oraculo-declarado": r"or[aá]culo|independiente|segundo camino|segunda v[ií]a|contra ngspice",
}
DEBIL = {
  "exacto-Fraction/Decimal": r"\bFraction\(|\bDecimal\(",
  "forma-cerrada/a-mano": r"forma cerrada|a mano|f[oó]rmula|anal[ií]tic|cerrada",
  "reimplementacion-math/np": r"\bmath\.(exp|sqrt|log|cos|sin|tan|atan|pi)|\bnp\.(exp|sqrt|log|cos|sin|pi)|_float\(",
}
def funcs(path):
    src = path.read_text(encoding="utf-8")
    try: tree = ast.parse(src)
    except SyntaxError: return src, []
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
            out.append((n.name, ast.get_source_segment(src, n) or ""))
    return src, out
cache = {}
res = []
for f in L.analiza()["filas"]:
    if f["indicio_oraculo"]: continue
    nombres = [s.split(":")[1] for s in f["simbolos"]]
    fuertes, debiles, nfun = set(), set(), 0
    for fich in f["pruebas"]:
        if fich not in cache: cache[fich] = funcs(RAIZ / fich)
        src, fs = cache[fich]
        for nombre_f, seg in fs:
            if any(re.search(r"\b%s\b" % re.escape(n), seg) for n in nombres):
                nfun += 1
                for k, p in FUERTE.items():
                    if re.search(p, seg, re.I): fuertes.add(k)
                for k, p in DEBIL.items():
                    if re.search(p, seg, re.I): debiles.add(k)
    nivel = "A" if fuertes else ("B" if debiles else ("C" if nfun else "D"))
    res.append({"id": f["id"], "titulo": f["titulo"], "nfun": nfun, "nivel": nivel,
                "fuertes": sorted(fuertes), "debiles": sorted(debiles), "pruebas": f["pruebas"]})
if len(sys.argv) > 1:
    json.dump(res, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
from collections import Counter
print(len(res), Counter(r["nivel"] for r in res))
