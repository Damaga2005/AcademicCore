"""Análisis y generación de la matriz trazable de Circuitos.

Uso::

    PYTHONPATH=src python tests/circuits_matriz_logica.py --write   # regenera el .md
    PYTHONPATH=src python tests/circuits_matriz_logica.py --check   # 0 si está al día

Qué hace (y qué no): lee los ítems ``CI-<FAM>-<n>`` del spec, comprueba por AST
que cada símbolo enlazado existe y conserva el enlace histórico a ficheros de prueba.
Además, ``analiza()`` devuelve evidencia AST suplementaria de invocaciones por módulo,
despacho CI-1 y aserciones presentes en la misma función de test. Esta evidencia no
prueba que la aserción corresponda a la llamada, que el oráculo sea independiente ni
que la prueba se haya ejecutado. El estado ``ENLAZADO`` sigue siendo solo un **enlace**.
"""

from __future__ import annotations

import ast
import re
import sys
from collections import Counter, OrderedDict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from circuits_matriz_datos import EXCLUIDOS, ITEMS, PREFIJOS, TITULOS_MANUALES  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
SPEC = RAIZ / "docs" / "labs" / "CIRCUITS_LAB.md"
DESTINO = RAIZ / "docs" / "labs" / "CIRCUITS_MATRIX.md"
BASE = RAIZ / "src" / "academic_core" / "domain" / "circuits"
ID = r"CI-(?:CCE|AC|DEV|AN|RF|PW|ME|CT)-\d{1,3}"
FAMILIAS = OrderedDict([
    ("CCE", "Circuitos y Componentes Electrónicos"), ("AC", "Análisis de Circuitos"),
    ("DEV", "Dispositivos"), ("AN", "Electrónica analógica"), ("RF", "Alta frecuencia"),
    ("PW", "Energía y tecnología"), ("ME", "Medida e incertidumbre"), ("CT", "Control"),
])
INDICIOS_ORACULO = ("oraculo", "ngspice", "verific", "auditoria", "canonic")
# Puertas que citan símbolos para comprobarlos: no son evidencia de que se prueben.
PROPIOS = {"test_circuits_matriz_trazable.py", "test_circuits_inventario_familias.py",
           "test_circuits_inventario_contrato.py"}


def _clave(i: str):
    _, fam, n = i.split("-")
    return (list(FAMILIAS).index(fam), int(n))


def items_del_spec() -> "OrderedDict[str, str]":
    """id -> título, en orden de familia y número; excluye ``EXCLUIDOS``."""
    lineas = SPEC.read_text(encoding="utf-8").splitlines()
    pats = [
        re.compile(r"\*\*(" + ID + r")\s*[·:.\-–—]\s*([^*]+?)\*\*"),
        re.compile(r"^\s*[-*]\s+\*\*(" + ID + r")\s*[—–-]\s*([^*]+?)\.?\*\*"),
        re.compile(r"^\|\s*\*{0,2}(" + ID + r")\*{0,2}\s*\|\s*([^|]+?)\s*\|"),
    ]
    titulos: dict = {}
    for linea in lineas:
        for p in pats:
            m = p.search(linea)
            if m and m.group(1) not in titulos:
                titulos[m.group(1)] = m.group(2).strip().rstrip(".")
    todos = set(re.findall(ID, "\n".join(lineas)))
    out = OrderedDict()
    for i in sorted(todos - set(EXCLUIDOS), key=_clave):
        out[i] = titulos.get(i) or TITULOS_MANUALES.get(i, "(sin título extraído)")
    return out


def _ruta(prefijo: str, modulo: str) -> Path:
    sub = PREFIJOS[prefijo]
    return (BASE / sub / (modulo + ".py")) if sub else (BASE / (modulo + ".py"))


def _publicos(ruta: Path) -> set:
    arbol = ast.parse(ruta.read_text(encoding="utf-8", errors="ignore"))
    return {n.name for n in arbol.body
            if isinstance(n, (ast.FunctionDef, ast.ClassDef))}


_cache_tests: dict = {}


def _tests() -> dict:
    if not _cache_tests:
        for p in sorted((RAIZ / "tests").glob("test_*.py")):
            if p.name not in PROPIOS:
                _cache_tests[p.name] = p.read_text(encoding="utf-8", errors="ignore")
    return _cache_tests


_cache_pruebas: dict = {}


