"""Pasada automática del contrato del §2 sobre las viñetas de Circuitos.

Uso::

    PYTHONPATH=src python tests/circuits_inventario_contrato_logica.py --write
    PYTHONPATH=src python tests/circuits_inventario_contrato_logica.py --check

Para cada viñeta del inventario (``circuits_inventario_familias_logica``) mira el
código de sus símbolos y sus pruebas y responde, **por indicios sintácticos**,
los puntos del contrato común (``COVERAGE_CATALOG.md`` §2) que se pueden medir
así. Los demás quedan ``NO_REVISADO``: exigen leer cada operación.

Cada indicio es una heurística declarada (ver ``CRITERIOS``). Un «sí» dice que el
patrón aparece, no que el punto se cumpla bien; un «no» dice que no se ha
encontrado, no que falte (puede estar con otro nombre). Nada de esto certifica.
"""

from __future__ import annotations

import ast
import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_inventario_familias_logica as IL  # noqa: E402
import circuits_matriz_logica as ML  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "docs" / "labs" / "CIRCUITS_INVENTARIO_CONTRATO.md"
INTEGRACION = (RAIZ / "src" / "academic_core" / "ui", RAIZ / "src" / "academic_core" / "application")
DOCS_EXCLUIDOS = {"CIRCUITS_INVENTARIO_FAMILIAS.md", "CIRCUITS_INVENTARIO_CONTRATO.md", "CIRCUITS_MATRIX.md"}

PAT_PASOS = re.compile(r"\b(traza|Traza|StepLog|Trace|pasos|anade|steps|explain)\b")
PAT_VERIF = re.compile(r"(sello|Sello|segundo_camino|segundo camino|_por_mna|verifica|Seal|VERIFIED|contrast|oraculo)")
PAT_FALLO = re.compile(r"(Error\(|UNSUPPORTED|no_soportado|NoSoportado|rechaz|no soportad)")
PAT_GENERATIVO = re.compile(r"(\brandom\b|Random\(|semilla|\bseed\b|itertools\.product|hypothesis)")

# punto del §2 -> (título, cómo se mide o por qué no se mide)
CRITERIOS: "OrderedDict[int, tuple[str, str]]" = OrderedDict([
    (4, ("casos normales", "NO_REVISADO: exige leer las pruebas de cada operación")),
    (5, ("casos límite y degenerados", "NO_REVISADO: exige leer las pruebas de cada operación")),
    (6, ("dominio/restricciones", "NO_REVISADO: exige leer cada operación")),
    (7, ("hipótesis", "NO_REVISADO: exige leer cada operación")),
    (8, ("métodos disponibles", "NO_REVISADO")),
    (9, ("selección del método", "NO_REVISADO")),
    (10, ("transformaciones", "NO_REVISADO")),
    (11, ("resultado exacto", "aritmética del código: `Fraction` (exacta) o `Decimal`, en la función o en su módulo")),
    (12, ("fallback y error", "la función contiene `raise` o un patrón de rechazo (`Error(`, `UNSUPPORTED`, «rechaz», «no soportad»); si solo aparece en el módulo, «módulo»")),
    (13, ("trazabilidad de pasos", "la función nombra `traza`/`Traza`/`StepLog`/`Trace`/`pasos`/`anade`/`steps`/`explain`; si solo el módulo, «módulo»")),
    (14, ("verificación independiente", "la función nombra un sello, un segundo camino, `_por_mna`, `verifica`, contraste u oráculo; si solo el módulo, «módulo». No evalúa si el segundo camino es de verdad independiente")),
    (15, ("representación gráfica", "NO_REVISADO")),
    (16, ("calculadora", "algún símbolo es una calculadora `calc_*`")),
    (17, ("tipos de ejercicio", "NO_REVISADO")),
    (18, ("errores típicos del estudiante", "NO_REVISADO")),
    (19, ("tests unitarios", "al menos un fichero de prueba nombra el símbolo (del inventario)")),
    (20, ("tests de propiedades/generativos", "alguna de esas pruebas usa `random`, semilla, `itertools.product` o `hypothesis`")),
    (21, ("integración", "el nombre del símbolo (o de su módulo, para `metodo_*`) aparece en `ui/` o `application/`")),
    (22, ("documentación", "el nombre aparece en algún `docs/labs/CIRCUITS_*.md` (sin contar los inventarios ni la matriz)")),
    (23, ("CI", "no: la CI de GitHub no se ha ejecutado para ninguna fase de Circuitos")),
    (24, ("estado", "el del inventario de familias")),
])
MEDIDOS = (11, 12, 13, 14, 16, 19, 20, 21, 22, 23, 24)
RANGO = {"sí": 2, "módulo": 1, "tubería": 1, "no": 0}
SOLVER = ML.BASE / "circuits" / "solver.py"


