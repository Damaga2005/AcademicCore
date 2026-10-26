# SPDX-License-Identifier: MIT
"""CI-9 (ola 21): filtros con OTA (gm-C) y con GIC de Antoniou (§10.11).

Evidencia que no sale de las fórmulas de diseño:

- **MNA de alterna** de cada netlist (solo conexiones y valores) frente a la
  `H(s)` escrita con los componentes, para las cinco formas de numerador.
- **Impedancia del GIC** medida en el circuito (un divisor con una R de
  prueba): `Z = jωL` para la bobina y `Z = −1/(ω²·D)` para el FDNR.
- **Frecuencias naturales** (`MnaS.polos`): con op-amp ideal son los polos
  de diseño; con el macromodelo se contrastan con los valores propios
  generalizados de `scipy.linalg.eig` sobre las mismas matrices (otro
  algoritmo, no otra estampación) y con el motor de alterna en `jω`.
- **Sensibilidades** del OTA de libro (`S^ω0_G1 = S^ω0_G2 = ½`,
  `S^Q_G3 = −1`) y la homogeneidad con `ΣS^ω0_G = +1`.
"""

from __future__ import annotations

import itertools
from decimal import Decimal, localcontext

import numpy as np
import pytest
import scipy.linalg

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida,
    con_precision,
)
from academic_core.domain.engineering.circuits.filtros import (
    _h_mna,
    circuito_etapa,
    contrasta_mna,
    disena_filtro,
)
from academic_core.domain.engineering.circuits.filtros_mna_s import MnaS
from academic_core.domain.engineering.circuits.filtros_topologias import (
    GIC_POLARIDAD,
    OpAmpReal,
    componentes_netlist,
    disena_etapa,
    omega0_q,
)
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_pi
from academic_core.domain.engineering.units import Quantity, parse_unit

C = Decimal("1e-8")
F0 = Decimal(1000)


def _w(f) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 50
        return 2 * decimal_pi() * Decimal(f)


def _fallos(filtro) -> dict:
    return {n: d for n, ok, d in filtro.verificacion if not ok}


def _numeradores():
    w0 = _w(F0)
    q = Decimal("0.9")
    return [
        ("pb", Decimal("0.8"), None, None),
        ("pa", Decimal("3"), None, None),
        ("pbanda", Decimal("12"), None, None),
        ("notch", Decimal(2), (Decimal(1), Decimal(0), w0 * w0), F0),
        ("notch", Decimal(2), (Decimal(1), Decimal(0), 2 * w0 * w0), None),
        ("todo", q, (Decimal(1), -w0 / q, w0 * w0), None),
    ]


# -- 1. OTA ------------------------------------------------------------------------

@pytest.mark.parametrize("forma,q,num,fz", _numeradores())
def test_ota_biquad_netlist_por_mna_reproduce_su_h(forma, q, num, fz):
    with con_precision():
        etapa = disena_etapa(forma, F0, q, C, numerador=num, fz=fz,
                             tecnologia="ota")
        assert etapa.topologia == "ota-biquad"
        puntos = contrasta_mna(circuito_etapa(etapa), etapa.tf,
                               (Decimal(300), F0 * Decimal("1.01"), Decimal(2500)))
    assert all(p.coincide for p in puntos), puntos
    assert max(p.error_relativo for p in puntos) <= Decimal("1e-40")


@pytest.mark.parametrize("forma", ["pb", "pa", "todo"])
def test_ota_de_primer_orden_por_mna(forma):
    with con_precision():
        etapa = disena_etapa(forma, F0, None, C, tecnologia="ota")
        assert etapa.topologia == "ota-1"
        puntos = contrasta_mna(circuito_etapa(etapa), etapa.tf,
                               (Decimal(100), F0, Decimal(9000)))
        wc, q = omega0_q(etapa.tf)
    assert q is None and abs(wc - _w(F0)) <= Decimal("1e-40") * wc
    assert all(p.coincide for p in puntos)


def test_ota_biquad_valores_de_libro():
    # Butterworth de 2.º orden a 1 kHz con C = 10 nF: gm1 = gm2 = ω0·C y
    # gm3 = ω0·C/Q (a mano: 2π·1000·1e-8 = 6,2832e-5 S).
    with con_precision():
        q = 1 / Decimal(2).sqrt()
        etapa = disena_etapa("pb", F0, q, C, tecnologia="ota")
        v = etapa.magnitudes
        assert abs(v["G1"] - Decimal("6.283185307179586e-5")) <= Decimal("1e-19")
        assert v["G1"] == v["G2"]
        assert abs(v["G3"] - v["G1"] / q) <= Decimal("1e-40")
        w0, q_real = omega0_q(etapa.tf)
    assert abs(w0 - _w(F0)) <= Decimal("1e-40") * w0
    assert abs(q_real - q) <= Decimal("1e-40")


