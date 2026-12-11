"""Análisis y generación del inventario de familias C-01 a C-13 de Circuitos.

Uso::

    PYTHONPATH=src python tests/circuits_inventario_familias_logica.py --write
    PYTHONPATH=src python tests/circuits_inventario_familias_logica.py --check

Lee las viñetas de ``docs/labs/COVERAGE_CATALOG.md`` §4, las cruza con
``circuits_inventario_familias_datos.INVENTARIO`` y con la matriz trazable
(``circuits_matriz_logica``), y escribe
``docs/labs/CIRCUITS_INVENTARIO_FAMILIAS.md``.

Qué establece y qué no:

* que cada viñeta está clasificada y que sus referencias existen (ítem ``CI-*``
  de la matriz o símbolo comprobado por AST) y alguna prueba las nombra;
* **no** establece que la viñeta esté completa ni que el resultado sea
  correcto, ni que las pruebas pasen (no ejecuta ninguna);
* la columna «Indicio regla 11» solo dice si algún fichero de la auditoría
  de la regla 11 (``CIRCUITS_REGLA11_AUDITORIA.md``) nombra un símbolo de la
  viñeta. Esos ficheros mezclan apartados que coinciden, parciales, no
  soportados y discrepancias, así que el indicio **no** dice que el motor
  resuelva un ejercicio oficial de esa viñeta.
"""

from __future__ import annotations

import re
import sys
from collections import Counter, OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import circuits_matriz_logica as ML  # noqa: E402
from circuits_inventario_familias_datos import INVENTARIO  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
CATALOGO = RAIZ / "docs" / "labs" / "COVERAGE_CATALOG.md"
REGLA11 = RAIZ / "docs" / "labs" / "CIRCUITS_REGLA11_AUDITORIA.md"
DESTINO = RAIZ / "docs" / "labs" / "CIRCUITS_INVENTARIO_FAMILIAS.md"
ID_CI = re.compile(r"^" + ML.ID + r"$")
ESTADOS = ("ENLAZADO", "ENLAZADO_CON_LIMITE", "PARCIAL", "SIN_PRUEBA", "SIN_ENLACE")


def vinetas_del_catalogo() -> "OrderedDict[str, tuple[str, list[str]]]":
    """``{familia: (título, [viñetas])}`` de las familias C-xx del §4."""
    texto = CATALOGO.read_text(encoding="utf-8")
    ini = texto.index("\n# 4. CIRCUITS_LAB")
    fin = texto.index("\n# 5. ", ini)
    out: "OrderedDict[str, tuple[str, list[str]]]" = OrderedDict()
    actual = None
    for linea in texto[ini:fin].splitlines():
        m = re.match(r"^## (C-\d{2}) (.+)$", linea)
        if m:
            actual = m.group(1)
            out[actual] = (m.group(2).strip(), [])
            continue
        if actual and linea.startswith("- "):
            out[actual][1].append(linea[2:].strip().rstrip(";.").strip())
    return out


def ficheros_regla11() -> set:
    return set(re.findall(r"^\| `(test_[^`]+\.py)` \|", REGLA11.read_text(encoding="utf-8"), re.M))


def _simbolo(s: str):
    """Comprueba un símbolo directo; devuelve (pruebas, error)."""
    try:
        pref, resto = s.split(".", 1)
        modulo, nombre = resto.split(":")
        if pref not in ML.PREFIJOS:
            raise ValueError(pref)
    except ValueError:
        return [], f"referencia mal formada {s!r}"
    ruta = ML._ruta(pref, modulo)
    if not ruta.exists():
        return [], f"el módulo de {s!r} no existe ({ruta.relative_to(RAIZ)})"
    if nombre not in ML._publicos(ruta):
        return [], f"{s!r} no es una función o clase de nivel superior"
    return ML.pruebas_de(pref, modulo, nombre), None