def _por_tuberia(simbolo: str, patron: re.Pattern, raise_cuenta: bool = False) -> bool:
    """Los métodos de CI-1 (``metodo_*``, ``selector``) no se verifican ni rechazan
    por sí mismos: lo hace la tubería ``solver.resolver_dc``, que los llama. Se
    cuenta solo si ``solver.py`` contiene de verdad el patrón."""
    modulo = simbolo.split(".", 1)[1].split(":")[0].split(".")[-1]
    if not (simbolo.startswith("c.") and (modulo.startswith("metodo_") or modulo == "selector")):
        return False
    texto = SOLVER.read_text(encoding="utf-8")
    return bool(patron.search(texto)) or (raise_cuenta and "raise " in texto)

_cache_fuente: dict = {}
_cache_corpus: dict = {}


def _fuente(simbolo: str):
    """(texto de la función, texto del módulo, nodo) o None."""
    if simbolo in _cache_fuente:
        return _cache_fuente[simbolo]
    pref, resto = simbolo.split(".", 1)
    modulo, nombre = resto.split(":")
    ruta = ML._ruta(pref, modulo)
    texto = ruta.read_text(encoding="utf-8", errors="ignore")
    arbol = ast.parse(texto)
    nodo = next((n for n in arbol.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == nombre), None)
    out = None if nodo is None else (ast.get_source_segment(texto, nodo) or "", texto, nodo)
    _cache_fuente[simbolo] = out
    return out


def _nivel(simbolo: str, patron: re.Pattern, raise_cuenta: bool = False) -> str:
    f = _fuente(simbolo)
    if f is None:
        return "no"
    fn, mod, nodo = f
    if patron.search(fn) or (raise_cuenta and any(isinstance(n, ast.Raise) for n in ast.walk(nodo))):
        return "sí"
    if patron.search(mod) or (raise_cuenta and "raise " in mod):
        return "módulo"
    if _por_tuberia(simbolo, patron, raise_cuenta):
        return "tubería"
    return "no"


def _exacto(simbolo: str) -> str:
    f = _fuente(simbolo)
    if f is None:
        return "no"
    fn, mod, _ = f
    if "Fraction" in fn or "Fraction" in mod:
        return "Fraction"
    if "Decimal" in fn or "Decimal" in mod:
        return "Decimal"
    return "no"


def _corpus(clave: str) -> str:
    if clave not in _cache_corpus:
        if clave == "integracion":
            partes = [p.read_text(encoding="utf-8", errors="ignore")
                      for d in INTEGRACION for p in sorted(d.rglob("*.py"))]
        else:
            partes = [p.read_text(encoding="utf-8", errors="ignore")
                      for p in sorted((RAIZ / "docs" / "labs").glob("CIRCUITS_*.md"))
                      if p.name not in DOCS_EXCLUIDOS]
        _cache_corpus[clave] = "\n".join(partes)
    return _cache_corpus[clave]


def _nombre_buscable(simbolo: str) -> str:
    modulo, nombre = simbolo.split(".", 1)[1].split(":")
    ultimo = modulo.split(".")[-1]
    return ultimo if ultimo.startswith("metodo_") or nombre in {"ejecuta", "elige"} else nombre


def _aparece(simbolo: str, clave: str) -> bool:
    return re.search(r"\b" + re.escape(_nombre_buscable(simbolo)) + r"\b", _corpus(clave)) is not None


def _mejor(valores) -> str:
    valores = list(valores)
    return max(valores, key=lambda v: RANGO[v]) if valores else "no"


def analiza() -> dict:
    inv = IL.analiza()
    filas = []
    for f in inv["filas"]:
        sim = f["simbolos"]
        textos_pruebas = [ML._tests().get(t, "") for t in f["pruebas"]]
        exactos = {_exacto(s) for s in sim}
        punto = {
            11: "Fraction" if "Fraction" in exactos else ("Decimal" if "Decimal" in exactos else "no"),
            12: _mejor(_nivel(s, PAT_FALLO, raise_cuenta=True) for s in sim),
            13: _mejor(_nivel(s, PAT_PASOS) for s in sim),
            14: _mejor(_nivel(s, PAT_VERIF) for s in sim),
            16: "sí" if any(s.split(":")[1].startswith("calc_") for s in sim) else "no",
            19: "sí" if f["pruebas"] else "no",
            20: "sí" if any(PAT_GENERATIVO.search(t) for t in textos_pruebas) else "no",
            21: "sí" if any(_aparece(s, "integracion") for s in sim) else "no",
            22: "sí" if any(_aparece(s, "docs") for s in sim) else "no",
            23: "no",
            24: f["estado"],
        }
        if not sim:
            for k in (11, 12, 13, 14, 16, 19, 20, 21, 22):
                punto[k] = "—"
        filas.append({**f, "punto": punto})
    return {"filas": filas, "errores": inv["errores"], "familias": inv["familias"]}