def pruebas_de(prefijo: str, modulo: str, nombre: str) -> list:
    """Ficheros de prueba que mencionan el símbolo y nombran su módulo."""
    clave = (modulo, nombre)
    if clave not in _cache_pruebas:
        _cache_pruebas[clave] = _pruebas_de(modulo, nombre)
    paquete = PREFIJOS[prefijo]
    if nombre == modulo.split(".")[-1] and _homonimo_en_otro_paquete(prefijo, modulo):
        # símbolo homónimo de un módulo que se repite entre paquetes
        # (``control.margins:margins`` y ``rf/margins.py``): la palabra sola
        # también la contiene quien importa ``rf.margins``, así que se exige
        # el módulo cualificado por su paquete
        pq = re.compile(r"\b" + re.escape(paquete) + r"(\.|\s+import\s+)" + re.escape(modulo) + r"\b")
        return [f for f in _cache_pruebas[clave] if pq.search(_tests()[f])]
    return list(_cache_pruebas[clave])


def _homonimo_en_otro_paquete(prefijo: str, modulo: str) -> bool:
    return any(_ruta(otro, modulo).exists() for otro, sub in PREFIJOS.items()
               if otro != prefijo and sub and sub != PREFIJOS[prefijo] and not sub.startswith(".."))


def _pruebas_de(modulo: str, nombre: str) -> list:
    ultimo = modulo.split(".")[-1]
    pn = re.compile(r"\b" + re.escape(nombre) + r"\b")
    pm = re.compile(r"\b" + re.escape(ultimo) + r"\b")
    if ultimo.startswith("metodo_"):
        # Los métodos de CI-1 se invocan por nombre desde ``resolver_dc(metodo=...)``
        # y comparten los puntos de entrada ``ejecuta``/``aplicable``: basta que la
        # prueba importe el módulo (evidencia más débil, y así se declara).
        return [f for f, t in _tests().items() if ultimo in t and pm.search(t)]
    return [f for f, t in _tests().items()
            if nombre in t and ultimo in t and pn.search(t) and pm.search(t)]



def _contiene_llamada(texto: str, nombre: str) -> bool:
    """Detecta una llamada AST por nombre; no confunde comentarios ni cadenas."""
    try:
        arbol = ast.parse(texto)
    except SyntaxError:
        return False
    return any(
        isinstance(n, ast.Call) and (
            (isinstance(n.func, ast.Name) and n.func.id == nombre)
            or (isinstance(n.func, ast.Attribute) and n.func.attr == nombre)
        )
        for n in ast.walk(arbol)
    )


_METODOS_DC = {
    "metodo_mallas": "MALLAS",
    "metodo_millman": "MILLMAN",
    "metodo_mna": "MNA",
    "metodo_nodal": "NODAL",
    "metodo_reduccion": "SERIE_PARALELO",
    "metodo_superposicion": "SUPERPOSICION",
}


def _despacha_metodo(texto: str, nombre: str) -> bool:
    """Compatibilidad de pruebas sintéticas: reconoce despacho literal CI-1."""
    if nombre not in _METODOS_DC:
        return False
    try:
        arbol = ast.parse(texto)
    except SyntaxError:
        return False
    importado = any(
        isinstance(n, ast.ImportFrom)
        and any(alias.name == nombre or alias.asname == nombre for alias in n.names)
        for n in ast.walk(arbol)
    )
    if not importado:
        return False
    esperado = _METODOS_DC[nombre]
    return any(
        isinstance(n, ast.Call)
        and ((isinstance(n.func, ast.Name) and n.func.id == "resolver_dc")
             or (isinstance(n.func, ast.Attribute) and n.func.attr == "resolver_dc"))
        and any(kw.arg == "metodo" and isinstance(kw.value, ast.Constant)
                and kw.value.value == esperado for kw in n.keywords)
        for n in ast.walk(arbol)
    )


def _nombre_modulo(prefijo: str, modulo: str) -> str:
    ruta = _ruta(prefijo, modulo).resolve()
    for raiz in (RAIZ / "src", RAIZ):
        try:
            relativa = ruta.relative_to(raiz.resolve()).with_suffix("")
            return ".".join(relativa.parts)
        except ValueError:
            continue
    raise ValueError(f"No se puede resolver el módulo de {prefijo}.{modulo}")


def _dotted(nodo) -> str:
    if isinstance(nodo, ast.Name):
        return nodo.id
    if isinstance(nodo, ast.Attribute):
        base = _dotted(nodo.value)
        return f"{base}.{nodo.attr}" if base else nodo.attr
    return ""


