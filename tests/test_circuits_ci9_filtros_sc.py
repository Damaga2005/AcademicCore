# SPDX-License-Identifier: MIT
"""CI-9 (ola 22): filtros de condensadores conmutados (§10.11).

El simulador de cargas (`filtros_sc`) no usa ninguna fórmula de diseño: solo
conservación de la carga en cada fase y op-amps ideales. Se contrasta con:

- **Integradores de libro**, derivados a mano aquí con el convenio del
  módulo (entrada muestreada y mantenida durante el periodo, salida leída
  al final de φ2):
  inversor (la rama carga y entrega en φ1) `H = −(C1/C2)/(1 − z⁻¹)`;
  no inversor (muestrea en φ1 y entrega en φ2, dentro del mismo periodo)
  `H = +(C1/C2)/(1 − z⁻¹)` — sin el `z⁻¹` del numerador que aparece cuando
  la salida se lee al final de φ1; integrador con pérdidas
  `H = −(Cs/C)/((1 + a) − z⁻¹)`.
- **La bilineal**: cada sección diseñada en `z` es `H_a(s)` con
  `s = 2·fclk·(z−1)/(z+1)`, y `H_a(j·2π·f')` con `f'` predistorsionada se
  evalúa con el motor de control (otro camino).
- **Propiedades** de todo sistema muestreado real: periodicidad en `fclk` y
  `H(fclk − f) = conj H(f)` (aliasing), y la convergencia del diseño
  «equivalente» `R = 1/(fclk·C)` al continuo como `1/fclk`.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

import pytest

from academic_core.domain.engineering.circuits.contrato import (
    EntradaInvalida,
    con_precision,
)
from academic_core.domain.engineering.circuits.filtros import (
    disena_filtro,
    predistorsiona,
)
from academic_core.domain.engineering.circuits.filtros_sc import (
    RedSC,
    estabilidad_sc,
    red_de_etapas,
    respuesta_sc,
)
from academic_core.domain.engineering.circuits.filtros_topologias import (
    disena_etapa,
)
from academic_core.domain.engineering.control.tf import make_tf
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.math.trig import (
    decimal_cos,
    decimal_pi,
    decimal_sin,
)

C = Decimal("1e-8")
F0 = Decimal(1000)
UNO = DecimalComplex(Decimal(1), Decimal(0))


def _w(f) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 50
        return 2 * decimal_pi() * Decimal(f)


def _z(f, fclk) -> DecimalComplex:
    with localcontext() as ctx:
        ctx.prec = 50
        ang = _w(f) / Decimal(fclk)
        return DecimalComplex(decimal_cos(ang), decimal_sin(ang))


def _fallos(filtro) -> dict:
    return {n: d for n, ok, d in filtro.verificacion if not ok}


# -- 1. Integradores de libro ------------------------------------------------------

def _integrador(fase_r_en_phi1: str) -> RedSC:
    """Cs = 1 entre las placas L y R; C2 = 4 de realimentación."""
    interruptores = [("L", "in", 1), ("L", "0", 2)]
    if fase_r_en_phi1 == "virtual":      # inversora: R a la tierra virtual en φ1
        interruptores += [("R", "n", 1), ("R", "0", 2)]
    else:                                # no inversora: R a tierra en φ1
        interruptores += [("R", "0", 1), ("R", "n", 2)]
    return RedSC(condensadores=(("L", "R", Decimal(1)), ("n", "out", Decimal(4))),
                 interruptores=tuple(interruptores),
                 opamps=(("0", "n", "out"),))


@pytest.mark.parametrize("f", ["123", "1234", "4900"])
def test_integradores_de_libro(f):
    fclk = Decimal(10000)
    with con_precision():
        z = _z(f, fclk)
        integral = UNO / (UNO - UNO / z)
        inv = respuesta_sc(_integrador("virtual"), fclk, (Decimal(f),))[0]
        noinv = respuesta_sc(_integrador("tierra"), fclk, (Decimal(f),))[0]
        cuarto = DecimalComplex(Decimal("0.25"), Decimal(0))
    assert (inv + cuarto * integral).modulus() <= Decimal("1e-40")
    assert (noinv - cuarto * integral).modulus() <= Decimal("1e-40")


def test_integrador_con_perdidas_de_libro():
    # Cs1 inversora (entrega en φ1) y amortiguamiento a = Csd/C1:
    # H = −(Cs1/C1)/((1 + a) − z⁻¹), derivado a mano de la carga en φ1.
    fclk = Decimal(20000)
    with con_precision():
        etapa = disena_etapa("pb", F0, None, C, tecnologia="sc", fclk=fclk,
                             sc_modo="equivalente")
        v = etapa.magnitudes
        a = v["Csd"] / v["C1"]
        g = v["Cs1"] / v["C1"]
        for f in (Decimal(50), Decimal(3000)):
            z = _z(f, fclk)
            esperado = DecimalComplex(-g, Decimal(0)) / (
                DecimalComplex(1 + a, Decimal(0)) - UNO / z)
            h = respuesta_sc(red_de_etapas((etapa,)), fclk, (f,))[0]
            assert (h - esperado).modulus() <= Decimal("1e-40")


# -- 2. Secciones exactas en z: la bilineal ----------------------------------------

def _secciones():
    w0 = _w(F0)
    q = Decimal("0.9")
    return [
        ("pb", Decimal("0.8"), None), ("pa", Decimal(3), None),
        ("pbanda", Decimal(12), None),
        ("notch", Decimal(2), (1, 0, w0 * w0)),
        ("notch", Decimal(2), (1, 0, 2 * w0 * w0)),
        ("notch", Decimal(2), (1, 0, Decimal("0.3") * w0 * w0)),
        ("todo", q, (1, -w0 / q, w0 * w0)),
        ("pb", None, None), ("pa", None, None), ("todo", None, None),
    ]


def _h_analogica(forma, q, num):
    w0 = _w(F0)
    if q is None:
        num = {"pb": (w0,), "pa": (1, 0), "todo": (-1, w0)}[forma]
        return make_tf(tuple(Decimal(x) for x in num), (Decimal(1), w0))
    if num is None:
        num = {"pb": (w0 * w0,), "pa": (1, 0, 0), "pbanda": (w0 / q, 0)}[forma]
    return make_tf(tuple(Decimal(x) for x in num), (Decimal(1), w0 / q, w0 * w0))


@pytest.mark.parametrize("forma,q,num", _secciones())
def test_seccion_sc_es_la_bilineal_de_su_seccion_continua(forma, q, num):
    fclk = Decimal(20000)
    with con_precision():
        etapa = disena_etapa(forma, F0, q, C, numerador=num, tecnologia="sc",
                             fclk=fclk)
        ha = _h_analogica(forma, q, num)
        frecuencias = (Decimal(0), Decimal(300), Decimal(1000), Decimal(2500),
                       Decimal(9000))
        hs = respuesta_sc(red_de_etapas((etapa,)), fclk, frecuencias)
        cocientes = []
        for f, h in zip(frecuencias, hs):
            ideal = ha.evaluate(DecimalComplex(Decimal(0), _w(predistorsiona(f, fclk))))
            if ideal.modulus() > Decimal("1e-20"):
                cocientes.append(h / ideal)
    k = cocientes[0]
    assert abs(k.im) <= Decimal("1e-40") * abs(k.re)
    assert all((x - k).modulus() <= Decimal("1e-40") * k.modulus() for x in cocientes)


def test_polos_en_z_son_la_bilineal_de_los_continuos():
    fclk = Decimal(20000)
    with con_precision():
        q = Decimal(3)
        etapa = disena_etapa("pb", F0, q, C, tecnologia="sc", fclk=fclk)
        polos = [p for p in estabilidad_sc(red_de_etapas((etapa,))) if p.modulus() != 0]
        w0 = _w(F0)
        k = DecimalComplex(2 * fclk, Decimal(0))
        sigma = -w0 / (2 * q)
        beta = (w0 * w0 - sigma * sigma).sqrt()
        esperados = []
        for b in (beta, -beta):
            p = DecimalComplex(sigma, b)
            esperados.append((k + p) / (k - p))
    assert len(polos) == 2
    for e in esperados:
        assert min((e - p).modulus() for p in polos) <= Decimal("1e-30")


# -- 3. Propiedades del muestreo ---------------------------------------------------

def test_periodicidad_y_aliasing():
    fclk = Decimal(20000)
    with con_precision():
        etapa = disena_etapa("pbanda", F0, Decimal(5), C, tecnologia="sc", fclk=fclk)
        red = red_de_etapas((etapa,))
        f = Decimal(1700)
        h, h_alias, h_periodo = respuesta_sc(red, fclk, (f, fclk - f, fclk + f))
    assert (h_alias - h.conjugate()).modulus() <= Decimal("1e-40")
    assert (h_periodo - h).modulus() <= Decimal("1e-40")


def test_equivalente_converge_como_uno_entre_fclk():
    errores = []
    with con_precision():
        for fclk in (Decimal(100000), Decimal(1000000)):
            etapa = disena_etapa("pb", F0, Decimal("0.8"), C, tecnologia="sc",
                                 fclk=fclk, sc_modo="equivalente")
            f = Decimal(700)
            h = respuesta_sc(red_de_etapas((etapa,)), fclk, (f,))[0]
            ideal = etapa.tf.evaluate(DecimalComplex(Decimal(0), _w(f)))
            errores.append((h - ideal).modulus() / ideal.modulus())
    razon = errores[0] / errores[1]
    assert Decimal(8) <= razon <= Decimal(12), razon


# -- 4. Diseños completos ----------------------------------------------------------

CASOS = [
    ("chebyshev1", dict(fp="1000", fs="2000")),
    ("eliptico", dict(fp="2000", fs="1000", respuesta="paso_alto")),
    ("butterworth", dict(fp="900", fp2="1100", fs="600", fs2="1650",
                         respuesta="paso_banda")),
    ("chebyshev2", dict(fp="600", fs="900", fs2="1100", fp2="1650",
                        respuesta="rechazo_banda")),
]


@pytest.mark.parametrize("tipo,kw", CASOS)
def test_sc_exacto_cumple_la_especificacion(tipo, kw):
    filtro = disena_filtro(tipo, ap_db="1", as_db="40", tecnologia="sc",
                           fclk="20000", **kw)
    assert not _fallos(filtro), _fallos(filtro)
    detalle = {n: d for n, ok, d in filtro.verificacion}
    assert any(n.startswith("el circuito conmutado reproduce H(z)") for n in detalle)
    m = filtro.magnitudes
    assert "fp predistorsionada" in m and m["SC · diseño"] == "bilineal"


def test_sc_exacto_con_reloj_justo_por_encima_de_nyquist():
    filtro = disena_filtro("chebyshev1", "1000", "1", "2000", "40",
                           tecnologia="sc", fclk="4100")
    assert not _fallos(filtro), _fallos(filtro)
    # fs predistorsionada: (fclk/π)·tan(π·2000/4100), muy por encima de 2000.
    assert filtro.magnitudes["fs predistorsionada"] > Decimal(15000)


def test_sc_equivalente_muestra_el_efecto_del_reloj():
    filtro = disena_filtro("chebyshev1", "1000", "1", "2000", "40",
                           tecnologia="sc", fclk="100000", sc_modo="equivalente")
    fallos = _fallos(filtro)
    assert set(fallos) == {
        "el circuito conmutado (cargas por fases) cumple Ap y As en los bordes "
        "pedidos y el muestreo hasta fclk/2"}
    assert filtro.magnitudes[
        "SC · desviación en la banda de paso frente al continuo sin reloj"] > Decimal("0.1")


def test_sc_paso_todo_exacto():
    filtro = disena_filtro("bessel", "1000", None, None, None, n=4,
                           respuesta="paso_todo", tecnologia="sc", fclk="200000")
    assert not _fallos(filtro), _fallos(filtro)


def test_sc_cascada_lleva_muestreo_entre_etapas():
    filtro = disena_filtro("butterworth", "1000", "1", "2000", "40",
                           tecnologia="sc", fclk="20000")
    m = filtro.magnitudes
    assert m["SC · retardo entre etapas"] == len(filtro.etapas) - 1
    assert any(k.startswith("SC · alias") for k in m)


def test_sc_ignora_la_gbw_y_lo_dice():
    filtro = disena_filtro("butterworth", "1000", "1", "2000", "40",
                           tecnologia="sc", fclk="20000", gbw="1e6")
    assert filtro.magnitudes["GBW"] == "no se modela"
    assert not filtro.gbw_real


@pytest.mark.parametrize("kw", [
    dict(),                                     # sin fclk
    dict(fclk="3999"),                          # Nyquist
    dict(fclk="20000", serie_c="E12"),          # serie E en SC
    dict(fclk="20000", sc_modo="otro"),
])
def test_sc_entradas_invalidas(kw):
    with pytest.raises(EntradaInvalida):
        disena_filtro("butterworth", "1000", "1", "2000", "40", tecnologia="sc", **kw)
