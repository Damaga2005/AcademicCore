# SPDX-License-Identifier: MIT
"""Puerta de PhysicsLab. Cuenta lo que hay y falla cerrada.

    PYTHONPATH=src python tools/physics_cert_gate.py

No es una certificación externa: solo comprueba inventario, fórmulas, ejemplos, sellos y el
catálogo de validación con solución oficial. Sale con código 1 si algo de lo exigido falla.
"""

from __future__ import annotations

import ast
import collections
import pathlib
import sys

from academic_core.domain.circuits.physics import comprobaciones, formulas, segundo_camino, validacion_externa
from academic_core.domain.circuits.physics.bloques import BLOQUES_FISICA
from academic_core.domain.circuits.physics.calculadoras import OPERACIONES, calcular, normalizar_entradas
from academic_core.domain.circuits.physics.muestras import MUESTRAS

FISICA = pathlib.Path(__file__).resolve().parents[1] / "src/academic_core/domain/circuits/physics"
#: palabras que delatan una condición de verificación alrededor del sello
_PISTAS = ("isclose", "abs(", "verif", "residu", "disc", "camino", "check", "err", "cierre", "coincide", "ok")
#: ejemplos que hoy quedan en «solo numérico». La lista solo puede encoger: una operación nueva
#: necesita un segundo camino o figurar aquí a la vista.
SOLO_NUMERICO_DECLARADAS = frozenset("""
aberraciones_seidel_aplicacion actividad_optica balance_volumen_control calculadora_fisica_nuclear_i_particules
calculadora_polaritzacio_i_cascada_retardadors campo_cercano_lejano_dipolo contacto_metal_semiconductor
heterounion_bandas litografia_resolucion_dosis niveles_moleculares_dunham_completo numeros_adimensionales
niveles_moleculares_cuarto_orden niveles_moleculares_quinto_orden niveles_moleculares_sexto_orden
ona_plana_1d_harmonico_medi ona_plana_condicions_contorn_fase_i_polaritzacio ona_plana_direccio_arbitraria_i_retards
ona_plana_medi_permetivitat_i_potencia_ajustada radar_pulsat_abast_atenuacio_i_ambiguitat
reconstruccio_ona_restriccions_geometriches secciones_eficaces_235u_evaluadas
""".split())


def _alterar(x):
    if isinstance(x, bool):
        return not x
    if isinstance(x, str):
        return x + "?"
    if isinstance(x, list):
        return [_alterar(y) for y in x]
    if isinstance(x, dict):
        return {k: _alterar(v) for k, v in x.items()}
    return x * 1.07 if x else 1.0


def revisar_segundos_caminos(ops: set[str]) -> tuple[dict, list[str]]:
    """Cada segundo camino coincide en su ejemplo y rechaza todas sus magnitudes alteradas un 7 %."""
    fallos, magnitudes, alteradas_no_vistas = [], 0, []
    sobran = sorted(set(segundo_camino.SEGUNDOS) - ops)
    if sobran:
        fallos.append(f"segundos caminos de operaciones inexistentes: {sobran}")
    for op, (funcion, _, tol) in segundo_camino.SEGUNDOS.items():
        if op not in ops:
            continue
        try:
            entrada = normalizar_entradas(MUESTRAS[op])
            valores = calcular({"operacion": op, "entrada": MUESTRAS[op]}).valores
            esperados = funcion(entrada, valores)
            cuantas, malas = segundo_camino.discrepancias(op, entrada, valores)
        except Exception as exc:  # noqa: BLE001 - la puerta informa, no oculta
            fallos.append(f"segundo camino {op}: {exc!r}")
            continue
        magnitudes += cuantas
        if malas:
            fallos.append(f"segundo camino {op}: no cuadra {malas}")
        for clave, x in esperados.items():
            if segundo_camino.cuadra(_alterar(segundo_camino.leer(valores, clave)), x, tol):
                alteradas_no_vistas.append(f"{op}.{clave}")
    if alteradas_no_vistas:
        fallos.append(f"alteraciones que no se detectan: {alteradas_no_vistas[:5]}")
    return {"operaciones_con_segundo_camino": len(segundo_camino.SEGUNDOS),
            "magnitudes_recalculadas_en_ejemplos": magnitudes}, fallos