def analiza() -> dict:
    catalogo = vinetas_del_catalogo()
    matriz = {f["id"]: f for f in ML.analiza()["filas"]}
    r11 = ficheros_regla11()
    errores, filas = [], []
    for fam in set(catalogo) - set(INVENTARIO):
        errores.append(f"{fam}: familia del catálogo sin inventario")
    for fam in set(INVENTARIO) - set(catalogo):
        errores.append(f"{fam}: familia inventariada que ya no está en el catálogo")
    for fam, (titulo, vinetas) in catalogo.items():
        datos = INVENTARIO.get(fam, {})
        for v in vinetas:
            if v not in datos:
                errores.append(f"{fam}: viñeta del catálogo sin clasificar: {v!r}")
        for v in datos:
            if v not in vinetas:
                errores.append(f"{fam}: viñeta clasificada que no está en el catálogo: {v!r}")
        for v in vinetas:
            if v not in datos:
                continue
            refs, parcial, nota = datos[v]
            pruebas, limites, sin_prueba, simbolos = set(), [], False, []
            for r in refs:
                if ID_CI.match(r):
                    fila = matriz.get(r)
                    if fila is None:
                        errores.append(f"{fam} {v!r}: {r} no está en la matriz trazable")
                        continue
                    if fila["estado"] != "ENLAZADO":
                        sin_prueba = True
                    pruebas.update(fila["pruebas"])
                    simbolos.extend(fila["simbolos"])
                    if fila["limite"]:
                        limites.append(f"{r}: {fila['limite']}")
                else:
                    pr, err = _simbolo(r)
                    if err:
                        errores.append(f"{fam} {v!r}: {err}")
                        continue
                    if not pr:
                        sin_prueba = True
                    pruebas.update(pr)
                    simbolos.append(r)
            if parcial and not nota:
                errores.append(f"{fam} {v!r}: parcial sin motivo")
            if not refs and not nota:
                errores.append(f"{fam} {v!r}: SIN_ENLACE sin motivo")
            if not refs:
                estado = "SIN_ENLACE"
            elif sin_prueba:
                estado = "SIN_PRUEBA"
            elif parcial:
                estado = "PARCIAL"
            elif limites:
                estado = "ENLAZADO_CON_LIMITE"
            else:
                estado = "ENLAZADO"
            filas.append({"familia": fam, "titulo_familia": titulo, "vineta": v,
                          "refs": list(refs), "simbolos": list(dict.fromkeys(simbolos)), "estado": estado, "nota": nota,
                          "limites": limites, "pruebas": sorted(pruebas),
                          "regla11": sorted(pruebas & r11)})
    return {"filas": filas, "errores": errores, "familias": catalogo}


def _celda(t: str) -> str:
    return t.replace("|", "\\|").replace("\n", " ")


def _lista(xs: list, n: int = 3) -> str:
    if not xs:
        return "—"
    cab = "<br>".join(f"`{x}`" for x in xs[:n])
    return cab + (f"<br>(+{len(xs) - n})" if len(xs) > n else "")