def renderiza(res: dict) -> str:
    filas = res["filas"]
    con_sim = [f for f in filas if f["simbolos"]]
    o = [
        "# Contrato del §2 sobre las viñetas de Circuitos (pasada automática)",
        "",
        "> **Generado** por `tests/circuits_inventario_contrato_logica.py --write` a partir de "
        "`CIRCUITS_INVENTARIO_FAMILIAS.md` (sus símbolos y pruebas). No se edita a mano: la puerta "
        "`tests/test_circuits_inventario_contrato.py` falla si no coincide.",
        "",
        "## Qué es y qué no es",
        "",
        "* Responde por **indicios sintácticos** los puntos del contrato común de `COVERAGE_CATALOG.md` §2 "
        "que se pueden medir mirando el código y las pruebas. Los demás quedan **NO_REVISADO**.",
        "* «sí» = el patrón aparece en la función; «módulo» = solo en su módulo; «tubería» = método de CI-1 "
        "(`metodo_*`, `selector`) que verifica y rechaza la tubería `solver.resolver_dc` que lo llama; «no» = no "
        "se ha encontrado (puede existir con otro nombre o en quien llama a la función); «—» = la viñeta no tiene "
        "símbolos (`SIN_ENLACE`).",
        "* Un «sí» **no** dice que el punto se cumpla bien: que una función nombre un sello no prueba que "
        "su segundo camino sea independiente, ni que una prueba con semilla sea una prueba de propiedades.",
        "* No ejecuta ninguna prueba. Ninguna viñeta queda CERTIFICADA.",
        "",
        "## Criterios",
        "",
        "| Punto §2 | Título | Cómo se mide |",
        "|---|---|---|",
    ]
    for k, (t, c) in CRITERIOS.items():
        o.append(f"| {k} | {t} | {c} |")
    o += ["", "## Recuento (viñetas con símbolos: " + str(len(con_sim)) + f" de {len(filas)})", "",
          "| Punto §2 | sí | módulo / tubería | no |", "|---|---|---|---|"]
    for k in (12, 13, 14):
        c = Counter(f["punto"][k] for f in con_sim)
        o.append(f"| {k} {CRITERIOS[k][0]} | {c.get('sí', 0)} | {c.get('módulo', 0)} / {c.get('tubería', 0)} | {c.get('no', 0)} |")
    c11 = Counter(f["punto"][11] for f in con_sim)
    o.append(f"| 11 {CRITERIOS[11][0]} | Fraction {c11.get('Fraction', 0)} · Decimal {c11.get('Decimal', 0)} | — | {c11.get('no', 0)} |")
    for k in (16, 19, 20, 21, 22, 23):
        c = Counter(f["punto"][k] for f in con_sim)
        o.append(f"| {k} {CRITERIOS[k][0]} | {c.get('sí', 0)} | — | {c.get('no', 0)} |")
    no_rev = [k for k in CRITERIOS if k not in MEDIDOS]
    o += ["", f"Puntos NO_REVISADO en todas las viñetas: {', '.join(str(k) for k in no_rev)} "
          f"({len(no_rev)} de 21; {len(no_rev) * len(filas)} casillas).", ""]
    cab = " | ".join(str(k) for k in MEDIDOS)
    for fam, (titulo, _) in res["familias"].items():
        o += ["", f"## {fam} {titulo}", "", f"| Viñeta | {cab} |", "|---|" + "---|" * len(MEDIDOS)]
        for f in (x for x in filas if x["familia"] == fam):
            o.append(f"| {IL._celda(f['vineta'])} | " + " | ".join(str(f["punto"][k]) for k in MEDIDOS) + " |")
    o += ["", "## Lo que esta pasada no establece", "",
          "* Los puntos 4–10, 15, 17 y 18 de ninguna viñeta: exigen leer cada operación.",
          "* Que un «sí» sea correcto: son coincidencias de patrón, no revisiones.",
          "* Que las pruebas pasen: no se ejecuta ninguna.", ""]
    return "\n".join(o)


def main(argv: list) -> int:
    res = analiza()
    if res["errores"]:
        print("\n".join(res["errores"]))
        return 2
    texto = renderiza(res)
    if "--write" in argv:
        DESTINO.write_text(texto, encoding="utf-8")
        print("escrito", DESTINO.relative_to(RAIZ))
        return 0
    if "--check" in argv:
        actual = DESTINO.read_text(encoding="utf-8") if DESTINO.exists() else ""
        if actual != texto:
            print("CIRCUITS_INVENTARIO_CONTRATO.md no está al día; ejecuta --write")
            return 1
        print("al día")
        return 0
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