def sellos_incondicionales() -> list[tuple[str, str]]:
    """(fichero, método) de cada ``Seal(VERIFIED, …)`` que no está detrás de una comprobación."""
    salida = []
    for fichero in sorted(FISICA.glob("*.py")):
        if fichero.name == "segundo_camino.py":  # su sello lo revisa ``revisar_segundos_caminos``
            continue
        arbol = ast.parse(fichero.read_text(encoding="utf-8"))
        for fn in (n for n in arbol.body if isinstance(n, ast.FunctionDef)):
            padres = {h: p for p in ast.walk(fn) for h in ast.iter_child_nodes(p)}
            aborta = any(
                isinstance(x, ast.If) and any(isinstance(y, ast.Raise) for y in x.body)
                and any(k in ast.unparse(x.test).lower() for k in
                        ("isclose", "verif", "residu", "disc", "camino", "cierre", "coincide"))
                for x in ast.walk(fn))
            for c in ast.walk(fn):
                if not (isinstance(c, ast.Call) and getattr(c.func, "id", "") == "Seal" and len(c.args) > 1
                        and isinstance(c.args[0], ast.Name) and c.args[0].id == "VERIFIED"):
                    continue
                nodo, protegido = c, aborta
                while nodo in padres:
                    nodo = padres[nodo]
                    if isinstance(nodo, ast.If) and any(k in ast.unparse(nodo.test).lower() for k in _PISTAS):
                        protegido = True
                if not protegido:
                    metodo = c.args[1].value if isinstance(c.args[1], ast.Constant) else ast.unparse(c.args[1])
                    salida.append((fichero.name, metodo))
    return salida


def informe() -> tuple[dict, list[str]]:
    fallos: list[str] = []
    ops = set(OPERACIONES)
    en_menu = [op for _, lista in BLOQUES_FISICA for op in lista]
    for nombre, conjunto in (("menú", set(en_menu)), ("fórmulas", set(formulas.FORMULAS)),
                             ("ejemplos", set(MUESTRAS))):
        if conjunto != ops:
            fallos.append(f"{nombre}: faltan {sorted(ops - conjunto)[:5]}, sobran {sorted(conjunto - ops)[:5]}")
    sellos: collections.Counter = collections.Counter()
    sin_declarar = []
    for op, entrada in MUESTRAS.items():
        try:
            veredicto = calcular({"operacion": op, "entrada": entrada}).sello.verdict
            sellos[veredicto] += 1
            if veredicto == "solo_numerico" and op not in SOLO_NUMERICO_DECLARADAS:
                sin_declarar.append(op)
        except Exception as exc:  # noqa: BLE001 - la puerta informa, no oculta
            fallos.append(f"ejemplo {op}: {exc}")
    if sin_declarar:
        fallos.append(f"«solo numérico» sin declarar: {sorted(sin_declarar)}")
    segundos, mas = revisar_segundos_caminos(ops)
    fallos += mas
    if sellos["discrepa"]:
        fallos.append(f"{sellos['discrepa']} ejemplos discrepan")
    sueltos = sellos_incondicionales()
    cubiertos = (set(comprobaciones.COMPROBACIONES) | comprobaciones.SIN_SEGUNDO_CAMINO
                 | comprobaciones.REFORMULACIONES)
    huerfanos = sorted({m for _, m in sueltos} - cubiertos)
    if huerfanos:
        fallos.append(f"sellos «verificado» sin comprobación: {huerfanos}")
    externa = validacion_externa.ejecutar_validacion_externa()
    if externa["difieren"] or externa["sin_valor_o_error"]:
        fallos.append("la validación con soluciones oficiales no cuadra")
    cifras = {
        "operaciones": len(ops),
        "formulas": sum(len(f) for f in formulas.FORMULAS.values()),
        "ejemplos_ejecutados": sum(sellos.values()),
        "sellos_en_ejemplos": dict(sellos),
        **segundos,
        "metodos_con_comprobacion_propia": len(comprobaciones.COMPROBACIONES),
        "validacion_externa": {k: externa[k] for k in
                               ("en_alcance", "coinciden", "difieren", "sin_valor_o_error", "no_soportados")},
        "operaciones_sin_caso_oficial": len(
            ops - {f["operacion"] for f in externa["detalle"] if f["tipo"] == "oficial"}),
        "operaciones_sin_caso_externo": len(ops - {f["operacion"] for f in externa["detalle"]}),
    }
    return cifras, fallos


def main() -> int:
    cifras, fallos = informe()
    for clave, valor in cifras.items():
        print(f"{clave}: {valor}")
    for f in fallos:
        print("FALLO", f)
    print("PUERTA FÍSICA:", "FALLA" if fallos else "pasa (alcance: lo contado arriba)")
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