def renderiza(res: dict) -> str:
    filas = res["filas"]
    c = Counter(f["estado"] for f in filas)
    con_r11 = sum(1 for f in filas if f["regla11"])
    o = [
        "# Inventario de las familias de Circuitos (C-01 a C-13)",
        "",
        "> **Generado** por `tests/circuits_inventario_familias_logica.py --write` a partir de "
        "`tests/circuits_inventario_familias_datos.py`, de `COVERAGE_CATALOG.md` §4 y de la matriz "
        "trazable (`CIRCUITS_MATRIX.md`). No se edita a mano: la puerta "
        "`tests/test_circuits_inventario_familias.py` falla si no coincide.",
        "",
        "## Qué es y qué no es",
        "",
        "* Cruza **cada viñeta** de las familias C-01 a C-13 del catálogo maestro con los ítems `CI-*` "
        "de la matriz trazable o con símbolos de código comprobados por AST, y con los ficheros de prueba "
        "que los nombran. Es el inventario ítem a ítem que pide el §2 del catálogo.",
        "* **No** prueba que una viñeta esté completa ni que su resultado sea correcto. Tampoco que las "
        "pruebas pasen: este generador no ejecuta ninguna. El resultado de las suites va en los gates.",
        "* El mapeo viñeta → referencias se hizo a mano (2026-12-08) leyendo títulos y módulos; es revisable.",
        "* «Indicio regla 11» solo indica que un fichero de `CIRCUITS_REGLA11_AUDITORIA.md` nombra un "
        "símbolo de la viñeta. Esos ficheros mezclan apartados que coinciden, parciales, no soportados y "
        "discrepancias: el indicio **no** dice que el motor resuelva un ejercicio oficial de esa viñeta. "
        "Los recuentos por apartado están en `CIRCUITS_VALIDACION_OFICIAL.md` y "
        "`ci9_ejercicios_reales/INFORME_CONSOLIDADO.md`.",
        "* Ninguna viñeta ni familia queda CERTIFICADA por este inventario.",
        "",
        "## Estados",
        "",
        "| Estado | Significado |",
        "|---|---|",
        "| `ENLAZADO` | referencias existentes, nombradas por al menos una prueba, sin límite declarado |",
        "| `ENLAZADO_CON_LIMITE` | como el anterior, pero algún ítem `CI-*` enlazado declara un límite en la matriz |",
        "| `PARCIAL` | las referencias cubren solo una parte de la viñeta (motivo en la nota) |",
        "| `SIN_PRUEBA` | alguna referencia existe pero ninguna prueba la nombra |",
        "| `SIN_ENLACE` | no se ha identificado código que la implemente (motivo en la nota) |",
        "",
        "## Recuento",
        "",
        "| Concepto | Viñetas |",
        "|---|---|",
        f"| En alcance (viñetas de C-01 a C-13) | {len(filas)} |",
    ]
    for e in ESTADOS:
        o.append(f"| `{e}` | {c.get(e, 0)} |")
    o += [f"| Con indicio regla 11 (ver arriba) | {con_r11} |",
          "| Excluidas | 0 |",
          "",
          "### Por familia",
          "",
          "| Familia | Viñetas | " + " | ".join(f"`{e}`" for e in ESTADOS) + " | Indicio regla 11 |",
          "|---|---|" + "---|" * len(ESTADOS) + "---|"]
    for fam, (titulo, _) in res["familias"].items():
        ff = [f for f in filas if f["familia"] == fam]
        cf = Counter(f["estado"] for f in ff)
        o.append(f"| {fam} {titulo} | {len(ff)} | "
                 + " | ".join(str(cf.get(e, 0)) for e in ESTADOS)
                 + f" | {sum(1 for f in ff if f['regla11'])} |")
    for fam, (titulo, _) in res["familias"].items():
        o += ["", f"## {fam} {titulo}", "",
              "| Viñeta | Referencias | Estado | Nota / límite | Pruebas (ficheros) | Indicio regla 11 |",
              "|---|---|---|---|---|---|"]
        for f in (f for f in filas if f["familia"] == fam):
            nota = "<br>".join(_celda(x) for x in ([f["nota"]] if f["nota"] else []) + f["limites"]) or "—"
            o.append(f"| {_celda(f['vineta'])} | {_lista(f['refs'], 6)} | {f['estado']} | {nota} | "
                     f"{_lista(f['pruebas'])} | {_lista(f['regla11'], 2)} |")
    o += ["", "## Lo que este inventario no establece", "",
          "* Que las pruebas enlazadas pasen hoy: la última suite completa de Circuitos se detuvo al 37 % "
          "el 2026-12-07 (`_cierre_2026-12-07/README.md`).",
          "* Que las viñetas `ENLAZADO` cubran todos sus casos, dominios y casos límite (§2 del catálogo, "
          "puntos 4 a 24): la pasada automática de `CIRCUITS_INVENTARIO_CONTRATO.md` mide solo los puntos "
          "11-14, 16 y 19-24 por indicios; el resto exige revisar cada operación.",
          "* Que exista validación con soluciones oficiales por viñeta.",
          "* Que la CI de GitHub pase: no se ha ejecutado.", ""]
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
            print("CIRCUITS_INVENTARIO_FAMILIAS.md no está al día; ejecuta --write")
            return 1
        print("al día")
        return 0
    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