def test_ota_paso_todo_cruza_las_entradas():
    with con_precision():
        w0 = _w(F0)
        q = Decimal("0.9")
        etapa = disena_etapa("todo", F0, q, C, numerador=(1, -w0 / q, w0 * w0),
                             tecnologia="ota")
        comps = circuito_etapa(etapa).components
    assert etapa.extra["s5"] == -1 and etapa.extra["s4"] == 1
    g5 = [c for c in comps if c.type == "G"][-1]
    # La quinta OTA lleva la entrada del filtro en su pin «−».
    assert g5.parameters["cn"] == "in" and g5.parameters["cp"] == "0"


def test_ota_sensibilidades_de_libro():
    filtro = disena_filtro("butterworth", "1000", "3.0103", "4000", "20", n=2,
                           tecnologia="ota")
    sens = {s.componente: s for s in filtro.sensibilidades if s.etapa == 1}
    mitad = Decimal("0.5")
    assert abs(sens["G1"].s_w0 - mitad) <= Decimal("1e-20")
    assert abs(sens["G2"].s_w0 - mitad) <= Decimal("1e-20")
    assert abs(sens["C1"].s_w0 + mitad) <= Decimal("1e-20")
    assert abs(sens["G3"].s_q + 1) <= Decimal("1e-20")
    assert abs(sens["G3"].s_w0) <= Decimal("1e-20")
    assert not _fallos(filtro)


# -- 2. GIC ------------------------------------------------------------------------

def _divisor_de_prueba(etapa, puerto_tipo: str, rs: Decimal):
    """`V1 – Rs – puerto – GIC – tierra` para medir la Z del GIC."""
    circuito = Circuit("gic-z")
    circuito.add(Component("V1", "V", Quantity(Decimal(1), parse_unit("V")),
                           {"+": "in", "-": "0"}))
    circuito.add(Component("R100", "R", Quantity(rs, parse_unit("ohm")),
                           {"1": "in", "2": "out"}))
    valores = dict(etapa.magnitudes)
    nombres = (("Rg1", "Cg2", "Rg3", "Rg4", "Rg5") if puerto_tipo == "bobina"
               else ("Cg1", "Rg2", "Cg3", "Rg4", "Rg5"))
    # La cadena Z1…Z5 se escribe aquí a mano con los valores de la etapa.
    unidades = {"R": parse_unit("ohm"), "C": parse_unit("F")}
    nudos = ("out", "g2", "g3", "g4", "g5")
    for k, nombre in enumerate(nombres):
        a = nudos[k]
        b = nudos[k + 1] if k < 4 else "0"
        circuito.add(Component(f"{nombre[0]}{10 + k}", nombre[0],
                               Quantity(valores[nombre], unidades[nombre[0]]),
                               {"1": a, "2": b}))
    (a1p, a1n), (a2p, a2n) = GIC_POLARIDAD[puerto_tipo]
    red = {"1": "out", "3": "g3", "5": "g5"}
    circuito.add(Component("O1", "O", None, {"+": red[a1p], "-": red[a1n], "o": "g2"}))
    circuito.add(Component("O2", "O", None, {"+": red[a2p], "-": red[a2n], "o": "g4"}))
    return circuito


@pytest.mark.parametrize("f", ["200", "1000", "7000"])
def test_gic_bobina_tiene_z_jwl(f):
    with con_precision():
        etapa = disena_etapa("pbanda", F0, Decimal(5), C, tecnologia="gic")
        v = etapa.magnitudes
        inductancia = v["Cg2"] * v["Rg1"] * v["Rg3"] * v["Rg5"] / v["Rg4"]
        assert abs(inductancia - 1 / (_w(F0) ** 2 * C)) <= Decimal("1e-40") * inductancia
        rs = Decimal(1000)
        (h, _m), = _h_mna(_divisor_de_prueba(etapa, "bobina", rs), (Decimal(f),))
        z = DecimalComplex(rs, 0) * h / (DecimalComplex(1, 0) - h)
        esperado = DecimalComplex(Decimal(0), _w(f) * inductancia)
    assert (z - esperado).modulus() <= Decimal("1e-30") * esperado.modulus()


def test_gic_fdnr_tiene_z_menos_uno_entre_w2_d():
    with con_precision():
        etapa = disena_etapa("pb", F0, Decimal("0.8"), C, tecnologia="gic")
        v = etapa.magnitudes
        d = v["Cg1"] * v["Cg3"] * v["Rg2"] * v["Rg4"] / v["Rg5"]
        rs = Decimal(1000)
        f = Decimal(1500)
        (h, _m), = _h_mna(_divisor_de_prueba(etapa, "fdnr", rs), (f,))
        z = DecimalComplex(rs, 0) * h / (DecimalComplex(1, 0) - h)
        esperado = -1 / (_w(f) ** 2 * d)
    assert abs(z.re - esperado) <= Decimal("1e-30") * abs(esperado)
    assert abs(z.im) <= Decimal("1e-30") * abs(esperado)


