# SPDX-License-Identifier: MIT
"""CI-9 (olas 17 y 18): Chebyshev II, elíptico, biquad de estado, rechazo de
banda y paso todo (§10.11).

Evidencia de caminos distintos:

- **scipy.signal** (coma flotante, otra implementación): orden
  (`cheb2ord`, `ellipord`), prototipos (`cheb2ap`, `ellipap`, `besselap`),
  transformaciones (`lp2hp_zpk`, `lp2bp_zpk`, `lp2bs_zpk`) y `|H(jω)|`
  (`freqs_zpk`); retardo de grupo por diferencias de la fase desenrollada de
  numpy.
- **MNA del circuito**: cada etapa (KHN, Tow-Thomas, paso todo de primer
  orden incluidos) y la cascada, resueltas por el motor de alterna.
- **propiedades**: módulo 1 del paso todo, ceros espejo, emparejamiento de
  los ceros con los polos de `Q` alto.

Es evidencia para los casos parametrizados, no para todo el espacio de
entrada.
"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from decimal import Decimal, localcontext

import pytest

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.filtros import disena_filtro
from academic_core.domain.engineering.circuits.filtros_aprox import (
    ellipk,
    orden_minimo,
)
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import decimal_pi

signal = pytest.importorskip("scipy.signal")
np = pytest.importorskip("numpy")

LP = dict(fp="1000", fs="2000", ap_db="1", as_db="40")
HP = dict(fp="2000", fs="1000", ap_db="1", as_db="40", respuesta="paso_alto")
BP = dict(fs="600", fp="900", fp2="1100", fs2="1650", ap_db="1",
          as_db="40", respuesta="paso_banda")
BS = dict(fp="600", fs="900", fs2="1100", fp2="1650", ap_db="1",
          as_db="40", respuesta="rechazo_banda")


def _w(f) -> float:
    return 2 * np.pi * float(f)


def _c(z) -> complex:
    return complex(float(z.re), float(z.im))


def _ordena(xs) -> list:
    return sorted(xs, key=lambda z: (round(z.real, 5), round(z.imag, 5)))


def _iguales(nuestros, suyos, rel=1e-9) -> None:
    a = _ordena([_c(z) for z in nuestros])
    b = _ordena(list(suyos))
    assert len(a) == len(b)
    for x, y in zip(a, b):
        assert abs(x - y) <= rel * max(abs(y), 1.0), (x, y)


def _fallos(filtro) -> list:
    return [(n, d) for n, ok, d in filtro.verificacion if not ok]


def _prototipo(tipo: str, n: int, ap: float, as_: float, omega_s: float):
    if tipo == "chebyshev2":
        z, p, k = signal.cheb2ap(n, as_)
        return z * omega_s, p * omega_s, k
    return signal.ellipap(n, ap, as_)


def _h(filtro, f) -> complex:
    with localcontext() as ctx:
        ctx.prec = 50
        w = Decimal(2) * decimal_pi() * Decimal(str(f))
        return _c(filtro.tf.evaluate(DecimalComplex(Decimal(0), w)))


# -- 1. funciones elípticas y orden ------------------------------------------

@pytest.mark.parametrize("k", ["0.1", "0.5", "0.9", "0.999999"])
def test_k_eliptica_coincide_con_mpmath(k):
    # mpmath a 60 cifras (parámetro m = k²). scipy en doble no vale cerca de
    # k = 1: el redondeo de k² en coma flotante ya mueve K en 1e-11.
    mpmath = pytest.importorskip("mpmath")
    with localcontext() as ctx:
        ctx.prec = 50
        nuestro = ellipk(Decimal(k))
    mpmath.mp.dps = 60
    suyo = Decimal(mpmath.nstr(mpmath.ellipk(mpmath.mpf(k) ** 2), 55))
    assert abs(nuestro - suyo) <= Decimal("1e-45") * suyo


@pytest.mark.parametrize("ap, as_, ws", [(1, 40, 2), (0.5, 60, 1.5),
                                        (0.1, 80, 1.2), (3, 20, 4)])
def test_el_orden_de_chebyshev_ii_y_eliptico_coincide_con_scipy(ap, as_, ws):
    with localcontext() as ctx:
        ctx.prec = 50
        n_c2, _ = orden_minimo("chebyshev2", Decimal(str(ap)),
                               Decimal(str(as_)), Decimal(str(ws)))
        n_el, _ = orden_minimo("eliptico", Decimal(str(ap)),
                               Decimal(str(as_)), Decimal(str(ws)))
    assert n_c2 == signal.cheb2ord(1, ws, ap, as_, analog=True)[0]
    assert n_el == signal.ellipord(1, ws, ap, as_, analog=True)[0]


@pytest.mark.parametrize("tipo, orden", [("chebyshev2", "cheb2ord"),
                                         ("eliptico", "ellipord")])
def test_el_orden_en_paso_alto_y_banda_coincide_con_scipy(tipo, orden):
    f = getattr(signal, orden)
    n_pa = f(_w(2000), _w(1000), 1, 40, analog=True)[0]
    n_pb = f([_w(900), _w(1100)], [_w(600), _w(1650)], 1, 40, analog=True)[0]
    assert disena_filtro(tipo, **HP).orden_prototipo == n_pa
    assert disena_filtro(tipo, **BP).orden_prototipo == n_pb


# -- 2. ceros, polos y |H| contra scipy ---------------------------------------

@pytest.mark.parametrize("tipo, n", [("chebyshev2", 4), ("chebyshev2", 5),
                                     ("eliptico", 3), ("eliptico", 4),
                                     ("eliptico", 6)])
@pytest.mark.parametrize("kw", [LP, HP, BP, BS],
                         ids=["pb", "pa", "pbanda", "rechazo"])
def test_ceros_polos_y_modulo_coinciden_con_scipy(tipo, n, kw):
    filtro = disena_filtro(tipo, n=n, **kw)
    r = filtro.respuesta
    omega_s = {"paso_bajo": 2.0, "paso_alto": 2.0}.get(r)
    if omega_s is None:
        omega_s = float(filtro.magnitudes["Ωs del prototipo"])
    z, p, k = _prototipo(tipo, n, 1.0, 40.0, omega_s)
    if r == "paso_bajo":
        z, p = z * _w(1000), p * _w(1000)
    elif r == "paso_alto":
        z, p, k = signal.lp2hp_zpk(z, p, k, wo=_w(2000))
    else:
        w0 = np.sqrt(_w(900 if r == "paso_banda" else 600)
                     * _w(1100 if r == "paso_banda" else 1650))
        bw = (_w(1100) - _w(900)) if r == "paso_banda" else (_w(1650) - _w(600))
        trans = signal.lp2bp_zpk if r == "paso_banda" else signal.lp2bs_zpk
        z, p, k = trans(z, p, k, wo=w0, bw=bw)
    _iguales(filtro.polos, p)
    _iguales(filtro.ceros, z)
    # |H| relativo a la referencia: scipy normaliza la ganancia a su modo,
    # así que se comparan las formas (cociente frente a un punto de paso).
    ref = {"paso_bajo": 10, "paso_alto": 50000, "paso_banda": 994.987437,
           "rechazo_banda": 10}[r]
    _w_, h_ref = signal.freqs_zpk(z, p, k, worN=[_w(ref)])
    for f in (300, 600, 900, 1000, 1100, 1650, 2000, 4000):
        _w_, h = signal.freqs_zpk(z, p, k, worN=[_w(f)])
        suyo = abs(h[0]) / abs(h_ref[0])
        nuestro = abs(_h(filtro, f)) / abs(_h(filtro, ref))
        assert abs(nuestro - suyo) <= 1e-8 * max(suyo, 1e-6)


@pytest.mark.parametrize("tipo", ["chebyshev2", "eliptico"])
@pytest.mark.parametrize("kw", [LP, HP, BP, BS],
                         ids=["pb", "pa", "pbanda", "rechazo"])
def test_todo_verificado_con_ceros(tipo, kw):
    filtro = disena_filtro(tipo, **kw)
    assert _fallos(filtro) == []
    assert filtro.ceros
    assert any(e.topologia == "khn" for e in filtro.etapas)


def test_chebyshev_ii_tiene_as_exacto_en_fs_y_menos_de_ap_en_fp():
    filtro = disena_filtro("chebyshev2", **LP)
    assert abs(filtro.as_real - Decimal(40)) <= Decimal("1e-30")
    assert filtro.ap_real < Decimal(1)
    # Ceros en ±j·Ωs/cos θk: el más bajo de un n = 5 en Ωs/cos(π/10).
    wz = min(z.im for z in filtro.ceros if z.im > 0)
    w_s = 2 * np.pi * 2000
    assert abs(float(wz) - w_s / np.cos(np.pi / 10)) <= 1e-9 * w_s


def test_el_eliptico_cumple_as_exacto_en_su_omega_s_efectivo():
    filtro = disena_filtro("eliptico", **LP)
    efectivo = filtro.magnitudes["Ωs efectivo del prototipo"]
    assert efectivo < Decimal(2)
    with localcontext() as ctx:
        ctx.prec = 50
        w = Decimal(2) * decimal_pi() * Decimal(1000) * efectivo
        modulo = filtro.tf.evaluate(DecimalComplex(Decimal(0), w)).modulus()
        atenuacion = -Decimal(20) * modulo.log10()
    assert abs(atenuacion - Decimal(40)) <= Decimal("1e-25")
    assert abs(filtro.ap_real - Decimal(1)) <= Decimal("1e-30")


def test_los_ceros_van_a_los_polos_de_q_alto_mas_cercanos():
    filtro = disena_filtro("eliptico", n=6, **LP)
    notch = [s for s in filtro.secciones if s.forma == "notch"]
    assert len(notch) == 3
    mas_alta = max(notch, key=lambda s: s.q)
    # El de Q más alto lleva el cero más cercano a su frecuencia.
    distancia = abs(mas_alta.fz - mas_alta.f0)
    otros = [s.fz for s in notch]
    assert all(distancia <= abs(fz - mas_alta.f0) for fz in otros)


# -- 3. rechazo de banda -------------------------------------------------------

def test_rechazo_de_banda_butterworth_contra_lp2bs():
    filtro = disena_filtro("butterworth", n=4, **BS)
    z, p, k = signal.buttap(4)
    factor = (10 ** 0.1 - 1) ** (1 / 8)
    z, p, k = signal.lp2bs_zpk(z, p / factor, k, wo=np.sqrt(_w(600) * _w(1650)),
                               bw=_w(1650) - _w(600))
    _iguales(filtro.polos, p)
    _iguales(filtro.ceros, z)
    assert all(e.topologia == "khn" and e.forma == "notch" for e in filtro.etapas)
    assert _fallos(filtro) == []
    # Los ceros están en ±jω0: el centro se anula de verdad.
    assert abs(_h(filtro, float(filtro.f0))) <= 1e-30


def test_rechazo_de_banda_ancho_usa_khn_con_q_menor_que_1():
    filtro = disena_filtro("butterworth", fp="100", fs="300", fs2="3000",
                           fp2="9000", ap_db="1", as_db="20",
                           respuesta="rechazo_banda")
    assert any(e.topologia == "khn" and e.q < 1 for e in filtro.etapas)
    assert _fallos(filtro) == []


def test_el_orden_del_rechazo_no_optimiza_los_bordes_como_scipy():
    # Ωs = min B·f/|f0² − f²| en fs1 y fs2, calculado aquí a mano.
    filtro = disena_filtro("butterworth", **BS)
    f02, b = 600 * 1650, 1650 - 600
    omega = min(b * f / abs(f02 - f * f) for f in (900, 1100))
    assert abs(float(filtro.magnitudes["Ωs del prototipo"]) - omega) <= 1e-12
    n = np.ceil(np.log10((10 ** 4 - 1) / (10 ** 0.1 - 1)) / (2 * np.log10(omega)))
    assert filtro.orden_prototipo == int(n)


# -- 4. paso todo ---------------------------------------------------------------

@pytest.mark.parametrize("tipo, n", [("bessel", 4), ("butterworth", 3),
                                     ("chebyshev1", 5), ("bessel", 1)])
def test_paso_todo_modulo_1_ceros_espejo_y_mna(tipo, n):
    filtro = disena_filtro(tipo, fp="1000", fs=None, ap_db=None, as_db=None,
                           n=n, respuesta="paso_todo")
    assert _fallos(filtro) == []
    for f in (10, 300, 1000, 5000, 100000):
        # En Decimal: pasar a float deja |H| a 1 ulp de 1 (~1e-16) y la cota no se
        # podría cumplir.
        with localcontext() as ctx:
            ctx.prec = 50
            w = Decimal(2) * decimal_pi() * Decimal(f)
            v = filtro.tf.evaluate(DecimalComplex(Decimal(0), w))
            assert abs(v.re * v.re + v.im * v.im - 1) <= Decimal("1e-25")
    # Retardo en continua: el doble que el del paso bajo con los mismos polos.
    if tipo == "bessel":
        p = signal.besselap(n, norm="mag")[1] * _w(1000)
        tau_pb = float(np.sum(np.real(-1 / p)))
        assert abs(float(filtro.magnitudes["Retardo de grupo en continua"])
                   - 2 * tau_pb) <= 1e-9 * tau_pb


def test_paso_todo_exige_n_y_una_aproximacion_sin_ceros():
    with pytest.raises(EntradaInvalida, match="da n"):
        disena_filtro("bessel", fp="1000", fs=None, ap_db=None, as_db=None,
                      respuesta="paso_todo")
    with pytest.raises(EntradaInvalida, match="sin ceros"):
        disena_filtro("eliptico", fp="1000", fs=None, ap_db=None, as_db=None,
                      n=3, respuesta="paso_todo")


# -- 5. biquad de estado ---------------------------------------------------------

@pytest.mark.parametrize("kw, salida", [
    (dict(LP, n=8, alta_q="tow-thomas"), "tow-thomas-pb"),
    (dict(BP, n=5, alta_q="tow-thomas"), "tow-thomas-pbanda"),
    (dict(LP, n=8, alta_q="khn"), "khn"),
    (dict(HP, n=8, alta_q="khn"), "khn"),
])
def test_alta_q_elige_el_biquad_de_estado_y_pasa_el_mna(kw, salida):
    filtro = disena_filtro("chebyshev1", **kw)
    altas = [e for e in filtro.etapas if e.q is not None and e.q > 10]
    assert altas and all(e.topologia == salida for e in altas)
    assert _fallos(filtro) == []


def test_alta_q_desconocida_se_rechaza():
    with pytest.raises(EntradaInvalida, match="alta_q"):
        disena_filtro("chebyshev1", n=8, alta_q="gic", **LP)


# -- 6. fase y retardo analíticos -------------------------------------------------

@pytest.mark.parametrize("tipo, kw", [("eliptico", LP), ("chebyshev1", BP),
                                      ("butterworth", HP)])
def test_el_retardo_analitico_coincide_con_numpy(tipo, kw):
    filtro = disena_filtro(tipo, **kw)
    z = [_c(x) for x in filtro.ceros]
    p = [_c(x) for x in filtro.polos]
    for punto in filtro.bode[3:-3:4]:
        f = float(punto.frecuencia)
        w = np.array([_w(f) * (1 - 1e-6), _w(f) * (1 + 1e-6)])
        _w_, h = signal.freqs_zpk(z, p, 1.0, worN=w)
        fase = np.unwrap(np.angle(h))
        numerico = -(fase[1] - fase[0]) / (w[1] - w[0])
        assert abs(float(punto.retardo_s) - numerico) <= 1e-5 * abs(numerico) + 1e-12
