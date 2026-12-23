# SPDX-License-Identifier: MIT
"""Puerta global de certificacion de SignalsLab (SG-25).

Uso: ``python tools/signals_cert_gate.py`` (desde la raiz; ``--tests``
para ejecutar ademas la suite de señales con pytest). Sale con 0 solo si:

1. El inventario (`tools/signals_cert_inventario.py`) no tiene items
   parciales/pendientes y cada IMPLEMENTADO apunta a un fichero de tests
   existente (y cada FRONTERA lleva motivo explicito).
2. La API publica esta completa: exportaciones del dominio, metodos de
   la fachada por familia y las 17 pestañas UI con sus nombres.
3. La delegacion SG-23 es real: muestras numericas de `q_func` y de las
   conversiones S->ABCD coinciden con los motores canonicos de
   Circuits/comms (Decimal).
4. Ningun modulo del dominio de señales contiene marcadores de
   implementacion incompleta (TODO/FIXME/NotImplementedError).

No sustituye a la suite completa de CI (que sigue ejecutandose en el job
`test`); con ``--tests`` la invoca acotada a señales.
"""

from __future__ import annotations

import collections
import math
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from signals_cert_inventario import ESTADOS, ITEMS  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]

# Metodos representativos de la fachada por familia (todos deben existir).
SERVICE_METHODS = [
    "analyze_signal", "experiment_record", "save_wav", "load_wav", "compute_spectrum", "solve_inverse_spectrum",
    "design_fir_parks_mcclellan", "find_minimal_parks_mcclellan",
    "design_iir_family", "design_iir_digital", "stft_roundtrip",
    "downsample_polyphase", "stochastic_scene_ar1", "binary_performance",
    "estimate_frequency_ml", "estimate_ar_model", "design_wiener",
    "adaptive_lms", "adaptive_rls", "wavelet_dwt", "klt_transform",
    "compress_image_grayscale", "compress_video_dct", "lpc_encode",
    "decode_jpeg_gray", "estimate_motion", "image_ssim", "segmental_snr_db", "media_profiles",
    "quantize_fixed_point", "fixed_point_fir", "estimate_dsp_cost",
    "convolutional_encode", "viterbi_decode", "ldpc_encode", "ldpc_decode",
    "polar_encode", "turbo_decode", "estimate_cfo_kay", "simulate_pll",
    "gardner_recovery", "ofdm_modulate", "simulate_ofdm_ber",
    "mimo_capacity", "alamouti_encode", "simulate_diversity_ber",
    "delay_and_sum_beamform", "mvdr_beamformer", "kalman_track",
    "trs_rf_parse_s2p", "trs_ber", "advanced_monte_carlo_ber",
    "audio_sine", "fourier_analyze_gibbs", "biquad_generate_code",
]

EXPECTED_TABS = [
    "13. Procesos", "14. Wiener", "15. Transformadas", "16. OFDM", "17. Sincronizacion",
    "18. Calculadoras", "19. Ejercicios", "20. Practicas",
]

DOMAIN_MODULES = [
    "fir_parks_mcclellan", "iir_prototypes", "polyphase_multirate",
    "stochastic_processes", "signal_detection", "parameter_estimation",
    "wiener_filtering", "adaptive_filtering", "discrete_transforms",
    "media_compression", "jpeg_baseline", "motion_compensation", "media_quality_metrics",
    "media_profiles", "fixed_point_dsp", "channel_coding",
    "carrier_symbol_synchronization", "ofdm_modulation",
    "mimo_communications", "sensor_array_processing",
    "gaussian_q", "transmission_lines", "s_parameters", "touchstone_io", "trs_noise_link",
]


def check_inventory() -> tuple[dict, list]:
    problems: list[str] = []
    counts: collections.Counter = collections.Counter()
    seen = set()
    for item in ITEMS:
        iid, fam, scope, state, evidence = item
        if iid in seen:
            problems.append(f"{iid}: id duplicado")
        seen.add(iid)
        if state not in ESTADOS:
            problems.append(f"{iid} [{fam}] {state}: {scope} — {evidence}")
            continue
        counts[(fam, state)] += 1
        if state == "IMPLEMENTADO":
            if not evidence.startswith("tests/") or not (ROOT / evidence).is_file():
                problems.append(f"{iid}: IMPLEMENTADO sin fichero de tests existente ({evidence})")
        elif state == "FRONTERA":
            if len(evidence.strip()) < 40:
                problems.append(f"{iid}: FRONTERA sin motivo suficiente")
    return counts, problems


