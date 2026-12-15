"""CI-13 §15.7 ultra-fidelidad 2: transpuestas, CSV citado, HTML, espacios, fuentes y OCR por formato."""
import random

import pytest

from academic_core.domain.circuits.exercises import enunciado as EN
from academic_core.domain.circuits.units import parse_quantity as q


def test_tabla_transpuesta():
    b = EN.analiza("| R1 | R2 | Vs |\n|---|---|---|\n| 4.7 kohm | 3.3 kohm | 12 V |\nCalcula V_o.")
    assert {d.nombre: d.texto for d in b.datos} == {"R1": "4.7 kohm", "R2": "3.3 kohm", "Vs": "12 V"}
    assert all(d.fuente == "tabla" for d in b.datos)


def test_csv_cabecera_tabs_y_citado_sin_cabecera():
    b = EN.analiza("Nombre\tValor\tUnidad\nR1\t4.7\tkohm\nCalcula V_o.")
    assert {d.nombre: d.texto for d in b.datos} == {"R1": "4.7 kohm"}
    b2 = EN.analiza('R1; "4,7"; kohm\nCalcula V_o.')
    assert {d.nombre: d.texto for d in b2.datos} == {"R1": "4.7 kohm"}
    assert b2.datos[0].fuente == "csv"


def test_html_entidades_y_fuente():
    txt = ("<table><tr><th>Magnitud</th><th>Valor</th></tr>"
           "<tr><td>R1</td><td>1000 &Omega;</td></tr></table>\nCalcula I1.")
    b = EN.analiza(txt)
    assert {d.nombre: d.texto for d in b.datos} == {"R1": "1000 Ω"}
    assert b.datos[0].fuente == "tabla-html"


def test_fuentes_por_formato():
    assert EN.analiza("R1 = 1 kohm. Calcula I1.").datos[0].fuente == "texto"
    assert EN.analiza("R1    1 kohm\nCalcula I1.").datos[0].fuente == "columnas"
    assert EN.analiza("R1, 1 kohm\nCalcula I1.").datos[0].fuente == "csv"


def test_propiedades_html_y_espacios_aleatorias():
    rng = random.Random(99)
    for _ in range(25):
        n = rng.randint(2, 4)
        filas_html, filas_esp, esperado = [], [], {}
        for i in range(n):
            nombre = f"R{i + 1}"
            val = rng.randint(1, 99)
            filas_html.append(f"<tr><td>{nombre}</td><td>{val}</td><td>kohm</td></tr>")
            filas_esp.append(f"{nombre}    {val} kohm")
            esperado[nombre] = q(f"{val} kohm").to_base()
        txt_h = ("<table><tr><th>Magnitud</th><th>Valor</th><th>Unidad</th></tr>"
                 + "".join(filas_html) + "</table>\nCalcula I1.")
        got_h = {d.nombre: q(d.texto).to_base() for d in EN.analiza(txt_h).datos}
        assert got_h == esperado
        txt_e = "\n".join(filas_esp) + "\nCalcula I1."
        got_e = {d.nombre: q(d.texto).to_base() for d in EN.analiza(txt_e).datos}
        assert got_e == esperado


def test_notaciones_y_unidades_espaciadas():
    b = EN.analiza("R1 = 1/2 kohm, R2 = 4.7 k ohm, R3 = 1,000.5 ohm. Calcula I1.")
    got = {d.nombre: d.texto for d in b.datos}
    assert got["R1"] == "0.5 kohm" and got["R2"] == "4.7 kohm" and got["R3"] == "1000.5 ohm"


def test_limipa_pdf_numeros_partidos():
    assert EN._limpia_pdf("transfe-\nrencia y 4.\n7 kohm y 12\nV") == "transferencia y 4.7 kohm y 12 V"


def test_ocr_sufijo_por_formato_y_fallo_total(monkeypatch):
    sufijos = []

    class _R:
        def __init__(self, rc, out="", err=""):
            self.returncode, self.stdout, self.stderr = rc, out, err

    def fake_run(cmd, **kw):
        sufijos.append(cmd[1])
        return _R(0, "Con Vs = 12 V, calcula I1.")

    monkeypatch.setattr(EN.shutil, "which", lambda _: "/fake/tesseract")
    monkeypatch.setattr(EN.subprocess, "run", fake_run)
    EN.analiza_imagen(b"GIF89a fakepng")
    assert sufijos[0].endswith(".gif")

    monkeypatch.setattr(EN.subprocess, "run", lambda *a, **k: _R(1, "", "sin datos"))
    with pytest.raises(EN.EnunciadoInvalido, match="tesseract falló"):
        EN.analiza_imagen(b"\x89PNG fakepng")


def test_hostil_html_anidado_y_tabla_enorme_sin_cuelgue():
    txt = "<table>" * 60 + "<tr><td>R1</td><td>1 kohm</td></tr>" + "</table>" * 60
    b = EN.analiza(txt + "\nCalcula I1.")
    assert isinstance(b, EN.Borrador)
    filas = "\n".join(f"| R{i} | {i} | ohm |" for i in range(1, 201))
    with pytest.raises(EN.EnunciadoInvalido, match="datos"):
        EN.analiza("| Magnitud | Valor | Unidad |\n|---|---|---|\n" + filas + "\nCalcula I1.")
