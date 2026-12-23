# SPDX-License-Identifier: MIT
"""Catálogo por caso de los ejercicios oficiales de SignalsLab (ES-01..ES-178),
SIG-GAP-04 punto 1 y punto 5 (2026-12-20).

Uso (desde la raíz):  python tools/signals_es_catalogue.py [--write]

Cada identificador ES-NN recibe exactamente un estado:

* ``coincide``: toda prueba del caso es «cumple» en la auditoría de la regla 11
  (el motor resuelve desde el enunciado transcrito y coincide con la oficial);
* ``errata de la fuente (motor correcto)``: como «coincide», pero la solución oficial
  contiene una errata documentada en la prueba; se aserta el valor correcto y la
  discrepancia con la errata (punto 5: discrepancia de la fuente, no defecto del motor);
* ``discrepa (defecto del motor)``: alguna prueba del caso es «discrepancia»;
* ``parcial``: «cumple» en lo comprobado, pero alguna subpregunta con respuesta oficial
  no la produce el motor (``NO_SOPORTADAS`` de la auditoría);
* ``no soportado``: alguna prueba es «no soportado»;
* ``excluido``: fuera de la regla 11 con motivo (sin solución oficial utilizable);
* ``fuente inaccesible``: el enunciado o sus datos no están disponibles (audios privados).

Los estados salen de ``tools/signals_regla11_audit.py`` (``REVISADOS``, ``NO_SOPORTADAS``)
y de las tablas de este fichero para lo que no tiene prueba propia o vive en otro nombre.
Las pruebas se asignan a un caso por su nombre (``test_esNN...``).

Límites: un «coincide» valida solo ese ejercicio (reglas 1-2); el estado de errata
depende del análisis hecho en la prueba (no confirmado por los autores de la solución).
"""
from __future__ import annotations

import ast
import importlib.util
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "docs" / "labs" / "SIGNALS_ES_CASE_CATALOGUE.md"
N_CASOS = 178

ESTADOS = ("coincide", "errata de la fuente (motor correcto)", "discrepa (defecto del motor)", "parcial",
           "no soportado", "excluido", "fuente inaccesible")

#: casos cuya solución oficial tiene una errata documentada en la prueba (motor correcto)
ERRATAS_FUENTE: dict = {
    19: "apartado 6: peso ×2 de las rayas 390/410 Hz",
    35: "R_p1p2 del final 10-1-2020 ej. 2.2: una de las tres opciones oficiales con el signo mal",
    41: "apartado 7: errata aritmética de la solución",
    49: "«Fmin=0» y «H(Fmin)=0» escritos por errata",
    51: "b_k a la mitad (errata ×2)",
    81: "|H(F)|² con 10F en lugar de 20F",
    90: "valor impreso con errata (ver la prueba)",
    92: "f3dB impresa con errata ×10",
    102: "suma de 11 términos impresa con errata",
    111: "π·tanh(π) en lugar de π·coth(π)",
    114: "valores de los polos impresos con errata",
    157: "signo de la DFT incoherente con su definición",
}

#: casos resueltos por una prueba con otro nombre: id -> (fichero, prueba)
PRUEBA_EN_OTRO_CASO: dict = {
    35: ("test_signals_exam_tanda2.py", "test_es74_control_2023g10_pulsos_correlacion_continua"),
}

#: casos sin prueba propia: id -> (estado, motivo)
SIN_PRUEBA: dict = {
    33: ("fuente inaccesible", "P6: la recuperación del canal 2 exige los audios de la práctica (material del usuario, fuera del repositorio)"),
    37: ("excluido", "final 2022 ej. 3: §22 deja las frecuencias de los usuarios «a confirmar»; sin enunciado numérico completo"),
    40: ("fuente inaccesible", "P1: dm_serie.mp3 es privado y opcional; una senoide sintética no es el enunciado"),
}


