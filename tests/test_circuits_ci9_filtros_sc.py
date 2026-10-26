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
- **Las dos no idealidades de primer orden** (ola 28), contra su derivación
  a mano en el integrador con pérdidas: la inyección de carga deja
  `q/C1` voltios de continua (independiente de `Csd`, `Cs1` y del reloj) y
  no toca `H(z)`; la GBW finita mueve el polo a `1 − α·Csd/(C1+Csd)` con
  `α = 1 − exp(−π·GBW/fclk)` y deja la ganancia de continua igual.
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
    alfa_asentamiento,
    estabilidad_sc,
    offset_sc,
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


# -- 5. No idealidades de primer orden (ola 28) ------------------------------------

def _perdidas(fclk=Decimal(20000)):
    """Sección de primer orden (`sc-1`) y sus capacidades, para derivar a mano."""
    etapa = disena_etapa("pb", F0, None, C, tecnologia="sc", fclk=fclk,
                         sc_modo="equivalente")
    return etapa, etapa.magnitudes


def test_inyeccion_de_carga_desplaza_la_continua_en_q_entre_c1():
    """`q/C1`, derivado a mano de la conservación de carga de las dos fases.

    φ1: `−(C1+Csd)·V1 = −C1·V0 + q` (los interruptores de φ2 abren y dejan
    `+q/2` en cada placa que va a la tierra virtual). φ2: `−C1·V = −C1·V1 − q`
    (los de φ1 dejan `−q/2` en el nudo virtual). Punto fijo: `V = q/C1`.
    """
    with con_precision():
        _etapa, v = _perdidas()
        c1, csd, cs1 = v["C1"], v["Csd"], v["Cs1"]
        q = Decimal("1e-12")
        for factor in (Decimal(1), Decimal("2.5"), Decimal("0.25")):
            red = red_de_etapas((_etapa,), q_inyeccion=factor * q)
            desvio, motivo = offset_sc(red)
            assert desvio is not None, motivo
            assert abs(desvio - factor * q / c1) <= Decimal("1e-40") * (
                factor * q / c1), (factor, desvio)
        # Y el valor no depende de las otras capacidades ni del reloj: es
        # q/C1, no q/(C1+Csd) ni q/Csd.
        assert abs(q / c1 - q / (c1 + csd)) > q / c1 / 10
        assert abs(q / c1 - q / csd) > q / c1 / 10
        assert cs1 != 0


def test_inyeccion_de_carga_no_cambia_h_ni_los_polos():
    with con_precision():
        etapa, _v = _perdidas()
        frecuencias = (Decimal(0), Decimal(300), Decimal(2500))
        sin = respuesta_sc(red_de_etapas((etapa,)), Decimal(20000), frecuencias)
        con = respuesta_sc(red_de_etapas((etapa,), q_inyeccion=Decimal("1e-12")),
                           Decimal(20000), frecuencias)
        for a, b in zip(sin, con):
            assert (a - b).modulus() <= Decimal("1e-45")
        p_sin = estabilidad_sc(red_de_etapas((etapa,)))
        p_con = estabilidad_sc(red_de_etapas((etapa,),
                                             q_inyeccion=Decimal("1e-12")))
        assert len(p_sin) == len(p_con)
        for a, b in zip(p_sin, p_con):
            assert (a - b).modulus() <= Decimal("1e-45")


def test_inyeccion_nula_es_el_modelo_ideal():
    with con_precision():
        etapa, _v = _perdidas()
        desvio, motivo = offset_sc(red_de_etapas((etapa,)))
        assert desvio == 0 and "sin inyección" in motivo
        cero = offset_sc(red_de_etapas((etapa,), q_inyeccion=Decimal(0)))[0]
        assert cero == 0


