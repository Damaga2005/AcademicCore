# SPDX-License-Identifier: MIT
"""CI-6: lo que quedaba abierto en el gate de la segunda auditoría y se cierra
en `GATE-CIRCUITS-LAB-CI6-3.md`.

* §8.5 excitaciones: seno amortiguado con fase (`dsine`), ruido gaussiano
  (`noise`) y CSV (`sim_transitorio.onda_csv`).
* §8.14: «paso mínimo alcanzado» (`AC-SIM-005`), «oscilación numérica»
  (`AC-SIM-006`) y los `arreglos` que propone cada error.
* §8.4: temperatura con modelo térmico (Is(T), Bf(T), R(T)).
* §8.8: ruido de cuantización y de fase en `corre("NOISE")`.

Oráculos: fórmulas cerradas escritas aquí (mpmath/float), no el código bajo
prueba; estadísticos con su error típico; el CSV contra el PWL escrito a mano.
Límites: casos concretos; el detector de oscilación es una heurística.
"""

from __future__ import annotations

import math
import statistics
import threading
from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_control as SC
from academic_core.domain.circuits.circuits import sim_parametrico as P
from academic_core.domain.circuits.circuits import sim_ruido as SR
from academic_core.domain.circuits.circuits import sim_transitorio as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna import transient as T
from academic_core.domain.circuits.mna.errors import InvalidCircuitError
from academic_core.domain.circuits.units import parse_quantity as q

@pytest.fixture(autouse=True)
def _restaura_precision_mpmath():
    """Una prueba baja la precisión global de mpmath: se restaura al acabar."""
    previa = mp.mp.dps
    yield
    mp.mp.dps = previa



def divisor(onda) -> Circuit:
    k = Circuit("div")
    k.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"}, {"wave": onda}, {}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    k.add(Component("R2", "R", q("1 kohm"), {"1": "out", "2": "0"}))
    return k


def rc(onda=None, r="1 kohm", c="1 uF") -> Circuit:
    k = Circuit("rc")
    k.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                    {"wave": onda} if onda else {}, {}))
    k.add(Component("R1", "R", q(r), {"1": "in", "2": "out"}))
    k.add(Component("C1", "C", q(c), {"1": "out", "2": "0"}))
    return k


ESCALON = {"type": "step", "v1": q("0 V"), "v2": q("1 V"), "t0": D(0)}


# ------------------------------------------------------------- §8.5 dsine --

DSINE = {"type": "dsine", "vo": q("0.1 V"), "va": q("2 V"), "freq": D(1000),
         "td": D("0.0002"), "theta": D(500), "phase": D(30)}


def dsine(t: float) -> float:
    if t < 2e-4:
        return 0.1 + 2 * math.sin(math.radians(30))
    return 0.1 + 2 * math.exp(-500 * (t - 2e-4)) * math.sin(
        2 * math.pi * 1000 * (t - 2e-4) + math.radians(30))


@pytest.mark.parametrize("motor", ["exacto", "rapido"])
def test_seno_amortiguado_contra_la_formula(motor):
    r = corre(divisor(DSINE), Analisis("TRAN", {"mira": "out", "tstop": "0.003",
                                                "h": "0.00001", "motor": motor}))
    assert max(abs(float(y) - dsine(float(t)) / 2) for t, y in r.puntos) < 1e-12
    assert r.medidas["quiebros"] == [D("0.0002")]          # td es un quiebro


def test_seno_amortiguado_validacion_y_los_caminos_exactos_lo_rehusan():
    def con(**cambios):
        return Component("V1", "V", q("0 V"), {"+": "a", "-": "0"},
                         {"wave": {**DSINE, **cambios}})
    T._validate_wave(con())
    with pytest.raises(InvalidCircuitError, match="freq"):
        T._validate_wave(con(freq=D(0)))
    with pytest.raises(InvalidCircuitError, match="theta"):
        T._validate_wave(con(theta=D(-1)))
    sin_theta = {k: v for k, v in DSINE.items() if k != "theta"}
    with pytest.raises(InvalidCircuitError, match="needs exactly"):
        T._validate_wave(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"},
                                   {"wave": sin_theta}))
    # el camino exacto por trozos de CI-2 no lo conoce y lo dice (no lo toma por `sine`)
    from academic_core.domain.circuits.circuits.transitorio import Tramo
    from academic_core.domain.circuits.circuits.transitorio_ondas import _valida_ondas
    from academic_core.domain.circuits.mna.errors import UnsupportedElementError
    with pytest.raises(UnsupportedElementError, match="dsine"):
        _valida_ondas([Tramo(rc(DSINE), 0, None)])


