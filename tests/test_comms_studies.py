# SPDX-License-Identifier: MIT
"""Los cuatro estudios de «Comunicaciones» y lo que se añadió al motor para ellos.

Oráculos que no comparten código con el motor: ``scipy.special`` (erfc, jv), simulaciones con generador propio,
transformadas de la señal muestreada y las tablas de sustitución de HDB3 de la norma G.703."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.special import erfc, jv

from academic_core.application import analog_modulation_study as AM
from academic_core.application import digital_link_study as DL
from academic_core.application import line_code_study as LC
from academic_core.application import noise_cascade_study as NC
from academic_core.domain.signals import line_codes as L
from academic_core.domain.signals.eye_pattern import eye, raised_cosine
from academic_core.domain.signals.gray_ber import points, psk_ber, qam_ber
from academic_core.domain.signals.trs_analog import bessel_j
from academic_core.domain.signals.trs_digital import LineCodeType, compute_line_code_psd_result, generate_eye_diagram_traces


def kpi(s, name):
    return next(k["value"] for k in s.kpi if k["name"] == name)


# ---------------------------------------------------------------- motor

def test_bessel_against_scipy():
    for x in (0, 0.5, 3, 7.99, 8.01, 15, 20, 30, 50, 200):
        for n in range(-6, int(x) + 20):
            assert bessel_j(n, x) == pytest.approx(jv(n, x), abs=1e-12)
    assert bessel_j(3, -20) == pytest.approx(jv(3, -20), abs=1e-12)


def _by_hand(kind, M, db, n, rng):
    """Montecarlo escrito aparte: Gray por reflexión, no con i ^ (i >> 1)."""
    def gray(bits):
        return [""] if bits == 0 else ["0" + g for g in gray(bits - 1)] + ["1" + g for g in reversed(gray(bits - 1))]
    k = int(math.log2(M))
    if kind == "psk":
        c, tags = np.exp(2j * np.pi * np.arange(M) / M), gray(k)
    else:
        side = math.isqrt(M)
        level, g = np.arange(1 - side, side, 2), gray(k // 2)
        c, tags = np.array([a + 1j * b for a in level for b in level]), [p + q for p in g for q in g]
    c = c / np.sqrt(np.mean(np.abs(c) ** 2))
    tags = np.array([[int(b) for b in t] for t in tags])
    sent = rng.integers(0, M, n)
    got = c[sent] + (rng.normal(size=n) + 1j * rng.normal(size=n)) * math.sqrt(1 / (2 * k * 10 ** (db / 10)))
    read = np.argmin(np.abs(got[:, None] - c), axis=1)
    return float(np.mean(tags[sent] != tags[read]))


@pytest.mark.parametrize("kind, M", [("psk", 8), ("psk", 16), ("qam", 16), ("qam", 64)])
@pytest.mark.parametrize("db", [0, 5, 9])
def test_the_exact_ber_against_a_simulation(kind, M, db):
    n = 200000
    p = (psk_ber if kind == "psk" else qam_ber)(M, 10 ** (db / 10))
    k = math.log2(M)
    assert _by_hand(kind, M, db, n, np.random.default_rng(M + db)) == pytest.approx(p, abs=5 * math.sqrt(p / n) + 1e-9), k


def test_the_exact_ber_against_the_closed_forms():
    for db in range(-5, 13):
        g = 10 ** (db / 10)
        for v in (psk_ber(2, g), psk_ber(4, g), qam_ber(4, g)):
            assert v == pytest.approx(erfc(math.sqrt(g)) / 2, rel=1e-6)
        q = [erfc(m * math.sqrt(0.4 * g)) / 2 for m in (1, 3, 5)]            # 16-QAM, la fórmula de tres términos de Cho y Yoon
        assert qam_ber(16, g) == pytest.approx((3 * q[0] + 2 * q[1] - q[2]) / 4, rel=1e-9)
    from academic_core.domain.signals.trs_digital import ber_square_qam
    for M in (4, 16, 64, 256):                                               # con mucha señal: antes salía la mitad
        for db in (14, 20, 25, 30):
            assert qam_ber(M, 10 ** (db / 10)) == pytest.approx(ber_square_qam(M, db), rel=1e-9, abs=0)
    for bad in (3, 8, 2, 0):
        with pytest.raises(ValueError):
            qam_ber(bad, 1.0)
    with pytest.raises(ValueError):
        psk_ber(6, 1.0)
    with pytest.raises(ValueError):
        psk_ber(8, -1.0)


@pytest.mark.parametrize("kind, M", [("psk", 2), ("psk", 4), ("psk", 8), ("qam", 16), ("qam", 256)])
def test_the_points(kind, M):
    c, labels = points(kind, M)
    assert np.mean(np.abs(c) ** 2) == pytest.approx(1) and sorted(labels) == list(range(M))
    d = np.abs(c[:, None] - c)
    near = np.min(d + 9 * np.eye(M))
    assert all(int(labels[i] ^ labels[j]).bit_count() == 1 for i in range(M) for j in range(M) if i != j and d[i, j] < near * 1.001)


def test_the_eye():
    n = np.arange(1, 8)
    for a in (0, 0.25, 0.5, 1):
        assert np.max(np.abs(raised_cosine(n, a))) < 1e-12 and raised_cosine(np.array([0.0]), a)[0] == pytest.approx(1)
    assert raised_cosine(np.array([1.0]), 0.5)[0] == pytest.approx(0, abs=1e-12)
    assert raised_cosine(np.array([1 / 0.7]), 0.35)[0] == pytest.approx(raised_cosine(np.array([1 / 0.7 + 1e-6]), 0.35)[0], abs=1e-5)
    widths = [eye(2, a).width for a in (0, 0.35, 1)]
    assert widths == sorted(widths) and widths[-1] == pytest.approx(1, abs=1e-6)   # con α = 1 todos los cruces caen a mitad de símbolo
    assert eye(4, 0.35).opening == pytest.approx(1) and eye(2, 0.35, 1.0).opening < 0.7
    old = [generate_eye_diagram_traces(alpha=a, num_traces=200).eye_width for a in (0.0, 0.35, 1.0)]
    assert old == sorted(old) and old[-1] == pytest.approx(1, abs=1e-6)            # antes salía 1, 0,825 y 0,5: al revés
    with pytest.raises(ValueError):
        eye(1, 0.5)


def test_rz_has_a_line_at_the_bit_rate():
    r = compute_line_code_psd_result(LineCodeType.RZ_UNIPOLAR, [0.0, 1000.0, 3500.0], rb=1000.0, amplitude=2.0)
    bits = np.random.default_rng(1).integers(0, 2, 8192)
    x = 2 * np.repeat(bits, 32) * np.tile(np.r_[np.ones(16), np.zeros(16)], 8192)
    X = np.abs(np.fft.fft(x) / len(x)) ** 2
    for f, w in r.spectral_lines:
        assert X[round(f / 1000 * 8192)] == pytest.approx(w, rel=0.08)
    assert [f for f, _w in r.spectral_lines] == [0.0, 1000.0, 3000.0]


# ---------------------------------------------------------------- códigos de línea

def test_hdb3():
    assert L.hdb3([1, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1]) == [1, 0, 0, 0, 1, -1, 1, -1, 0, 0, -1, 1, 0, 0, 1, -1]
    rng = np.random.default_rng(4)
    for _ in range(300):
        b = (rng.integers(0, 2, 80) * rng.integers(0, 2, 80)).tolist()
        v = L.hdb3(b)
        assert L.undo_hdb3(v) == b and "0000" not in "".join(str(abs(x)) for x in v)
        broken, last = [], 0
        for x in v:
            if x and x == last:
                broken.append(x)
            last = x or last
        assert all(p == -q for p, q in zip(broken, broken[1:], strict=False)) and abs(sum(v)) <= 2


@pytest.mark.parametrize("code", [c for c, _n in L.CODES])
def test_the_spectrum_against_a_periodogram(code):
    """Con una FFT de la onda muestreada, que no usa ni las fórmulas ni la estimación del motor."""
    bits = np.random.default_rng(8).integers(0, 2, 512 * 64)
    x = np.repeat(L.halves(bits, code), 8).reshape(512, -1)                   # 16 muestras por bit, tramos de 64 bits
    P = np.mean(np.abs(np.fft.fft(x, axis=1) / 16) ** 2, axis=0) / 64
    k = np.array([n for n in range(3, 160) if n % 64 not in (0, 1, 63)])
    s = L.spectrum(code, k / 64)
    assert np.max(np.abs(P[k] * np.sinc(k / 1024) ** 2 - s.density)) < 0.2 * max(0.25, s.density.max())
    assert np.mean(np.abs(P[k] - s.density)) < 0.04 * max(0.25, s.density.max())


def test_the_waves():
    b = [1, 0, 1, 1, 0]
    want = {"nrz_unipolar": "1100111100", "nrz_polar": "++--++++--", "nrzi": "++++--++++", "rz_unipolar": "1000101000", "rz_polar": "+0-0+0+0-0", "ami": "++00--++00", "ami_rz": "+000-0+000", "manchester": "-++--+-++-", "manchester_diff": "-+-++--+-+"}
    for code, text in want.items():
        assert L.halves(b, code).tolist() == [{"+": 1, "1": 1, "-": -1, "0": 0}[c] for c in text], code
    assert L.longest_still(L.halves([1, 0, 0, 0, 1], "ami")) == 3
    with pytest.raises(Exception, match="código"):
        L.halves(b, "nada")


@pytest.mark.parametrize("args, text", [(("ami", "", "1", "1"), "bits"), (("ami", "102", "1", "1"), "ceros y unos"), (("ami", "1" * 65, "1", "1"), "64"), (("ami", "1", "0", "1"), "Rb"), (("nada", "1", "1", "1"), "código")])
def test_wrong_line_codes(args, text):
    assert text in LC.study(*args).error


# ---------------------------------------------------------------- digital

def test_what_each_modulation_needs():
    s = DL.study("qam16", "1000000", "0,25", "10", "0,00001", "")
    assert s.error == "" and all(c["ok"] for c in s.checks)
    assert kpi(s, "Símbolos por segundo") == "250 kBd" and kpi(s, "Banda ocupada") == "312,5 kHz"
    for _id, _name, fam, M in DL.KINDS:
        db = DL.required(fam, M, 1e-5)
        assert DL.ber(fam, M, 10 ** (db / 10)) == pytest.approx(1e-5, rel=1e-6)
    assert DL.required("psk", 2, 1e-5) == pytest.approx(9.588, abs=2e-3)
    assert DL.shannon(1) == pytest.approx(0) and DL.shannon(1e-6) == pytest.approx(10 * math.log10(math.log(2)), abs=1e-4)


def test_no_room_and_below_shannon():
    s = DL.study("qpsk", "1000000", "0,25", "", "0,001", "320000")
    assert any("16-PSK" in n or "16-QAM" in n for n in s.notes)
    s = DL.study("qam256", "1000000", "0,25", "5", "0,001", "1000")
    assert any("ni con 256-QAM" in n for n in s.notes) and any("Shannon" in n for n in s.notes)
    assert DL.study("bpsk", "1000", "0", "", "0,001", "").error == ""


def test_what_is_not_simulated_is_said():
    s = DL.study("qpsk", "1000", "0,5", "12", "0,001", "")
    assert any("no se ha podido comprobar" in n for n in s.notes) and not any("Simulando" in c["text"] for c in s.checks)


@pytest.mark.parametrize("args, text", [(("x", "1", "0", "", "0,1", ""), "modulación"), (("qpsk", "1e", "0", "", "0,1", ""), "Rb"), (("qpsk", "1", "2", "", "0,1", ""), "α"), (("qpsk", "1", "0", "a", "0,1", ""), "Eb/N0"), (("qpsk", "1", "0", "", "0,6", ""), "BER"), (("qpsk", "1", "0", "", "", ""), "Falta")])
def test_wrong_links(args, text):
    assert text in DL.study(*args).error


# ---------------------------------------------------------------- analógica

@pytest.mark.parametrize("kind, x", [("am", 0.6), ("am", 1.4), ("dsb", 1), ("usb", 1), ("lsb", 0.7), ("fm", 0.2), ("fm", 5), ("fm", 30), ("pm", 2)])
def test_the_lines_against_the_fft_of_the_real_signal(kind, x):
    """La señal real muestreada, con fc = 400·fm, y su FFT: no se usa la envolvente del estudio."""
    n = np.arange(4096) / 4096
    m, w = np.cos(2 * np.pi * n), 2 * np.pi * 400 * n
    hilbert = np.sin(2 * np.pi * n)
    s = {"am": (1 + x * m) * np.cos(w), "dsb": x * m * np.cos(w), "usb": x / 2 * (m * np.cos(w) - hilbert * np.sin(w)), "lsb": x / 2 * (m * np.cos(w) + hilbert * np.sin(w))}.get(kind, np.cos(w + x * hilbert))
    S = 2 * np.abs(np.fft.rfft(3 * s)) / 4096
    rays = AM.lines_of(kind, 3.0, x)
    for k in range(300, 501):
        assert S[k] == pytest.approx(abs(rays.get(k - 400, 0.0)), abs=1e-9)
    study = AM.study(kind, "3", "400", "1", str(x), "2", "")
    assert study.error == "" and all(c["ok"] for c in study.checks)
    assert sum(v * v for v in rays.values()) / 4 == pytest.approx(9 * np.mean(s ** 2) / 2, rel=1e-9)


def test_noise_and_threshold():
    s = AM.study("fm", "1", "100000000", "15000", "75000", "50", "15")
    assert kpi(s, "Señal a ruido a la salida") == "30,74 dB" and any("umbral" in n for n in s.notes)
    assert kpi(AM.study("am", "1", "1000000", "1000", "1", "50", "30"), "Señal a ruido a la salida") == "25,23 dB"
    assert any("Sobremodulada" in n for n in AM.study("am", "1", "1000", "10", "1,2", "50", "").notes)
    assert any("portadora casi desaparece" in n for n in AM.study("fm", "1", "1000000", "1000", "2405", "50", "").notes)


@pytest.mark.parametrize("args, text", [(("x", "1", "9", "1", "1", "1", ""), "modulación"), (("am", "1", "1", "1", "1", "1", ""), "sitio"), (("fm", "1", "1000", "1", "0", "1", ""), "mayor que cero"), (("fm", "1", "100000", "1", "300", "1", ""), "200"), (("am", "1", "9", "1", "11", "1", ""), "10"), (("am", "", "9", "1", "1", "1", ""), "Ac"), (("am", "1", "9", "1", "1", "0", ""), "R")])
def test_wrong_analog(args, text):
    assert text in AM.study(*args).error


# ---------------------------------------------------------------- ruido

def test_noise_by_stages():
    s = NC.study("LNA 20 1; Cable -6; FI 40 4", "290", "1000000", "10", "-90")
    f = 10 ** 0.1 + (10 ** 0.6 - 1) / 100 + (10 ** 0.4 - 1) / (100 * 10 ** -0.6)
    assert s.error == "" and all(c["ok"] for c in s.checks) and kpi(s, "Figura de ruido") == f"{10 * math.log10(f):.2f} dB".replace(".", ",").replace("0 dB", " dB")
    floor = 10 * math.log10(1.380649e-23 * 290 * f * 1e6) + 30
    assert kpi(s, "Ruido a la entrada").startswith(f"−{abs(floor):.1f}".replace(".", ","))
    # un cable con todo a 290 K y la antena también: a la salida hay kTB, ni más ni menos
    cable = NC.study("Cable −3", "290", "1", "", "")
    assert kpi(cable, "Figura de ruido") == "3 dB"
    assert [line.y[-1] for line in cable.figures[0].lines] == pytest.approx([10 * math.log10(1.380649e-23 * 290) + 30])


def test_the_order_matters():
    assert any("El orden importa" in n and "LNA → Cable" in n for n in NC.study("Cable -6; LNA 20 1", "290", "1000", "", "").notes)
    assert not NC.study("LNA 20 1; Cable -6", "290", "1000", "", "").notes


@pytest.mark.parametrize("text, said", [("", "alguna etapa"), ("LNA", "falta la ganancia"), ("LNA 20", "figura de ruido"), ("LNA 20 -1", "negativa"), ("A 200 1", "demasiados"), ("; ".join(["A 1 1"] * 11), "10")])
def test_wrong_stages(text, said):
    assert said in NC.study(text, "290", "1", "", "").error


@pytest.mark.parametrize("module", [DL, AM, LC, NC])
def test_the_examples(module):
    for _id, _name, *args in module.EXAMPLES:
        s = module.study(*args)
        assert s.error == "" and s.checks and all(c["ok"] for c in s.checks) and s.figures and s.steps and s.table
        assert all(len(r) == len(s.heads) for r in s.table)


def test_the_studies_know_no_qt():
    for module in (DL, AM, LC, NC):
        assert "PySide6" not in open(module.__file__, encoding="utf-8").read()


# ---------------------------------------------------------------- problemas con solución oficial (regla 11)

def test_official_cornell_ece4880_homework_6_problem_1():
    """Cornell ECE 4880 (otoño 2016), Homework 6 Solution, problema 1: figura de ruido de tres módulos en tres órdenes.

    https://ocw.ece.cornell.edu/files/2017/03/ece4880_homework6sol-25z1f8v.pdf (SHA-256 c279f633…1e248698).
    La solución da un decimal y lo corta en vez de redondearlo (10,76 → 10,7): la tolerancia es 0,1 dB."""
    m = {1: "M1 10 3", 2: "M2 20 10", 3: "M3 20 20"}
    for order, official in (((1, 2, 3), 4.7), ((2, 1, 3), 10.0), ((1, 3, 2), 10.7)):
        s = NC.study("; ".join(m[i] for i in order), "290", "1", "", "")
        assert float(kpi(s, "Figura de ruido").split()[0].replace(",", ".")) == pytest.approx(official, abs=0.1)


def test_official_uc3m_digital_communications_exercise_1_6():
    """UC3M, Digital Communications (M. Lázaro), ejercicio 1.6: 9600 bit/s sin ISI, con toda la banda de 1 a 4 kHz y una QAM.

    https://www.tsc.uc3m.es/~mlazaro/Docencia/DC/ (MD-DC-E1-Exercises.pdf y MD-DC-E1-Solutions.pdf).
    Solución: 16-QAM, raíz de coseno alzado con α = 0,25 y portadora de 2,5 kHz. Se empieza por la QAM más simple y el
    estudio dice cuál es la primera que cabe. La BER no la da el enunciado y no influye en lo que se pide."""
    first = DL.study("qpsk", "9600", "", "", "0,00001", "1000; 4000")
    assert any("la modulación más sencilla que sí es 16-QAM" in n for n in first.notes)
    s = DL.study("qam16", "9600", "", "", "0,00001", "1000; 4000")
    assert kpi(s, "Portadora") == "2,5 kHz"
    assert next(r["text"] for r in s.steps if r["title"].startswith("Caída")).endswith("= 0,25")


def test_official_gate_2026_ec_question_44():
    """GATE EC 2026, pregunta 44: BER de QPSK con Eb/N0 = 8,4 dB; clave oficial, 10⁻⁴ (ver test_aero_validacion_oficial_gate2026)."""
    s = DL.study("qpsk", "1", "0", "8,4", "0,0001", "")
    assert kpi(s, "Con tu Eb/N0") == "9,971·10⁻⁵" and kpi(s, "Eb/N0 necesaria") == "8,4 dB"


def test_partial_utk_ece342_fm_with_index_2():
    """Parcial: Univ. de Tennessee, ECE 342, Extra Exercise Solutions Chapter 5, segundo problema (β = 2, fm = 15 kHz).

    La solución usa la regla 2·(β + 2)·fm, y el estudio 2·(β + 1)·fm: no se compara la banda. Sí las Jₖ(2) de su tabla y
    la potencia hasta la tercera raya (99,76 %). Además la prueba pone Δf = β·fm, que el enunciado no da."""
    s = AM.study("fm", "1", "1000000", "15000", "30000", "1", "")
    rays = AM.lines_of("fm", 1.0, 2.0)
    for k, official in {0: 0.2239, 1: 0.5767, 2: 0.3528, 3: 0.1289, 4: 0.034, 5: 0.007}.items():
        assert abs(rays[k]) == pytest.approx(official, abs=1e-4)
    assert "99,76 % de la potencia" in next(r["text"] for r in s.steps if r["title"] == "Banda")


@pytest.mark.parametrize("band, text", [("4000; 1000", "borde"), ("1; 2; 3", "borde"), ("", "Escribe α")])
def test_wrong_bands(band, text):
    assert text in DL.study("qpsk", "1", "", "", "0,1", band).error