def test_inyeccion_en_un_integrador_puro_no_tiene_punto_fijo():
    """Sin pérdidas el polo está en z = 1 y la continua se va: se declara.

    Integrador con una sola rama conmutada y sin interruptor de descarga en
    φ2: la inyección entra en el nudo virtual y no tiene contrapartida que la
    cancele, así que `I − A` es singular y no hay punto fijo.
    """
    with con_precision():
        red = RedSC(condensadores=(("L", "R", Decimal(1)),
                                   ("n", "out", Decimal(4))),
                    interruptores=(("L", "in", 1), ("L", "0", 2), ("R", "n", 1)),
                    opamps=(("0", "n", "out"),),
                    q_inyeccion=Decimal("1e-12"))
        polos = [p for p in estabilidad_sc(red) if p.modulus() != 0]
        assert abs(polos[0].re - 1) <= Decimal("1e-30")
        desvio, motivo = offset_sc(red)
        assert desvio is None and "z = 1" in motivo


def _alfa(fclk, gbw) -> Decimal:
    with localcontext() as ctx:
        ctx.prec = 60
        x = ctx.divide(ctx.multiply(decimal_pi(ctx), gbw), fclk)
        return ctx.subtract(Decimal(1), ctx.exp(ctx.minus(x)))


@pytest.mark.parametrize("razon", ["0.5", "1", "4"])
def test_gbw_finita_mueve_el_polo_a_uno_menos_alfa_por_la_perdida(razon):
    """`z = 1 − α·Csd/(C1+Csd)`, derivado a mano del asentamiento por fase.

    φ1 asienta solo `α` de `(C1·V0 − Cs1·u)/D` y φ2 otro `α` de su mapa; el
    producto deja `A = 1 − α·(1 − C1/D) = 1 − α·Csd/D`.
    """
    fclk = Decimal(20000)
    gbw = Decimal(razon) * fclk
    with con_precision():
        etapa, v = _perdidas(fclk)
        alfa = _alfa(fclk, gbw)
        assert abs(alfa_asentamiento(red_de_etapas((etapa,), gbw=gbw),
                                     fclk) - alfa) <= Decimal("1e-40")
        esperado = 1 - alfa * (v["Csd"] / (v["C1"] + v["Csd"]))
        polos = [p for p in estabilidad_sc(red_de_etapas((etapa,), gbw=gbw), fclk)
                 if p.modulus() != 0]
        assert len(polos) == 1
        assert abs(polos[0].re - esperado) <= Decimal("1e-25")
        assert abs(polos[0].im) <= Decimal("1e-25")


def test_gbw_infinita_reproduce_el_modelo_ideal():
    fclk = Decimal(20000)
    with con_precision():
        etapa, _v = _perdidas(fclk)
        ideal = respuesta_sc(red_de_etapas((etapa,)), fclk, (Decimal(700),))[0]
        grande = respuesta_sc(red_de_etapas((etapa,), gbw=Decimal("1e12")), fclk,
                              (Decimal(700),))[0]
        assert (ideal - grande).modulus() <= Decimal("1e-45")
        assert alfa_asentamiento(red_de_etapas((etapa,), gbw=Decimal("1e12")),
                                 fclk) == 1


def test_gbw_finita_no_cambia_la_ganancia_de_continua():
    """`B` y `1−A` escalan los dos por `α`: el cociente no se mueve."""
    fclk = Decimal(20000)
    with con_precision():
        etapa, _v = _perdidas(fclk)
        cero = Decimal(0)
        h_ideal = respuesta_sc(red_de_etapas((etapa,)), fclk, (cero,))[0]
        for gbw in (Decimal(2000), Decimal(20000), Decimal(200000)):
            h = respuesta_sc(red_de_etapas((etapa,), gbw=gbw), fclk, (cero,))[0]
            assert abs(h.modulus() - h_ideal.modulus()) <= Decimal("1e-40") * (
                h_ideal.modulus())