def _audit():
    spec = importlib.util.spec_from_file_location("signals_regla11_audit", RAIZ / "tools" / "signals_regla11_audit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pruebas_por_caso(mod) -> dict:
    """id -> [(fichero, prueba, primera línea del docstring)]."""
    out: dict = {}
    for ruta in mod.ficheros():
        for n in ast.parse(ruta.read_text(encoding="utf-8")).body:
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"):
                m = re.match(r"test_es(\d+)", n.name)
                if m:
                    doc = (ast.get_docstring(n) or "").strip().splitlines()
                    out.setdefault(int(m.group(1)), []).append((ruta.name, n.name, doc[0] if doc else ""))
    return out


def catalogo() -> list:
    """[(id, estado, pruebas, nota)] para ES-01..ES-178."""
    mod = _audit()
    por_caso = pruebas_por_caso(mod)
    filas = []
    for i in range(1, N_CASOS + 1):
        if i in SIN_PRUEBA:
            estado, nota = SIN_PRUEBA[i]
            filas.append((i, estado, [], nota))
            continue
        pruebas = por_caso.get(i, [])
        if i in PRUEBA_EN_OTRO_CASO:
            f, n = PRUEBA_EN_OTRO_CASO[i]
            pruebas = pruebas + [(f, n, "")]
        if not pruebas:
            filas.append((i, "SIN CLASIFICAR", [], "ninguna prueba ni motivo"))
            continue
        veredictos = {mod.REVISADOS.get(n, ("sin veredicto",))[0] for _, n, _ in pruebas}
        notas = "; ".join(mod.REVISADOS[n][1] for _, n, _ in pruebas if n in mod.REVISADOS)
        subq = [q for _, n, _ in pruebas for q in mod.NO_SOPORTADAS.get(n, [])]
        if "discrepancia" in veredictos:
            estado = "discrepa (defecto del motor)"
        elif "no soportado" in veredictos:
            estado = "no soportado"
        elif veredictos & {"parcial", "derivado", "sin motor", "sin veredicto"}:
            estado = "SIN CLASIFICAR"
        elif "excluido" in veredictos:
            estado = "excluido" if veredictos == {"excluido"} else "SIN CLASIFICAR"
        elif subq:
            estado, notas = "parcial", "; ".join(subq)
        elif i in ERRATAS_FUENTE:
            estado, notas = "errata de la fuente (motor correcto)", ERRATAS_FUENTE[i]
        else:
            estado = "coincide"
        filas.append((i, estado, pruebas, notas))
    return filas


def informe() -> str:
    filas = catalogo()
    cuenta = {e: sum(1 for f in filas if f[1] == e) for e in ESTADOS}
    sin = [f[0] for f in filas if f[1] not in ESTADOS]
    lineas = ["# SignalsLab: catálogo por caso de los ejercicios oficiales (ES-01..ES-178)", "",
              "Generado por `python tools/signals_es_catalogue.py --write` (SIG-GAP-04, puntos 1 y 5). "
              "Los estados salen de la auditoría de la regla 11 (`tools/signals_regla11_audit.py`) y de las "
              "tablas del generador; `tests/test_signals_es_case_catalogue.py` falla si un caso queda sin "
              "clasificar, si una prueba citada no existe o si este fichero no coincide con el generado.", "",
              f"Casos: {len(filas)}. " + "; ".join(f"{e}: {cuenta[e]}" for e in ESTADOS)
              + f"; sin clasificar: {len(sin)}.", "",
              "Solo «coincide» y «errata de la fuente (motor correcto)» cuentan como resueltos por el motor y "
              "contrastados con la solución oficial. «parcial» tiene subpreguntas oficiales que el motor no "
              "produce; «excluido» y «fuente inaccesible» no validan nada (sus pruebas, si las hay, son de "
              "regresión).", "",
              "**Discrepancias de la fuente frente a defectos del motor (punto 5).** Una discrepancia con la "
              "oficial se clasifica como errata de la fuente solo cuando la prueba documenta el análisis "
              "(segundo camino, coherencia con los datos del propio enunciado) y asierta el valor correcto "
              "y que el valor impreso queda fuera de tolerancia; si no, sería «discrepa (defecto del motor)». "
              f"Defectos del motor abiertos: {cuenta['discrepa (defecto del motor)']}. Defecto del motor "
              "encontrado y corregido al revisar ES-28 (2026-12-20): `design_fir_window_for_template` "
              "devolvía L = 133 con Hamming; el mínimo es 121, como dice la oficial («121 a 131»).", "",
              "| Caso | Estado | Prueba(s) | Nota |", "|---|---|---|---|"]
    for i, estado, pruebas, nota in filas:
        p = "<br>".join(f"`{f}::{n}`" for f, n, _ in pruebas) or "—"
        lineas.append(f"| ES-{i:02d} | {estado} | {p} | {nota.replace('|', '/')} |")
    lineas += ["", "## Qué no está demostrado", "",
               "- Un estado «coincide» valida ese ejercicio con ese enunciado y esa respuesta oficial; no "
               "prueba la corrección general del motor (reglas 1-2 de AGENTS.md).",
               "- Las respuestas oficiales de ES-01..ES-40 se transcribieron del material del usuario (fuera "
               "del repositorio) a la tabla de §22 de SIGNALS_LAB.md; no se han vuelto a cotejar con los PDF.",
               "- Las erratas de la fuente se basan en el análisis de cada prueba; no están confirmadas por "
               "los autores de las soluciones.",
               "- P3 y P8 no tienen material (decisión D22): no generan casos ES y no se han revisado.",
               "- ES-33 y ES-40 dependen de audios que no están disponibles; ES-37 y los excluidos no tienen "
               "una respuesta oficial numérica utilizable."]
    return "\n".join(lineas) + "\n"


def main(argv) -> int:
    txt = informe()
    if "--write" in argv:
        SALIDA.write_text(txt, encoding="utf-8")
    print(txt)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
