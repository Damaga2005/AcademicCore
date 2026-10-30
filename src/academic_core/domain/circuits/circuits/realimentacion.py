# SPDX-License-Identifier: MIT
"""CI-9 (ola 10): la realimentacion negativa por bloques (§10.7).

El §10.7 pide cuatro cosas que se resuelven aqui con aritmetica **exacta**
(`Decimal` ✓, sin coma flotante ✗):

- la **clasificacion de la topologia** ✓ — que se muestrea en la salida (tension
  o corriente ✓) y que se resta en la entrada (serie o paralelo ✓) — con la
  justificacion del recorrido del lazo ✓;
- las **ecuaciones** ✓: ``Af = A/(1 + Aβ)`` ✓ con ``T = Aβ`` ✓, la
  **desensibilizacion** ``dAf/Af = 1/(1+T)·dA/A`` ✓, la **reduccion de
  distorsion y ruido interno** por el mismo factor ✓, las **impedancias**
  ``×(1+T)`` o ``÷(1+T)`` segun la conexion ✓ y el **ancho de banda**
  ``×(1+T)`` ✓ (con `A` de un polo ✓, declarado ✓);
- el **error frente a 1/β** ✓, que es el criterio de bondad del lazo ✓;
- el **ejemplo canonico** del temario ✓ (`A = 10⁵` ✓ y `β = 0,01` ✓ →
  `T = 1000` ✓, `Af = 99,90` ✓ y error **0,1 %** ✓).

**Lo que NO hace esta ola** (declarado ✓): construir el amplificador basico
`A′` **con la carga de β** y compararlo contra el **MNA del circuito
completo** ✓, el **flujograma con la regla de Mason** ✓ y la **formula de
Blackman** ✓ (`Z = Z0·(1+Tsc)/(1+Toc)` ✓). Eso necesita resolver la red ✓ y
va en su propia ola ✓ — las funciones de aqui son las de bloque ✓, que son
las que el temario usa para el diseno ✓.

**Convenio de signos** ✓: `A` y `β` con su signo ✓; la realimentacion es
**negativa** cuando ``Aβ > 0`` ✓ (si `Aβ ≤ 0` se declara ✓: o es positiva ✓
o el lazo es degenerado ✓).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.pasos import Traza
from academic_core.domain.engineering.math.logarithm import make_context

__all__ = [
    "MUESTREOS",
    "MEZCLAS",
    "TOPOLOGIAS",
    "Realimentacion",
    "clasificar_topologia",
    "solve_realimentacion",
]

#: Lo que se **muestrea** en la salida ✓.
MUESTREOS = ("tension", "corriente")
#: Lo que se **resta** en la entrada ✓.
MEZCLAS = ("serie", "paralelo")
#: Las cuatro topologias del §10.7 ✓ (mezcla-muestreo ✓).
TOPOLOGIAS = ("serie-paralelo", "paralelo-paralelo", "serie-serie",
              "paralelo-serie")

_FACTORES = {
    # topologia: (factor de Rif, factor de Rof) ✓ donde "sube" es ×(1+T) ✓
    # y "baja" es ÷(1+T) ✓.
    "serie-paralelo": ("sube", "baja"),      # tension-tension ✓
    "paralelo-paralelo": ("baja", "baja"),   # transresistencia ✓
    "serie-serie": ("sube", "sube"),         # transconductancia ✓
    "paralelo-serie": ("baja", "sube"),      # corriente-corriente ✓
}

_NOMBRE = {
    "serie-paralelo": "serie-paralelo (tension-tension)",
    "paralelo-paralelo": "paralelo-paralelo (transresistencia)",
    "serie-serie": "serie-serie (transconductancia)",
    "paralelo-serie": "paralelo-serie (corriente-corriente)",
}


def _positivo(valor: Decimal, que: str) -> Decimal:
    if valor is None or valor <= 0:
        raise EntradaInvalida(f"{que} debe ser positivo, y es {valor}")
    return valor


def clasificar_topologia(mezcla: str, muestreo: str) -> str:
    """La topologia que sale de como se mezcla y como se muestrea ✓.

    - **serie** en la entrada ✓ → la tension de la fuente y la de
      realimentacion se **oponen** en la malla de entrada ✓ (tension-tension ✓),
    - **paralelo** en la entrada ✓ → las **corrientes** se restan en el nudo ✓,
    - **tension** en la salida ✓ → se **abre** el puerto de muestreo ✓,
    - **corriente** en la salida ✓ → se **cortocircuita** ese puerto ✓.
    """
    mezcla = (mezcla or "").strip().lower()
    muestreo = (muestreo or "").strip().lower()
    if mezcla not in MEZCLAS:
        raise EntradaInvalida(
            f"la mezcla es 'serie' o 'paralelo', y es {mezcla!r}")
    if muestreo not in MUESTREOS:
        raise EntradaInvalida(
            f"el muestreo es 'tension' o 'corriente', y es {muestreo!r}")
    # El nombre del temario es "mezcla-muestreo" ✓ con el muestreo en su forma
    # **de conexion** ✓: la tension se toma en **paralelo** con la carga ✓ y la
    # corriente en **serie** con ella ✓.
    estilo = "paralelo" if muestreo == "tension" else "serie"
    return f"{mezcla}-{estilo}"


@dataclass(frozen=True)
class Realimentacion:
    """El lazo de realimentacion en su forma de bloques ✓."""

    a: Decimal
    beta: Decimal
    mezcla: str
    muestreo: str
    topologia: str
    t: Decimal              # T = Aβ ✓
    af: Decimal             # Af = A/(1+T) ✓
    af_ideal: Decimal       # 1/β ✓
    error: Decimal          # |Af − 1/β|/|1/β| ✓
    sensibilidad: Decimal   # 1/(1+T) ✓
    ri: Decimal | None = None
    ro: Decimal | None = None
    rif: Decimal | None = None
    rof: Decimal | None = None
    bw: Decimal | None = None
    bw_f: Decimal | None = None
    pasos: tuple = ()
    convencion: str = ("Af = A/(1+Aβ) con T = Aβ; el error interno (distorsion "
                       "y ruido) se reduce por 1/(1+T); la impedancia de "
                       "entrada sube o baja con (1+T) segun la mezcla y la de "
                       "salida segun el muestreo; el ancho de banda se "
                       "multiplica por (1+T)")

    @property
    def nombre(self) -> str:
        """El nombre largo de la topologia ✓ (con su magnitud ✓)."""
        return _NOMBRE[self.topologia]


def solve_realimentacion(a: Decimal, beta: Decimal, mezcla: str, muestreo: str,
                         *, ri: Decimal | None = None,
                         ro: Decimal | None = None,
                         bw: Decimal | None = None, ctx=None,
                         traza: Traza | None = None) -> Realimentacion:
    r"""El lazo completo ✓: ``Af`` ✓, el error ✓, las impedancias ✓ y el BW ✓.

    Con `A` y `β` con signo ✓ y ``Aβ > 0`` ✓ (realimentacion negativa ✓):

    - ``T = Aβ`` ✓ y ``Af = A/(1+T)`` ✓,
    - ``1/β`` ✓ como referencia ideal ✓ y ``error = |Af − 1/β|/|1/β|`` ✓,
    - ``1/(1+T)`` ✓ es a la vez la **desensibilizacion** ✓ y el factor que
      reduce la **distorsion** y el **ruido interno** ✓,
    - ``Rif`` y ``Rof`` ✓ con el factor que toca a la topologia ✓,
    - ``BW_f = BW·(1+T)`` ✓ — con `A` de **un polo** ✓ (declarado ✓).

    Los datos que no se dan (`ri`, `ro`, `bw`) dejan sus columnas a `None` ✓:
    el lazo se puede estudiar sin ellos ✓.
    """
    ctx = ctx or make_context()
    mezcla = (mezcla or "").strip().lower()
    muestreo = (muestreo or "").strip().lower()
    topologia = clasificar_topologia(mezcla, muestreo)
    a = Decimal(a) if not isinstance(a, Decimal) else a
    beta = Decimal(beta) if not isinstance(beta, Decimal) else beta
    if a == 0:
        raise EntradaInvalida("la ganancia del amplificador basico no puede ser cero")
    if beta == 0:
        raise EntradaInvalida("sin beta no hay lazo de realimentacion")
    t = ctx.multiply(a, beta)
    if t <= 0:
        raise EntradaInvalida(
            f"la realimentacion debe ser negativa (Aβ > 0) y Aβ = {t}: con "
            "ese signo el lazo no estabiliza la ganancia")
    uno_mas_t = ctx.add(Decimal(1), t)
    af = ctx.divide(a, uno_mas_t)
    af_ideal = ctx.divide(Decimal(1), beta)
    error = ctx.divide(abs(ctx.subtract(af, af_ideal)), abs(af_ideal))
    sensibilidad = ctx.divide(Decimal(1), uno_mas_t)

    f_ri, f_ro = _FACTORES[topologia]

    def _aplica(valor, factor):
        if valor is None:
            return None
        valor = _positivo(valor, "la impedancia")
        return (ctx.multiply(valor, uno_mas_t) if factor == "sube"
                else ctx.divide(valor, uno_mas_t))

    rif = _aplica(ri, f_ri)
    rof = _aplica(ro, f_ro)
    bw_f = None
    if bw is not None:
        bw = _positivo(bw, "el ancho de banda")
        bw_f = ctx.multiply(bw, uno_mas_t)

    pasos = (
        ("ASSUME", f"topologia {_NOMBRE[topologia]}",
         "se clasifica por lo que se muestrea en la salida y lo que se resta "
         "en la entrada ✓",
         f"mezcla {mezcla} ✓ / muestreo {muestreo} ✓"),
        ("SOLVE", "T = A·β", "la ganancia de lazo ✓", f"T = {t}"),
        ("SOLVE", "Af = A/(1 + T)", "la ganancia realimentada ✓",
         f"Af = {af}"),
        ("SOLVE", "1/β", "la ganancia ideal del lazo ✓", f"1/β = {af_ideal}"),
        ("VERIFY", "error = |Af − 1/β|/|1/β|", "la bondad del lazo ✓",
         f"error = {error}"),
        ("SOLVE", "dAf/Af = dA/(A·(1+T))",
         "la desensibilizacion ✓ (y la reduccion de distorsion y ruido ✓)",
         f"1/(1+T) = {sensibilidad}"),
        ("SOLVE", f"Rif ({f_ri} con 1+T)", "la impedancia de entrada ✓",
         f"Rif = {rif}"),
        ("SOLVE", f"Rof ({f_ro} con 1+T)", "la impedancia de salida ✓",
         f"Rof = {rof}"),
        ("SOLVE", "BWf = BW·(1+T)", "el ancho de banda ✓ (A de un polo ✓)",
         f"BWf = {bw_f}"),
    )
    if traza is not None:
        for tipo, titulo, enunciado, comprobacion in pasos:
            traza.anade(tipo, titulo, enunciado, comprobacion=comprobacion)
    return Realimentacion(a=a, beta=beta, mezcla=mezcla, muestreo=muestreo,
                          topologia=topologia, t=t, af=af, af_ideal=af_ideal,
                          error=error, sensibilidad=sensibilidad, ri=ri, ro=ro,
                          rif=rif, rof=rof, bw=bw, bw_f=bw_f, pasos=pasos)