@pytest.mark.parametrize("forma,topologia", [
    ("pb", "gic-pb"), ("pa", "gic-pa"), ("pbanda", "gic-pbanda"),
])
def test_gic_netlist_por_mna(forma, topologia):
    with con_precision():
        etapa = disena_etapa(forma, F0, Decimal(3), C, tecnologia="gic")
        assert etapa.topologia == topologia
        puntos = contrasta_mna(circuito_etapa(etapa), etapa.tf,
                               (Decimal(300), F0 * Decimal("1.01"), Decimal(2500)))
    assert all(p.coincide for p in puntos)


def test_gic_notch_solo_con_wz_igual_a_w0():
    with con_precision():
        w0 = _w(F0)
        igual = disena_etapa("notch", F0, Decimal(2), C,
                             numerador=(1, 0, w0 * w0), fz=F0, tecnologia="gic")
        distinto = disena_etapa("notch", F0, Decimal(2), C,
                                numerador=(1, 0, 2 * w0 * w0),
                                fz=F0 * Decimal(2).sqrt(), tecnologia="gic")
        puntos = contrasta_mna(circuito_etapa(igual), igual.tf,
                               (Decimal(300), Decimal(2500)))
    assert igual.topologia == "gic-notch" and distinto.topologia == "khn"
    assert all(p.coincide for p in puntos)


def _polos_scipy(circuito) -> np.ndarray:
    m = MnaS(circuito)
    g = np.array([[float(x) for x in fila] for fila in m.g])
    c = np.array([[float(x) for x in fila] for fila in m.cap])
    valores = scipy.linalg.eig(-g, c, right=False)
    return valores[np.isfinite(valores)]


@pytest.mark.parametrize("tipo,forma", [("bobina", "pbanda"), ("fdnr", "pb")])
def test_gic_solo_la_polaridad_elegida_es_estable(tipo, forma):
    op = OpAmpReal(Decimal("1e5"), Decimal("1e7"))
    resultados = {}
    with con_precision():
        etapa = disena_etapa(forma, F0, Decimal(5), C, tecnologia="gic")
        for pol in itertools.product((("1", "3"), ("3", "1")),
                                     (("5", "3"), ("3", "5"))):
            circuito = Circuit("gic")
            circuito.add(Component("V1", "V", Quantity(Decimal(1), parse_unit("V")),
                                   {"+": "in", "-": "0"}))
            for comp in componentes_netlist(etapa, etapa.topologia, "in", "out",
                                            "e1", {"V": 1}, op,
                                            gic_polaridad={tipo: pol}):
                circuito.add(comp)
            polos = MnaS(circuito).polos(_w(F0))
            resultados[pol] = max(p.re for p in polos)
            ref = _polos_scipy(circuito)
            # scipy: mismo signo del polo más a la derecha (salvo el del origen).
            assert (max(ref.real) > 1) == (resultados[pol] > 0), (pol, max(ref.real))
    elegida = GIC_POLARIDAD[tipo]
    for pol, re_max in resultados.items():
        if pol == elegida:
            assert re_max <= 0
        else:
            assert re_max > 0, pol


def test_fdnr_con_op_amp_real_y_polarizacion_es_estable():
    # Antes de la ola 27 el FDNR real tenía un polo en el origen (nudo sin
    # camino de continua) y esta comprobación fallaba; la polarización Rg del
    # netlist real lo quita (ver test_polarizacion_del_fdnr_quita_el_polo_en_el_origen).
    filtro = disena_filtro("chebyshev1", "1000", "1", "2000", "40",
                           tecnologia="gic", gbw="1e7")
    clave = ("con el modelo real (macromodelo del op-amp, OTA no ideal y "
             "polarización del FDNR), cada etapa es estable")
    assert clave not in _fallos(filtro)
    # Con op-amp ideal, el polo del origen se declara y el resto coincide.
    detalle = {n: d for n, ok, d in filtro.verificacion}
    assert "origen" in detalle[
        "cada etapa: las frecuencias naturales de su circuito (MNA en s) son "
        "los polos de su H(s)"]


def test_gic_bobina_con_op_amp_real_es_estable_y_cumple():
    filtro = disena_filtro("chebyshev1", "2000", "1", "1000", "40",
                           respuesta="paso_alto", tecnologia="gic", gbw="1e7")
    assert [e.topologia for e in filtro.etapas] == ["cr", "gic-pa", "gic-pa"]
    assert not _fallos(filtro)