# ------------------------------------------------------------- §8.5 noise --

RUIDO = {"type": "noise", "vo": q("0.5 V"), "na": q("0.2 V"), "nt": D("0.00001"),
         "seed": D(7)}


def test_ruido_reproducible_interpolado_y_con_su_estadistica():
    spec = T._validate_wave(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"},
                                      {"wave": RUIDO}))
    ctx = T.make_context()
    v = [T._wave_value(spec, D(0), D("0.00001") * k, ctx) for k in range(4001)]
    assert v == [T._wave_value(spec, D(0), D("0.00001") * k, ctx) for k in range(4001)]
    # entre dos muestras, la recta
    medio = T._wave_value(spec, D(0), D("0.000015"), ctx)
    import decimal
    with decimal.localcontext(decimal.Context(prec=60)):     # el oráculo, no a 28 cifras
        assert abs(medio - (v[1] + v[2]) / 2) < D("1e-45")
    xs = [float(x) for x in v]
    n = len(xs)
    assert abs(statistics.mean(xs) - 0.5) < 4 * 0.2 / math.sqrt(n)
    assert abs(statistics.pstdev(xs) / 0.2 - 1) < 4 / math.sqrt(2 * n)
    otra = T._validate_wave(Component("V1", "V", q("0 V"), {"+": "a", "-": "0"},
                                      {"wave": {**RUIDO, "seed": D(8)}}))
    assert T._wave_value(otra, D(0), D("0.00003"), ctx) != v[3]


def test_ruido_por_corre_en_los_dos_motores_y_en_las_muestras():
    a = corre(divisor(RUIDO), Analisis("TRAN", {"mira": "out", "tstop": "0.0005",
                                                "h": "0.00001", "motor": "exacto"}))
    b = corre(divisor(RUIDO), Analisis("TRAN", {"mira": "out", "tstop": "0.0005",
                                                "h": "0.00001", "motor": "rapido"}))
    assert [t for t, _ in a.puntos] == [t for t, _ in b.puntos]
    assert max(abs(x - y) for (_t, x), (_u, y) in zip(a.puntos, b.puntos)) < D("1e-12")
    g = T.muestras_ruido(7, 50)
    for t, y in a.puntos:
        k = t / D("0.00001")
        if k == k.to_integral_value():
            assert abs(y - (D("0.5") + D("0.2") * g[int(k)]) / 2) < D("1e-12")


def test_ruido_validacion_y_tope():
    def con(**c):
        return Component("V1", "V", q("0 V"), {"+": "a", "-": "0"}, {"wave": {**RUIDO, **c}})
    for cambio, msj in (({"na": q("-1 V")}, "na"), ({"nt": D(0)}, "nt"),
                        ({"seed": D("1.5")}, "seed")):
        with pytest.raises(InvalidCircuitError, match=msj):
            T._validate_wave(con(**cambio))
    with pytest.raises(InvalidCircuitError, match="tope"):
        T.muestras_ruido(1, T.MAX_MUESTRAS_RUIDO)


