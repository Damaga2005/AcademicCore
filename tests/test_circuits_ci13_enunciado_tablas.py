"""CI-13 §15.7: asistente de enunciado con tablas (markdown/CSV), PDF con capa de texto y OCR declarado."""
import pytest

from academic_core.application.circuits_exercises import CircuitExercisesService
from academic_core.domain.circuits.exercises import carga, corrige
from academic_core.domain.circuits.exercises import enunciado as EN
from academic_core.infrastructure import circuits_enunciado_archivos as AR
from academic_core.errors import ValidationError

TABLA_MD = """Datos del circuito:

| Magnitud | Valor | Unidad |
|---|---|---|
| Vs | 12 | V |
| R1 | 4.7 | kohm |
| R2 | 3.3 | kohm |

Calcula V_o y la potencia en R2.
"""


def test_tabla_markdown_tres_columnas():
    b = EN.analiza(TABLA_MD)
    assert {d.nombre: d.texto for d in b.datos} == {"Vs": "12 V", "R1": "4.7 kohm", "R2": "3.3 kohm"}
    assert b.listo and not b.conflictos
    assert not any("sin nombre" in a for a in b.avisos)
    crudo = EN.construye(b, "asist/tabla", [{"id": "vo", "magnitud": "Vo", "unidad": "V",
                                             "formula": "Vo = Vs*R2/(R1+R2)", "esperado": "4.95 V"}])
    assert corrige(carga(crudo), {"vo": "4.95 V"}).veredicto == "correcto"


def test_tabla_markdown_dos_columnas_y_csv():
    b = EN.analiza("| Nombre | Valor |\n|---|---|\n| R1 | 1 kohm |\n| C1 | 100 nF |\nCalcula I1.")
    assert {d.nombre: d.texto for d in b.datos} == {"R1": "1 kohm", "C1": "100 nF"}
    b2 = EN.analiza("R1, 4.7 kohm\nC1; 100; nF\nVs; 12; V\nCalcula V_o.")
    assert {d.nombre: d.texto for d in b2.datos} == {"R1": "4.7 kohm", "C1": "100 nF", "Vs": "12 V"}
    assert b2.listo


def test_conflicto_tabla_contra_texto_no_se_resuelve_solo():
    b = EN.analiza("R1 = 2 kohm.\n\n| Magnitud | Valor | Unidad |\n|---|---|---|\n| R1 | 1 | kohm |\nCalcula I1.")
    assert ("R1", ("2 kohm", "1 kohm")) in b.conflictos
    assert not b.listo


def _pdf_minimo(lineas):
    def esc(s):
        return s.replace(chr(92), chr(92) * 2).replace("(", chr(92) + "(").replace(")", chr(92) + ")")
    stream = "BT /F1 18 Tf 72 750 Td 22 TL " + " ".join(f"({esc(l)}) Tj T*" for l in lineas) + " ET"
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
         b"/Resources << /Font << /F1 5 0 R >> >> >>"),
        b"<< /Length " + str(len(stream.encode())).encode() + b" >>\nstream\n" + stream.encode() + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return bytes(out)


def test_pdf_con_capa_de_texto_y_tabla():
    pdf = _pdf_minimo(["Con Vs = 12 V y R1 = 1 kohm, calcula I1.", "| Magnitud | Valor |",
                       "|---|---|", "| R2 | 3.3 kohm |"])
    b = AR.analiza_pdf(pdf)
    assert {d.nombre: d.texto for d in b.datos} == {"Vs": "12 V", "R1": "1 kohm", "R2": "3.3 kohm"}
    svc = CircuitExercisesService()
    r = svc.analiza_pdf_enunciado(pdf)
    assert r["listo"] and {d["nombre"] for d in r["datos"]} == {"Vs", "R1", "R2"}


def test_pdf_escaneado_sin_texto_se_declara():
    pdf = _pdf_minimo([])
    with pytest.raises(EN.EnunciadoInvalido, match="capa de texto"):
        AR.analiza_pdf(pdf)
    with pytest.raises(ValidationError):
        CircuitExercisesService().analiza_pdf_enunciado(pdf)
    with pytest.raises(EN.EnunciadoInvalido):
        AR.analiza_pdf(b"")


def test_imagen_sin_ocr_disponible_se_declara(monkeypatch):
    monkeypatch.setattr(AR.shutil, "which", lambda _: None)
    with pytest.raises(EN.EnunciadoInvalido, match="OCR no disponible"):
        AR.analiza_imagen(b"\x89PNG datos falsos")
    with pytest.raises(ValidationError):
        CircuitExercisesService().analiza_imagen_enunciado(b"\x89PNG datos falsos")
