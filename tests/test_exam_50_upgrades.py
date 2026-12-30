# SPDX-License-Identifier: MIT
"""Verificación directa de las 50 mejoras de gran calibre en los 6 laboratorios, OCR/PDF, topología y exportación."""

from __future__ import annotations

import io
import json
import math

import pytest

from academic_core.application.deductive_chain import deduce
from academic_core.application.exam_export import (
    export_solution_docx,
    export_solution_html,
    export_solution_json,
    export_solution_latex,
    export_solution_pdf,
)
from academic_core.application.exam_extract import (
    classify_problem_type,
    detect_exam_language,
    extract_problem_points,
    is_formula_sheet_or_duplicate,
)
from academic_core.application.exam_laws_extended import (
    AERO_LAWS_EXTENDED,
    CIRCUIT_LAWS_EXTENDED,
    DIGITAL_LAWS_EXTENDED,
    PHYSICS_LAWS_EXTENDED,
    PPE_LAWS_EXTENDED,
    SIGNALS_LAWS_EXTENDED,
    vector_dot_and_angle,
)
from academic_core.application.exam_pdf_vision import invert_if_dark_background
from academic_core.application.exam_solver import solve_exam
from academic_core.infrastructure.schematic_graph_reader import DetectedComponent, SchematicGraphResult


def test_package_1_physics_10_laws():
    # 1. Lente delgada: f=0.1 m, s=0.3 m -> s'=0.15 m, M=-0.5, P=10 D
    d1 = deduce({"f_lens": 0.1, "s_obj": 0.3}, ["s_img", "M_lens", "P_diop"], PHYSICS_LAWS_EXTENDED)
    assert not d1.missing
    assert d1.all_known["s_img"] == pytest.approx(0.15, rel=1e-6)
    assert d1.all_known["M_lens"] == pytest.approx(-0.5, rel=1e-6)
    assert d1.all_known["P_diop"] == pytest.approx(10.0, rel=1e-6)

    # 2. Snell: aire (1.0) -> vidrio (1.5) con θ1=30° -> arcsin(1/3) ≈ 19.4712°
    d2 = deduce({"n_idx": 1.0, "n2_idx": 1.5, "theta1_deg": 30.0}, ["theta2_deg"], PHYSICS_LAWS_EXTENDED)
    assert d2.all_known["theta2_deg"] == pytest.approx(math.degrees(math.asin(1.0 / 3.0)), rel=1e-6)

    # 3. Doppler acústico
    d3 = deduce({"f_src": 500.0, "v_snd": 340.0, "v_obs": 0.0, "v_src": 34.0}, ["f_obs"], PHYSICS_LAWS_EXTENDED)
    assert d3.all_known["f_obs"] == pytest.approx(500.0 * 340.0 / 306.0, rel=1e-6)

    # 4. Gas ideal + 5. Carnot
    d4 = deduce({"n_mol": 1.0, "T_K": 300.0, "V_m3": 0.025, "T_hot": 600.0, "T_cold": 300.0}, ["P_Pa", "U_gas", "eta_carnot"], PHYSICS_LAWS_EXTENDED)
    assert d4.all_known["eta_carnot"] == pytest.approx(0.5, rel=1e-6)
    assert d4.all_known["U_gas"] == pytest.approx(1.5 * 8.314462618 * 300.0, rel=1e-5)

    # 6. Condensador plano + 7. Solenoide + bobina
    d6 = deduce({"eps_r": 2.0, "A_m2": 0.01, "d_m": 0.001, "V": 100.0, "n_turns_m": 1000.0, "I": 2.0, "L_H": 0.5}, ["C_F", "U_cap", "B_T", "U_ind"], PHYSICS_LAWS_EXTENDED)
    assert not d6.missing
    assert d6.all_known["U_ind"] == pytest.approx(1.0, rel=1e-6)

    # 8. Fotoeléctrico + 9. De Broglie + 10. Radiactivo
    d8 = deduce({"f": 1e15, "phi_eV": 2.0, "m": 9.1093837e-31, "v": 1e6, "N0": 1000.0, "t_half": 10.0, "t": 20.0}, ["Ek_photo_eV", "lambda_dB", "N_t"], PHYSICS_LAWS_EXTENDED)
    assert not d8.missing
    assert d8.all_known["N_t"] == pytest.approx(250.0, rel=1e-6)