def test_ruido_dos_hilos_ven_la_misma_secuencia():
    referencia = list(T.muestras_ruido(12345, 3000))
    T._RUIDO.pop(99991, None)
    salida = {}

    def pide(k):
        salida[k] = list(T.muestras_ruido(99991, 3000))
    hilos = [threading.Thread(target=pide, args=(k,)) for k in range(4)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    concurrente = salida[0]
    T._RUIDO.pop(99991, None)
    esperado = list(T.muestras_ruido(99991, 3000))          # un solo hilo, desde cero
    assert all(x == esperado for x in salida.values()) and concurrente == esperado
    assert referencia == T.muestras_ruido(12345, 3000)[:len(referencia)]


# --------------------------------------------------------------- §8.5 CSV --

PWL = {"type": "pwl", "points": ((D(0), q("0 V")), (D("0.001"), q("5 V")),
                                 (D("0.01"), q("5 V")))}


@pytest.mark.parametrize("texto", [
    "t;v\n0;0\n0,001;5\n0,01;5\n",
    "# exportado\ntime,volt\n0,0\n0.001,5\n\n0.01,5\n",
    "0 0\n0.001\t5\n0.01 5",
])
def test_csv_es_el_pwl(texto):
    assert ST.onda_csv(texto) == PWL
    a = corre(divisor(ST.onda_csv(texto)), Analisis("TRAN", {"mira": "out", "tstop": "0.003"}))
    b = corre(divisor(PWL), Analisis("TRAN", {"mira": "out", "tstop": "0.003"}))
    assert a.puntos == b.puntos


def test_csv_rehusa_lo_que_no_cumple():
    for texto, msj in (("", "vacío"), ("t,v\n", "sin filas"), ("0,1\n0,2\n", "creciente"),
                       ("-1,0\n0,1\n", "creciente"), ("0,1\nx,2\n", "fila 2"),
                       ("0,1,2\n1,1,1\n", "fila 2"), ("0;1\n1;nan\n", "fila 2")):
        with pytest.raises(EntradaInvalida, match=msj):
            ST.onda_csv(texto)
    with pytest.raises(EntradaInvalida, match="más de 2"):
        ST.onda_csv("0,0\n1,1\n2,2\n", max_filas=2)
    with pytest.raises(EntradaInvalida, match="magnitud"):
        ST.onda_csv("0,0\n1,1\n", "W")
    assert ST.onda_csv("0,0\n1,1\n", "A")["points"][1][1] == q("1 A")


# ------------------------------------------------------------------- §8.14 --

def test_oscilacion_numerica_del_trapecio_ac_sim_006():
    c = rc(ESCALON, r="1 ohm", c="1 nF")             # τ = 1 ns ≪ h = 100 ns
    with pytest.raises(ST.SimulacionOscilacion) as e:
        corre(c, Analisis("TRAN", {"mira": "out", "tstop": "1e-5", "h": "1e-7"}))
    assert e.value.code == "AC-SIM-006" and "Gear" in str(e.value)
    assert {"metodo": "BE"} in SC.arreglos(e.value)
    # con un paso que resuelve τ (h = τ/100) el trapecio no oscila: ni error ni aviso
    r = corre(c, Analisis("TRAN", {"mira": "out", "tstop": "1e-9", "h": "1e-11"}))
    assert "avisos" not in r.medidas


def test_oscilacion_como_aviso_si_el_segundo_camino_pasa(monkeypatch):
    monkeypatch.setattr(ST, "compara", lambda r1, r2, nudo: D(0))
    r = corre(rc(ESCALON, r="1 ohm", c="1 nF"),
              Analisis("TRAN", {"mira": "out", "tstop": "1e-5", "h": "1e-7"}))
    (aviso,) = r.medidas["avisos"]
    assert aviso["codigo"] == "AC-SIM-006" and aviso["racha"] >= ST.RACHA_OSCILACION
    assert {"metodo": "BDF2"} in aviso["arreglos"]


def test_detector_de_oscilacion():
    zig = [D((-1) ** k) * D("0.9") ** k for k in range(30)]
    assert ST.oscilacion_numerica(zig) >= 20
    suave = [D(1) - D("0.9") ** k for k in range(30)]
    assert ST.oscilacion_numerica(suave) == 0
    ruido_fino = [D(1) + D((-1) ** k) * D("1e-9") for k in range(30)]   # bajo el umbral
    assert ST.oscilacion_numerica(ruido_fino) == 0
    assert ST.oscilacion_numerica([D(1), D(2)]) == 0


def test_paso_minimo_ac_sim_005():
    with pytest.raises(ST.SimulacionPasoMinimo) as e:
        corre(rc(ESCALON), Analisis("TRAN", {"mira": "out", "tstop": "0.002",
                                             "paso": "adaptativo", "reltol": "1e-40",
                                             "abstol": "1e-45"}))
    assert e.value.code == "AC-SIM-005" and "Ron/Roff" in str(e.value)
    assert {"metodo": "BDF2"} in SC.arreglos(e.value)


def test_arreglos_de_los_demas_errores():
    assert {"motor": "rapido"} in SC.arreglos(SC.SimulacionTiempoAgotado("x"))
    assert SC.arreglos(ValueError("x")) == []


# -------------------------------------------------------------------- §8.4 --

def test_temperatura_con_modelo_termico_diodo_contra_lambert():
    c = Circuit("d")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1.5"), "Vt": q("25.85 mV")}))
    mt = {"tnom": 27, "xti": 3, "eg": "1.11"}
    fam = P.familia(c, Analisis("OP"), [{"parametro": "TEMP", "valores": [27, 100],
                                         "modelo_t": mt}])
    mp.mp.dps = 40
    k_q = mp.mpf("1.380649e-23") / mp.mpf("1.602176634e-19")
    for _l, asig, r in fam:
        tk = mp.mpf(str(asig["TEMP"])) + mp.mpf("273.15")
        tn = mp.mpf(27) + mp.mpf("273.15")
        vt = k_q * tk
        n = mp.mpf("1.5")
        is_t = mp.mpf("1e-14") * (tk / tn) ** (3 / n) * mp.exp((tk / tn - 1) * mp.mpf("1.11") / (n * vt))
        nvt = n * vt
        i = nvt / 1000 * mp.lambertw(is_t * 1000 / nvt * mp.exp((5 + is_t * 1000) / nvt)).real - is_t
        assert abs(float(dict(r.puntos)["b"]) - float(5 - i * 1000)) < 1e-10
    # a tnom el modelo no cambia nada
    (_l, _a, r27), (_l2, _a2, r100) = fam
    sin = P.familia(c, Analisis("OP"), [{"parametro": "TEMP", "valores": [27]}])[0][2]
    assert abs(dict(r27.puntos)["b"] - dict(sin.puntos)["b"]) < D("1e-20")


def test_temperatura_resistencia_y_bjt():
    c = Circuit("r")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "b", "2": "0"}))
    caliente = P.aplica(c, "TEMP", D(77), {"tc": {"R1": ("0.004", "1e-6")}})
    r1 = next(x for x in caliente.components if x.ref == "R1").value.to_base()
    assert r1 == D(1000) * (1 + D("0.004") * 50 + D("1e-6") * 2500)
    v = dict(corre(caliente, Analisis("OP")).puntos)["b"]
    assert abs(v - 10 * D(1000) / (D(1000) + r1)) < D("1e-26")    # oráculo a 28 cifras
    q1 = Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                   {"polarity": "NPN", "Is": q("1e-15 A"), "Bf": q("100"), "Br": q("1"),
                    "Nf": q("1"), "Nr": q("1"), "Vt": q("25.85 mV")})
    b = Circuit("q")
    b.add(q1)
    out = P.aplica(b, "TEMP", D(127), {"xtb": "1.5"}).components[0].parameters
    import decimal
    with decimal.localcontext(decimal.Context(prec=60)):          # oráculo a 60 cifras
        razon = (D(127) + D("273.15")) / (D(27) + D("273.15"))
        vt = D("1.380649E-23") / D("1.602176634E-19") * (D(127) + D("273.15"))
        assert abs(out["Bf"].to_base() / (100 * razon ** D("1.5")) - 1) < D("1e-45")
        is_esp = D("1e-15") * razon ** 3 * ((razon - 1) * D("1.11") / vt).exp()
        assert abs(out["Is"].to_base() / is_esp - 1) < D("1e-45")


