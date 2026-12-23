"""CI-13 §15.7 fidelidad: pipes escapados, unidad en cabecera, CSV con cabecera, HTML,
columnas por espacios, notación científica, equivalencia física y OCR con fallback."""
import subprocess as _sp

from academic_core.domain.circuits.exercises import enunciado as EN
from academic_core.infrastructure import circuits_enunciado_archivos as AR


def test_pipe_escapado_y_unidad_en_cabecera():
    txt = ("| Magnitud | Valor (kohm) | Nota |\n|---|---|---|\n"
           "| R1 | 4.7 | valor \\| nominal |\n| R2 | 3.3 | segundo |\nCalcula V_o.")
    b = EN.analiza(txt)
    assert {d.nombre: d.texto for d in b.datos} == {"R1": "4.7 kohm", "R2": "3.3 kohm"}


def test_valor_ya_con_unidad_no_se_duplica():
    b = EN.analiza("| Magnitud | Valor | Unidad |\n|---|---|---|\n| R1 | 4.7 kohm | kohm |\nCalcula V_o.")
    assert {d.nombre: d.texto for d in b.datos} == {"R1": "4.7 kohm"}


def test_csv_con_cabecera_reordenada_y_citado():
    b = EN.analiza("Valor;Unidad;Nombre\n4,7;kohm;R1\nCalcula V_o.")
    assert {d.nombre: d.texto for d in b.datos} == {"R1": "4.7 kohm"}


def test_tabla_html_y_columnas_por_espacios():
    txt = ("<table><tr><th>Magnitud</th><th>Valor</th><th>Unidad</th></tr>"
           "<tr><td>Vs</td><td>12</td><td>V</td></tr></table>\nR1    4.7 kohm\nCalcula V_o.")
    b = EN.analiza(txt)
    assert {d.nombre: d.texto for d in b.datos} == {"Vs": "12 V", "R1": "4.7 kohm"}


def test_cientifico_miles_y_equivalencia_fisica_sin_conflicto():
    b = EN.analiza("IS = 1e-14 A y R1 = 1 000 ohm. Calcula I1.")
    assert {d.nombre: d.texto for d in b.datos} == {"IS": "1e-14 A", "R1": "1000 ohm"}
    b2 = EN.analiza("R1 = 1 kohm.\n\n| Magnitud | Valor | Unidad |\n|---|---|---|\n| R1 | 1000 | ohm |\nCalcula I1.")
    assert [d.nombre for d in b2.datos] == ["R1"] and not b2.conflictos


def test_fila_tabla_ilegible_avisa_y_no_inventa():
    b = EN.analiza("| Magnitud | Valor |\n|---|---|\n| R1 | abc |\nCalcula I1.")
    assert b.datos == ()
    assert any("no se pudo leer el valor de" in a and "R1" in a for a in b.avisos)


def test_ocr_falso_con_fallback_de_idioma(monkeypatch):
    llamadas = []

    class _R:
        def __init__(self, rc, out="", err=""):
            self.returncode, self.stdout, self.stderr = rc, out, err

    def fake_run(cmd, **kw):
        llamadas.append(cmd)
        if "-l" in cmd and "spa+eng" in cmd:
            return _R(1, "", "Error opening data file")
        return _R(0, "Con Vs = 12 V y R1 = 1 kohm, calcula I1.")

    monkeypatch.setattr(AR.shutil, "which", lambda _: "/fake/tesseract")
    monkeypatch.setattr(AR.subprocess, "run", fake_run)
    b = AR.analiza_imagen(b"\x89PNG fakepng")
    assert {d.nombre: d.texto for d in b.datos} == {"Vs": "12 V", "R1": "1 kohm"}
    assert len(llamadas) == 2 and "spa+eng" in llamadas[0] and "eng" in llamadas[1]
    assert _sp is not None
