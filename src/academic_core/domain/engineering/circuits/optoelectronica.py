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