def test_temperatura_modelo_termico_rehusa():
    c = Circuit("r")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    with pytest.raises(EntradaInvalida, match="claves desconocidas"):
        P.aplica(c, "TEMP", D(50), {"xtq": 1})
    with pytest.raises(EntradaInvalida, match="no son R"):
        P.aplica(c, "TEMP", D(50), {"tc": {"V1": (0, 0)}})
    with pytest.raises(EntradaInvalida, match="R\\(T\\) ≤ 0"):
        P.aplica(c, "TEMP", D(-200), {"tc": {"R1": ("0.01", "0")}})


# -------------------------------------------------------------------- §8.8 --

def test_cuantizacion_contra_las_formulas():
    r = SR.cuantizacion(12, "2", fs="1e6", banda="1e4")
    q_ = 2 / 4096
    assert abs(float(r["q"]) - q_) < 1e-18
    assert abs(float(r["e_rms"]) - q_ / math.sqrt(12)) < 1e-18
    assert abs(float(r["e_rms_banda"]) - q_ / math.sqrt(12) * math.sqrt(2e4 / 1e6)) < 1e-18
    assert abs(float(r["snr_ideal_db"]) - (6.02 * 12 + 1.76 + 10 * math.log10(50))) < 1e-9
    # sin circuito ni sobremuestreo, el ENOB de la senoide a fondo de escala ≈ B
    r2 = SR.cuantizacion(10, "1")
    assert abs(float(r2["enob"]) - 10) < 0.01
    with pytest.raises(EntradaInvalida):
        SR.cuantizacion(0, "1")
    with pytest.raises(EntradaInvalida):
        SR.cuantizacion(8, "1", fs="1e3")
    with pytest.raises(EntradaInvalida):
        SR.cuantizacion(8, "1", fs="1e3", banda="600")


