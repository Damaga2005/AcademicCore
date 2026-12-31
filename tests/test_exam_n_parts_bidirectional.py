# SPDX-License-Identifier: MIT
"""Pruebas de resolución de N apartados consecutivos, despeje inverso bidireccional y cadenas simbólicas."""

from __future__ import annotations

import math

import pytest

from academic_core.application.deductive_chain import Law, deduce
from academic_core.application.exam_solver import solve_exam, split_exam_parts


def _val(part, key: str) -> float:
    for q in part.values:
        if q.key == key and isinstance(q.value, (int, float)):
            return float(q.value)
    raise KeyError(f"{key} not in {[q.key for q in part.values]}")


def test_split_arbitrary_n_parts_letters_numbers_roman_and_guards():
    # 12 apartados con letras a) .. l)
    letters = "Datos base. " + " ".join(f"{chr(ord('a') + i)}) Calcula la magnitud {i + 1}." for i in range(12))
    stem, ps = split_exam_parts(letters)
    assert stem == "Datos base."
    assert len(ps) == 12
    assert [p.label for p in ps] == [chr(ord("a") + i) for i in range(12)]

    # 12 apartados numerados 1) .. 12)
    nums = "Enunciado. " + " ".join(f"{i}) Halla el valor del paso {i}." for i in range(1, 13))
    _, ps_n = split_exam_parts(nums)
    assert len(ps_n) == 12
    assert [p.label for p in ps_n] == [str(i) for i in range(1, 13)]

    # Apartados romanos i) .. v)
    rom = "Sistema. i) Calcula x. ii) Calcula y. iii) Calcula z. iv) Calcula w. v) Calcula u."
    _, ps_r = split_exam_parts(rom)
    assert [p.label for p in ps_r] == ["i", "ii", "iii", "iv", "v"]

    # Guardas intactas: opciones tipo test y referencias «como en el apartado b)»
    _, ps_mc = split_exam_parts("Pregunta: a) 0 b) 1 c) 2 d) 3")
    assert len(ps_mc) == 1


def test_bidirectional_inverse_deduction_all_labs():
    # Señales: 2 saltos inversos (C_bps, B_Hz -> SNR_lin -> SNR_dB)
    # B = 20 MHz, C = 100 Mbps => C/B = 5 => 1 + SNR_lin = 32 => SNR_lin = 31 => SNR_dB = 10*log10(31) = 14.9136 dB
    s_sig = solve_exam(
        "Un canal tiene ancho de banda B = 20 MHz y capacidad C = 100 Mbps. Calcula la relación señal-ruido SNR en dB.",
        "signals",
    )
    assert s_sig.all_solved
    assert _val(s_sig.parts[0], "SNR_dB") == pytest.approx(10.0 * math.log10(31.0), rel=1e-3)

    # Circuitos 1: RLC inverso (f0 = 1 MHz, L = 10 uH -> C)
    s_rlc = solve_exam(
        "Un circuito RLC resonante tiene f0 = 1 MHz y L = 10 uH. Calcula la capacidad C.",
        "circuits",
    )
    assert s_rlc.all_solved
    c_expected = 1.0 / ((2.0 * math.pi * 1e6) ** 2 * 10e-6)
    assert _val(s_rlc.parts[0], "C") == pytest.approx(c_expected, rel=1e-3)

    # Circuitos 2: Potencia AC híbrida (forward S_VA + inverse pf)
    s_pf = solve_exam(
        "Una carga AC tiene V_rms = 230 V, I_rms = 10 A y P_ac = 1840 W. Calcula el factor de potencia.",
        "circuits",
    )
    assert s_pf.all_solved
    assert _val(s_pf.parts[0], "pf") == pytest.approx(0.8, rel=1e-3)

    # Aeroespacial: Tsiolkovsky inverso (Δv = 3000 m/s, Isp = 300 s, mf = 1000 kg -> m0_kg)
    s_aero = solve_exam(
        "Un cohete requiere Δv = 3000 m/s con Isp = 300 s y masa final mf = 1000 kg. Calcula la masa inicial m0.",
        "aerospace",
    )
    assert s_aero.all_solved
    m0_expected = 1000.0 * math.exp(3000.0 / (300.0 * 9.80665))
    assert _val(s_aero.parts[0], "m0_kg") == pytest.approx(m0_expected, rel=1e-3)

    # Lógica digital: 2 saltos inversos (f_max = 200 MHz -> T_min = 5 ns -> t_comb = 3.5 ns)
    s_dig = solve_exam(
        "Un circuito secuencial opera a f_max = 200 MHz con t_cq = 1 ns y t_setup = 0.5 ns. Calcula el retardo combinacional t_comb.",
        "digital",
    )
    assert s_dig.all_solved
    assert _val(s_dig.parts[0], "t_comb_max") == pytest.approx(3.5, rel=1e-3)