def test_gbw_finita_separa_la_respuesta_del_ideal():
    """Con `GBW ≈ fclk` el asentamiento se nota; el sentido es el esperado."""
    fclk = Decimal(20000)
    with con_precision():
        etapa, _v = _perdidas(fclk)
        f = Decimal(1000)
        ideal = respuesta_sc(red_de_etapas((etapa,)), fclk, (f,))[0]
        lento = respuesta_sc(red_de_etapas((etapa,), gbw=fclk), fclk, (f,))[0]
        assert (ideal - lento).modulus() > Decimal("1e-3") * ideal.modulus()
        # α < 1 ⇒ menos pérdida por periodo ⇒ polo más cerca del círculo.
        p_ideal = [p for p in estabilidad_sc(red_de_etapas((etapa,))) if p.modulus()]
        p_lento = [p for p in estabilidad_sc(red_de_etapas((etapa,), gbw=fclk),
                                             fclk) if p.modulus()]
        assert p_lento[0].modulus() > p_ideal[0].modulus()


def test_gbw_sin_fclk_se_rechaza():
    with con_precision():
        etapa, _v = _perdidas()
        red = red_de_etapas((etapa,), gbw=Decimal("1e6"))
        with pytest.raises(EntradaInvalida):
            alfa_asentamiento(red, None)


def test_sc_aplica_la_gbw_y_la_inyeccion_en_el_servicio():
    filtro = disena_filtro("butterworth", "1000", "1", "2000", "40",
                           tecnologia="sc", fclk="20000", gbw="1e6",
                           q_inj=Decimal("1e-12"))
    m = filtro.magnitudes
    assert m["GBW"] == "asentamiento por fase"
    assert m["SC · asentamiento por fase"] == 1
    assert m["SC · inyección de carga por interruptor"] == Decimal("1e-12")
    assert m["SC · desviación de continua por inyección"] > 0
    detalle = {n: ok for n, ok, _d in filtro.verificacion}
    assert detalle["la inyección de carga no cambia H(z): es un término afín, "
                   "solo desplaza la continua"]
    assert detalle["la GBW finita no cambia la ganancia de continua: el retardo "
                   "de asentamiento escala A, B y O por el mismo α"]
    assert not _fallos(filtro), _fallos(filtro)


def test_sc_con_gbw_baja_lo_dice_con_la_especificacion():
    """`GBW = fclk` no basta: el asentamiento incumple Ap y la bilineal."""
    filtro = disena_filtro("butterworth", "1000", "1", "2000", "40",
                           tecnologia="sc", fclk="20000", gbw="20000")
    fallos = _fallos(filtro)
    assert set(fallos) == {
        "el circuito conmutado reproduce H(z) = H(s) por la bilineal "
        "(predistorsionada), con una ganancia real",
        "el circuito conmutado (cargas por fases) cumple Ap y As en los bordes "
        "pedidos y el muestreo hasta fclk/2"}
    assert filtro.magnitudes["SC · asentamiento por fase"] < 1


def test_sc_inyeccion_solo_en_condensadores_conmutados():
    with pytest.raises(EntradaInvalida):
        disena_filtro("butterworth", "1000", "1", "2000", "40",
                      q_inj=Decimal("1e-12"))


def test_el_servicio_acepta_q_inj_con_unidad_y_gbw_en_sc():
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    vista = app.engineering.filtro(
        "butterworth", respuesta="paso_bajo", fp="1 kHz", fs="2 kHz",
        ap_db="1", as_db="40", tecnologia="sc", fclk="20 kHz",
        gbw="10 MHz", q_inj="1 pC")
    assert vista.estado == "SOLVED", vista.motivo
    filas = {f[0]: f[1] for f in vista.filas}
    assert filas["SC · inyección de carga por interruptor"] == Decimal("1e-12")
    assert filas["SC · GBW del op-amp"] == Decimal("1e7")
    assert filas["GBW"] == "asentamiento por fase"
    assert any(n.startswith("la inyección de carga no cambia H(z)")
               for n, ok, _d in vista.verificacion if ok)


@pytest.mark.parametrize("kw", [
    dict(),                                     # sin fclk
    dict(fclk="3999"),                          # Nyquist
    dict(fclk="20000", serie_c="E12"),          # serie E en SC
    dict(fclk="20000", sc_modo="otro"),
])
def test_sc_entradas_invalidas(kw):
    with pytest.raises(EntradaInvalida):
        disena_filtro("butterworth", "1000", "1", "2000", "40", tecnologia="sc", **kw)