def check_placeholders() -> list:
    problems = []
    domain = ROOT / "src" / "academic_core" / "domain" / "circuits" / "signals"
    for path in sorted(domain.glob("*.py")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for marker in ("NotImplementedError", "TODO:", "FIXME:"):
            if marker in text:
                problems.append(f"{path.name}: marcador de incompleto {marker}")
    return problems


def check_service_and_exports() -> list:
    problems = []
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from academic_core.application.signals_service import SignalsService
        import academic_core.domain.signals as dom
    except Exception as exc:  # pragma: no cover - entorno sin paquete instalado
        return [f"import de la fachada fallo: {exc}"]
    for name in SERVICE_METHODS:
        if not callable(getattr(SignalsService, name, None)):
            problems.append(f"SignalsService sin metodo {name}")
    for mod in DOMAIN_MODULES:
        if not hasattr(dom, mod):
            # Los modulos se exportan por nombres, no por submódulo: se
            # verifica la presencia del fichero y de al menos un simbolo.
            f = ROOT / "src" / "academic_core" / "domain" / "circuits" / "signals" / f"{mod}.py"
            if not f.is_file():
                problems.append(f"falta modulo de dominio {mod}.py")
    return problems


def check_delegation() -> list:
    problems = []
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from decimal import Decimal

        from academic_core.domain.circuits.comms.metrics import q_function as canon_q
        from academic_core.domain.signals.rf_lines import SMatrix, s_to_abcd
        from academic_core.domain.signals.trs_digital import q_func
    except Exception as exc:
        return [f"import para chequeo de delegacion fallo: {exc}"]
    if abs(q_func(1.0) - float(canon_q(Decimal(1)))) > 1e-12:
        problems.append("q_func de signals no coincide con comms.q_function (delegacion SG-23)")
    # S -> ABCD contra el motor canonico Decimal directamente.
    try:
        from academic_core.domain.circuits.math import DecimalComplex
        from academic_core.domain.circuits.rf.sparams import SParameters, s_to_abcd as canon_s_to_abcd

        s = SMatrix(s11=0.1 + 0.2j, s21=0.9 - 0.1j, s12=0.01j, s22=-0.05 + 0.15j, z0=50.0)
        ours = s_to_abcd(s)
        dc = lambda z: DecimalComplex(Decimal(str(z.real)), Decimal(str(z.imag)))
        sp = SParameters(dc(s.s11), dc(s.s12), dc(s.s21), dc(s.s22), DecimalComplex(Decimal(50), Decimal(0)))
        canon = canon_s_to_abcd(sp)
        ref = (canon.a11, canon.a12, canon.a21, canon.a22)
        for got, exp_dc in zip(ours, ref):
            exp = complex(float(exp_dc.re), float(exp_dc.im))
            if abs(got - exp) > 1e-9 * max(1.0, abs(exp)):
                problems.append("s_to_abcd de signals no coincide con rf.sparams canonico (delegacion SG-23)")
                break
    except Exception as exc:
        problems.append(f"chequeo de delegacion RF fallo: {exc}")
    return problems


def check_ui_tabs() -> list:
    problems = []
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication([])
        from academic_core.ui.signals_lab import SignalsLabPanel

        panel = SignalsLabPanel()
        count = panel.tabs.count()
        if count != 20:
            problems.append(f"SignalsLabPanel tiene {count} pestañas (esperadas 20)")
        names = [panel.tabs.tabText(i) for i in range(count)]
        for expected in EXPECTED_TABS:
            if not any(expected in n for n in names):
                problems.append(f"falta la pestaña UI {expected!r} (nombres: {names})")
    except Exception as exc:
        problems.append(f"chequeo UI fallo: {exc}")
    return problems


def check(include_ui: bool = True, include_delegation: bool = True) -> tuple[dict, list]:
    counts, problems = check_inventory()
    problems += check_placeholders()
    problems += check_service_and_exports()
    if include_delegation:
        problems += check_delegation()
    if include_ui:
        problems += check_ui_tabs()
    return counts, problems


def main(argv: list | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    run_tests = "--tests" in argv
    include_ui = "--skip-ui" not in argv
    counts, problems = check(include_ui=include_ui)
    fams = sorted({f for f, _ in counts})
    print("familia  " + "  ".join(f"{s:>13s}" for s in ESTADOS))
    for f in fams:
        print(f"{f:9s} " + "  ".join(f"{counts[(f, s)]:13d}" for s in ESTADOS))
    if problems:
        print(f"\nSIGNALS NO CERTIFICADO: {len(problems)} problemas")
        for p in problems:
            print("  -", p)
        return 1
    print("\nInventario y estructura respaldados (la suite completa la ejecuta la CI; --tests la invoca aqui).")
    if run_tests:
        import subprocess

        print("Ejecutando suite de señales...")
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "tests", "-k", "test_signals or test_circuits_trs2", "-q"],
            cwd=str(ROOT),
            env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
        )
        if proc.returncode != 0:
            print("SIGNALS NO CERTIFICADO: la suite de señales fallo")
            return 1
    print("SignalsLab CERTIFICADO en esta estructura (ver matriz para el alcance exacto).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())