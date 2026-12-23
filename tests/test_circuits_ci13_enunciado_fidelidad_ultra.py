"""CI-13 §15.7 ultra-fidelidad: propiedades aleatorias exactas, fragmentos verbatim y hostilidad."""
import random
from fractions import Fraction

import pytest

from academic_core.domain.circuits.exercises import enunciado as EN
from academic_core.infrastructure import circuits_enunciado_archivos as AR
from academic_core.domain.circuits.units import parse_quantity as q


def test_propiedad_tablas_markdown_aleatorias_exactas():
    rng = random.Random(20261215)
    simbolos = ["R1", "R2", "C1", "L1", "Vs", "I1"]
    unidades = ["ohm", "kohm", "V", "mV", "nF", "uF", "mA", "Hz"]
    for trial in range(60):
        filas = []
        esperado = {}
        for nombre in rng.sample(simbolos, rng.randint(2, 5)):
            u = rng.choice(unidades)
            val = Fraction(rng.randint(1, 9999), rng.choice([1, 10, 100]))
            dec = (f"{float(val):.3f}".rstrip("0").rstrip(".")
                   if rng.random() < 0.5 else str(val.numerator) if val.denominator == 1
                   else f"{val.numerator},{val.denominator}")
            # valor escrito: con coma decimal o punto, unidad en columna propia
            if "," in dec and rng.random() < 0.5:
                dec = dec.replace(",", ".")
            filas.append(f"| {nombre} | {dec} | {u} |")
            esperado[nombre] = q(f"{dec.replace(',', '.')} {u}")
        txt = ("| Magnitud | Valor | Unidad |\n|---|---|---|\n" + "\n".join(filas)
               + "\nCalcula V_o.")
        b = EN.analiza(txt)
        got = {d.nombre: d for d in b.datos}
        assert set(got) == set(esperado), (trial, txt, got)
        for nombre, cantidad in esperado.items():
            assert q(got[nombre].texto).to_base() == cantidad.to_base(), (trial, nombre)
            assert got[nombre].fragmento in txt
        assert not b.conflictos, (trial, b.conflictos)


def test_propiedad_csv_cabecera_reordenada():
    rng = random.Random(7)
    for trial in range(30):
        v1 = rng.randint(1, 99)
        v2 = rng.randint(1, 99)
        txt = (f"Unidad;Valor;Nombre\nkohm;{v1};R1\nnF;{v2};C1\nCalcula I1.")
        b = EN.analiza(txt)
        got = {d.nombre: q(d.texto).to_base() for d in b.datos}
        assert got == {"R1": q(f"{v1} kohm").to_base(), "C1": q(f"{v2} nF").to_base()}, trial


def test_hostil_sin_cuelgues_ni_invenciones():
    # tabla enorme: se rehúsa por tope de datos, rápido y con mensaje claro
    filas = "\n".join(f"| R{i} | {i} | ohm |" for i in range(1, 201))
    txt = "| Magnitud | Valor | Unidad |\n|---|---|---|\n" + filas + "\nCalcula I1."
    with pytest.raises(EN.EnunciadoInvalido, match="datos"):
        EN.analiza(txt)
    # basura binaria y HTML roto: borrador vacío, nunca excepción rara ni datos inventados
    for hostil in ("| R1 | 4.7 | kohm |\n| R2 |", "<table><tr><td>R1<td>4.7",
                   chr(0) * 100 + "???", "|\n|\n|", "R1" + " |" * 500):
        b = EN.analiza(hostil)
        assert isinstance(b, EN.Borrador)
    with pytest.raises(EN.EnunciadoInvalido):
        AR.analiza_pdf(b"esto no es un pdf en absoluto, son bytes")
    with pytest.raises(EN.EnunciadoInvalido):
        AR.analiza_pdf(b"%PDF-1.4 basura rota")


def test_notaciones_cientificas_y_signos():
    b = EN.analiza("IS = 1×10^-14 A, V1 = −5 V y R1 = 1 000 Ω. Calcula I1.")
    assert {d.nombre: d.texto for d in b.datos} == {
        "IS": "1e-14 A", "V1": "-5 V", "R1": "1000 Ω"}


def test_limpieza_pdf_ligaduras_y_guiones():
    assert EN.limpia_pdf("transfe-\nrencia \ufb01n") == "transferencia fin"
    assert EN.limpia_pdf("sin cambios\ncon\ttabs") == "sin cambios\ncon\ttabs"


def test_ocr_basura_no_inventa_datos(monkeypatch):
    class _R:
        returncode, stdout, stderr = 0, "### @@@ texto ilegible ###", ""

    monkeypatch.setattr(AR.shutil, "which", lambda _: "/fake/tesseract")
    monkeypatch.setattr(AR.subprocess, "run", lambda *a, **k: _R())
    b = AR.analiza_imagen(b"\x89PNG fakepng")
    assert b.datos == () and not b.listo