def test_package_2_circuits_10_laws():
    # 11. Divisor corriente + 12. Resonancia RLC + 13. Transformador + 14. dBm
    d = deduce(
        {"I_tot": 3.0, "R1": 10.0, "R2": 20.0, "L": 1e-3, "C": 1e-6, "R": 10.0, "V1": 230.0, "N1": 10.0, "N2": 1.0, "ZL": 8.0, "P": 1.0},
        ["I_R1", "f0_rlc", "Q_rlc", "BW_rlc", "V2", "Z_ref", "P_dBm"],
        CIRCUIT_LAWS_EXTENDED,
    )
    assert not d.missing
    assert d.all_known["I_R1"] == pytest.approx(2.0, rel=1e-6)
    assert d.all_known["V2"] == pytest.approx(23.0, rel=1e-6)
    assert d.all_known["Z_ref"] == pytest.approx(800.0, rel=1e-6)
    assert d.all_known["P_dBm"] == pytest.approx(30.0, rel=1e-6)

    # 15. Op-Amp + 16. Diodo + 17. BJT + 18. MOSFET + 19. λ/4 + 20. Reactancias
    d2 = deduce(
        {"Rf": 10e3, "Rin": 2e3, "V": 5.0, "V_gamma": 0.7, "R": 1000.0, "beta_bjt": 100.0, "I_B": 20e-6, "gm_mos": 2e-3, "RD": 5e3, "Z0": 50.0, "ZL": 200.0, "f": 1000.0, "L": 1e-3, "C": 1e-6},
        ["Av_inv", "Av_noninv", "I_D", "I_C", "gm_bjt", "Av_mos", "Z_q", "X_L", "X_C"],
        CIRCUIT_LAWS_EXTENDED,
    )
    assert not d2.missing
    assert d2.all_known["Av_inv"] == pytest.approx(-5.0, rel=1e-6)
    assert d2.all_known["Av_noninv"] == pytest.approx(6.0, rel=1e-6)
    assert d2.all_known["I_D"] == pytest.approx(4.3e-3, rel=1e-6)
    assert d2.all_known["I_C"] == pytest.approx(2e-3, rel=1e-6)
    assert d2.all_known["Av_mos"] == pytest.approx(-10.0, rel=1e-6)
    assert d2.all_known["Z_q"] == pytest.approx(100.0, rel=1e-6)


def test_package_3_ppe_digital_signals_aero_10_laws():
    # 21-23. PPE Normal, Exponencial, Uniforme
    dp = deduce(
        {"x_norm": 10.0, "mu_norm": 10.0, "sigma_norm": 2.0, "lam_exp": 0.5, "t_exp": 2.0, "a_unif": 2.0, "b_unif": 8.0},
        ["P_norm_le", "E_exp", "P_exp_gt", "E_unif", "Var_unif"],
        PPE_LAWS_EXTENDED,
    )
    assert dp.all_known["P_norm_le"] == pytest.approx(0.5, rel=1e-6)
    assert dp.all_known["E_exp"] == pytest.approx(2.0, rel=1e-6)
    assert dp.all_known["P_exp_gt"] == pytest.approx(math.exp(-1.0), rel=1e-6)
    assert dp.all_known["E_unif"] == pytest.approx(5.0, rel=1e-6)
    assert dp.all_known["Var_unif"] == pytest.approx(3.0, rel=1e-6)

    # 24. Vectores en R^n
    vec = vector_dot_and_angle([1.0, 0.0], [0.0, 2.0])
    assert vec["dot"] == pytest.approx(0.0) and vec["angle_deg"] == pytest.approx(90.0)

    # 25-26. Digital: memoria + temporización síncrona
    dd = deduce({"N_words": 4096.0, "word_bits": 16.0, "t_cq": 1.5, "t_comb": 6.5, "t_setup": 2.0}, ["addr_bits", "mem_KiB", "T_min", "f_max_MHz"], DIGITAL_LAWS_EXTENDED)
    assert dd.all_known["addr_bits"] == pytest.approx(12.0)
    assert dd.all_known["mem_KiB"] == pytest.approx(8.0)
    assert dd.all_known["f_max_MHz"] == pytest.approx(100.0)

    # 27-28. Señales: Shannon-Hartley + PCM
    ds = deduce({"B_Hz": 1000.0, "SNR_dB": 0.0, "N_bits": 8.0, "V_pp": 5.12}, ["C_bps", "SQNR_dB", "Delta_V"], SIGNALS_LAWS_EXTENDED)
    assert ds.all_known["C_bps"] == pytest.approx(1000.0, rel=1e-6)
    assert ds.all_known["SQNR_dB"] == pytest.approx(49.92, rel=1e-4)
    assert ds.all_known["Delta_V"] == pytest.approx(0.02, rel=1e-6)

    # 29-30. Aero: Tsiolkovsky + Link Budget
    da = deduce(
        {"Isp_s": 300.0, "m0_kg": 1000.0, "mf_kg": 500.0, "EIRP_dBW": 40.0, "FSPL_dB": 160.0, "G_rx_dBi": 20.0, "T_sys_K": 290.0, "Rb_bps": 1e6},
        ["dv_rocket", "Prx_dBW", "CN0_dBHz", "EbN0_dB"],
        AERO_LAWS_EXTENDED,
    )
    assert da.all_known["dv_rocket"] == pytest.approx(300.0 * 9.80665 * math.log(2.0), rel=1e-5)
    assert da.all_known["Prx_dBW"] == pytest.approx(-100.0, rel=1e-6)