@lru_cache(maxsize=8192)
def _evidencia_en_test(texto: str, modulo: str, nombre: str) -> list[dict]:
    """Busca invocaciones importadas del módulo y aserciones en la misma función test."""
    try:
        arbol = ast.parse(texto)
    except SyntaxError:
        return []
    padre, ultimo = modulo.rpartition(".")[0], modulo.rpartition(".")[2]
    importaciones_directas: set[str] = set()
    alias_modulo: set[str] = set()
    alias_solver: set[str] = set()
    resolver_directo: set[str] = set()
    metodo_importado = False
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.ImportFrom) and nodo.module:
            if nodo.module == modulo:
                for alias in nodo.names:
                    if alias.name == nombre:
                        importaciones_directas.add(alias.asname or alias.name)
            if nodo.module == padre:
                for alias in nodo.names:
                    if alias.name == ultimo:
                        alias_modulo.add(alias.asname or alias.name)
                    if alias.name in {nombre, ultimo}:
                        metodo_importado = True
                    if alias.name == "solver":
                        alias_solver.add(alias.asname or alias.name)
            if nodo.module == f"{padre}.solver":
                for alias in nodo.names:
                    if alias.name == "resolver_dc":
                        resolver_directo.add(alias.asname or alias.name)
        elif isinstance(nodo, ast.Import):
            for alias in nodo.names:
                if alias.name == modulo:
                    alias_modulo.add(alias.asname or alias.name)
                if alias.name == f"{padre}.solver":
                    alias_solver.add(alias.asname or alias.name)
    # CI-1 reexporta sus métodos en el paquete circuits y los despacha por literal.
    metodo = nombre in _METODOS_DC and metodo_importado
    esperado = _METODOS_DC.get(nombre)
    resultados = []
    for funcion in ast.walk(arbol):
        if not isinstance(funcion, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not funcion.name.startswith("test_"):
            continue
        llamadas = []
        for nodo in ast.walk(funcion):
            if not isinstance(nodo, ast.Call):
                continue
            objetivo = _dotted(nodo.func)
            directa = (
                (isinstance(nodo.func, ast.Name) and nodo.func.id in importaciones_directas)
                or any(objetivo == f"{alias}.{nombre}" for alias in alias_modulo)
                or objetivo == f"{modulo}.{nombre}"
            )
            resolver_llamada = (
                isinstance(nodo.func, ast.Name) and nodo.func.id in resolver_directo
            ) or (
                isinstance(nodo.func, ast.Attribute)
                and nodo.func.attr == "resolver_dc"
                and _dotted(nodo.func.value) in alias_solver
            ) or objetivo == f"{padre}.solver.resolver_dc"
            dispatch = metodo and resolver_llamada and any(
                kw.arg == "metodo" and isinstance(kw.value, ast.Constant)
                and kw.value.value == esperado for kw in nodo.keywords
            )
            if directa or dispatch:
                llamadas.append("dispatch" if dispatch else "directa")
        if llamadas:
            asercion = any(
                isinstance(n, ast.Assert)
                or (isinstance(n, ast.Call) and (
                    _dotted(n.func) == "pytest.raises"
                    or _dotted(n.func).endswith(".raises")
                ))
                for n in ast.walk(funcion)
            )
            resultados.append({
                "test": funcion.name,
                "invocacion": "dispatch" if "dispatch" in llamadas else "directa",
                "asercion_en_funcion": asercion,
            })
    return resultados


def evidencia_invocacion(prefijo: str, modulo: str, nombre: str) -> list[dict]:
    """Evidencia AST auxiliar por símbolo; no certifica corrección del oráculo."""
    nombre_mod = _nombre_modulo(prefijo, modulo)
    evidencias = []
    for fichero, texto in _tests().items():
        for hallazgo in _evidencia_en_test(texto, nombre_mod, nombre):
            evidencias.append({"fichero": fichero, **hallazgo})
    return evidencias


def pruebas_que_invocan(nombre: str) -> list:
    """Compatibilidad auxiliar de nombre; no se usa como estado de matriz."""
    return [
        fichero for fichero, texto in _tests().items()
        if _contiene_llamada(texto, nombre) or _despacha_metodo(texto, nombre)
    ]


def analiza() -> dict:
    """Clasifica cada ítem. Devuelve ``{'filas': [...], 'errores': [...]}``."""
    spec = items_del_spec()
    errores, filas = [], []
    for i in set(spec) - set(ITEMS):
        errores.append(f"{i}: ítem del spec sin clasificar en circuits_matriz_datos.ITEMS")
    for i in set(ITEMS) - set(spec):
        errores.append(f"{i}: clasificado pero ya no está en el spec (o está excluido)")
    for i, titulo in spec.items():
        if i not in ITEMS:
            continue
        simbolos, limite = ITEMS[i]
        existentes, ficheros, evidencia = [], [], []
        for s in simbolos:
            try:
                pref, resto = s.split(".", 1)
                modulo, nombre = resto.split(":")
                if pref not in PREFIJOS:
                    raise ValueError(pref)
            except ValueError:
                errores.append(f"{i}: símbolo mal formado {s!r}")
                continue
            ruta = _ruta(pref, modulo)
            if not ruta.exists():
                errores.append(f"{i}: el módulo de {s!r} no existe ({ruta.relative_to(RAIZ)})")
                continue
            if nombre not in _publicos(ruta):
                errores.append(f"{i}: {s!r} no es una función o clase de nivel superior")
                continue
            existentes.append(s)
            ficheros.extend(pruebas_de(pref, modulo, nombre))
            evidencia.extend(
                {"simbolo": s, **hallazgo}
                for hallazgo in evidencia_invocacion(pref, modulo, nombre)
            )
        ficheros = sorted(set(ficheros))
        evidencia = sorted(evidencia, key=lambda e: (e["simbolo"], e["fichero"], e["test"]))
        if not simbolos:
            estado = "SIN_ENLACE"
        elif not ficheros:
            estado = "SIN_PRUEBA"
        else:
            estado = "ENLAZADO"
        filas.append({"id": i, "titulo": titulo, "simbolos": existentes,
                      "pruebas": ficheros, "estado": estado, "limite": limite,
                      "evidencia_invocacion": evidencia,
                      "pruebas_invocadas": sorted({e["fichero"] for e in evidencia}),
                      "pruebas_con_asercion": sorted({e["fichero"] for e in evidencia
                                                       if e["asercion_en_funcion"]}),
                      "indicio_oraculo": [f for f in ficheros
                                          if any(k in f for k in INDICIOS_ORACULO)]})
    return {"filas": filas, "errores": errores}


def _celda(texto: str) -> str:
    return texto.replace("|", "\\|").replace("\n", " ")


def renderiza(res: dict) -> str:
    filas = res["filas"]
    por_estado = Counter(f["estado"] for f in filas)
    con_limite = sum(1 for f in filas if f["estado"] == "ENLAZADO" and f["limite"])
    con_indicio = sum(1 for f in filas if f["indicio_oraculo"])
    o = []
    o.append("# Matriz trazable de Circuitos: ítem del spec → símbolo → pruebas\n")
    o.append("> **Generado** por `tests/circuits_matriz_logica.py --write` a partir de "
             "`tests/circuits_matriz_datos.py` y del spec. No se edita a mano: la puerta "
             "`tests/test_circuits_matriz_trazable.py` falla si este fichero no coincide.\n")
    o.append("## Qué es y qué no es\n")
    o.append("* Es un **enlace verificable**: el ítem aparece en el spec, el símbolo enlazado "
             "existe en el código (comprobado por AST) y al menos un fichero de prueba lo "
             "menciona y nombra su módulo. Para los módulos `metodo_*` de CI-1 (puntos de entrada genéricos "
             "`ejecuta`/`aplicable`) basta que la prueba importe el módulo: evidencia más débil.")
    o.append("* **No** prueba que el ítem esté completo ni que el resultado sea correcto. "
             "Un símbolo puede cubrir solo una parte del ítem; eso va en la columna «Límite».")
    o.append("* `SIN_ENLACE` **no** significa «no implementado»: significa que no se ha "
             "identificado por nombre un símbolo que lo implemente. Puede existir bajo otro nombre.")
    o.append("* La columna «Indicio de oráculo» solo mira si el nombre del fichero de prueba "
             "sugiere un oráculo o verificación independiente (`oraculo`, `ngspice`, `verific`, "
             "`auditoria`, `canonic`). **No está evaluada ítem por ítem.**")
    o.append("* Los ids `CI-*` tienen varios significados en el spec (bloque, familia, tipo de "
             "catálogo; §22). Esta matriz usa solo los de familia `CI-CCE/AC/DEV/AN/RF/PW/ME/CT`.\n")
    o.append("## Recuento\n")
    o.append("| Concepto | Ítems |\n|---|---|")
    o.append(f"| En alcance (ítems con id en el spec) | {len(filas)} |")
    o.append(f"| `ENLAZADO` (símbolo existente y referenciado por pruebas) | {por_estado['ENLAZADO']} |")
    o.append(f"| · de ellos, con límite declarado | {con_limite} |")
    o.append(f"| `SIN_PRUEBA` (símbolo existente, ninguna prueba lo menciona) | {por_estado['SIN_PRUEBA']} |")
    o.append(f"| `SIN_ENLACE` (sin símbolo identificado) | {por_estado['SIN_ENLACE']} |")
    o.append(f"| Con indicio de oráculo por nombre de fichero | {con_indicio} |")
    o.append(f"| Excluidos del recuento | {len(EXCLUIDOS)} |")
    for k, v in EXCLUIDOS.items():
        o.append(f"|   · `{k}` | {_celda(v)} |")
    o.append("\nLos ítems no se pueden dar por «ejecutados y pasando» desde esta tabla: el "
             "resultado de las pruebas se anota en el CHANGELOG y en los gates, no aquí.\n")
    o.append("### Por familia\n")
    o.append("| Familia | Ítems | ENLAZADO | SIN_PRUEBA | SIN_ENLACE |\n|---|---|---|---|---|")
    for fam, nombre in FAMILIAS.items():
        sub = [f for f in filas if f["id"].split("-")[1] == fam]
        c = Counter(f["estado"] for f in sub)
        o.append(f"| {fam} · {nombre} | {len(sub)} | {c['ENLAZADO']} | {c['SIN_PRUEBA']} | {c['SIN_ENLACE']} |")
    for fam, nombre in FAMILIAS.items():
        o.append(f"\n## {fam} · {nombre}\n")
        o.append("| Ítem | Título | Símbolos | Pruebas (ficheros) | Estado | Límite / hueco | Indicio de oráculo |")
        o.append("|---|---|---|---|---|---|---|")
        for f in (x for x in filas if x["id"].split("-")[1] == fam):
            sim = "<br>".join(f"`{s}`" for s in f["simbolos"]) or "—"
            pru = "<br>".join(f"`{p}`" for p in f["pruebas"][:3])
            if len(f["pruebas"]) > 3:
                pru += f"<br>(+{len(f['pruebas']) - 3})"
            ind = "<br>".join(f"`{p}`" for p in f["indicio_oraculo"][:2]) or "no evaluado"
            o.append(f"| `{f['id']}` | {_celda(f['titulo'])} | {sim} | {pru or '—'} | "
                     f"{f['estado']} | {_celda(f['limite']) or '—'} | {ind} |")
    o.append("\n## Lo que esta matriz no establece\n")
    o.append("1. Que un ítem `ENLAZADO` esté completo: el enlace es por símbolo, no por alcance.")
    o.append("2. Que las pruebas citadas pasen: se citan, no se ejecutan aquí.")
    o.append("3. Que los símbolos de `SIN_ENLACE` no existan: solo que no se han identificado.")
    o.append("4. La corrección numérica de ningún ítem. Los contrastes y oráculos por fase están "
             "en los gates y matrices de fase (p. ej. `CIRCUITS_CI12_2_MATRIX.md`, "
             "`CIRCUITS_CI12_3_MATRIX.md`, `CIRCUITS_CI7_MATRIX.md`, `CIRCUITS_CI15_MATRIX.md`, "
             "`CIRCUITS_CI16_MATRIX.md`, gates CI-6, CI-9, CI-13 y CI-14); esta matriz no evalúa "
             "ese contraste ítem por ítem.")
    o.append("5. Las fases CI-10, CI-11 y CI-13 a CI-16 no tienen ítems propios en esta matriz salvo "
             "los que el spec numera por familia; su estado se sigue en §21.2.2 de `CIRCUITS_LAB.md` "
             "y en sus gates/matrices (`GATE-CIRCUITS-LAB-CI13-CIERRE.md`, CI-14 y CI-15 y "
             "`CIRCUITS_CI16_MATRIX.md`; CI-10 y CI-11 no tienen gate propio). **Su estado no está "
             "establecido aquí**: parte de su contenido existe en código y pruebas (RF, "
             "`parametros_s`, convertidores, magnéticos; `test_circuits_ci44_rf.py`, "
             "`test_circuits_ci38_convertidores.py`, `test_circuits_ci40_magneticos_tecnologia.py`) "
             "entregado bajo otras olas. Ninguna fase está certificada y la CI de GitHub no se ha "
             "ejecutado (revisión documental del 2026-12-16).\n")
    return "\n".join(o) + "\n"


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
            print("CIRCUITS_MATRIX.md no está al día; ejecuta --write")
            return 1
        print("al día")
        return 0
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