def test_ruido_de_fase_leeson_y_jitter_contra_mpmath():
    mp.mp.dps = 30
    f0, ql, ps, nf, fc, t = 1e9, 20, 1e-3, 6, 1e4, 300
    r = SR.ruido_fase(f0, ql, ps, nf, fc, t, delta_f=["1e3", "1e5"], f1="1e3", f2="1e7")
    A = mp.mpf(10) ** (mp.mpf(nf) / 10) * mp.mpf("1.380649e-23") * t / (2 * mp.mpf(ps))

    def ele(df):
        return A * (1 + (mp.mpf(f0) / (2 * ql * df)) ** 2) * (1 + fc / df)
    for df, L in r["L_dBc_Hz"]:
        assert abs(float(L) - float(10 * mp.log10(ele(mp.mpf(str(df)))))) < 1e-9
    integral = mp.quad(ele, [mp.mpf("1e3"), 1e4, 1e5, 1e6, mp.mpf("1e7")])
    assert abs(float(r["integral_ssb"]) / float(integral) - 1) < 1e-12
    assert abs(float(r["jitter_s"]) - float(mp.sqrt(2 * integral) / (2 * mp.pi * f0))) < 1e-24


def test_noise_de_corre_con_cuantizacion_y_fase():
    c = Circuit("dr")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "o"}))
    c.add(Component("R2", "R", q("9 kohm"), {"1": "o", "2": "0"}))
    r = corre(c, Analisis("NOISE", {"salida": "o", "f1": 10, "f2": 10010,
                                    "cuantizacion": {"bits": 16, "vfs": "2"},
                                    "ruido_fase": {"f0": "1e8", "ql": "50", "ps": "1e-3",
                                                   "f1": "1e3", "f2": "1e6"}}))
    cq = r.medidas["cuantizacion"]
    total = math.sqrt(float(cq["e_rms"]) ** 2 + float(r.medidas["total_rms"]) ** 2)
    assert abs(float(cq["total_rms"]) - total) < 1e-15
    assert "jitter_s" in r.medidas["ruido_fase"]
    with pytest.raises(EntradaInvalida, match="claves desconocidas"):
        corre(c, Analisis("NOISE", {"salida": "o", "f1": 10, "f2": 100,
                                    "cuantizacion": {"bits": 8, "vfs": 1, "x": 1}}))


# -------------------------------------------------------------------- §8.6 --

def _ec(r1: str = "220 kohm", rc: str = "1 kohm") -> Circuit:
    c = Circuit("q")
    c.add(Component("V1", "V", q("0 V"), {"+": "i", "-": "0"},
                    {"ac_mag": q("1 mV"), "ac_phase": D(0)}))
    c.add(Component("V2", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "i", "2": "b"}))
    c.add(Component("R1", "R", q(r1), {"1": "vcc", "2": "b"}))
    c.add(Component("R2", "R", q(rc), {"1": "vcc", "2": "c"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"), "Br": q("1"),
                     "Nf": q("1"), "Nr": q("1"), "Vt": q("25.85 mV")}))
    return c


def test_modelo_pi_frente_al_dispositivo_completo_en_banda_media():
    from academic_core.domain.circuits.circuits import sim_ac
    r = sim_ac.contrasta_hibrido_pi(_ec(), "i", "c", "10000")
    assert r["rel"] < float(sim_ac.TOL_PI)
    d = r["dispositivos"]["Q1"]
    # el π de libro, a mano: gm = Ic/Vt, rπ = β/gm; |Av| ≈ gm·Rc·rπ/(rπ + Xc) ≈ gm·Rc
    assert abs(float(d["gm"]) - float(d["Ic"]) / 0.02585) < 1e-12
    assert abs(abs(r["pi"]) - float(d["gm"]) * 1000) / (float(d["gm"]) * 1000) < 0.01


def test_modelo_pi_se_rehusa_fuera_de_activa():
    from academic_core.domain.circuits.circuits import sim_ac
    from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
    with pytest.raises(InvarianteRota, match="saturación"):
        sim_ac.contrasta_hibrido_pi(_ec(r1="10 kohm"), "i", "c", "10000")
    with pytest.raises(EntradaInvalida, match="BJT"):
        sim_ac.contrasta_hibrido_pi(rc(), "in", "out", "1000")
