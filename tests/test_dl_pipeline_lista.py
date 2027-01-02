"""El pipeline «Diseño Digital» ejecuta todas las pruebas del laboratorio digital.

`.github/workflows/digital.yml` lista los ficheros a mano. Hasta 2026-12-04 faltaban
`test_dl8b_sta.py`, `test_dl8b_sta_periodos.py` y `test_dl8b_latch_lienzo.py`: aunque el
pipeline hubiera arrancado, no las habría ejecutado. Esta prueba falla si un `tests/test_dl*.py`
no aparece en la orden de pytest del pipeline, o si la orden nombra uno que no existe.
"""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _orden_pytest() -> str:
    texto = (RAIZ / ".github" / "workflows" / "digital.yml").read_text(encoding="utf-8")
    lineas = [ln for ln in texto.splitlines()
              if "python -m pytest" in ln and '-m "perf"' not in ln]
    assert len(lineas) == 1, "se esperaba una sola orden principal de pytest en digital.yml"
    return lineas[0]


def test_pipeline_digital_lista_todas_las_pruebas_dl() -> None:
    orden = _orden_pytest()
    listados = set(re.findall(r"tests/(test_dl[\w]*\.py)", orden))
    existentes = {p.name for p in (RAIZ / "tests").glob("test_dl*.py")}
    assert existentes - listados == set(), f"sin ejecutar en el pipeline: {sorted(existentes - listados)}"
    assert listados - existentes == set(), f"el pipeline nombra ficheros que no existen: {sorted(listados - existentes)}"
