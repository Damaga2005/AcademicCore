"""CI-13 §15.7 ultra3: matriz de formatos x unidades x decimales, compactas, JSON/LaTeX y hostilidad."""
import pytest

from academic_core.domain.circuits.exercises import enunciado as EN
from academic_core.infrastructure import circuits_enunciado_archivos as AR
from academic_core.domain.circuits.units import parse_quantity as q

VALORES = {"kohm": "4.7", "V": "12", "mA": "250", "nF": "100", "Hz": "1000"}


def _dec(val, estilo):
    return val.replace(".", ",") if estilo == "coma" else val


def _texto(formato, val, unidad):
    if formato == "md3":
        return (f"| Magnitud | Valor | Unidad |\n|---|---|---|\n| R1 | {val} | {unidad} |\n"
                "Calcula V_o.")
    if formato == "md2hu":
        return f"| Magnitud | Valor ({unidad}) |\n|---|---|\n| R1 | {val} |\nCalcula V_o."
    if formato == "md-sin-separador":
        return f"| Magnitud | Valor | Unidad |\n| R1 | {val} | {unidad} |\nCalcula V_o."
    if formato == "md-sin-pipes-ext":
        return (f"Magnitud | Valor | Unidad\n---|---|---\nR1 | {val} | {unidad}\n"
                "Calcula V_o.")
    if formato == "md-transpuesta":
        return f"| R1 | Vs |\n|---|---|\n| {val} {unidad} | 12 V |\nCalcula V_o."
    if formato == "csv-coma":
        return f"R1, {val} {unidad}\nCalcula V_o."
    if formato == "csv-punto":
        return f"R1; {val}; {unidad}\nCalcula V_o."
    if formato == "csv-tab-cabecera":
        return f"Nombre\tValor\tUnidad\nR1\t{val}\t{unidad}\nCalcula V_o."
    if formato == "html":
        return ("<table><tr><th>Magnitud</th><th>Valor</th><th>Unidad</th></tr>"
                f"<tr><td>R1</td><td>{val}</td><td>{unidad}</td></tr></table>\nCalcula V_o.")
    if formato == "latex":
        bs = chr(92)
        return (bs + "begin{tabular}{lll}" + chr(10) + bs + "toprule" + chr(10) +
                f"Magnitud & Valor & Unidad {bs}{bs}" + chr(10) +
                f"R1 & {val} & {unidad} {bs}{bs}" + chr(10) + bs + "bottomrule" + chr(10)
                + bs + "end{tabular}" + chr(10) + "Calcula V_o.")
    if formato == "json":
        return ('[{"nombre": "R1", "valor": ' + (val.replace(",", "."))
                + f', "unidad": "{unidad}"}}]\nCalcula V_o.')
    if formato == "espacios":
        return f"R1    {val} {unidad}\nCalcula V_o."
    raise AssertionError(formato)


FUENTE_ESPERADA = {
    "md3": "tabla", "md2hu": "tabla", "md-sin-separador": "tabla", "md-sin-pipes-ext": "tabla",
    "md-transpuesta": "tabla", "csv-coma": "csv", "csv-punto": "csv", "csv-tab-cabecera": "csv",
    "html": "tabla-html", "latex": "tabla-latex", "json": "json", "espacios": "columnas",
}


@pytest.mark.parametrize("formato", sorted(FUENTE_ESPERADA))
@pytest.mark.parametrize("unidad", sorted(VALORES))
@pytest.mark.parametrize("estilo", ["punto", "coma"])
def test_matriz_formatos_unidades_decimales(formato, unidad, estilo):
    val = _dec(VALORES[unidad], estilo)
    b = EN.analiza(_texto(formato, val, unidad))
    got = {d.nombre: d for d in b.datos}
    assert "R1" in got, (formato, unidad, estilo, b.datos, b.conflictos, b.avisos)
    esperado = {"kohm": "4700 ohm", "V": "12 V", "mA": "0.25 A",
                "nF": "100 nF", "Hz": "1000 Hz"}[unidad]
    assert q(got["R1"].texto).to_base() == q(esperado).to_base()
    assert got["R1"].fuente == FUENTE_ESPERADA[formato]
    assert got["R1"].fragmento in _texto(formato, val, unidad)


def test_compactas_y_notaciones():
    b = EN.analiza("R1 = 4k7 ohm, R2 = 470R, C1 = 4u7F, R3 = 1/2 kohm. Calcula I1.")
    got = {d.nombre: d.texto for d in b.datos}
    assert got == {"R1": "4.7 kohm", "R2": "470 ohm", "C1": "4.7 uF", "R3": "0.5 kohm"}


def test_miles_anglosajones_sin_tocar_decimal_espanola():
    b = EN.analiza("R1 = 1,000.5 ohm y R2 = 4,7 kohm. Calcula I1.")
    got = {d.nombre: d.texto for d in b.datos}
    assert got["R1"] == "1000.5 ohm" and got["R2"] == "4.7 kohm"


def test_tolerancia_y_rango_se_avisan_no_se_inventan():
    b = EN.analiza("R1 = 4.7 kohm ±5%. Calcula I1.")
    assert {d.nombre: d.texto for d in b.datos} == {"R1": "4.7 kohm"}
    assert any("tolerancia declarada" in a for a in b.avisos)
    b2 = EN.analiza("R1 entre 1 kohm y 2 kohm. Calcula I1.")
    assert b2.datos == () and any("rango declarado" in a for a in b2.avisos)


def test_latex_sin_cabecera_y_json_invalido_no_cuelga():
    bs = chr(92)
    txt = (bs + "begin{tabular}{ll}" + chr(10) + "R1 & 4.7 kohm " + bs + bs + chr(10) + bs + "end{tabular}" + chr(10) + "Calcula V_o.")
    b = EN.analiza(txt)
    assert {d.nombre: d.texto for d in b.datos} == {"R1": "4.7 kohm"}
    b2 = EN.analiza('[{"nombre": "R1", "valor": }] Calcula I1.')
    assert isinstance(b2, EN.Borrador)


def test_ocr_otros_formatos_y_fallo_total(monkeypatch):
    sufijos = []

    class _R:
        def __init__(self, rc, out="", err=""):
            self.returncode, self.stdout, self.stderr = rc, out, err

    def fake_ok(cmd, **kw):
        sufijos.append(cmd[1])
        return _R(0, "Con Vs = 12 V, calcula I1.")

    monkeypatch.setattr(AR.shutil, "which", lambda _: "/fake/tesseract")
    monkeypatch.setattr(AR.subprocess, "run", fake_ok)
    AR.analiza_imagen(b"\xff\xd8\xff.jpeg-falso")
    AR.analiza_imagen(b"BM bmp-falso")
    AR.analiza_imagen(b"II*\x00 tiff-falso")
    assert [s.rsplit(".", 1)[-1] for s in sufijos] == ["jpg", "bmp", "tiff"]

    monkeypatch.setattr(AR.subprocess, "run", lambda *a, **k: _R(1, "", "sin datos"))
    with pytest.raises(EN.EnunciadoInvalido, match="tesseract falló"):
        AR.analiza_imagen(b"\x89PNG fakepng")


@pytest.mark.parametrize("hostil", [
    "|" * 4000,
    "<table>" * 60 + "<tr><td>R1</td></tr>",
    "[" * 800,
    "R1 = " + "9" * 4000 + " kohm",
    "\\begin{tabular}{" + "x" * 3000,
    "R1;" * 2000,
    "| R1 |" * 1500,
])
def test_hostilidad_formateada(hostil):
    b = EN.analiza(hostil + "\nCalcula I1.")
    assert isinstance(b, EN.Borrador)
