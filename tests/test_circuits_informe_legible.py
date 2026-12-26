# SPDX-License-Identifier: MIT
"""NX-3 y NX-4: el informe de práctica se lee (netlist SPICE, pasos con sus números) y su LaTeX compila."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from academic_core.domain.circuits.circuits import dibujo, resolutor, salidas
from academic_core.domain.circuits.circuits.bloques import SubSheet

RC = "V1 in 0 AC 1\nR1 in out 1k\nC1 out 0 100n\n"
PUENTE = "V1 a 0 10\nR1 a b 1k\nR2 b 0 2k\nR3 a c 3k\nR4 c 0 1k\n"
BJT = ("VCC cc 0 12\nVi s 0 AC 1m\nC1 s b 10u\nR1 cc b 47k\nR2 b 0 10k\nRC cc c 2.2k\nRE e 0 1k\n"
       "Q1 c b e NPN\n.model NPN NPN(Bf=100)\n")
DIODO = "V1 in 0 5\nR1 in a 1k\nD1 a 0 D\n.model D D(Is=1e-14)\n"


def _circuito(net):
    return resolutor._circuito(net)[0]


def _pasos(net, modo, **kw):
    return [p.descripcion for p in dibujo.pasos(_circuito(net), modo, **kw)[1:]]


def _netlist(circuito, biblioteca=None):
    md = salidas.render_informe(salidas.informe_practica(circuito, biblioteca), "md")
    return md.split("```spice\n")[1].split("```")[0]


@pytest.mark.parametrize("net", [RC, PUENTE, BJT, DIODO, "V1 in 0 SIN(0 5 1k)\nR1 in 0 1k\n"])
def test_the_netlist_has_nothing_internal_and_reads_back_the_same(net):
    original = _circuito(net)
    text = _netlist(original)
    assert "*@" not in text and "{" not in text and "engcircuit" not in text
    again = _circuito(text)                     # ida y vuelta por el lector de SPICE
    assert {(c.ref, c.type, c.value.to_base(), tuple(c.pins.values())) for c in again.components if c.value is not None} \
        == {(c.ref, c.type, c.value.to_base(), tuple(c.pins.values())) for c in original.components if c.value is not None}
    assert {c.ref: (c.parameters or {}).get("ac_mag") for c in again.components if c.type == "V"} \
        == {c.ref: (c.parameters or {}).get("ac_mag") for c in original.components if c.type == "V"}


def test_what_spice_cannot_reproduce_is_said_inside():
    assert "* AVISO: V1: forma SIN exportada tal cual" in _netlist(_circuito("V1 in 0 SIN(0 5 1k)\nR1 in 0 1k\n"))


def test_an_unknown_sheet_is_still_an_error():
    from academic_core.domain.circuits.circuit import Circuit, Component
    c = Circuit("c")
    c.add(Component("X1", "X", None, {"p": "a", "q": "0"}, {"sheet": "nada"}))
    with pytest.raises(Exception, match="nada"):
        salidas.informe_practica(c, {})
    assert SubSheet                              # la biblioteca es de estas


def test_the_last_step_gives_its_numbers():
    # a mano: V_b = 10·2/3, V_c = 10·1/4; R_th = 1k∥2k + 3k∥1k
    assert _pasos(PUENTE, "thevenin", polo_a="b", polo_b="c")[-1].startswith(
        "desde b y c la red es una fuente de 4,167 V en serie con 1,417 kΩ")
    # z11 = R1∥(R3+R4) + … resuelto aparte: con b abierto, 4k ∥ 3k = 12/7 k
    assert "z11 = 1714;" in _pasos(PUENTE, "dos_puertos", a1="a", b1="0", a2="b", b2="0")[-1]
    # |H| = 1/√(1+(ωRC)²) = 0,8467 y −32,14° a 1 kHz
    assert "V(out) = 846,7 mV ∠ −32,14°" in _pasos(RC, "fasores", f="1 kHz")[-1]
    assert _pasos("V1 in 0 5\nR1 in out 1k\nC1 out 0 1u\n", "transitorio", condiciones={"C1": "1 V"})[-1] == "red en el instante inicial: C1 = 1 V"


@pytest.mark.parametrize("net, modo, kw", [
    (RC, "laplace_simbolico", {}), (RC.replace("AC 1", "5"), "laplace", {"s": "1000"}), (RC, "fasores", {"f": "1k"}),
    (PUENTE, "thevenin", {"polo_a": "b", "polo_b": "c"}), (BJT, "pequena_senal", {}), (BJT, "media_banda", {}),
    (DIODO, "diodo_tramos", {}), (DIODO, "diodo_tramos", {"estados": {"D1": "on"}})])
def test_no_step_shows_filler_python_or_fifty_digits(net, modo, kw):
    for text in _pasos(net, modo, **kw):
        assert "datos del modo" not in text and "verificado por el motor" not in text
        assert not re.search(r"\['|\{'|Decimal|Quantity|Fraction", text), text
        assert not re.search(r"\d{12}", text), text


def test_a_bare_prefix_is_a_frequency():
    # «1k» ponía bien las impedancias pero dejaba los nodos sin resolver
    a, b = (dibujo.pasos(_circuito(RC), "fasores", f=f)[-1].datos for f in ("1k", "1 kHz"))
    assert "sin_nodos" not in a and a["nodos"] == b["nodos"]


def test_an_ac_only_source_is_not_called_dc():
    assert "fuente DC" not in _pasos(RC, "laplace_simbolico")[0]
    assert "fuente DC" in _pasos(RC.replace("AC 1", "5"), "laplace_simbolico")[0]


def _compila(tex, carpeta):
    (carpeta / "r.tex").write_text(tex, encoding="utf-8", newline="\n")
    out = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "r.tex"], cwd=carpeta, capture_output=True, timeout=120)
    assert out.returncode == 0, out.stdout.decode("latin-1")[-900:]


con_latex = pytest.mark.skipif(shutil.which("pdflatex") is None, reason="pdflatex no está instalado")


@con_latex
@pytest.mark.parametrize("net, modo, kw", [
    (RC, "fasores", {"f": "1 kHz"}), (RC, "laplace_simbolico", {}), (BJT, "pequena_senal", {}), (DIODO, "diodo_tramos", {})])
def test_the_latex_compiles_with_phasors_and_laplace(net, modo, kw, tmp_path):
    c = _circuito(net)
    doc = salidas.informe_practica(c, pasos=_pasos(net, modo, **kw), resultados=[("V(out)", "846,7 mV ∠ −32,14°")])
    _compila(salidas.render_informe(doc, "latex"), tmp_path)


@con_latex
def test_the_latex_compiles_with_any_character_someone_writes(tmp_path):
    odd = "v(0⁻) x₁₂ 10⁻⁹ ⁿ₊ ½ ① ﬁ é ñ ç ŀ ő ẽ x̄ ‑ ‹ › ₿ 電 🙂 ⏚ \u200b\u202f\u00a0 ÅΩμ £€ ¿¡"
    doc = salidas.informe_practica(_circuito(PUENTE), titulo="Práctica ∠ ₀ 🙂", enunciado=odd, notas=odd, pasos=[odd])
    _compila(salidas.render_informe(doc, "latex"), tmp_path)


def test_a_character_without_latex_is_shown_by_its_code_not_dropped():
    tex = salidas.render_informe(salidas.informe_practica(_circuito(PUENTE), enunciado="電 y ₇ y ⁻"), "latex")
    assert "\\DeclareUnicodeCharacter{96FB}{\\texttt{[U+96FB]}}" in tex
    assert "\\DeclareUnicodeCharacter{2087}{\\ensuremath{{}_{7}}}" in tex
    assert "\\DeclareUnicodeCharacter{207B}{\\ensuremath{{}^{-}}}" in tex
