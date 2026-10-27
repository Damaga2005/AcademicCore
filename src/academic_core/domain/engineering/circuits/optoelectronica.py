# SPDX-License-Identifier: MIT
"""CI-9 (ola 7): materiales optoelectronicos y el LED (§9.7).

El §9.7 pide, en su primer bloque, la **heterounion** (los saltos de banda
`ΔEc` y `ΔEv` por la regla de Anderson y el potencial interno `Vbi`), y en el
segundo el **LED**: la longitud de onda del gap (`λ[µm] = 1,24/Eg[eV]`), las
eficiencias cuantica interna y externa, la resistencia limitadora y la
potencia optica.

Todo es aritmetica **exacta** (`Decimal`): las constantes fisicas entran con
su valor exacto declarado (CODATA) y el `1,24` del libro es su forma
redondeada (se comprueba que `λ·Eg` da `1,23984...` ✓). Lo que el modelo no
cubre se **declara**, no se aproxima.

Unidades: los gaps en **eV**, las afinidades electronicas en **eV**, las
longitudes de onda en **µm**, los tiempos en **s**, las corrientes en **A**,
las potencias en **W** y las resistencias en **Ω**.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.math.logarithm import make_context

__all__ = [
    "CelulaSolar",
    "ModuloFV",
    "DimensionadoFV",
    "modulo_fotovoltaico",
    "dimensiona_fotovoltaica",
    "Laser",
    "modo_de_cavidad",
    "separacion_modal",
    "solve_laser",
    "Fotodiodo",
    "celula_solar",
    "fotodiodo",
    "nep",
    "responsividad",
    "ruido_shot",
    "ruido_termico",
    "C_LUZ",
    "H_PLANCK",
    "K_BOLTZMANN",
    "LAMBDA_UM_EV",
    "Q_ELECTRON",
    "Heterounion",
    "LED",
    "energia_de_gap",
    "heterounion",
    "longitud_de_onda",
    "solve_led",
]

#: Las constantes fisicas exactas (CODATA 2018 ✓, sin redondear ✓).
H_PLANCK = Decimal("6.62607015e-34")        # J·s (exacta por definicion ✓)
C_LUZ = Decimal("299792458")                # m/s (exacta ✓)
Q_ELECTRON = Decimal("1.602176634e-19")     # C (exacta ✓)
K_BOLTZMANN = Decimal("1.380649e-23")       # J/K (exacta ✓)

#: `hc/q` en `eV·µm`: el `1,24` del libro ✓ (1,2398419840... ✓).
LAMBDA_UM_EV = Decimal(1_000_000) * H_PLANCK * C_LUZ / Q_ELECTRON

#: el valor que usa el libro, para comprobar la identidad ✓
LAMBDA_UM_EV_LIBRO = Decimal("1.24")


def _positivo(valor: Decimal, que: str) -> Decimal:
    if valor is None or valor <= 0:
        raise EntradaInvalida(f"{que} debe ser positiva, y es {valor}")
    return valor


def _no_negativo(valor: Decimal, que: str) -> Decimal:
    if valor is None or valor < 0:
        raise EntradaInvalida(f"{que} no puede ser negativa, y es {valor}")
    return valor


def longitud_de_onda(eg_ev: Decimal, ctx=None) -> Decimal:
    r"""La longitud de onda del borde de absorcion: ``λ[µm] = 1,24/Eg[eV]`` ✓.

    Es `hc/(q·Eg)` con las constantes exactas ✓: el `1,24` del libro es esa
    constante redondeada a tres cifras ✓ (se declara ✓).
    """
    ctx = ctx or make_context()
    eg_ev = _positivo(eg_ev, "el gap")
    return ctx.divide(LAMBDA_UM_EV, eg_ev)


def energia_de_gap(lam_um: Decimal, ctx=None) -> Decimal:
    """El gap que corresponde a una longitud de onda ✓ (la inversa ✓)."""
    ctx = ctx or make_context()
    lam_um = _positivo(lam_um, "la longitud de onda")
    return ctx.divide(LAMBDA_UM_EV, lam_um)


@dataclass(frozen=True)
class Heterounion:
    """Los saltos de banda de una heterounion abrupta ✓ (regla de Anderson ✓)."""

    eg1: Decimal
    chi1: Decimal
    eg2: Decimal
    chi2: Decimal
    d_ec: Decimal        # ΔEc = |χ1 − χ2| ✓
    d_ev: Decimal        # ΔEv = |(χ1+Eg1) − (χ2+Eg2)| ✓
    d_eg: Decimal        # ΔEg = |Eg1 − Eg2| ✓
    delta1: Decimal = Decimal(0)     # EF − Ev1 (lado 1 ✓)
    delta2: Decimal = Decimal(0)     # Ec2 − EF (lado 2 ✓)
    vbi: Decimal = Decimal(0)        # el potencial interno ✓, en V
    pasos: tuple = ()
    convencion: str = ("ΔEc = |χ1 − χ2|, ΔEv = |(χ1+Eg1) − (χ2+Eg2)| y "
                       "ΔEg = |Eg1 − Eg2|; los dos saltos van en sentidos "
                       "opuestos, y por eso ΔEc + ΔEv = ΔEg")

    @property
    def comprobacion(self) -> Decimal:
        """``ΔEc + ΔEv − ΔEg`` ✓: cero cuando la regla de Anderson cuadra ✓."""
        return self.d_ec + self.d_ev - self.d_eg


def heterounion(eg1: Decimal, chi1: Decimal, eg2: Decimal, chi2: Decimal, *,
                delta1: Decimal = Decimal(0), delta2: Decimal = Decimal(0),
                ctx=None, traza: Traza | None = None) -> Heterounion:
    r"""Los saltos de banda y el potencial interno de una heterounion ✓.

    La **regla de Anderson** da los saltos con las afinidades electronicas ✓:

    - ``ΔEc = |χ1 − χ2|`` ✓,
    - ``ΔEv = |(χ1 + Eg1) − (χ2 + Eg2)|`` ✓,
    - ``ΔEg = |Eg1 − Eg2|`` ✓,

    y los dos saltos van en **sentidos opuestos** ✓ (uno sube y el otro baja ✓),
    de donde sale la **comprobacion de rango** que pide el §9.7 ✓:
    ``ΔEc + ΔEv = ΔEg`` ✓. Si los dos fueran en el mismo sentido el par de
    materiales no reparte el gap ✓ y se **declara** (`EntradaInvalida` ✓).

    El **potencial interno** es la diferencia de los niveles de Fermi de los
    dos materiales en el equilibrio ✓:

    ``q·Vbi = Eg1 − (χ1 − χ2) − δ1 − δ2`` ✓

    con ``δ1 = EF − Ev1`` (lado p ✓) y ``δ2 = Ec2 − EF`` (lado n ✓). En una
    homounion (`χ1 = χ2` ✓) se reduce a la formula clasica
    ``q·Vbi = Eg − δ1 − δ2`` ✓.
    """
    ctx = ctx or make_context()
    eg1 = _positivo(eg1, "el gap del material 1")
    eg2 = _positivo(eg2, "el gap del material 2")
    chi1 = _no_negativo(chi1, "la afinidad del material 1")
    chi2 = _no_negativo(chi2, "la afinidad del material 2")
    delta1 = _no_negativo(delta1, "el nivel de Fermi del lado 1")
    delta2 = _no_negativo(delta2, "el nivel de Fermi del lado 2")

    desnivel = ctx.subtract(chi1, chi2)          # χ1 − χ2 (con signo ✓)
    valencia = ctx.add(desnivel, ctx.subtract(eg1, eg2))   # (χ1+Eg1)−(χ2+Eg2) ✓
    if desnivel * valencia > 0:
        raise EntradaInvalida(
            "esos materiales no reparten el gap entre las dos bandas: los dos "
            "saltos van en el mismo sentido y ΔEc+ΔEv=ΔEg no se cumple (no es "
            "una alineacion de tipo I)")
    d_ec = abs(desnivel)
    d_ev = abs(valencia)
    d_eg = abs(ctx.subtract(eg1, eg2))
    # q·Vbi en eV ✓: numericamente igual a Vbi en voltios ✓ (lado 1 = p ✓).
    vbi_ev = ctx.subtract(ctx.subtract(eg1, desnivel), ctx.add(delta1, delta2))
    if vbi_ev <= 0:
        raise EntradaInvalida(
            "el potencial interno sale nulo o negativo: con esos niveles de "
            "Fermi la union no queda en equilibrio")

    pasos = (
        ("ASSUME", "heterounion abrupta", "regla de Anderson ✓",
         f"χ1 = {chi1} eV, χ2 = {chi2} eV"),
        ("SOLVE", "ΔEc = |χ1 − χ2|", "el salto de la banda de conduccion ✓",
         f"ΔEc = {d_ec} eV"),
        ("SOLVE", "ΔEg = |Eg1 − Eg2|", "la diferencia de gaps ✓",
         f"ΔEg = {d_eg} eV"),
        ("SOLVE", "ΔEv = |(χ1+Eg1) − (χ2+Eg2)|",
         "el salto de la banda de valencia ✓",
         f"ΔEv = {d_ev} eV"),
        ("SOLVE", "q·Vbi = Eg1 − (χ1−χ2) − δ1 − δ2", "el potencial interno ✓",
         f"Vbi = {vbi_ev} V"),
        ("VERIFY", "ΔEc + ΔEv = ΔEg", "la comprobacion de rango del §9.7 ✓",
         f"{(d_ec + d_ev) - d_eg}"),
    )
    if traza is not None:
        for tipo, titulo, enunciado, comprobacion in pasos:
            traza.anade(tipo, titulo, enunciado, comprobacion=comprobacion)
    return Heterounion(eg1=eg1, chi1=chi1, eg2=eg2, chi2=chi2, d_ec=d_ec,
                       d_ev=d_ev, d_eg=d_eg, delta1=delta1, delta2=delta2,
                       vbi=vbi_ev, pasos=pasos)


@dataclass(frozen=True)
class LED:
    """Un LED: el gap, la longitud de onda, las eficiencias y el punto de luz ✓."""

    eg_ev: Decimal
    lam_um: Decimal
    tau_r: Decimal
    tau_nr: Decimal
    extraccion: Decimal
    eta_int: Decimal
    eta_ext: Decimal
    i_f: Decimal
    v_f: Decimal
    vs: Decimal
    r_limitadora: Decimal
    potencia: Decimal
    pasos: tuple = ()
    convencion: str = "λ[µm] = 1,24/Eg[eV]; η_int = τ_nr/(τ_r + τ_nr); η_ext = η_int·extracción"


def solve_led(eg_ev: Decimal, tau_r: Decimal, tau_nr: Decimal,
              extraccion: Decimal, i_f: Decimal, v_f: Decimal,
              vs: Decimal, *, ctx=None, traza: Traza | None = None) -> LED:
    r"""El LED completo: la luz que da, sus eficiencias y su resistencia ✓.

    - ``λ[µm] = 1,24/Eg[eV]`` ✓ (el color ✓),
    - ``η_int = τ_nr/(τ_r + τ_nr)`` ✓ (la fraccion radiativa ✓),
    - ``η_ext = η_int·extraccion`` ✓ (lo que sale del encapsulado ✓),
    - ``P = η_ext·(I_F/q)·(hc/λ)`` ✓ (una potencia por foton ✓),
    - ``R = (Vs − V_F)/I_F`` ✓ (la resistencia limitadora ✓).

    La I-V del diodo **no** se reimplementa aqui ✗: la resuelve el motor
    certificado del diodo ✓ (CI-9 ola 3 ✓) con la resistencia limitadora que
    sale de esta cuenta ✓.
    """
    ctx = ctx or make_context()
    eg_ev = _positivo(eg_ev, "el gap")
    tau_r = _positivo(tau_r, "el tiempo de vida radiativo")
    tau_nr = _positivo(tau_nr, "el tiempo de vida no radiativo")
    extraccion = _positivo(extraccion, "la extraccion")
    if extraccion > 1:
        raise EntradaInvalida(
            f"la extraccion es una fraccion y no puede pasar de 1: {extraccion}")
    i_f = _positivo(i_f, "la corriente del LED")
    v_f = _positivo(v_f, "la tension del LED")
    vs = _positivo(vs, "la tension de la fuente")
    if vs <= v_f:
        raise EntradaInvalida(
            "la fuente no supera la tension del LED: con eso no hay corriente "
            "ni resistencia limitadora que dar")

    lam_um = longitud_de_onda(eg_ev, ctx)
    eta_int = ctx.divide(tau_nr, ctx.add(tau_r, tau_nr))
    eta_ext = ctx.multiply(eta_int, extraccion)
    # Los fotones por segundo y la energia de cada foton ✓.
    fotones = ctx.divide(ctx.multiply(eta_ext, i_f), Q_ELECTRON)
    energia_foton = ctx.multiply(Q_ELECTRON, eg_ev)      # en julios ✓
    potencia = ctx.multiply(fotones, energia_foton)
    r_limitadora = ctx.divide(ctx.subtract(vs, v_f), i_f)

    pasos = (
        ("SOLVE", "λ = 1,24/Eg", "la longitud de onda del borde ✓",
         f"λ = {lam_um} µm"),
        ("SOLVE", "η_int = τ_nr/(τ_r + τ_nr)", "la fraccion radiativa ✓",
         f"η_int = {eta_int}"),
        ("SOLVE", "η_ext = η_int·extracción", "lo que sale del chip ✓",
         f"η_ext = {eta_ext}"),
        ("SOLVE", "P = η_ext·(I_F/q)·Eg", "la potencia optica ✓",
         f"P = {potencia} W"),
        ("SOLVE", "R = (Vs − V_F)/I_F", "la resistencia limitadora ✓",
         f"R = {r_limitadora} Ω"),
    )
    if traza is not None:
        traza.anade(
            "ASSUME", "el LED es un diodo con gap directo",
            "todo lo inyectado por encima del gap se convierte en fotones "
            "(menos lo que se pierde por recombinacion y por extraccion)",
            comprobacion=f"Eg = {eg_ev} eV")
        for tipo, titulo, enunciado, comprobacion in pasos:
            traza.anade(tipo, titulo, enunciado, comprobacion=comprobacion)
    return LED(eg_ev=eg_ev, lam_um=lam_um, tau_r=tau_r, tau_nr=tau_nr,
               extraccion=extraccion, eta_int=eta_int, eta_ext=eta_ext,
               i_f=i_f, v_f=v_f, vs=vs, r_limitadora=r_limitadora,
               potencia=potencia, pasos=pasos)


def voltaje_termico(temperatura: Decimal = Decimal(300), ctx=None) -> Decimal:
    """``VT = k·T/q`` ✓ en voltios ✓ (a 300 K, 25,85 mV ✓)."""
    ctx = ctx or make_context()
    temperatura = _positivo(temperatura, "la temperatura")
    return ctx.divide(ctx.multiply(K_BOLTZMANN, temperatura), Q_ELECTRON)


# -- CI-9 (ola 8): fotodetectores y celula solar ------------------------------


def _ln(valor: Decimal, ctx) -> Decimal:
    r"""El logaritmo natural con el contexto exacto ✓ (`ln = log10·ln10` ✓)."""
    from academic_core.domain.engineering.math.logarithm import (
        decimal_ln10,
        decimal_log10,
    )

    return ctx.multiply(decimal_log10(valor, ctx), decimal_ln10(ctx))


def _exp(valor: Decimal, ctx) -> Decimal:
    r"""La exponencial certificada de `control.response` ✓ (sin motor nuevo ✓)."""
    from academic_core.domain.engineering.control.response import decimal_exp

    return decimal_exp(valor, ctx)


def responsividad(eta: Decimal, lam_um: Decimal, ganancia: Decimal = Decimal(1),
                  ctx=None) -> Decimal:
    r"""La responsividad del fotodiodo: ``R = η·λ[µm]/1,24 A/W`` ✓.

    Es ``η·q·λ/(h·c)`` ✓ con las constantes exactas ✓ (el `1,24` del libro ✓
    es `LAMBDA_UM_EV` ✓). La **ganancia** `M` es la del APD ✓ (`M = 1` en un
    PIN ✓).
    """
    ctx = ctx or make_context()
    eta = _no_negativo(eta, "la eficiencia cuantica")
    if eta > 1:
        raise EntradaInvalida(
            f"la eficiencia cuantica no puede pasar de 1: {eta}")
    lam_um = _positivo(lam_um, "la longitud de onda")
    ganancia = _positivo(ganancia, "la ganancia del APD")
    return ctx.divide(ctx.multiply(ctx.multiply(eta, lam_um), ganancia),
                      LAMBDA_UM_EV)


@dataclass(frozen=True)
class Fotodiodo:
    """Un fotodiodo: la responsividad, la corriente y las dos tensiones ✓."""

    eta: Decimal
    lam_um: Decimal
    ganancia: Decimal
    responsividad: Decimal
    p_opt: Decimal
    i_s: Decimal
    vt: Decimal
    i_l: Decimal
    isc: Decimal
    voc: Decimal
    pasos: tuple = ()
    convencion: str = ("R = η·λ/1,24 A/W; ISC = R·P; VOC = VT·ln(1 + IL/IS)")


def fotodiodo(eta: Decimal, lam_um: Decimal, p_opt: Decimal, i_s: Decimal,
              vt: Decimal, *, ganancia: Decimal = Decimal(1), ctx=None,
              traza: Traza | None = None) -> Fotodiodo:
    r"""El fotodiodo en **cortocircuito** y en **abierto** ✓.

    - ``R = η·λ[µm]/1,24`` ✓ (A/W ✓) — con la ganancia del APD si la hay ✓,
    - ``ISC = R·P`` ✓ (la corriente de cortocircuito ✓),
    - ``VOC = VT·ln(1 + IL/IS)`` ✓ (la de abierto ✓, con `IS` la saturacion
      del diodo ✓ y `VT = n·k·T/q` ✓).

    La **corriente de oscuridad** no se inventa ✗: es la `i_s` que entra ✓ (se
    declara ✓), y con ella y el ancho de banda salen el ruido *shot* y el
    termico ✓ (`ruido_shot` ✓ / `ruido_termico` ✓).
    """
    ctx = ctx or make_context()
    lam_um = _positivo(lam_um, "la longitud de onda")
    p_opt = _no_negativo(p_opt, "la potencia optica")
    i_s = _positivo(i_s, "la corriente de saturacion")
    vt = _positivo(vt, "el voltaje termico")
    r = responsividad(eta, lam_um, ganancia, ctx)
    i_l = ctx.multiply(r, p_opt)
    isc = i_l
    voc = ctx.multiply(vt, _ln(ctx.add(Decimal(1), ctx.divide(i_l, i_s)), ctx))

    pasos = (
        ("SOLVE", "R = η·λ/1,24", "la responsividad del fotodiodo ✓",
         f"R = {r} A/W"),
        ("SOLVE", "ISC = R·P", "la corriente de cortocircuito ✓",
         f"ISC = {isc} A"),
        ("SOLVE", "VOC = VT·ln(1 + IL/IS)", "la tension de abierto ✓",
         f"VOC = {voc} V"),
    )
    if traza is not None:
        traza.anade("ASSUME", "fotodiodo con la corriente de oscuridad dada",
                    "la saturacion `IS` del diodo es la corriente de "
                    "oscuridad declarada ✓",
                    comprobacion=f"IS = {i_s} A")
        for tipo, titulo, enunciado, comprobacion in pasos:
            traza.anade(tipo, titulo, enunciado, comprobacion=comprobacion)
    return Fotodiodo(eta=eta, lam_um=lam_um, ganancia=ganancia, responsividad=r,
                     p_opt=p_opt, i_s=i_s, vt=vt, i_l=i_l, isc=isc, voc=voc,
                     pasos=pasos)


def ruido_shot(corriente: Decimal, ancho_de_banda: Decimal, ctx=None) -> Decimal:
    r"""El ruido *shot*: ``i_n = raiz(2·q·I·B)`` ✓ (A ✓, valor eficaz ✓)."""
    ctx = ctx or make_context()
    corriente = _positivo(corriente, "la corriente")
    ancho_de_banda = _positivo(ancho_de_banda, "el ancho de banda")
    dos_q_i_b = ctx.multiply(ctx.multiply(Decimal(2), Q_ELECTRON),
                             ctx.multiply(corriente, ancho_de_banda))
    return ctx.sqrt(dos_q_i_b)


def ruido_termico(resistencia: Decimal, ancho_de_banda: Decimal,
                  temperatura: Decimal = Decimal(300), ctx=None) -> Decimal:
    r"""El ruido termico de la carga: ``i_n = raiz(4·k·T·B/R)`` ✓ (A ✓)."""
    ctx = ctx or make_context()
    resistencia = _positivo(resistencia, "la resistencia")
    ancho_de_banda = _positivo(ancho_de_banda, "el ancho de banda")
    temperatura = _positivo(temperatura, "la temperatura")
    cuatro_k_t_b = ctx.multiply(
        ctx.multiply(Decimal(4), K_BOLTZMANN),
        ctx.multiply(temperatura, ancho_de_banda))
    return ctx.sqrt(ctx.divide(cuatro_k_t_b, resistencia))


def nep(responsividad_: Decimal, corriente_de_ruido: Decimal,
        ancho_de_banda: Decimal, ctx=None) -> Decimal:
    r"""La potencia equivalente de ruido: ``NEP = i_n/R`` ✓ (W/raiz(Hz) ✓).

    El ruido se mide en un ancho de banda de **1 Hz** ✓ (la convencion del
    NEP ✓): con `i_n` a ese ancho ✓, `NEP = i_n/R` ✓.
    """
    ctx = ctx or make_context()
    responsividad_ = _positivo(responsividad_, "la responsividad")
    corriente_de_ruido = _positivo(corriente_de_ruido, "la corriente de ruido")
    ancho_de_banda = _positivo(ancho_de_banda, "el ancho de banda")
    # i_n ya viene con el ancho de banda pedido ✓: se lleva a 1 Hz ✓.
    return ctx.divide(corriente_de_ruido,
                      ctx.multiply(responsividad_,
                                   ctx.sqrt(ancho_de_banda)))


@dataclass(frozen=True)
class CelulaSolar:
    """Una celula solar: la I-V, el punto de maxima potencia y el rendimiento ✓."""

    i_l: Decimal
    i_s: Decimal
    n: Decimal
    vt: Decimal
    area_cm2: Decimal
    irradiancia: Decimal        # mW/cm²
    isc: Decimal
    voc: Decimal
    v_mpp: Decimal
    i_mpp: Decimal
    p_mpp: Decimal
    ff: Decimal
    ff_green: Decimal
    eficiencia: Decimal
    pasos: tuple = ()
    convencion: str = ("I(V) = IL − IS·(exp(V/(n·VT)) − 1); MPP por bisección "
                       "de dP/dV = 0; FF = P_mpp/(ISC·VOC) y la formula de "
                       "Green como segundo camino")


def _corriente_de_la_celula(v: Decimal, i_l: Decimal, i_s: Decimal,
                            nvt: Decimal, ctx) -> Decimal:
    """La I-V exacta de la celula ✓: `I(V) = IL − IS·(exp(V/nVT) − 1)` ✓."""
    exponente = _exp(ctx.divide(v, nvt), ctx)
    return ctx.subtract(i_l, ctx.multiply(i_s, ctx.subtract(exponente, Decimal(1))))


def celula_solar(i_l: Decimal, i_s: Decimal, n: Decimal, vt: Decimal,
                 area_cm2: Decimal, irradiancia: Decimal, *, ctx=None,
                 traza: Traza | None = None) -> CelulaSolar:
    r"""La celula solar completa ✓ (§9.7 ✓).

    - ``ISC = IL`` ✓ y ``VOC = n·VT·ln(1 + IL/IS)`` ✓,
    - el **punto de maxima potencia** por **biseccion exacta** de
      ``dP/dV = I + V·dI/dV = 0`` ✓ entre 0 y `VOC` ✓ (aritmetica `Decimal`
      ✓, sin coma flotante ✗; tolerancia declarada ✓),
    - ``FF = P_mpp/(ISC·VOC)`` ✓ y ``η = P_mpp/P_in`` ✓, con
      ``P_in = irradiancia·area`` ✓ (mW/cm² × cm² ✓),
    - el **segundo camino** es la formula de **Green** ✓
      ``FF ≈ (v_oc − ln(v_oc + 0,72))/(v_oc + 1)`` ✓ con
      ``v_oc = VOC/(n·VT)`` ✓ — una comprobacion independiente del MPP ✓.
    """
    ctx = ctx or make_context()
    i_l = _positivo(i_l, "la corriente de iluminacion")
    i_s = _positivo(i_s, "la corriente de saturacion")
    n = _positivo(n, "el factor de idealidad")
    vt = _positivo(vt, "el voltaje termico")
    area_cm2 = _positivo(area_cm2, "la superficie")
    irradiancia = _positivo(irradiancia, "la irradiancia")
    nvt = ctx.multiply(n, vt)

    isc = i_l
    voc = ctx.multiply(nvt, _ln(ctx.add(Decimal(1), ctx.divide(i_l, i_s)), ctx))

    def pendiente(v: Decimal) -> Decimal:
        # dP/dV = I + V·dI/dV ✓ con dI/dV = −IS/nVT·exp(V/nVT) ✓.
        exponente = _exp(ctx.divide(v, nvt), ctx)
        di_dv = ctx.divide(ctx.multiply(i_s, exponente), nvt)
        di_dv = ctx.subtract(Decimal(0), di_dv)
        return ctx.add(_corriente_de_la_celula(v, i_l, i_s, nvt, ctx),
                       ctx.multiply(v, di_dv))

    # La derivada de la potencia es positiva en 0 ✓ y negativa en VOC ✓: la
    # raiz esta dentro y la biseccion no puede escaparse ✓.
    bajo = Decimal(0)
    alto = voc
    for _ in range(200):
        medio = ctx.divide(ctx.add(bajo, alto), Decimal(2))
        if pendiente(medio) > 0:
            bajo = medio
        else:
            alto = medio
        if ctx.subtract(alto, bajo) <= ctx.multiply(alto, Decimal("1e-30")):
            break
    v_mpp = ctx.divide(ctx.add(bajo, alto), Decimal(2))
    i_mpp = _corriente_de_la_celula(v_mpp, i_l, i_s, nvt, ctx)
    p_mpp = ctx.multiply(v_mpp, i_mpp)

    ff = ctx.divide(p_mpp, ctx.multiply(isc, voc))
    p_in = ctx.multiply(ctx.multiply(irradiancia, Decimal("1e-3")), area_cm2)
    eficiencia = ctx.divide(p_mpp, p_in)

    v_oc_norm = ctx.divide(voc, nvt)
    ff_green = ctx.divide(
        ctx.subtract(v_oc_norm,
                     _ln(ctx.add(v_oc_norm, Decimal("0.72")), ctx)),
        ctx.add(v_oc_norm, Decimal(1)))

    pasos = (
        ("SOLVE", "ISC = IL", "la corriente de cortocircuito ✓",
         f"ISC = {isc} A"),
        ("SOLVE", "VOC = n·VT·ln(1 + IL/IS)", "la tension de abierto ✓",
         f"VOC = {voc} V"),
        ("SOLVE", "dP/dV = I + V·dI/dV = 0", "el punto de maxima potencia ✓",
         f"V_mpp = {v_mpp} V, I_mpp = {i_mpp} A"),
        ("SOLVE", "P_mpp = V_mpp·I_mpp", "la potencia maxima ✓",
         f"P_mpp = {p_mpp} W"),
        ("SOLVE", "FF = P_mpp/(ISC·VOC)", "el factor de forma ✓",
         f"FF = {ff}"),
        ("SOLVE", "η = P_mpp/(irradiancia·area)", "el rendimiento ✓",
         f"η = {eficiencia}"),
        ("VERIFY", "Green: FF = (v_oc − ln(v_oc+0,72))/(v_oc+1)",
         "el segundo camino del factor de forma ✓",
         f"FF_green = {ff_green}"),
    )
    if traza is not None:
        traza.anade("ASSUME", "una celula solar de una sola union",
                    "la I-V del diodo con la corriente de iluminacion en "
                    "paralelo ✓ (sin resistencias parásitas ✓)",
                    comprobacion=f"n = {n}")
        for tipo, titulo, enunciado, comprobacion in pasos:
            traza.anade(tipo, titulo, enunciado, comprobacion=comprobacion)
    return CelulaSolar(i_l=i_l, i_s=i_s, n=n, vt=vt, area_cm2=area_cm2,
                       irradiancia=irradiancia, isc=isc, voc=voc,
                       v_mpp=v_mpp, i_mpp=i_mpp, p_mpp=p_mpp, ff=ff,
                       ff_green=ff_green, eficiencia=eficiencia, pasos=pasos)


# -- CI-PW-20: modulo fotovoltaico con Rs y Rsh, MPP y dimensionado ---------------

#: Tolerancia relativa declarada de los Newton y de la busqueda del MPP.
TOL_FV = Decimal("1e-28")
MAX_ITER_FV = 200


@dataclass(frozen=True)
class ModuloFV:
    """La I-V implicita de un diodo con Rs y Rsh y su punto de maxima potencia."""

    i_ph: Decimal
    i_0: Decimal
    n: Decimal
    vt: Decimal
    rs: Decimal
    rsh: Decimal | None        # None = Rsh infinita
    ns: int
    isc: Decimal
    voc: Decimal
    v_mpp: Decimal
    i_mpp: Decimal
    p_mpp: Decimal
    ff: Decimal
    residuo_mpp: Decimal       # |dP/dV| en el MPP, en W/V
    pasos: tuple = ()
    convencion: str = ("I = Iph − I0·(exp((V + I·Rs)/(Ns·n·VT)) − 1) − (V + I·Rs)/Rsh; "
                       "Newton monotono para I(V) y VOC; MPP por biseccion de dP/dV")


def _fv_residuo(v, i, i_ph, i_0, a, rs, gsh, ctx):
    x = ctx.add(v, ctx.multiply(i, rs))
    e = _exp(ctx.divide(x, a), ctx)
    f = ctx.subtract(ctx.subtract(ctx.subtract(i_ph, ctx.multiply(i_0, ctx.subtract(e, Decimal(1)))),
                                  ctx.multiply(x, gsh)), i)
    h = ctx.add(ctx.divide(ctx.multiply(i_0, e), a), gsh)  # -dI_diodo+sh/dx
    return f, h


def _fv_corriente(v, i_ph, i_0, a, rs, gsh, ctx) -> Decimal:
    """I(V) por Newton. f(I) es decreciente y concava: desde la derecha
    (I = Iph, donde f ≤ 0 si V ≥ 0) cada paso queda a la derecha de la
    raiz y la sucesion baja de forma monotona."""
    i = i_ph
    for _ in range(MAX_ITER_FV):
        f, h = _fv_residuo(v, i, i_ph, i_0, a, rs, gsh, ctx)
        df = ctx.subtract(ctx.minus(ctx.multiply(h, rs)), Decimal(1))
        paso = ctx.divide(f, df)
        i = ctx.subtract(i, paso)
        if paso.copy_abs() <= ctx.multiply(TOL_FV, ctx.add(i.copy_abs(), i_0)):
            return i
    raise EntradaInvalida("Newton de I(V) sin converger en 200 pasos")


def modulo_fotovoltaico(i_ph: Decimal, i_0: Decimal, n: Decimal, vt: Decimal,
                        rs: Decimal = Decimal(0), rsh: Decimal | None = None,
                        ns: int = 1, *, ctx=None,
                        traza: Traza | None = None) -> ModuloFV:
    r"""Modulo (o celula, `ns = 1`) de un diodo con resistencias parasitas.

    - `ISC`: Newton de I con V = 0 ✓; `VOC`: Newton de V con I = 0 desde
      `a·ln(Iph/I0 + 1)` (el valor con Rsh infinita, a la derecha de la raiz) ✓,
    - `dP/dV = I + V·dI/dV`, con `dI/dV = −h/(1 + Rs·h)` y
      `h = I0/a·e^((V+I·Rs)/a) + 1/Rsh` (derivada implicita exacta) ✓,
    - el MPP por **biseccion** de `dP/dV` en `[0, VOC]`: `dP/dV(0) = ISC > 0`
      y `dP/dV(VOC) = VOC·dI/dV < 0`, asi que el cambio de signo esta
      garantizado (el spec dice Newton; la biseccion se elige porque no
      puede salirse del intervalo) ✓.
    """
    ctx = ctx or make_context()
    i_ph = _positivo(i_ph, "la fotocorriente")
    i_0 = _positivo(i_0, "la corriente de saturacion")
    n = _positivo(n, "el factor de idealidad")
    vt = _positivo(vt, "el voltaje termico")
    rs = _no_negativo(rs, "la resistencia serie")
    if rsh is not None:
        _positivo(rsh, "la resistencia paralelo")
    if not isinstance(ns, int) or isinstance(ns, bool) or ns < 1:
        raise EntradaInvalida("ns: numero entero de celulas en serie ≥ 1")
    a = ctx.multiply(Decimal(ns), ctx.multiply(n, vt))
    gsh = Decimal(0) if rsh is None else ctx.divide(Decimal(1), rsh)

    isc = _fv_corriente(Decimal(0), i_ph, i_0, a, rs, gsh, ctx)

    v = ctx.multiply(a, _ln(ctx.add(ctx.divide(i_ph, i_0), Decimal(1)), ctx))
    for _ in range(MAX_ITER_FV):
        e = _exp(ctx.divide(v, a), ctx)
        g = ctx.subtract(ctx.subtract(i_ph, ctx.multiply(i_0, ctx.subtract(e, Decimal(1)))),
                         ctx.multiply(v, gsh))
        dg = ctx.minus(ctx.add(ctx.divide(ctx.multiply(i_0, e), a), gsh))
        paso = ctx.divide(g, dg)
        v = ctx.subtract(v, paso)
        if paso.copy_abs() <= ctx.multiply(TOL_FV, v):
            break
    else:
        raise EntradaInvalida("Newton de VOC sin converger en 200 pasos")
    voc = v

    def pendiente(vv: Decimal) -> tuple:
        ii = _fv_corriente(vv, i_ph, i_0, a, rs, gsh, ctx)
        _f, h = _fv_residuo(vv, ii, i_ph, i_0, a, rs, gsh, ctx)
        di_dv = ctx.minus(ctx.divide(h, ctx.add(Decimal(1), ctx.multiply(rs, h))))
        return ctx.add(ii, ctx.multiply(vv, di_dv)), ii

    bajo, alto = Decimal(0), voc
    for _ in range(MAX_ITER_FV):
        medio = ctx.divide(ctx.add(bajo, alto), Decimal(2))
        d, _ii = pendiente(medio)
        if d > 0:
            bajo = medio
        else:
            alto = medio
        if ctx.subtract(alto, bajo) <= ctx.multiply(alto, TOL_FV):
            break
    v_mpp = ctx.divide(ctx.add(bajo, alto), Decimal(2))
    residuo, i_mpp = pendiente(v_mpp)
    p_mpp = ctx.multiply(v_mpp, i_mpp)
    ff = ctx.divide(p_mpp, ctx.multiply(isc, voc))
    pasos = (
        ("SOLVE", "ISC: I(0) por Newton", "la corriente de cortocircuito", f"ISC = {isc} A"),
        ("SOLVE", "VOC: I(VOC) = 0 por Newton", "la tension de abierto", f"VOC = {voc} V"),
        ("SOLVE", "dP/dV = I + V·dI/dV = 0", "el punto de maxima potencia",
         f"V_mpp = {v_mpp} V, I_mpp = {i_mpp} A, P_mpp = {p_mpp} W"),
        ("SOLVE", "FF = P_mpp/(ISC·VOC)", "el factor de forma", f"FF = {ff}"),
        ("VERIFY", "|dP/dV| en el MPP", "la derivada se anula", f"{residuo.copy_abs()} W/V"),
    )
    if traza is not None:
        traza.anade("ASSUME", "un diodo con Rs y Rsh",
                    "parametros constantes (sin dependencia de irradiancia ni T)",
                    comprobacion=f"Rs = {rs} Ω, Rsh = {rsh if rsh is not None else '∞'} Ω")
        for tipo, titulo, enunciado, comprobacion in pasos:
            traza.anade(tipo, titulo, enunciado, comprobacion=comprobacion)
    return ModuloFV(i_ph=i_ph, i_0=i_0, n=n, vt=vt, rs=rs, rsh=rsh, ns=ns, isc=isc,
                    voc=voc, v_mpp=v_mpp, i_mpp=i_mpp, p_mpp=p_mpp, ff=ff,
                    residuo_mpp=residuo.copy_abs(), pasos=pasos)


@dataclass(frozen=True)
class DimensionadoFV:
    """Paneles y baterias de una instalacion aislada."""

    energia_dia_wh: Decimal
    modulos: int
    energia_generada_wh: Decimal
    capacidad_ah: Decimal
    baterias: int
    pasos: tuple = ()
    convencion: str = ("E_gen = Nmod·P_mod·HSP·η; C = E·autonomia/(V·DoD); "
                       "modulos y baterias redondeados hacia arriba")


def _techo(x: Decimal) -> int:
    return int(x.to_integral_value(rounding="ROUND_CEILING"))


def dimensiona_fotovoltaica(energia_dia_wh: Decimal, p_modulo_w: Decimal,
                            hsp_h: Decimal, rendimiento: Decimal,
                            autonomia_dias: Decimal, dod: Decimal,
                            v_bateria: Decimal, c_bateria_ah: Decimal, *,
                            ctx=None) -> DimensionadoFV:
    """Numero de modulos `⌈E/(P_mod·HSP·η)⌉` y de baterias en paralelo
    `⌈E·autonomia/(V·DoD)/C_bat⌉` (§12.10). El segundo camino es la
    minimalidad: con un modulo (o bateria) menos no se llega."""
    ctx = ctx or make_context()
    energia_dia_wh = _positivo(energia_dia_wh, "la energia diaria")
    p_modulo_w = _positivo(p_modulo_w, "la potencia del modulo")
    hsp_h = _positivo(hsp_h, "las horas de sol pico")
    autonomia_dias = _positivo(autonomia_dias, "la autonomia")
    v_bateria = _positivo(v_bateria, "la tension de bateria")
    c_bateria_ah = _positivo(c_bateria_ah, "la capacidad de bateria")
    if not (0 < rendimiento <= 1) or not (0 < dod <= 1):
        raise EntradaInvalida("0 < rendimiento ≤ 1 y 0 < DoD ≤ 1")
    por_modulo = ctx.multiply(ctx.multiply(p_modulo_w, hsp_h), rendimiento)
    modulos = _techo(ctx.divide(energia_dia_wh, por_modulo))
    generada = ctx.multiply(Decimal(modulos), por_modulo)
    capacidad = ctx.divide(ctx.multiply(energia_dia_wh, autonomia_dias),
                           ctx.multiply(v_bateria, dod))
    baterias = _techo(ctx.divide(capacidad, c_bateria_ah))
    if generada < energia_dia_wh or ctx.multiply(Decimal(modulos - 1), por_modulo) >= energia_dia_wh:
        raise EntradaInvalida("el redondeo de modulos no es minimo (fallo interno)")
    if ctx.multiply(Decimal(baterias), c_bateria_ah) < capacidad or \
            ctx.multiply(Decimal(baterias - 1), c_bateria_ah) >= capacidad:
        raise EntradaInvalida("el redondeo de baterias no es minimo (fallo interno)")
    pasos = (
        ("SOLVE", "Nmod = ⌈E/(P·HSP·η)⌉", "los modulos", f"{modulos} modulos, {generada} Wh/dia"),
        ("SOLVE", "C = E·autonomia/(V·DoD)", "la capacidad", f"{capacidad} Ah"),
        ("SOLVE", "Nbat = ⌈C/C_bat⌉", "las baterias en paralelo", f"{baterias}"),
    )
    return DimensionadoFV(energia_dia_wh, modulos, generada, capacidad, baterias, pasos)


# -- CI-9 (ola 9): los laseres de semiconductor ---------------------------------


def modo_de_cavidad(n: Decimal, L_um: Decimal, m: Decimal, ctx=None) -> Decimal:
    r"""El modo ``m`` de una cavidad de Fabry-Perot: ``λ[µm] = 2·n·L/m`` ✓."""
    ctx = ctx or make_context()
    n = _positivo(n, "el indice de grupo")
    L_um = _positivo(L_um, "la longitud de la cavidad")
    m = _positivo(m, "el orden del modo")
    return ctx.divide(ctx.multiply(ctx.multiply(Decimal(2), n), L_um), m)


def separacion_modal(n: Decimal, L_um: Decimal, lam_um: Decimal,
                     ctx=None) -> Decimal:
    r"""La separacion entre modos: ``Δλ[µm] = λ²/(2·n·L)`` ✓."""
    ctx = ctx or make_context()
    n = _positivo(n, "el indice de grupo")
    L_um = _positivo(L_um, "la longitud de la cavidad")
    lam_um = _positivo(lam_um, "la longitud de onda")
    return ctx.divide(ctx.multiply(lam_um, lam_um),
                      ctx.multiply(ctx.multiply(Decimal(2), n), L_um))


@dataclass(frozen=True)
class Laser:
    """Un laser de semiconductor: el umbral, la pendiente y la potencia ✓."""

    n: Decimal
    L_um: Decimal
    m: Decimal
    r1: Decimal
    r2: Decimal
    alpha_i: Decimal
    gamma: Decimal
    a_cm2: Decimal
    n_tr: Decimal
    tau_s: Decimal
    eta_i: Decimal
    v_cm3: Decimal
    i: Decimal
    lam_um: Decimal
    d_lam_um: Decimal
    alpha_m: Decimal
    g_th: Decimal
    n_th: Decimal
    i_th: Decimal
    eta_d: Decimal
    pendiente: Decimal
    potencia: Decimal
    pasos: tuple = ()
    convencion: str = ("ganancia = perdidas: Γ·g_th = α_i + α_m con "
                       "α_m = ln(1/(R1·R2))/(2L); I_th = q·V·N_th/τ; "
                       "η_d = η_i·α_m/(α_i+α_m)")

    @property
    def encendido(self) -> bool:
        """Por debajo del umbral el laser no da luz coherente ✓."""
        return self.i > self.i_th


def solve_laser(n: Decimal, L_um: Decimal, m: Decimal, r1: Decimal, r2: Decimal,
                alpha_i: Decimal, gamma: Decimal, a_cm2: Decimal,
                n_tr: Decimal, tau_s: Decimal, eta_i: Decimal,
                w_um: Decimal, d_um: Decimal, i: Decimal, *, ctx=None,
                traza: Traza | None = None) -> Laser:
    r"""El laser completo ✓ (§9.7 ✓).

    El **balance de portadores** en el umbral (con la densidad de fotones
    aun nula ✓) es

    ``η_i·I/(q·V) = N/τ`` ✓ → ``I_th = q·V·N_th/τ`` ✓,

    y la **condición de umbral** iguala la ganancia a las perdidas ✓:

    ``Γ·g_th = α_i + α_m`` ✓ con ``α_m = ln(1/(R1·R2))/(2L)`` ✓.

    El **balance de fotones** por encima del umbral da la **pendiente** ✓
    (un foton por electron util ✓):

    ``dP/dI = η_d·(hc/λ)/q`` ✓ con ``η_d = η_i·α_m/(α_i + α_m)`` ✓.

    La **cavidad de Fabry-Perot** da ``λ_m = 2·n·L/m`` ✓ y
    ``Δλ = λ²/(2·n·L)`` ✓.

    Unidades: `L` y `w`/`d` en µm ✓, `a` en cm² ✓, `N_tr` en cm⁻³ ✓,
    `alpha_i` en cm⁻¹ ✓, `tau` en s ✓ y `I` en A ✓. El volumen activo sale en
    cm³ ✓ y `V·N` es adimensional ✓ (el numero de portadores ✓).
    """
    ctx = ctx or make_context()
    n = _positivo(n, "el indice de grupo")
    L_um = _positivo(L_um, "la longitud de la cavidad")
    m = _positivo(m, "el orden del modo")
    r1 = _positivo(r1, "la reflectividad del espejo 1")
    r2 = _positivo(r2, "la reflectividad del espejo 2")
    if r1 > 1 or r2 > 1:
        raise EntradaInvalida(
            f"las reflectividades son fracciones y no pasan de 1: {r1}, {r2}")
    alpha_i = _no_negativo(alpha_i, "las perdidas internas")
    gamma = _positivo(gamma, "el factor de confinamiento")
    if gamma > 1:
        raise EntradaInvalida(
            f"el confinamiento es una fraccion y no pasa de 1: {gamma}")
    a_cm2 = _positivo(a_cm2, "la ganancia diferencial")
    n_tr = _no_negativo(n_tr, "la transparencia")
    tau_s = _positivo(tau_s, "el tiempo de vida")
    eta_i = _positivo(eta_i, "la eficiencia de inyeccion")
    if eta_i > 1:
        raise EntradaInvalida(
            f"la eficiencia de inyeccion no pasa de 1: {eta_i}")
    w_um = _positivo(w_um, "la anchura del guia")
    d_um = _positivo(d_um, "el espesor del activo")
    i = _no_negativo(i, "la corriente")

    lam_um = modo_de_cavidad(n, L_um, m, ctx)
    d_lam_um = separacion_modal(n, L_um, lam_um, ctx)
    # Las perdidas del espejo van en cm⁻¹ ✓: la cavidad, en cm ✓.
    L_cm = ctx.divide(L_um, Decimal(10_000))
    ln_espejos = _ln(ctx.divide(Decimal(1), ctx.multiply(r1, r2)), ctx)
    alpha_m = ctx.divide(ln_espejos, ctx.multiply(Decimal(2), L_cm))
    g_th = ctx.divide(ctx.add(alpha_i, alpha_m), gamma)
    n_th = ctx.add(n_tr, ctx.divide(g_th, a_cm2))
    # El volumen activo en cm³ ✓ y el numero de portadores ✓.
    v_cm3 = ctx.multiply(
        ctx.multiply(ctx.divide(w_um, Decimal(10_000)),
                     ctx.divide(d_um, Decimal(10_000))),
        L_cm)
    i_th = ctx.divide(
        ctx.multiply(Q_ELECTRON, ctx.multiply(v_cm3, n_th)), tau_s)
    eta_d = ctx.divide(ctx.multiply(eta_i, alpha_m),
                       ctx.add(alpha_i, alpha_m))
    # La energia del foton entre la carga ✓ es una tension ✓ (V ✓).
    pendiente = ctx.divide(ctx.multiply(eta_d, LAMBDA_UM_EV), lam_um)
    potencia = (ctx.multiply(pendiente, ctx.subtract(i, i_th))
                if i > i_th else Decimal(0))

    pasos = (
        ("SOLVE", "λ = 2·n·L/m", "el modo de la cavidad ✓",
         f"λ = {lam_um} µm"),
        ("SOLVE", "Δλ = λ²/(2·n·L)", "la separacion entre modos ✓",
         f"Δλ = {d_lam_um} µm"),
        ("SOLVE", "α_m = ln(1/(R1·R2))/(2L)", "las perdidas del espejo ✓",
         f"α_m = {alpha_m} cm⁻¹"),
        ("SOLVE", "Γ·g_th = α_i + α_m", "la condicion de umbral ✓",
         f"g_th = {g_th} cm⁻¹"),
        ("SOLVE", "N_th = N_tr + g_th/a", "la densidad de umbral ✓",
         f"N_th = {n_th} cm⁻³"),
        ("SOLVE", "I_th = q·V·N_th/τ", "la corriente de umbral ✓",
         f"I_th = {i_th} A"),
        ("SOLVE", "η_d = η_i·α_m/(α_i + α_m)", "la eficiencia diferencial ✓",
         f"η_d = {eta_d}"),
        ("SOLVE", "dP/dI = η_d·(hc/λ)/q", "la pendiente de la L-I ✓",
         f"dP/dI = {pendiente} W/A"),
        ("SOLVE", "P = dP/dI·(I − I_th)", "la potencia de salida ✓",
         f"P = {potencia} W"),
    )
    if traza is not None:
        traza.anade("ASSUME", "laser de semiconductor con ganancia lineal",
                    "g = a·(N − N_tr) ✓ y un solo modo ✓; por debajo del "
                    "umbral no hay emision estimulada ✓",
                    comprobacion=f"a = {a_cm2} cm²")
        for tipo, titulo, enunciado, comprobacion in pasos:
            traza.anade(tipo, titulo, enunciado, comprobacion=comprobacion)
    return Laser(n=n, L_um=L_um, m=m, r1=r1, r2=r2, alpha_i=alpha_i,
                 gamma=gamma, a_cm2=a_cm2, n_tr=n_tr, tau_s=tau_s,
                 eta_i=eta_i, v_cm3=v_cm3, i=i, lam_um=lam_um,
                 d_lam_um=d_lam_um, alpha_m=alpha_m, g_th=g_th, n_th=n_th,
                 i_th=i_th, eta_d=eta_d, pendiente=pendiente,
                 potencia=potencia, pasos=pasos)
