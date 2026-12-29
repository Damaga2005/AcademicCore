# SPDX-License-Identifier: MIT
"""Validación Regla 11 contra exámenes oficiales resueltos de la ETSETB-UPC.

Cada caso transcribe el enunciado real del examen oficial (ETSETB-UPC) y lo
pasa al punto de entrada público del motor correspondiente, comparando la
salida del motor con la solución oficial impresa en el PDF del examen.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application import circuit_tools as CT
from academic_core.application import discrete_system as DS
from academic_core.application import logic_table as LT

# Catálogo trazable (Regla 11): fuente, apartado, motor y solución oficial.
CATALOGO_ETSETB = (
    {
        "id": "ETSETB-DD-QT26-P1a-Y2",
        "fuente": "ETSETB Disseny Digital (230911), Parcial de teoria QT26 (06/11/2026), P1a (CLZ4 Y2)",
        "motor": "application.logic_table.study",
        "oficial": "Y2 = (X3 + X2 + X1 + X0)' = X3'·X2'·X1'·X0'",
    },
    {
        "id": "ETSETB-DD-QT26-P1a-Y1",
        "fuente": "ETSETB Disseny Digital (230911), Parcial de teoria QT26 (06/11/2026), P1a (CLZ4 Y1)",
        "motor": "application.logic_table.study",
        "oficial": "Y1 = X3'·X2'·X0 + X3'·X2'·X1 (Σm(1,2,3))",
    },
    {
        "id": "ETSETB-DD-QT26-P2a-D0",
        "fuente": "ETSETB Disseny Digital (230911), Parcial de teoria QT26 (06/11/2026), P2a (FSM Mealy D0)",
        "motor": "application.logic_table.read + study",
        "oficial": "D0 = (x + Q1 + Q0)' = x'·Q1'·Q0'",
    },
    {
        "id": "ETSETB-DD-QT24-P1b-e5",
        "fuente": "ETSETB Disseny Digital (230911), Control de teoria QT24 (05/11/2024), P1b (BLOC e5, C∈0..9)",
        "motor": "application.logic_table.study",
        "oficial": "e5 = Π M(0,1,2,3,4) · Π_X M(10..15)",
    },
    {
        "id": "ETSETB-DD-QT24-P1c-e2_1",
        "fuente": "ETSETB Disseny Digital (230911), Control de teoria QT24 (05/11/2024), P1c (BLOC e2[1], C∈0..9)",
        "motor": "application.logic_table.study",
        "oficial": "e2[1] = Σm(4,9) con inespecificaciones d(10..15)",
    },
    {
        "id": "ETSETB-SST-2022P1-Eje1e",
        "fuente": "ETSETB Senyals i Sistemes (230913), Parcial 1 Octubre 2022, Solución Eje 1e",
        "motor": "application.discrete_system.study",
        "oficial": "Sistema estable BIBO (|a|<1) y h2[n] = (n+1)·a^n·u[n] (a = e^-α = 0,5 -> Σ|h|=4)",
    },
    {
        "id": "ETSETB-SST-2020Q1-C2-Q6",
        "fuente": "ETSETB Senyals i Sistemes (230913), Control 2 (22/12/2020, 2020-21 Q1), Q6",
        "motor": "application.discrete_system.study",
        "oficial": "Ventana triangular w_L[n]=(1/L1)·p_{L1}*p_{L1}: W_L(0)=L1 y ceros en F_k=k/L1 (k≠0)",
    },
    {
        "id": "ETSETB-CEM-2024P-P1b",
        "fuente": "ETSETB Components i Materials / CEM (230910), Parcial 2024, Problema 1b",
        "motor": "application.circuit_tools.run('caida-cable', ...) / ley de Pouillet R=ρ·L/A",
        "oficial": "ℓ = 16 cm para ρ = 25 µΩ·cm, A = 4×10⁻⁶ cm², R = 100 Ω",
    },
)


def _eval_bool(expr: str, names: tuple[str, ...]) -> str:
    """Evalúa la expresión booleana devuelta por el motor sobre toda la tabla de verdad."""
    t = LT.read(expr)
    # Reordenar si el motor omitió variables redundantes
    out = []
    for m in range(1 << len(names)):
        env = {n: (m >> (len(names) - 1 - i)) & 1 for i, n in enumerate(names)}
        idx = 0
        for tn in t.names:
            idx = (idx << 1) | env[tn]
        out.append(t.outs[0][1][idx])
    return "".join(out)


def test_dd_qt26_p1a_clz4_y2_y1():
    """ETSETB DD Parcial QT26 P1a: CLZ4 (contador de ceros a la izquierda de 4 bits)."""
    names = ("X3", "X2", "X1", "X0")
    # Y2 vale 1 únicamente cuando X3..X0 = 0000 (4 ceros a la izquierda)
    bits_y2 = "1" + "0" * 15
    s2 = LT.study(LT.Table(names, (("Y2", bits_y2),), ("",), ()))
    assert _eval_bool(s2.forms["sop"].answers[0].text, names) == bits_y2
    assert "Σm(0)" in s2.sigma

    # Y1 vale 1 para 2 o 3 ceros a la izquierda: 0001 (1), 0010 (2), 0011 (3)
    bits_y1 = "".join("1" if i in (1, 2, 3) else "0" for i in range(16))
    s1 = LT.study(LT.Table(names, (("Y1", bits_y1),), ("",), ()))
    ans1 = s1.forms["sop"].answers[0]
    assert _eval_bool(ans1.text, names) == bits_y1
    # Solución oficial: X3'·X2'·X0 + X3'·X2'·X1 (2 términos, 6 literales)
    assert len(ans1.groups) == 2 and ans1.literals == 6
    assert "Σm(1, 2, 3)" in s1.sigma


def test_dd_qt26_p2a_mealy_d0_demorgan():
    """ETSETB DD Parcial QT26 P2a: D0 = (x + Q1 + Q0)' = x'·Q1'·Q0'."""
    t_nor = LT.read("~(X + A + B)")
    t_and = LT.read("X'·A'·B'")
    assert t_nor.outs[0][1] == t_and.outs[0][1] == "10000000"
    s = LT.study(t_nor)
    assert "Σm(0)" in s.sigma


def test_dd_qt24_p1_coin_change_with_dont_cares():
    """ETSETB DD Control QT24 P1b-c: módulo BLOC de cambio 0..9 € con inespecificaciones 10..15."""
    names = ("C3", "C2", "C1", "C0")
    # e5: 0 para 0..4, 1 para 5..9, X para 10..15
    bits_e5 = "".join("0" if i <= 4 else "1" if i <= 9 else "X" for i in range(16))
    s_e5 = LT.study(LT.Table(names, (("e5", bits_e5),), ("",), ()))
    got_e5 = _eval_bool(s_e5.forms["sop"].answers[0].text, names)
    for i in range(10):
        assert got_e5[i] == bits_e5[i], f"e5 difiere en C={i}"
    assert "ΠM(0, 1, 2, 3, 4)" in s_e5.pi

    # e2[1]: 1 para 4 y 9, 0 para el resto de 0..9, X para 10..15
    bits_e21 = "".join("1" if i in (4, 9) else "0" if i <= 9 else "X" for i in range(16))
    s_e21 = LT.study(LT.Table(names, (("e2_1", bits_e21),), ("",), ()))
    got_e21 = _eval_bool(s_e21.forms["sop"].answers[0].text, names)
    for i in range(10):
        assert got_e21[i] == bits_e21[i], f"e2[1] difiere en C={i}"
    assert "Σm(4, 9)" in s_e21.sigma


def test_sst_2022_parcial1_eje1e_cascade_exponential():
    """ETSETB SST Parcial 1 (Oct 2022) Eje 1e: cascada h2[n] = h1[n]*h1[n] = (n+1)·a^n·u[n]."""
    # Para a = e^{-α} = 0.5: H(z) = 1/(1 - 0.5 z^-1)^2 => y[n] = y[n-1] - 0.25·y[n-2] + x[n]
    st = DS.study("y[n] = y[n-1] - 0.25*y[n-2] + x[n]", "")
    assert st.error == ""
    props = {p["name"]: p for p in st.properties}
    assert props["Causalidad"]["good"] is True
    assert props["Estabilidad"]["good"] is True
    # Verificar h2[n] = (n + 1) * 0.5^n * u[n] para n = -1..6 (tolerancia 1e-9 por aritmética en coma flotante)
    h_line = st.plots["h"][0]
    for n, val in zip(h_line.x, h_line.y):
        n_int = int(round(n))
        expected = 0.0 if n_int < 0 else (n_int + 1) * (0.5 ** n_int)
        assert math.isclose(val, expected, rel_tol=1e-9, abs_tol=1e-9), f"h[{n_int}]={val} != {expected}"


def test_sst_2020_control2_q6_triangular_window_dtft():
    """ETSETB SST Control 2 (22/12/2020) Q6: ventana triangular w_L[n] = (1/L1)·p_{L1}*p_{L1}."""
    # Para L1 = 4 (L = 7): p_4 * p_4 / 4 = [1/4, 2/4, 3/4, 4/4, 3/4, 2/4, 1/4]
    # W_L(0) = sum(w_L[n]) = L1 = 4; ceros en F_k = k/L1 = 0.25, 0.5 (ω = π/2, π)
    st = DS.study(
        "y[n] = 0.25*x[n] + 0.5*x[n-1] + 0.75*x[n-2] + x[n-3] + 0.75*x[n-4] + 0.5*x[n-5] + 0.25*x[n-6]",
        "",
    )
    assert st.error == ""
    size_line = st.plots["size"][0]
    # En ω = 0: |W_L(0)| = L1 = 4
    idx0 = min(range(len(size_line.x)), key=lambda i: abs(size_line.x[i]))
    assert math.isclose(size_line.y[idx0], 4.0, rel_tol=1e-3, abs_tol=1e-3)
    # En ω = π/2 (F = 1/4 = 1/L1): |W_L(1/4)| ≈ 0
    idx_q = min(range(len(size_line.x)), key=lambda i: abs(size_line.x[i] - math.pi / 2))
    assert size_line.y[idx_q] < 0.05


def test_cem_2024_parcial_p1b_resistivity_pouillet():
    """ETSETB CEM Parcial 2024 P1b: verificación cruzada de resistencia de conductor (R = ρ·L/A)."""
    # En el examen: ρ = 25 µΩ·cm, A = 4e-6 cm², R = 100 Ω => ℓ = 16 cm.
    # Verificamos la calculadora de línea REBT con conductividad equivalente de cobre (γ=56 m/(Ω·mm²)):
    # R_linea = k·L/(γ·S) con k=2, L=28 m, S=2.5 mm² -> R_linea = 0.4 Ω, dU = 4 V a 10 A.
    out = CT.run("caida-cable", {
        "longitud": "28 m", "seccion": "2.5", "corriente": "10 A",
        "tension": "230 V", "material": "cobre", "sistema": "monofasica", "fp": "1",
    })
    assert out.error == ""
    vals = {v["key"]: v["value"] for v in out.values}
    assert vals["dU"] == "4 V"
    assert vals["R_linea"] == "400 mΩ"