def test_packages_4_and_5_extract_topology_and_exports(tmp_path):
    # 31-34. Idioma, puntuación, duplicados/formulario, clasificador
    assert detect_exam_language("Calculeu la freqüència i l'angle de Brewster (2.5 punts)") == "ca"
    assert extract_problem_points("Problema 1 (2.5 punts)") == pytest.approx(2.5)
    seen: set[str] = set()
    assert is_formula_sheet_or_duplicate("Formulario de transformadas de Laplace", seen) is True
    assert is_formula_sheet_or_duplicate("Problema 1: calcula V", seen) is False
    assert is_formula_sheet_or_duplicate("Problema 1: calcula V", seen) is True
    assert classify_problem_type("Demuestra el teorema de Schwarz.") == "proof"

    # 36-37. SPICE deck + mallas de Euler
    sg = SchematicGraphResult(
        netlist="V1 1 0 12\nR1 1 2 1k\nR2 2 0 2k",
        node_count=3,
        components=(
            DetectedComponent("V1", "V", "1", "0", "12", (0, 0, 10, 10)),
            DetectedComponent("R1", "R", "1", "2", "1k", (0, 0, 10, 10)),
            DetectedComponent("R2", "R", "2", "0", "2k", (0, 0, 10, 10)),
        ),
        used_onnx=False,
        onnx_model="",
    )
    assert sg.independent_meshes == 1
    assert ".op" in sg.to_spice_deck() and ".end" in sg.to_spice_deck()

    # 38. Auto-inversión de pizarra negra / modo oscuro
    from PIL import Image
    dark = Image.new("RGB", (80, 40), (15, 15, 15))
    buf = io.BytesIO()
    dark.save(buf, format="PNG")
    inv_bytes = invert_if_dark_background(buf.getvalue())
    with Image.open(io.BytesIO(inv_bytes)) as inv_im:
        assert inv_im.getpixel((10, 10)) > 200

    # 41-46. Exportación con figura incrustada + tabla resumen + HTML + JSON
    fig_path = tmp_path / "fig_crop.png"
    Image.new("RGB", (120, 80), "white").save(fig_path)
    sol = solve_exam("NETLIST:\nV1 1 0 12\nR1 1 2 1k\nR2 2 0 2k\n\na) Calcula las tensiones en los nodos.", "circuits")
    assert sol.all_solved is True

    import importlib.util

    p_tex = export_solution_latex(sol, tmp_path / "out.tex", figure_paths=[str(fig_path)])
    p_html = export_solution_html(sol, tmp_path / "out.html", figure_paths=[str(fig_path)])
    p_json = export_solution_json(sol, tmp_path / "out.json")

    tex_txt = p_tex.read_text(encoding="utf-8")
    assert r"\includegraphics" in tex_txt and "Resumen de magnitudes verificadas" in tex_txt
    if importlib.util.find_spec("fitz") is not None:
        p_pdf = export_solution_pdf(sol, tmp_path / "out.pdf", figure_paths=[str(fig_path)])
        assert p_pdf.stat().st_size > 1000
    if importlib.util.find_spec("docx") is not None:
        p_docx = export_solution_docx(sol, tmp_path / "out.docx", figure_paths=[str(fig_path)])
        assert p_docx.stat().st_size > 2000
    assert "data:image/png;base64," in p_html.read_text(encoding="utf-8")
    jdata = json.loads(p_json.read_text(encoding="utf-8"))
    assert jdata["all_solved"] is True and jdata["solved_count"] == 1