def test_ten_consecutive_parts_chained_and_local_override():
    # Examen encadenado de 10 apartados consecutivos (a..j) con ecuaciones explícitas, sistema y despeje inverso local
    exam = (
        "En un sistema se cumple 2*x + y = 10, x - y = 2, a1 = x^2 + y^2, a2 = a1 + 5, "
        "a3 = 2*a2, a4 = a3 - 10, a5 = sqrt(a4 + 19), a6 = a5^2, a7 = a6 / 5, a8 = a7 + x, a9 = a8 * y. "
        "a) Halla x e y. "
        "b) Calcula a1. "
        "c) Calcula a2. "
        "d) Calcula a3. "
        "e) Calcula a4. "
        "f) Calcula a5. "
        "g) Calcula a6. "
        "h) Calcula a7. "
        "i) Calcula a8. "
        "j) Si ahora a3 = 100, halla el valor correspondiente de a2."
    )
    sol = solve_exam(exam, "maths")
    assert len(sol.parts) == 10
    assert sol.all_solved, [(p.label, p.solved, p.error) for p in sol.parts]
    # x = 4, y = 2 -> a1 = 20 -> a2 = 25 -> a3 = 50 -> a4 = 40 -> a5 = sqrt(59) -> a6 = 59 -> a7 = 11.8 -> a8 = 15.8
    assert _val(sol.by_label("a"), "x") == pytest.approx(4.0, rel=1e-6)
    assert _val(sol.by_label("a"), "y") == pytest.approx(2.0, rel=1e-6)
    assert _val(sol.by_label("b"), "a1") == pytest.approx(20.0, rel=1e-6)
    assert _val(sol.by_label("c"), "a2") == pytest.approx(25.0, rel=1e-6)
    assert _val(sol.by_label("d"), "a3") == pytest.approx(50.0, rel=1e-6)
    assert _val(sol.by_label("e"), "a4") == pytest.approx(40.0, rel=1e-6)
    assert _val(sol.by_label("f"), "a5") == pytest.approx(math.sqrt(59.0), rel=1e-6)
    assert _val(sol.by_label("g"), "a6") == pytest.approx(59.0, rel=1e-6)
    assert _val(sol.by_label("h"), "a7") == pytest.approx(11.8, rel=1e-6)
    assert _val(sol.by_label("i"), "a8") == pytest.approx(15.8, rel=1e-6)
    # Override local en j): a3 = 100 => a2 = 50
    assert _val(sol.by_label("j"), "a2") == pytest.approx(50.0, rel=1e-6)


def test_inverse_deduction_fails_closed_on_ambiguous_roots():
    # Función no monótona en (0, 1): x*(1 - x) = 0.2 tiene dos raíces positivas -> debe fallar cerrado
    ambig_law = Law("ambig", "Producto p(1-p)", ("p",), "y", "y", "", "y = p(1-p)", lambda s: s["p"] * (1.0 - s["p"]) if 0 < s["p"] < 1 else None)
    res = deduce({"y": 0.2}, ["p"], [ambig_law])
    assert "p" in res.missing
    assert not res.reached
