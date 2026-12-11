# SPDX-License-Identifier: MIT
"""Reclasificación formal de los ítems pendientes de A-01…A-07 (capa 43).

Genera ``docs/labs/AEROSPACE_PENDIENTES_RECLASIFICACION.md`` desde los
inventarios canónicos. NO cambia ningún estado del inventario ni certifica
nada: asigna a cada pendiente (todo lo que no es OFICIAL ni NA, es decir lo
que hace fallar ambas puertas) una categoría de bloqueo y la siguiente
acción honesta, con overrides manuales solo donde la documentación de
validación ya registra el motivo (erratas de fuente, datos de tabla ausentes
en el enunciado, exclusiones motivadas de NPTEL).

Uso: ``py -3 tools/aero_pendientes_reclasificacion.py [--output RUTA]``
"""

from __future__ import annotations

import argparse
import collections
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from aero_cert_inventario import ITEMS as ITEMS_A01  # noqa: E402
from aero_cert_inventario_a04_a07 import ITEMS as ITEMS_A04  # noqa: E402

DEFAULT_OUTPUT = "docs/labs/AEROSPACE_PENDIENTES_RECLASIFICACION.md"
PENDING_STATES = ("PUBLICADA", "ORACULO", "PARCIAL", "HUECO")

# Motivos ya documentados en BUSQUEDA/validación (no se inventan aquí).
_OVERRIDES = {
    "AS-14b": "DATOS_AUSENTES_EN_ENUNCIADO",
    "AS-15": "DATOS_AUSENTES_EN_ENUNCIADO",
    "AS-33h": "ERRATA_O_MODELO",
    "AS-23": "ERRATA_O_MODELO",
    "TV-01": "ERRATA_O_MODELO",
    "AS-10": "ERRATA_O_MODELO",
    "PH-15": "EXCLUIDO_MOTIVADO",
}

_ACCION = {
    "SIN_CASO_OFICIAL": "Buscar examen/libro/norma con solución impresa y añadir caso de regla 11; mientras tanto, oráculo independiente.",
    "FUENTE_PUBLICADA_NO_OFICIAL": "Complementar con fuente oficial; lo publicado no certifica.",
    "ALCANCE_PARCIAL": "Completar la parte sin caso o partir el ítem con evidencia nueva; no degradar el alcance en silencio.",
    "ERRATA_O_MODELO": "Errata o diferencia de modelo documentada: no forzar la coincidencia; manda la fuente oficial cuando exista.",
    "DATOS_AUSENTES_EN_ENUNCIADO": "Sin los datos de tabla del enunciado no hay caso oficial construible; no inventar coeficientes.",
    "EXCLUIDO_MOTIVADO": "Excluido con motivo en su doc de validación; no codificar una regla para este ejercicio.",
    "SIN_IMPLEMENTAR": "Implementar el modelo o excluirlo formalmente con motivo.",
}

_BY_STATE = {
    "PUBLICADA": "FUENTE_PUBLICADA_NO_OFICIAL",
    "ORACULO": "SIN_CASO_OFICIAL",
    "PARCIAL": "ALCANCE_PARCIAL",
    "HUECO": "SIN_IMPLEMENTAR",
}


def classify(item) -> str:
    iid, _fam, _scope, state, _evidence = item
    if iid in _OVERRIDES:
        return _OVERRIDES[iid]
    return _BY_STATE[state]


def pending_items() -> list:
    items = [it for it in ITEMS_A01 + ITEMS_A04 if it[3] in PENDING_STATES]
    return sorted(items, key=lambda it: (it[1], it[0]))


def build_markdown() -> str:
    items = pending_items()
    counts = collections.Counter(classify(it) for it in items)
    n_a01 = sum(1 for it in items if it[1] in ("A-01", "A-02", "A-03"))
    n_a04 = sum(1 for it in items if it[1] in ("A-04", "A-05", "A-06", "A-07"))
    lines = [
        "# Reclasificación formal de pendientes A-01…A-07 (capa 43)",
        "",
        "Generado por `tools/aero_pendientes_reclasificacion.py` desde los inventarios",
        "canónicos. Esto NO cambia ningún estado del inventario ni certifica nada:",
        "cada ítem pendiente (todo lo que no es OFICIAL ni NA) queda con una categoría",
        "de bloqueo y su siguiente acción. Las puertas siguen en NO CERTIFICADO.",
        "",
        f"Total pendientes: {len(items)} (A-01…A-03: {n_a01}; A-04…A-07: {n_a04}).",
        "",
        "| Categoría | Nº |",
        "|---|---:|",
    ]
    for cat in sorted(counts):
        lines.append(f"| {cat} | {counts[cat]} |")
    lines += [
        "",
        "## Detalle por ítem",
        "",
        "| ID | Familia | Estado inventario | Categoría | Siguiente acción |",
        "|---|---|---|---|---|",
    ]
    for iid, fam, _scope, state, _evidence in items:
        cat = classify((iid, fam, _scope, state, _evidence))
        lines.append(f"| {iid} | {fam} | {state} | {cat} | {_ACCION[cat]} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    text = build_markdown()
    out = ROOT / args.output
    out.write_text(text, encoding="utf-8")
    items = pending_items()
    counts = collections.Counter(classify(it) for it in items)
    print(f"{out.relative_to(ROOT)}: {len(items)} pendientes {dict(sorted(counts.items()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())