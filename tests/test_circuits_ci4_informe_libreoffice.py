# SPDX-License-Identifier: MIT
"""CI-4 §7.9: el informe DOCX abierto por **LibreOffice real** (externo).

`soffice --headless --convert-to` abre el `.docx` que escribe
`documents/render_docx.py` y lo convierte a texto y a PDF; si LibreOffice no
lo pudiera abrir no habría salida. Después se busca el contenido (títulos,
tabla de materiales, netlist, caracteres que hay que escapar) en lo que
LibreOffice ha leído, no en lo que escribimos. Se contrastó con LibreOffice
24.2 (Ubuntu 24.04).

Qué **no** demuestra: que Microsoft Word lo abra (no hay Word en el entorno),
ni el aspecto tipográfico.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from academic_core.documents import render_docx
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.salidas import informe_practica
from academic_core.domain.circuits.units import parse_quantity as q

SOFFICE = shutil.which("soffice") or shutil.which("libreoffice")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(SOFFICE is None, reason="LibreOffice no está instalado"),
]


def _doc():
    c = Circuit("div")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("4.7 kohm"), {"1": "in", "2": "out"}))
    c.add(Component("R2", "R", q("4.7 kohm"), {"1": "out", "2": "0"}))
    return informe_practica(c, titulo="Práctica <1> & divisor", enunciado="Mide V(out).",
                            hipotesis="Régimen lineal.", resultados=[("V(out)", "6 V")],
                            pasos=["Abrir C", "Cortocircuitar L"])


def _convierte(tmp_path: Path, formato: str) -> Path:
    docx = tmp_path / "informe.docx"
    docx.write_bytes(render_docx.render(_doc()))
    perfil = tmp_path / "perfil"
    r = subprocess.run([SOFFICE, f"-env:UserInstallation=file://{perfil}", "--headless",
                        "--convert-to", formato, "--outdir", str(tmp_path), str(docx)],
                       capture_output=True, text=True, timeout=180, check=False)
    salida = tmp_path / f"informe.{formato.split(':')[0]}"
    assert salida.exists(), (r.stdout, r.stderr)
    return salida


def test_libreoffice_lee_el_docx(tmp_path):
    texto = _convierte(tmp_path, "txt:Text (encoded):UTF8").read_text(encoding="utf-8-sig")
    lineas = [x.strip() for x in texto.splitlines() if x.strip()]
    assert lineas[0] == "Práctica <1> & divisor"
    for buscado in ("Enunciado", "Componentes", "Netlist", "Hipótesis", "R1 in out 4.7kohm",
                    "Mide V(out).", "Abrir C", "Cortocircuitar L", "6 V"):
        assert any(buscado in x for x in lineas), (buscado, lineas)
    # la tabla de materiales llega como tabla: cada celda en su línea
    i = lineas.index("Tipo")
    assert lineas[i:i + 5] == ["Tipo", "Valor", "Unidad", "Cantidad", "Referencias"]
    assert "R1, R2" in lineas


def test_libreoffice_lo_convierte_a_pdf_a4(tmp_path):
    pypdf = pytest.importorskip("pypdf")
    pdf = _convierte(tmp_path, "pdf")
    lector = pypdf.PdfReader(str(pdf))
    texto = " ".join(" ".join(p.extract_text() for p in lector.pages).split())
    assert "Práctica <1> & divisor" in texto and "R1 in out 4.7kohm" in texto
    caja = lector.pages[0].mediabox
    assert abs(float(caja.width) - 595.3) < 2 and abs(float(caja.height) - 841.9) < 2