# -- 3. Diseños completos ----------------------------------------------------------

CASOS = [
    ("chebyshev1", dict(fp="1000", fs="2000")),
    ("eliptico", dict(fp="2000", fs="1000", respuesta="paso_alto")),
    ("butterworth", dict(fp="900", fp2="1100", fs="600", fs2="1650",
                         respuesta="paso_banda")),
    ("chebyshev2", dict(fp="600", fs="900", fs2="1100", fp2="1650",
                        respuesta="rechazo_banda")),
]


@pytest.mark.parametrize("tecnologia", ["ota", "gic"])
@pytest.mark.parametrize("tipo,kw", CASOS)
def test_disenos_completos_verifican(tecnologia, tipo, kw):
    filtro = disena_filtro(tipo, ap_db="1", as_db="40", tecnologia=tecnologia, **kw)
    assert not _fallos(filtro), _fallos(filtro)
    assert filtro.magnitudes["Tecnología"] == tecnologia
    if tecnologia == "ota":
        assert all(e.topologia.startswith("ota") for e in filtro.etapas)


def test_paso_todo_con_ota():
    filtro = disena_filtro("bessel", "1000", None, None, None, n=4,
                           respuesta="paso_todo", tecnologia="ota")
    assert [e.topologia for e in filtro.etapas] == ["ota-biquad", "ota-biquad"]
    assert not _fallos(filtro)


def test_gic_declara_las_etapas_que_van_por_khn():
    filtro = disena_filtro("eliptico", "1000", "1", "2000", "40", tecnologia="gic")
    assert all(e.topologia == "khn" for e in filtro.etapas)
    assert filtro.magnitudes["Etapas sin realización GIC"] == "1, 2"


def test_ota_con_op_amp_real_estable():
    filtro = disena_filtro("butterworth", "1000", "1", "2000", "40",
                           tecnologia="ota", gbw="1e7")
    detalle = {n: (ok, d) for n, ok, d in filtro.verificacion}
    assert detalle["con el modelo real (macromodelo del op-amp, OTA no ideal y "
                   "polarización del FDNR), cada etapa es estable"][0]
    assert detalle["con op-amps reales, la cascada por el motor de alterna "
                   "coincide con el producto de las etapas (MNA en s)"][0]


def test_tecnologia_desconocida():
    with pytest.raises(EntradaInvalida):
        disena_filtro("butterworth", "1000", "1", "2000", "40", tecnologia="valvulas")


# -- 4. El MNA en s frente al motor de alterna -------------------------------------

@pytest.mark.parametrize("tecnologia,forma", [
    ("rc", "pb"), ("ota", "notch"), ("gic", "pbanda"), ("rc", "notch"),
])
def test_mna_en_s_coincide_con_el_motor_de_alterna(tecnologia, forma):
    op = OpAmpReal(Decimal("1e5"), Decimal("1e7"))
    with con_precision():
        w0 = _w(F0)
        num = (1, 0, 2 * w0 * w0) if forma == "notch" else None
        etapa = disena_etapa(forma, F0, Decimal(4), C, numerador=num,
                             alta_q="khn", tecnologia=tecnologia)
        for modelo in (None, op):
            circuito = circuito_etapa(etapa, modelo)
            mna = MnaS(circuito)
            for f in (Decimal(150), Decimal(1700)):
                (h_ac, _m), = _h_mna(circuito, (f,))
                h_s = mna.resuelve(DecimalComplex(0, _w(f)), {"V1": Decimal(1)})["out"]
                assert (h_ac - h_s).modulus() <= Decimal("1e-40") * h_s.modulus()


def test_mna_en_s_polos_ideales_son_los_de_diseno():
    with con_precision():
        etapa = disena_etapa("pb", F0, Decimal("0.7"), C)   # Sallen-Key
        polos = MnaS(circuito_etapa(etapa)).polos(_w(F0))
        w0, q = omega0_q(etapa.tf)
        sigma = -w0 / (2 * q)
    assert len(polos) == 2
    assert all(abs(p.re - sigma) <= Decimal("1e-30") * w0 for p in polos)


def test_mna_en_s_rechaza_tipos_no_lineales():
    circuito = Circuit("d")
    circuito.add(Component("V1", "V", Quantity(Decimal(1), parse_unit("V")),
                           {"+": "in", "-": "0"}))
    circuito.add(Component("D1", "D", None, {"A": "in", "K": "0"},
                           {"Is": Quantity(Decimal("1e-14"), parse_unit("A"))}))
    with pytest.raises(EntradaInvalida):
        MnaS(circuito)
