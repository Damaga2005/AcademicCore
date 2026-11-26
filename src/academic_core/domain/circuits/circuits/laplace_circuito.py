# SPDX-License-Identifier: MIT
"""CI-2 ola 10 (§4.8): el circuito transformado, **resuelto** — de `V(s)` a `x(t)`.

La ola 4 dejó la tabla y las fracciones parciales (sobre un `N(s)/D(s)` ya dado) y
la ola 9 dejó el constructor transformado (`L → s·L`, `C → 1/(s·C)`) con `Z(s)` y
`H(s)` de un divisor. Faltaba el paso que ata las dos: **resolver el circuito
transformado** y volver al tiempo con la tabla.

Aquí se hace, con **aritmética racional exacta en `s`** (nunca `float`):

1. Cada elemento va a su impedancia (o admitancia) en `s` y cada **condición
   inicial** a su fuente: `C` con `v_C(0⁻)` es `1/(s·C)` en serie con `v_C(0⁻)/s`;
   `L` con `i_L(0⁻)` es `s·L` en serie con `−L·i_L(0⁻)`.
2. Se monta el **MNA en `s`** con los mismos convenios que `mna/problem.py` y se
   resuelve por eliminación de Gauss sobre **funciones racionales** (polinomios
   con coeficientes `Fraction` simplificados por su mcd: los grados no crecen).
3. `V_nodo(s)` se descompone en fracciones parciales (`laplace.fracciones_parciales`)
   y se **antitransforma** con la tabla (`Termino.evalua` da el valor numérico).

**Convenio declarado (Transformada unilateral, t ≥ 0).** Una fuente DC entrega
`V₀/s` (o `I₀/s`): el escalón desde cero, que es lo que la transformada unilateral
de una constante para `t ≥ 0` vale, y lo que el alumno calcula «para t > 0». El
pasado del circuito no desaparece: va en las condiciones iniciales.

**Segundo camino independiente y exacto (§4.12).** En un `s` **real** toda
impedancia es una resistencia (`s·L` y `1/(s·C)` son números), así que el circuito
transformado se vuelve **resistivo** y lo resuelve el motor exacto ya certificado
(`resolver_dc`, MNA con `Fraction`) — con las mismas fuentes `V₀/s` y las
condiciones iniciales como fuentes. Se contrasta `V_nodo(s)` en cuatro `s` reales
(de `1/80` a `800`); además se **recombina** la descomposición en el plano `s`
(igualdad exacta). Si algo no cuadra, el sello lo dice: nunca se muestra como bueno.

**Alcance honesto.** Valores numéricos (sin símbolos: eso es el MNA simbólico,
XL) y elementos `R`, `L`, `C`, `V`, `I`; desde el 2026-11-07 también las
dependientes `E`, `G`, `H`, `F` y el op-amp ideal `O`, con el estampado de
`mna/problem.py` (la corriente de control de una L o un C, en `s` y con su
condición inicial). Diodos, transistores, interruptores y el transformador
ideal `T` se **declaran** `UNSUPPORTED` con el motivo (el `T` entra desde el
2026-11-07). Desde el 2026-11-09 (duodécima tanda), los **diodos** a tramos por
`resolver_laplace_con_diodos` cuando ningún diodo cambia de estado en t ≥ 0
(certificado por el transitorio con diodos con la cola certificada); si alguno
cambia, no hay una V(s) única y se rehúsa con el instante. Sin tope de incógnitas desde el 2026-11-08 (antes 24,
`LIMIT_EXCEEDED`). El dibujo y el grafo simbólico en `s` siguen con
`TIPOS` (sin dependientes). No hay Qt.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace as L
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.metodo_comun import (
    a_fraccion, halla_ref,
)
from academic_core.domain.circuits.circuits.pasos import (
    Hipotesis, Sello, Traza,
)
from academic_core.domain.circuits.mna.errors import (
    MissingReferenceError, UnsupportedElementError,
)
from academic_core.domain.circuits.units import Quantity, parse_unit

_CERO = Fraction(0)
_UNO = Fraction(1)

#: hasta aquí, Gauss-Jordan sobre funciones racionales (el camino de siempre,
#: §4.15: traza explicada completa hasta 8 nodos)
TOPE_GAUSS = 8
#: por encima de `TOPE_GAUSS` se resuelve solo la incógnita pedida por Bareiss
#: sin fracciones (`_resuelve_una`), sin tope de incógnitas ni de almacenadores
#: desde el 2026-11-08 (antes 24 y 24); el coste medido está en
#: `GATE-CIRCUITS-LAB-CI0-CI5-CIERRE.md` §3.3 (L7)
#: puntos reales de `s` del segundo camino (los mismos de la ola 9)
PUNTOS_S = (Fraction(1, 80), Fraction(1, 8), Fraction(8), Fraction(800))
#: tolerancia relativa del contraste en `s` real (`Decimal` no da más)
TOLERANCIA = Fraction(1, 10 ** 12)
#: tipos que el transformado sabe llevar a `s` (y que el dibujo y el grafo
#: simbólico, que importan esta tupla, saben pintar)
TIPOS = ("R", "L", "C", "V", "I")
#: desde el 2026-11-07, además: fuentes dependientes (E, G, H, F), op-amp
#: ideal (O) y transformador ideal (T), con el estampado de `mna/problem.py`;
#: sus ganancias y razones son números reales, así que en `s` no cambian
TIPOS_DEPENDIENTES = ("E", "G", "H", "F", "O", "T")
#: ramas con incógnita de corriente propia
_RAMAS_V = ("V", "E", "H", "O")

_ESTADOS = ("SOLVED", "UNSUPPORTED", "LIMIT_EXCEEDED", "INVALID_INPUT")


def _dec(v) -> Decimal:
    v = Fraction(v)
    return Decimal(v.numerator) / Decimal(v.denominator)


def _num(v) -> str:
    """Un número para leer en un mensaje, sin notación científica rara."""
    return f"{float(v):g}"


def _frac_texto(v: Fraction) -> str:
    """Un exacto como lo escribiría un alumno: entero o fracción."""
    v = Fraction(v)
    return (str(v.numerator) if v.denominator == 1
            else f"{v.numerator}/{v.denominator}")


# --------------------------------------------------------------------------- #
# Funciones racionales en `s` (num/den de polinomios con `Fraction`)
# --------------------------------------------------------------------------- #

def _normaliza(num, den) -> tuple:
    """`num/den` en forma canónica: mónica, sin factores comunes, cero = 0/1."""
    num = L.limpia([Fraction(c) for c in num])
    den = L.limpia([Fraction(c) for c in den])
    if len(den) == 1 and den[0] == 0:
        raise EntradaInvalida("denominador nulo en una función racional")
    if len(num) == 1 and num[0] == 0:
        return (_CERO,), (_UNO,)
    g = L.mcd(num, den)
    qn, rn = L.divide(num, g)
    qd, rd = L.divide(den, g)
    if any(rn) or any(rd):  # pragma: no cover - el mcd divide exacto
        raise EntradaInvalida("la simplificación por el mcd dejó resto")
    lc = qd[0]
    return tuple(c / lc for c in qn), tuple(c / lc for c in qd)


def _es_monomio(p) -> bool:
    """¿Le queda algún término además del de mayor grado? (`3·s` sí, `s+1` no)."""
    return all(c == 0 for c in p[1:])


def _coef(c: Fraction) -> str:
    return str(c.numerator) if c.denominator == 1 else f"{c.numerator}/{c.denominator}"


def _poli_texto(p) -> str:
    """Un polinomio en `s`, legible: `s^2+1000*s+1`, `2*s`, `5`."""
    n = L.grado(p)
    partes: list[tuple[str, str]] = []
    for i, c in enumerate(p):
        if c == 0:
            continue
        pot = n - i
        if pot == 0:
            cuerpo = _coef(abs(c))
        elif pot == 1:
            cuerpo = "s" if abs(c) == 1 else f"{_coef(abs(c))}*s"
        else:
            cuerpo = f"s^{pot}" if abs(c) == 1 else f"{_coef(abs(c))}*s^{pot}"
        partes.append(("-" if c < 0 else "+", cuerpo))
    if not partes:
        return "0"
    texto = ("-" if partes[0][0] == "-" else "") + partes[0][1]
    for signo, cuerpo in partes[1:]:
        texto += f" {signo} {cuerpo}"
    return texto


@dataclass(frozen=True)
class Racional:
    """Una función racional exacta en `s`, en forma canónica (`Racional.de`).

    `num` y `den` son `Poli` (coeficientes `Fraction`, de mayor a menor grado),
    `den` mónico y coprimos: dos racionales iguales son **iguales como dato**,
    así que comparar y hashear funciona sin tolerancias.
    """

    num: tuple
    den: tuple

    def __post_init__(self):
        num, den = _normaliza(self.num, self.den)
        object.__setattr__(self, "num", num)
        object.__setattr__(self, "den", den)

    @classmethod
    def de(cls, num, den) -> "Racional":
        return cls(tuple(Fraction(c) for c in num), tuple(Fraction(c) for c in den))

    @classmethod
    def const(cls, x) -> "Racional":
        return cls((Fraction(x),), (_UNO,))

    @classmethod
    def en_s(cls, k=_UNO, pot: int = 1) -> "Racional":
        """`k/s^pot`: la fuente DC de la transformada unilateral (`k/s`)."""
        if pot < 1:
            raise EntradaInvalida(f"potencia de s no válida: {pot}")
        return cls((Fraction(k),), (Fraction(1),) + (_CERO,) * pot)

    @property
    def cero(self) -> bool:
        return self.num == (_CERO,)

    def __add__(self, otro) -> "Racional":
        o = _como_racional(otro)
        return Racional(
            L.suma(L.multiplica(self.num, o.den), L.multiplica(o.num, self.den)),
            L.multiplica(self.den, o.den))

    def __neg__(self) -> "Racional":
        return Racional(tuple(-c for c in self.num), self.den)

    def __sub__(self, otro) -> "Racional":
        return self + (-_como_racional(otro))

    def __mul__(self, otro) -> "Racional":
        o = _como_racional(otro)
        return Racional(L.multiplica(self.num, o.num),
                        L.multiplica(self.den, o.den))

    def __truediv__(self, otro) -> "Racional":
        o = _como_racional(otro)
        if o.cero:
            raise ZeroDivisionError(f"división por cero en s: {self.texto()}")
        return Racional(L.multiplica(self.num, o.den),
                        L.multiplica(self.den, o.num))

    def evalua(self, s) -> Fraction:
        """El valor exacto en un `s` real (el único que usa el segundo camino)."""
        if isinstance(s, float):
            raise EntradaInvalida("s como float no entra: el exacto se exige")
        s = Fraction(s)
        d = L.evalua(self.den, s)
        if d == 0:
            raise ZeroDivisionError(f"polo en s = {_num(s)}: {self.texto()}")
        return L.evalua(self.num, s) / d

    def texto(self) -> str:
        """`5000/(s+1000)`, `1/s`, `(s+1)/(s^2+3*s+2)`, `(1/2)/s`."""
        num = _poli_texto(self.num)
        if self.den == (_UNO,):
            return num
        den = _poli_texto(self.den)
        # el paréntesis evita leer «1/2/s» o «s + 1/s + 2» de dos maneras
        if "/" in num or (L.grado(self.num) > 0 and not _es_monomio(self.num)):
            num = f"({num})"
        if not _es_monomio(self.den):
            den = f"({den})"
        return f"{num}/{den}"


def _como_racional(x) -> Racional:
    """Un `Racional` se queda; un número se vuelve constante."""
    return x if isinstance(x, Racional) else Racional.const(x)


__all__ = [
    "InformeLaplace", "PUNTOS_S", "Racional", "TIPOS", "TOPE_GAUSS",
    "circuito_en_s", "condiciones_previas", "resolver_laplace", "resolver_laplace_con_diodos",
    "tension_en_s",
]


# --------------------------------------------------------------------------- #
# El MNA en `s` (mismos convenios que `mna/problem.py`, en racionales)
# --------------------------------------------------------------------------- #

def _iniciales(condiciones) -> dict:
    return {str(k).upper(): Fraction(v) for k, v in (condiciones or {}).items()}


def _condicion(iniciales: dict, ref: str) -> Fraction:
    """La condición inicial del elemento; 0 si no se dio (reposo)."""
    for k in (ref.upper(), ref):
        if k in iniciales:
            return Fraction(iniciales[k])
    return _CERO


def _ref_libre(usadas: set, letra: str) -> str:
    k = 9000
    while f"{letra}{k}".upper() in usadas:
        k += 1
    usadas.add(f"{letra}{k}".upper())
    return f"{letra}{k}"


def normaliza_controles(circuito: Circuit) -> tuple[Circuit, list]:
    """Reescribe, de forma exacta, los controles de corriente que el estampado
    por sustitución no representa (L7, 2026-11-08). Devuelve (circuito, notas).

    * **H/F controlada por un devanado de un T** (`control_ref` = ``"T1:1"``,
      corriente 1→2 del primario, o ``"T1:2"``, corriente 3→4 del secundario):
      se intercala un amperímetro (fuente V de 0 V) en serie con ese devanado,
      por un nodo interno, y el control pasa al amperímetro. ``"T1"`` a secas es
      ambiguo (dos corrientes) y se rehúsa con la indicación.
    * **Control circular F → F → … → F.** La corriente de una F es solo
      `β·I_control`; si todo el ciclo son F, cada corriente es la siguiente por
      `−β` (la orientación con la que la F reporta su corriente), así que
      `I = Π(−β)·I`. Con `Π(−β) ≠ 1` la única solución es **I = 0** en todo el
      ciclo: cada F del ciclo pasa a una fuente I de 0 A (los que la controlan
      ven 0). Con `Π(−β) = 1` la corriente del ciclo queda **indeterminada**
      (cualquier valor cumple): se rehúsa con ese motivo, no se elige uno.
    """
    import re
    from dataclasses import replace
    from academic_core.domain.circuits.mna.dependent import gain_fraction
    comps = list(circuito.components)
    por_ref = {c.ref.upper(): c for c in comps}
    usadas = set(por_ref) | {n.upper() for n in circuito.nets}
    notas: list = []
    # 1) devanados de T como control
    amperimetro: dict = {}
    nuevos: list = []
    patas: dict = {}
    for c in comps:
        if c.type.upper() not in ("H", "F"):
            continue
        ctrl = str((c.parameters or {}).get("control_ref", ""))
        m = re.fullmatch(r"(?i)(T\d+):([12])", ctrl.strip())
        if ctrl.upper() in por_ref and por_ref[ctrl.upper()].type.upper() == "T":
            raise EntradaInvalida(
                f"{c.ref}: control_ref {ctrl!r} es un transformador ideal, que lleva "
                f"dos corrientes: usa {ctrl}:1 (primario, 1→2) o {ctrl}:2 "
                f"(secundario, 3→4)")
        if not m:
            continue
        tref, pata = m.group(1).upper(), int(m.group(2))
        if tref not in por_ref or por_ref[tref].type.upper() != "T":
            raise EntradaInvalida(f"{c.ref}: control_ref {ctrl!r} no nombra un "
                                  f"devanado de un transformador ideal del circuito")
        clave = (tref, pata)
        if clave not in amperimetro:
            vref = _ref_libre(usadas, "V")
            interno = f"{por_ref[tref].ref}#{pata}"
            while interno.upper() in usadas:
                interno += "_"
            usadas.add(interno.upper())
            pin = "1" if pata == 1 else "3"
            fuera = por_ref[tref].pins[pin]
            nuevos.append(Component(vref, "V", Quantity(Decimal(0), parse_unit("V")),
                                    {"+": fuera, "-": interno}))
            patas.setdefault(tref, {})[pin] = interno
            amperimetro[clave] = vref
            notas.append(f"{vref}: amperímetro de 0 V en serie con el devanado "
                         f"{pata} de {por_ref[tref].ref} (controla "
                         f"{'el primario 1→2' if pata == 1 else 'el secundario 3→4'})")
    if amperimetro:
        comps2 = []
        for c in comps:
            if c.ref.upper() in patas:
                c = replace(c, pins={**c.pins, **patas[c.ref.upper()]})
            ctrl = str((c.parameters or {}).get("control_ref", "")).strip()
            m = re.fullmatch(r"(?i)(T\d+):([12])", ctrl)
            if c.type.upper() in ("H", "F") and m:
                c = replace(c, parameters={**c.parameters, "control_ref":
                                           amperimetro[(m.group(1).upper(), int(m.group(2)))]})
            comps2.append(c)
        comps = comps2 + nuevos
        por_ref = {c.ref.upper(): c for c in comps}
    # 2) ciclos de F
    sig = {c.ref.upper(): str(c.parameters.get("control_ref", "")).upper()
           for c in comps if c.type.upper() == "F" and c.parameters}
    en_ciclo: dict = {}
    for inicio in sorted(sig):
        camino, x = [], inicio
        while x in sig and x not in camino and x not in en_ciclo:
            camino.append(x)
            x = sig[x] if por_ref.get(sig[x]) is not None and \
                por_ref[sig[x]].type.upper() == "F" else None
            if x is None:
                break
        if x is not None and x in camino:
            ciclo = camino[camino.index(x):]
            prod = Fraction(1)
            for r in ciclo:
                prod *= -gain_fraction(por_ref[r].value)
            if prod == 1:
                raise EntradaInvalida(
                    "control circular " + " → ".join(ciclo + [ciclo[0]])
                    + ": Π(−β) = 1, la corriente del ciclo queda indeterminada "
                      "(cualquier valor cumple las ecuaciones)")
            for r in ciclo:
                en_ciclo[r] = _ref_libre(usadas, "I")
            notas.append("control circular " + " → ".join(ciclo + [ciclo[0]])
                         + f": Π(−β) = {prod} ≠ 1, así que I = Π(−β)·I solo "
                           "admite I = 0; cada F del ciclo pasa a 0 A")
    if en_ciclo:
        comps2 = []
        for c in comps:
            if c.ref.upper() in en_ciclo:
                comps2.append(Component(en_ciclo[c.ref.upper()], "I",
                                        Quantity(Decimal(0), parse_unit("A")),
                                        {"+": c.pins["+"], "-": c.pins["-"]}))
                continue
            ctrl = str((c.parameters or {}).get("control_ref", "")).upper()
            if c.type.upper() in ("H", "F") and ctrl in en_ciclo:
                c = replace(c, parameters={**c.parameters, "control_ref": en_ciclo[ctrl]})
            comps2.append(c)
        comps = comps2
    if not notas:
        return circuito, notas
    copia = Circuit(circuito.name)
    for c in comps:
        copia.add(c)
    copia.nets.update(circuito.nets)
    return copia, notas


def _sin_elemento(circuito: Circuit, ref: str) -> Circuit:
    copia = Circuit(f"{circuito.name}-sin-{ref}")
    for c in circuito.components:
        if c.ref.upper() != ref.upper():
            copia.add(c)
    copia.nets.update(circuito.nets)
    return copia


def pendiente(c) -> Fraction:
    """La pendiente `k` (V/s o A/s) de una fuente en rampa `V₀ + k·(t − t₀)`.

    Solo la pone `transitorio_general` al partir una onda `step`/`pulse` en
    trozos lineales (parámetro ``rampa`` = ``(k, t₀)``); 0 si no la hay.
    """
    r = (c.parameters or {}).get("rampa")
    if r is None:
        return _CERO
    return Fraction(r[0])


def exponenciales(c) -> tuple:
    """Los sumandos `A·e^{−a·(t − t₀)}` de una fuente: `((A, a), ...)`.

    Los pone `transitorio_ondas` al partir una onda `exp` (parámetro ``exps`` =
    ``(((A, a), ...), t₀)``); vacío si no los hay.
    """
    e = (c.parameters or {}).get("exps")
    if e is None:
        return ()
    return tuple((Fraction(A), Fraction(a)) for A, a in e[0])


def _fuente_en_s(c, valor: Fraction, escalon: bool) -> Racional:
    """`V₀/s + k/s² + Σ A/(s + a)` (escalón, rampa y exponenciales desde t = 0),
    o `V₀` sin escalón."""
    k, exps = pendiente(c), exponenciales(c)
    if not escalon:
        if k or exps:
            raise EntradaInvalida(
                f"{c.ref}: una rampa o una exponencial solo existen como escalón en s")
        return Racional.const(valor)
    out = Racional.en_s(valor)
    if k:
        out = out + Racional.en_s(k, 2)
    for A, a in exps:
        out = out + Racional(*_normaliza((A,), (_UNO, a)))
    return out


def _mna_en_s(circuito: Circuit, iniciales: dict, escalon: bool = True):
    """El sistema `A(s)·x = z(s)` del circuito transformado, en racionales.

    ``escalon``: las fuentes DC entran como `V₀/s` (escalón a t = 0), que es el
    convenio de la transformada unilateral para `t ≥ 0`; con `False` entran como
    `V₀` (la fuente ya estaba puesta y la respuesta es la libre).
    """
    from academic_core.domain.circuits.mna.claves_fuente import comprueba_claves_fuente
    for c in circuito.components:
        comprueba_claves_fuente(c)   # 2026-11-09: antes una clave mal escrita se ignoraba
        if c.type.upper() not in TIPOS + TIPOS_DEPENDIENTES:
            raise UnsupportedElementError(
                f"{c.ref}: el transformado de Laplace cubre R, L, C, V, I, las "
                f"dependientes E/G/H/F y el op-amp ideal O (tipo "
                f"{c.type.upper()} fuera: eso es CI-9/CI-5)")
    from academic_core.domain.circuits.mna.problem import _EXPECTED_DIMENSION
    for c in circuito.components:
        t = c.type.upper()
        # razón 0 admitida desde el 2026-11-08 (como en DC): V(3) − V(4) = 0 e
        # i₁ = 0, un sistema bien planteado; solo se exige que sea un número
        if t == "T" and (c.value is None or c.value.dimension != _EXPECTED_DIMENSION[t]):
            raise EntradaInvalida(f"{c.ref}: la razón de un transformador ideal "
                                  f"es un número (adimensional)")
        if t in ("E", "G", "H", "F"):
            # la misma comprobación que mna/problem.py: una E de «2 V» no es una
            # ganancia (el segundo camino la rechazaría y el sello quedaría sin
            # verificar; aquí se rechaza antes, en voz alta)
            if c.value is None or c.value.dimension != _EXPECTED_DIMENSION[t]:
                raise EntradaInvalida(
                    f"{c.ref}: la ganancia de un {t} tiene la dimensión equivocada "
                    f"({c.value.format() if c.value is not None else 'sin valor'})")
            falta = [k for k in (("control_ref",) if t in ("H", "F") else ("cp", "cn"))
                     if k not in (c.parameters or {})]
            if falta:
                raise EntradaInvalida(f"{c.ref}: falta {', '.join(falta)}")
    if any(c.type.upper() in ("H", "F") for c in circuito.components):
        from academic_core.domain.circuits.mna.dependent import check_control_cycles
        try:
            check_control_cycles(circuito)
        except Exception as exc:  # CircularControlError: el circuito es inválido
            raise EntradaInvalida(str(exc)) from exc
    ref = halla_ref(circuito)
    nodos = tuple(sorted(n for n in circuito.nets if n != ref))
    # ramas con incógnita de corriente: fuentes V, E, H, O y las dos patas de
    # cada transformador ideal («T1:1» primario, «T1:2» secundario)
    fuentes_v = tuple(sorted(
        c.ref for c in circuito.components if c.type.upper() in _RAMAS_V)) + tuple(sorted(
        f"{c.ref}:{k}" for c in circuito.components if c.type.upper() == "T"
        for k in (1, 2)))
    n = len(nodos) + len(fuentes_v)
    # sin tope de incógnitas ni de almacenadores (2026-11-08; antes 24 y 24):
    # Bareiss vale para cualquier N; el coste crece y el gate lo mide
    indice = {nn: i for i, nn in enumerate(nodos)}
    indice.update({r: len(nodos) + j for j, r in enumerate(fuentes_v)})

    cero = Racional.const(0)
    matriz = [[cero] * n for _ in range(n)]
    rhs = [cero] * n

    def idx(nn):
        return indice.get(nn)

    def rama(a: str, b: str, y: Racional, inyecta: Racional) -> None:
        """Una rama a→b con admitancia `y` y el término `y·E` que inyecta."""
        ia, ib = idx(a), idx(b)
        if ia is not None:
            matriz[ia][ia] += y
        if ib is not None:
            matriz[ib][ib] += y
        if ia is not None and ib is not None:
            matriz[ia][ib] -= y
            matriz[ib][ia] -= y
        if ia is not None:
            rhs[ia] += inyecta
        if ib is not None:
            rhs[ib] -= inyecta

    for c in circuito.components:
        t = c.type.upper()
        if t == "R":
            r = a_fraccion(c.value, c.ref)
            if r <= 0:
                raise EntradaInvalida(f"{c.ref}: R = {_num(r)} Ω no es positiva")
            rama(c.pins["1"], c.pins["2"], Racional.const(1 / r),
                 Racional.const(0))
        elif t == "L":
            v = a_fraccion(c.value, c.ref)
            if v <= 0:
                raise EntradaInvalida(f"{c.ref}: L = {_num(v)} H no es positiva")
            i0 = _condicion(iniciales, c.ref)
            y = _normaliza((_UNO,), (v, _CERO))          # 1/(s·L)
            # V = s·L·I − L·i(0⁻): la c.i. es una fuente en serie, E = −L·i0
            rama(c.pins["1"], c.pins["2"], Racional(*y),
                 Racional(*y) * Racional.const(-v * i0))
        elif t == "C":
            v = a_fraccion(c.value, c.ref)
            if v <= 0:
                raise EntradaInvalida(f"{c.ref}: C = {_num(v)} F no es positiva")
            v0 = _condicion(iniciales, c.ref)
            y = _normaliza((v, _CERO), (_UNO,))          # s·C
            # I = s·C·V − C·v(0⁻): E = v0/s → y·E = C·v0 (constante)
            rama(c.pins["1"], c.pins["2"], Racional(*y),
                 Racional(*y) * Racional.en_s(v0))
        elif t == "V":
            vs = a_fraccion(c.value, c.ref)
            k = indice[c.ref]
            ia, ib = idx(c.pins["+"]), idx(c.pins["-"])
            uno = Racional.const(1)
            if ia is not None:
                matriz[ia][k] += uno
                matriz[k][ia] += uno
            if ib is not None:
                matriz[ib][k] -= uno
                matriz[k][ib] -= uno
            rhs[k] += _fuente_en_s(c, vs, escalon)
        elif t == "I":
            is_ = a_fraccion(c.value, c.ref)
            ia, ib = idx(c.pins["+"]), idx(c.pins["-"])
            inyecta = _fuente_en_s(c, is_, escalon)
            if ia is not None:
                rhs[ia] += inyecta
            if ib is not None:
                rhs[ib] -= inyecta
    _estampa_dependientes(circuito, iniciales, escalon, matriz, rhs, indice, idx)
    return nodos, fuentes_v, matriz, rhs, indice, ref


def _estampa_dependientes(circuito, iniciales, escalon, matriz, rhs, indice, idx):
    """E, G, H, F y O en `s`, copiando el estampado de `mna/problem.py`.

    La corriente de control de H y F es una forma lineal en las incógnitas
    (`{nodo: coef}`, `{rama: coef}`, constante), ya en `s`: la de una L es
    `(V_a − V_b)/(s·L) + i₀/s`; la de un C, `s·C·(V_a − V_b) − C·v₀`; la de una
    fuente I, `−I(s)` (la que va de + a − por dentro). Orientación: la misma
    que reporta el motor de DC.
    """
    from academic_core.domain.circuits.mna.dependent import gain_fraction
    por_ref = {c.ref.upper(): c for c in circuito.components}
    uno = Racional.const(1)
    resueltas: dict = {}

    def k_de(ref):
        return indice[por_ref[ref.upper()].ref]

    def forma(ref_upper: str, activos=()):
        if ref_upper in resueltas:
            return resueltas[ref_upper]
        if ref_upper not in por_ref:
            raise EntradaInvalida(f"la corriente de control es de {ref_upper}, que no existe")
        if ref_upper in activos:
            raise EntradaInvalida(f"control de corriente circular en {ref_upper}")
        c = por_ref[ref_upper]
        t = c.type.upper()
        if t in ("V", "E", "H"):
            f = ({}, {c.ref: uno}, Racional.const(0))
        elif t == "O":
            f = ({}, {c.ref: -uno}, Racional.const(0))
        elif t == "R":
            g = Racional.const(1 / a_fraccion(c.value, c.ref))
            f = ({c.pins["1"]: g, c.pins["2"]: -g}, {}, Racional.const(0))
        elif t == "L":
            v = a_fraccion(c.value, c.ref)
            y = Racional(*_normaliza((_UNO,), (v, _CERO)))
            f = ({c.pins["1"]: y, c.pins["2"]: -y}, {},
                 Racional.en_s(_condicion(iniciales, c.ref)))
        elif t == "C":
            v = a_fraccion(c.value, c.ref)
            y = Racional(*_normaliza((v, _CERO), (_UNO,)))
            f = ({c.pins["1"]: y, c.pins["2"]: -y}, {},
                 Racional.const(-v * _condicion(iniciales, c.ref)))
        elif t == "I":
            is_ = a_fraccion(c.value, c.ref)
            f = ({}, {}, -_fuente_en_s(c, is_, escalon))
        elif t == "G":
            gm = Racional.const(gain_fraction(c.value))
            p = c.parameters
            f = ({p["cp"]: -gm, p["cn"]: gm}, {}, Racional.const(0))
        elif t == "F":
            beta = Racional.const(gain_fraction(c.value))
            sub = forma(str(c.parameters["control_ref"]).upper(), activos + (ref_upper,))
            f = ({n: -beta * v for n, v in sub[0].items()},
                 {r: -beta * v for r, v in sub[1].items()}, -beta * sub[2])
        else:
            raise UnsupportedElementError(f"{c.ref}: un {t} no lleva corriente de control")
        resueltas[ref_upper] = f
        return f

    def aplica(fila, f, escala, negativo):
        signo = Racional.const(-1 if negativo else 1)
        for nn, coef in f[0].items():
            j = idx(nn)
            if j is not None:
                matriz[fila][j] += signo * escala * coef
        for r, coef in f[1].items():
            matriz[fila][k_de(r)] += signo * escala * coef
        rhs[fila] -= signo * escala * f[2]

    def rama_v(c, k):
        ia, ib = idx(c.pins["+"]), idx(c.pins["-"])
        if ia is not None:
            matriz[ia][k] += uno
            matriz[k][ia] += uno
        if ib is not None:
            matriz[ib][k] -= uno
            matriz[k][ib] -= uno

    for c in circuito.components:
        t = c.type.upper()
        if t == "E":
            mu = Racional.const(gain_fraction(c.value))
            k = indice[c.ref]
            rama_v(c, k)
            icp, icn = idx(c.parameters["cp"]), idx(c.parameters["cn"])
            if icp is not None:
                matriz[k][icp] -= mu
            if icn is not None:
                matriz[k][icn] += mu
        elif t == "H":
            k = indice[c.ref]
            rama_v(c, k)
            aplica(k, forma(str(c.parameters["control_ref"]).upper()),
                   Racional.const(gain_fraction(c.value)), True)
        elif t == "O":
            k = indice[c.ref]
            inp, inm, io = idx(c.pins["+"]), idx(c.pins["-"]), idx(c.pins["o"])
            if io is not None:
                matriz[io][k] -= uno
            if inp is not None:
                matriz[k][inp] += uno
            if inm is not None:
                matriz[k][inm] -= uno
        elif t == "G":
            gm = Racional.const(gain_fraction(c.value))
            ip, im = idx(c.pins["+"]), idx(c.pins["-"])
            icp, icn = idx(c.parameters["cp"]), idx(c.parameters["cn"])
            for fila, sg in ((ip, -1), (im, 1)):
                if fila is None:
                    continue
                if icp is not None:
                    matriz[fila][icp] += Racional.const(sg) * gm
                if icn is not None:
                    matriz[fila][icn] -= Racional.const(sg) * gm
        elif t == "F":
            beta = Racional.const(gain_fraction(c.value))
            f = forma(str(c.parameters["control_ref"]).upper())
            ip, im = idx(c.pins["+"]), idx(c.pins["-"])
            if ip is not None:
                aplica(ip, f, beta, True)
            if im is not None:
                aplica(im, f, beta, False)
        elif t == "T":
            # i1 = corriente 1→2, i2 = corriente 3→4 (las dos salen de su pin +);
            # V(3) − V(4) − n·(V(1) − V(2)) = 0 en la fila k1, i1 + n·i2 = 0 en k2
            n = Racional.const(Fraction(c.value.to_base()))
            p1, p2 = idx(c.pins["1"]), idx(c.pins["2"])
            s1, s2 = idx(c.pins["3"]), idx(c.pins["4"])
            k1, k2 = indice[f"{c.ref}:1"], indice[f"{c.ref}:2"]
            for fila, col, v in ((p1, k1, uno), (p2, k1, -uno), (s1, k2, uno), (s2, k2, -uno)):
                if fila is not None:
                    matriz[fila][col] += v
            for col, v in ((s1, uno), (s2, -uno), (p1, -n), (p2, n)):
                if col is not None:
                    matriz[k1][col] += v
            matriz[k2][k1] += uno
            matriz[k2][k2] += n


def _coste(entrada: Racional) -> tuple:
    """Cuánto ocupa una entrada: se elige pivote por lo barato (determinista)."""
    return (L.grado(entrada.num) + L.grado(entrada.den), len(entrada.num),
            len(entrada.den))


def _resuelve(matriz: list, rhs: list) -> list:
    """Gauss-Jordan exacto sobre racionales, con pivote barato y determinista."""
    n = len(rhs)
    a = [list(matriz[i]) + [rhs[i]] for i in range(n)]
    for k in range(n):
        mejor = None
        for i in range(k, n):
            if a[i][k].cero:
                continue
            coste = (_coste(a[i][k]), i)
            if mejor is None or coste < mejor[0]:
                mejor = (coste, i)
        if mejor is None:
            raise EntradaInvalida(
                f"sistema singular en s en la columna {k}: revisa lazos de "
                f"fuentes de tensión o nodos colgantes")
        i0 = mejor[1]
        a[k], a[i0] = a[i0], a[k]
        piv = a[k][k]
        for j in range(k, n + 1):
            a[k][j] = a[k][j] / piv
        for i in range(n):
            if i == k:
                continue
            f = a[i][k]
            if f.cero:
                continue
            for j in range(k, n + 1):
                a[i][j] = a[i][j] - f * a[k][j]
    return [a[i][n] for i in range(n)]


def _es_cero(p) -> bool:
    return len(p) == 1 and p[0] == 0


def _mcm(a, b):
    g = L.mcd(a, b)
    q, r = L.divide(L.multiplica(a, b), g)
    if any(r):  # pragma: no cover - el mcd divide exacto
        raise EntradaInvalida("mcm de polinomios con resto")
    return q


def _fila_polinomica(fila: list) -> list:
    """Una fila de racionales por el mcm de sus denominadores: polinomios.

    Multiplicar una ecuación (fila de la matriz y su término independiente)
    por un polinomio no nulo no cambia la solución.
    """
    m = (_UNO,)
    for e in fila:
        m = _mcm(m, e.den)
    out = []
    for e in fila:
        q, r = L.divide(L.multiplica(e.num, m), e.den)
        if any(r):  # pragma: no cover - el mcm es múltiplo de cada den
            raise EntradaInvalida("fila polinómica con resto")
        out.append(q or (_CERO,))
    return out


def _resuelve_una(matriz: list, rhs: list, k: int) -> Racional:
    """La incógnita `k`, exacta, por eliminación de Bareiss sin fracciones.

    La columna `k` pasa a ser la última (reordenar incógnitas no cambia la
    solución) y se elimina la matriz ampliada `[A | b]`, ya polinómica fila a
    fila. Bareiss divide cada paso por el pivote anterior con **división
    exacta** de polinomios (resto cero, comprobado: si no, falla cerrado), así
    que no hay mcd en cada operación como en Gauss-Jordan. Al final la última
    fila da `det(A')·x_k = det(A'_k)`, y `Racional` simplifica una sola vez.
    """
    n = len(rhs)
    orden = [j for j in range(n) if j != k] + [k]
    a = [_fila_polinomica([fila[j] for j in orden] + [b])
         for fila, b in zip(matriz, rhs)]
    previo = (_UNO,)
    for p in range(n):
        candidatos = [(L.grado(a[i][p]), len(a[i][p]), i)
                      for i in range(p, n) if not _es_cero(a[i][p])]
        if not candidatos:
            raise EntradaInvalida(
                f"sistema singular en s en la columna {p}: revisa lazos de "
                f"fuentes de tensión o nodos colgantes")
        i0 = min(candidatos)[2]
        a[p], a[i0] = a[i0], a[p]
        piv = a[p][p]
        for i in range(p + 1, n):
            f = a[i][p]
            for j in range(p + 1, n + 1):
                num = L.resta(L.multiplica(a[i][j], piv), L.multiplica(f, a[p][j]))
                q, r = L.divide(num, previo)
                q = q or (_CERO,)  # `divide` da () como cociente de grado < 0
                if any(r):
                    raise EntradaInvalida(
                        "Bareiss: la división por el pivote anterior dejó resto "
                        "(no debería pasar): no se da resultado")
                a[i][j] = q
            a[i][p] = (_CERO,)
        previo = piv
    return Racional(a[n - 1][n], a[n - 1][n - 1])


def _resuelve_nudo(matriz: list, rhs: list, k: int) -> Racional:
    """Gauss-Jordan hasta `TOPE_GAUSS` incógnitas (sin cambios); Bareiss por encima."""
    if len(rhs) <= TOPE_GAUSS:
        return _resuelve(matriz, rhs)[k]
    return _resuelve_una(matriz, rhs, k)


def tension_en_s(circuito: Circuit, nodo: str, condiciones=None,
                 escalon: bool = True) -> Racional:
    """`V_nodo(s)` del circuito transformado, exacto (§4.8 pasos 1-2).

    ``condiciones`` asocia `ref` del elemento a su condición inicial
    (`C` → `v_C(0⁻)`, `L` → `i_L(0⁻)`); lo que no aparezca parte del reposo.
    """
    iniciales = _iniciales(condiciones)
    circuito, _notas = normaliza_controles(circuito)
    nodos, _f, matriz, rhs, indice, ref = _mna_en_s(circuito, iniciales, escalon)
    if nodo == ref:
        return Racional.const(0)
    if nodo not in indice or nodo not in nodos:
        raise EntradaInvalida(
            f"el circuito {circuito.name!r} no tiene el nodo {nodo!r} "
            f"(hay {', '.join(sorted(circuito.nets))})")
    return _resuelve_nudo(matriz, rhs, indice[nodo])


# --------------------------------------------------------------------------- #
# El informe: `V(s)`, los términos, `x(t)` y el sello
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class InformeLaplace:
    """Lo que deja resolver el circuito transformado (§4.8)."""

    estado: str                    # SOLVED | UNSUPPORTED | LIMIT_EXCEEDED | INVALID_INPUT
    nodo: str = ""
    vs_texto: str = ""             # V_nodo(s)
    polos: str = ""                # la factorización del denominador
    terminos: tuple = ()           # los sumandos de x(t) (laplace.Termino)
    xt_texto: str = ""             # x(t), la antitransformada
    inicial: str = ""              # x(0⁺) por el teorema del valor inicial
    final: str = ""                # x(∞) por el del valor final (si aplica)
    comprobacion: str = ""
    motivo: str = ""
    sello: Sello | None = None
    traza: Traza = field(default_factory=Traza)
    digest: str = ""
    exacto: bool = True            # False: x(t) viene de `laplace_numerico` (50 cifras, no exacto)

    def __post_init__(self):
        if self.estado not in _ESTADOS:
            raise ValueError(f"estado de Laplace malo: {self.estado!r}")

    @property
    def ok(self) -> bool:
        return self.estado == "SOLVED"

    def evalua(self, t) -> Decimal:
        """`x(t)` numérico: la suma de los sumandos, a 50 dígitos de trabajo."""
        from academic_core.domain.circuits.circuits.contrato import (
            con_precision,
        )
        with con_precision():
            return sum((term.evalua(t) for term in self.terminos), Decimal(0))

    def linea(self) -> str:
        if self.estado != "SOLVED":
            return f"{self.estado}: {self.motivo or self.comprobacion}"
        cola = f"V({self.nodo}, s) = {self.vs_texto}"
        if self.xt_texto:
            cola += f"\n{self.nodo}(t) = {self.xt_texto}"
        if self.sello is not None:
            cola += f"\n{self.sello.linea()}"
        return cola


def _polos_texto(den) -> str:
    """El denominador en factores: `(s+2)·(s+3)`, o el motivo si no factoriza."""
    try:
        lineales, cuads, otros = L.factoriza_total(den)
    except EntradaInvalida as exc:  # pragma: no cover - den ≠ 0 siempre factoriza
        return str(exc)
    partes = []
    for r, m in lineales:
        if r == 0:
            factor = "s"
        elif -r > 0:
            factor = f"(s+{_frac_texto(-r)})"
        else:
            factor = f"(s−{_frac_texto(r)})"
        partes.append(factor + (f"^{m}" if m > 1 else ""))
    for cuad, m in cuads + otros:
        partes.append(f"({_poli_texto(cuad)})" + (f"^{m}" if m > 1 else ""))
    return "·".join(partes) if partes else _poli_texto(den)


def _junta_formulas(terminos) -> str:
    """`5−5·e^(−1000·t)` en vez de `5 + −5·e^(−1000·t)`."""
    trozos = [t.formula for t in terminos if t.formula]
    if not trozos:
        return "0"
    texto = trozos[0]
    for trozo in trozos[1:]:
        if trozo.startswith("-"):
            texto += f"−{trozo[1:]}"
        else:
            texto += f"+{trozo}"
    return texto


def _termino_en_s(term, s: Fraction) -> Fraction:
    """El sumando, de vuelta al plano `s` (para recombinar y comprobar)."""
    from math import factorial
    if term.kind == "delta":
        return Fraction(term.params[0])
    if term.kind == "delta_n":
        return Fraction(term.params[0]) * s ** int(term.params[1])
    if term.kind == "raices":
        # el bloque como función racional (identidad de la traza, exacta)
        return term.params[0].en_s(s)
    if term.kind == "exp":
        k, a = term.params
        return Fraction(k) / (s + a)
    if term.kind == "t_exp":
        k, a, pot = term.params
        return Fraction(k) * factorial(int(pot)) / (s + a) ** (int(pot) + 1)
    kc, ks, sig, w2 = term.params[:4]
    if term.kind == "modo" and term.params[4]:
        # t^p·f(t) ↔ (−1)^p·F^(p)(s), con F de la forma de abajo (cos o cosh)
        p = int(term.params[4])
        num = (Fraction(kc), Fraction(ks) - Fraction(kc) * sig)
        den = (Fraction(1), -2 * Fraction(sig), Fraction(sig) ** 2 + Fraction(w2))
        return (-1) ** p * L._taylor_en(num, den, s, p)
    return (Fraction(kc) * (s - sig) + Fraction(ks)) / ((s - sig) ** 2 + Fraction(w2))


def _comprueba_recombina(v: Racional, terminos, traza: Traza) -> tuple:
    """La descomposición, recombinada en `s`, es `V(s)` (igualdad exacta)."""
    vistos = 0
    for s in (Fraction(3), Fraction(1, 2), Fraction(7, 3)):
        try:
            objetivo = v.evalua(s)
        except ZeroDivisionError:
            continue
        suma = sum((_termino_en_s(t, s) for t in terminos), _CERO)
        if suma != objetivo:
            return False, (f"la descomposición no recombina en s={_num(s)}: "
                           f"{_num(suma)} frente a {_num(objetivo)}")
        vistos += 1
    texto = (f"la descomposición recombina exacto en {vistos} punto(s) del "
             f"plano s")
    traza.anade("VERIFY", "LAPLACE", "recombinación exacta en el plano s",
                despues=texto,
                motivo="los residuos reconstruyen V(s), no se aproxima")
    return True, texto


def circuito_en_s(circuito: Circuit, s: Fraction, iniciales: dict,
                  escalon: bool = True, emitir=None) -> Circuit:
    """El transformado en un `s` **real**: resistencias, y las c.i. en fuentes.

    `L → s·L` en serie con `−L·i₀` pasa a `R = s·L` en paralelo con la fuente
    `−i₀/s`; `C → 1/(s·C)` en serie con `v₀/s`, a `R = 1/(s·C)` con `v₀·C`.
    Las fuentes DC entran como `V₀/s` (`I₀/s`), igual que en el MNA en `s`.

    ``emitir`` (opcional) se llama **tras sustituir cada elemento** con
    ``(estado, ref, antes, despues, motivo, regla, destinos)`` y el circuito
    parcial ya montado, para que el dibujo dinámico (§6.6.5 TR-S-1) arme su
    paso a paso **sin repetir** esta construcción.
    """
    ohm, amp = parse_unit("ohm"), parse_unit("A")
    chk = Circuit(f"{circuito.name}·s={_num(s)}")
    usados = {c.ref.upper() for c in circuito.components}

    def libre(letra: str) -> str:
        k = 1
        while f"{letra}{k}" in usados:
            k += 1
        usados.add(f"{letra}{k}")
        return f"{letra}{k}"

    # índice de la pieza que se está tratando: cada foto es un estado
    # **completo** (§6.10), lo ya sustituido más lo pendiente tal cual estaba.
    # Antes del 2026-11-14 la foto era solo lo montado y el paso intermedio
    # perdía las piezas aún no tratadas.
    actual = [0]

    def foto() -> Circuit:
        # instantánea barata: los `Component` son frozen, así que se comparte
        resto = list(circuito.components[actual[0] + 1:])
        redes = set(chk.nets) | {n for c in resto for n in c.pins.values()}
        return Circuit(chk.name, list(chk.components) + resto, redes, chk.notes)

    def avisa(ref, antes, despues, motivo, destinos=()):
        if emitir is not None:
            emitir(foto(), ref, antes, despues, motivo, "TR-S-1",
                   tuple(destinos))

    # H y F controlados por una L o un C: en s real la L es una R con su fuente
    # de c.i. en paralelo, así que se mide con un amperímetro (V de 0 V en serie)
    controlados = {str((c.parameters or {}).get("control_ref", "")).upper()
                   for c in circuito.components if c.type.upper() in ("H", "F")}
    amperimetro: dict = {}
    for c in circuito.components:
        if c.ref.upper() in controlados and c.type.upper() in ("L", "C"):
            amperimetro[c.ref.upper()] = libre("V")
    nets = set(circuito.nets)

    def pines(c):
        """Los pines del almacenador; con amperímetro, el 1 pasa a un nodo medio."""
        if c.ref.upper() not in amperimetro:
            return dict(c.pins)
        medio = f"{c.ref}_amp"
        while medio in nets:
            medio += "_"
        nets.add(medio)
        chk.add(Component(amperimetro[c.ref.upper()], "V",
                          Quantity(Decimal(0), parse_unit("V")),
                          {"+": c.pins["1"], "-": medio}))
        return {"1": medio, "2": c.pins["2"]}

    for k, c in enumerate(circuito.components):
        actual[0] = k
        t = c.type.upper()
        if t == "R":
            chk.add(Component(c.ref, "R", c.value, dict(c.pins)))
        elif t in ("E", "G", "O", "T"):
            chk.add(c)  # ganancias y razón reales: iguales en cualquier s
        elif t in ("H", "F"):
            ctrl = str(c.parameters["control_ref"]).upper()
            if ctrl in amperimetro:
                chk.add(Component(c.ref, t, c.value, dict(c.pins),
                                  {**c.parameters, "control_ref": amperimetro[ctrl]},
                                  dict(c.metadata or {})))
            else:
                chk.add(c)
        elif t == "L":
            # el ref cambia con el tipo (el formato lo exige): L1 → s·L1 = R en
            # serie con −L·i₀, que como Norton es esa R con la fuente −i₀/s
            v = a_fraccion(c.value, c.ref)
            i0 = _condicion(iniciales, c.ref)
            rref = libre("R")
            pl = pines(c)
            chk.add(Component(rref, "R", Quantity(_dec(s * v), ohm), pl))
            despues = f"s·L = {_num(s * v)} Ω"
            destinos = [rref] + ([amperimetro[c.ref.upper()]]
                                 if c.ref.upper() in amperimetro else [])
            if i0:
                iref = libre("I")
                chk.add(Component(iref, "I", Quantity(_dec(-i0 / s), amp),
                                  {"+": pl["1"], "-": pl["2"]}))
                despues += f" ∥ {_num(-i0 / s)} A (c.i. como fuente)"
                destinos.append(iref)
            if c.ref.upper() in amperimetro:
                despues += (f", con amperímetro {amperimetro[c.ref.upper()]} (0 V) "
                            f"en serie: su corriente controla una H o una F")
            avisa(c.ref, "bobina", despues,
                  "en s la bobina es s·L en serie con −L·i(0⁻)", destinos)
        elif t == "C":
            v = a_fraccion(c.value, c.ref)
            v0 = _condicion(iniciales, c.ref)
            rref = libre("R")
            pc = pines(c)
            chk.add(Component(rref, "R", Quantity(_dec(1 / (s * v)), ohm), pc))
            despues = f"1/(s·C) = {_num(1 / (s * v))} Ω"
            destinos = [rref] + ([amperimetro[c.ref.upper()]]
                                 if c.ref.upper() in amperimetro else [])
            if v0:
                iref = libre("I")
                chk.add(Component(iref, "I", Quantity(_dec(v0 * v), amp),
                                  {"+": pc["1"], "-": pc["2"]}))
                despues += f" ∥ {_num(v0 * v)} A (c.i. como fuente)"
                destinos.append(iref)
            if c.ref.upper() in amperimetro:
                despues += (f", con amperímetro {amperimetro[c.ref.upper()]} (0 V) "
                            f"en serie: su corriente controla una H o una F")
            avisa(c.ref, "condensador", despues,
                  "en s el condensador es 1/(s·C) en serie con v(0⁻)/s",
                  destinos)
        else:  # V, I: la fuente DC es un escalón (V₀/s, I₀/s)
            valor = a_fraccion(c.value, c.ref)
            v_s = valor / s if escalon else valor
            if pendiente(c) or exponenciales(c):
                if not escalon:
                    raise EntradaInvalida(
                        f"{c.ref}: una rampa o una exponencial solo existen como "
                        f"escalón en s")
                v_s += pendiente(c) / (s * s)
                v_s += sum((A / (s + a) for A, a in exponenciales(c)), _CERO)
            unidad = parse_unit("V" if t == "V" else "A")
            chk.add(Component(c.ref, t, Quantity(_dec(v_s), unidad),
                              dict(c.pins)))
            if escalon:
                avisa(c.ref, f"fuente DC de {_num(valor)} "
                             f"{'V' if t == 'V' else 'A'}",
                      f"{_num(v_s)} {'V' if t == 'V' else 'A'} (escalón /s)",
                      "la transformada unilateral de una DC es V₀/s")
    return chk


def _coincide(a: Fraction, b: Fraction) -> bool:
    if a == b:
        return True
    m = max(abs(a), abs(b))
    return m != 0 and abs(a - b) / m <= TOLERANCIA


def _comprueba_mna(circuito: Circuit, nodo: str, v: Racional, iniciales: dict,
                   traza: Traza, escalon: bool = True) -> tuple:
    """Contraste con el motor exacto: en `s` real el transformado es resistivo."""
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    vistos = 0
    for s in PUNTOS_S:
        try:
            objetivo = v.evalua(s)
        except ZeroDivisionError:  # un polo justo en el punto: no comparable
            continue
        chk = circuito_en_s(circuito, s, iniciales, escalon)
        try:
            sol = resolver_dc(chk).solucion.tensiones
        except Exception as exc:  # el motor no cubre el caso: se declara
            return False, f"no comprobable en s={_num(s)}: {exc}"
        dado = sol.get(nodo, _CERO)
        if not _coincide(objetivo, dado):
            return False, (f"NO COINCIDE en s={_num(s)}: transformado "
                           f"{_num(objetivo)} V frente a motor exacto "
                           f"{_num(dado)} V")
        vistos += 1
    texto = f"el MNA exacto coincide en {vistos} punto(s) reales de s"
    traza.anade("VERIFY", "LAPLACE", "MNA exacto en s real (transformado resistivo)",
                despues=texto,
                motivo="el motor de DC resuelve el transformado sin usar "
                       "las fracciones parciales")
    return True, texto


def resolver_laplace(circuito: Circuit, nodo: str, condiciones=None,
                     escalon: bool = True, traza: Traza | None = None,
                     numerico: bool = False) -> InformeLaplace:
    """Resuelve el circuito transformado y vuelve al tiempo (§4.8).

    Devuelve el informe con `V(s)`, la descomposición, `x(t)`, los teoremas de
    valor inicial/final y el sello del segundo camino. Lo que no cubre se
    **declara** (`UNSUPPORTED`, `LIMIT_EXCEEDED`, `INVALID_INPUT`), nunca se
    aproxima en silencio.
    """
    traza = Traza() if traza is None else traza
    iniciales = _iniciales(condiciones)
    traza.anade("CLASSIFY", "LAPLACE", "circuito transformado a s",
                antes=f"{len(circuito.components)} elemento(s)",
                sustitucion="R→R, L→s·L, C→1/(s·C)",
                motivo="la transformada unilateral convierte la EDO en álgebra")
    if iniciales:
        traza.anade("ASSUME", "LAPLACE", "condiciones iniciales dadas",
                    sustitucion="; ".join(
                        f"{k}(0⁻)={_frac_texto(v)}"
                        for k, v in sorted(iniciales.items())),
                    hipotesis=(Hipotesis(
                        "continuidad de V_C e I_L en t = 0", "CONFIRMADA"),),
                    motivo="la c.i. entra como fuente, el resto no salta")
    try:
        circuito, notas = normaliza_controles(circuito)
        for nota in notas:
            traza.anade("FORMULATE", "LAPLACE", "control de corriente reescrito",
                        despues=nota,
                        motivo="el estampado por sustitución no lo representa tal cual")
        nodos, fuentes_v, matriz, rhs, _indice, ref = _mna_en_s(
            circuito, iniciales, escalon)
    except UnsupportedElementError as exc:
        return InformeLaplace("UNSUPPORTED", nodo, motivo=str(exc), traza=traza)
    except MissingReferenceError as exc:
        return InformeLaplace("INVALID_INPUT", nodo, motivo=str(exc), traza=traza)
    except EntradaInvalida as exc:
        estado = ("LIMIT_EXCEEDED" if "tope" in str(exc) else "INVALID_INPUT")
        return InformeLaplace(estado, nodo, motivo=str(exc), traza=traza)
    if nodo == ref:
        return InformeLaplace(
            "SOLVED", nodo, vs_texto="0", xt_texto="0",
            motivo="el nodo es la referencia: su tensión es 0 por definición",
            traza=traza)
    if nodo not in nodos:
        return InformeLaplace(
            "INVALID_INPUT", nodo,
            motivo=f"el circuito no tiene el nodo {nodo!r}: hay "
                   f"{', '.join(sorted(circuito.nets))}", traza=traza)
    traza.anade("FORMULATE", "LAPLACE", "MNA en s",
                antes=f"{len(nodos)} nodos + {len(fuentes_v)} corrientes de rama (V, E, H, O, T)",
                despues=f"matriz {len(rhs)}×{len(rhs)} de funciones racionales",
                sustitucion="fuentes DC como escalón (V₀/s, I₀/s)" if escalon
                else "fuentes constantes (V₀)",
                motivo="los convenios son los de mna/problem.py, en racionales")
    try:
        v = _resuelve_nudo(matriz, rhs, nodos.index(nodo))
    except EntradaInvalida as exc:
        return InformeLaplace("INVALID_INPUT", nodo, motivo=str(exc),
                              traza=traza)
    traza.anade("SOLVE", "LAPLACE", "eliminación exacta en s",
                despues=f"V({nodo}, s) = {v.texto()}",
                motivo=("Gauss-Jordan sobre funciones racionales simplificadas "
                        "por su mcd") if len(rhs) <= TOPE_GAUSS else
                       ("Bareiss sin fracciones sobre polinomios, solo para "
                        f"V({nodo}); un mcd al final"))
    polos = _polos_texto(v.den)
    if v.cero:
        traza.anade("RESULT", "LAPLACE", "respuesta nula",
                    motivo="V(s) = 0: el nodo no ve señal")
        return InformeLaplace("SOLVED", nodo, "0", polos, (), "0", "0", "0",
                              "V(s) = 0: el nodo no ve señal",
                              sello=Sello("verificado", "V(s) = 0",
                                          "no hay nada que antitransformar"),
                              traza=traza)
    try:
        # `fracciones_parciales` devuelve los sumandos y el resto de la división;
        # que la descomposición **está completa** lo dice la recombinación de
        # abajo (exacta), no el resto. Desde la decimosexta tanda la impropia
        # más allá de δ no se rechaza: el cociente exacto da δ^(k) (`delta_n`).
        # Desde el 2026-11-11 un factor de grado ≥ 3 sin raíces en forma cerrada
        # tampoco: va como suma exacta sobre sus raíces (`raices`). Con
        # `numerico=True` se deja como antes (ese factor va al camino numérico,
        # que es lo que pide quien llama así y no exige la aritmética exacta
        # módulo el factor).
        terminos = tuple(L.fracciones_parciales(v.num, v.den, traza, impulsos=True,
                                                raices=not numerico)[0])
    except EntradaInvalida as exc:
        if not numerico:
            return InformeLaplace(
                "UNSUPPORTED", nodo, v.texto(), polos, motivo=str(exc),
                traza=traza)
        return _informe_numerico(circuito, nodo, v, polos, iniciales, escalon,
                                 traza, str(exc))
    xt = _junta_formulas(terminos)
    traza.anade("SOLVE", "LAPLACE", "fracciones parciales y tabla",
                antes=f"V(s) = {v.texto()}",
                despues=f"{nodo}(t) = {xt}",
                sustitucion=polos,
                motivo="cada residuo es un par de la tabla de Laplace")
    inicial = final = ""
    try:
        inicial = _frac_texto(L.valor_inicial(v.num, v.den))
    except EntradaInvalida:
        inicial = ""
    try:
        final = _frac_texto(L.valor_final(v.num, v.den))
    except EntradaInvalida as exc:
        final = f"(no aplica: {exc})"
    traza.anade("CHECK_ASSUMPTION", "LAPLACE", "teoremas de valor inicial y final",
                despues=f"x(0⁺) = {inicial or '—'}; x(∞) = {final or '—'}",
                motivo="los teoremas comprueban el resultado sin antitransformar")
    ok_rec, txt_rec = _comprueba_recombina(v, terminos, traza)
    if not ok_rec:
        return InformeLaplace("UNSUPPORTED", nodo, v.texto(), polos, terminos,
                              xt, inicial, final, txt_rec,
                              motivo=txt_rec, traza=traza)
    ok_mna, txt_mna = _comprueba_mna(circuito, nodo, v, iniciales, traza, escalon)
    comprobacion = "; ".join(t for t in (txt_rec, txt_mna) if t)
    sello = Sello(
        "verificado" if ok_mna else "no_verificado",
        "MNA exacto en s real + recombinación exacta",
        comprobacion or txt_mna)
    traza.anade("VERIFY", "LAPLACE", "sello del segundo camino",
                despues=sello.linea(),
                motivo="un resultado sin segundo camino no se muestra como bueno")
    digest = hashlib.sha256("\n".join([
        circuito.to_netlist(), nodo, v.texto(), xt, str(escalon)]).encode(
    )).hexdigest()[:16]
    return InformeLaplace("SOLVED", nodo, v.texto(), polos, terminos, xt,
                          inicial, final, comprobacion,
                          sello=sello, traza=traza, digest=digest)


class _TerminoNumerico:
    """Adaptador: `InformeLaplace.evalua` suma `término.evalua(t)`."""

    def __init__(self, resp):
        self.resp = resp

    def evalua(self, t):
        return self.resp.evalua(t)


def _informe_numerico(circuito, nodo, v, polos, iniciales, escalon, traza, motivo_exacto):
    """Antitransformada numérica (no exacta) cuando la exacta se rehúsa; rotulada `exacto=False`."""
    from academic_core.domain.circuits.circuits.laplace_numerico import (
        antitransformada_numerica,
    )
    from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
    try:
        resp = antitransformada_numerica(v.num, v.den)
    except (EntradaInvalida, InvarianteRota) as exc:
        return InformeLaplace("UNSUPPORTED", nodo, v.texto(), polos,
                              motivo=f"{motivo_exacto}; el camino numérico tampoco: {exc}", traza=traza)
    traza.anade("ASSUME", "LAPLACE", "antitransformada NUMÉRICA (no exacta)",
                antes=f"el camino exacto rehúsa: {motivo_exacto}",
                despues=resp.texto(),
                motivo="raíces por Aberth a 50 cifras; se rotula como no exacta")
    try:
        inicial = _frac_texto(L.valor_inicial(v.num, v.den))
    except EntradaInvalida:
        inicial = ""
    try:
        final = _frac_texto(L.valor_final(v.num, v.den))
    except EntradaInvalida as exc:
        final = f"(no aplica: {exc})"
    ok_mna, txt_mna = _comprueba_mna(circuito, nodo, v, iniciales, traza, escalon)
    comprobacion = "; ".join(resp.comprobaciones + ([txt_mna] if txt_mna else []))
    sello = Sello("verificado" if ok_mna else "no_verificado",
                  "MNA exacto en s real + recombinación numérica (50 cifras, NO exacta)",
                  comprobacion)
    digest = hashlib.sha256("\n".join([circuito.to_netlist(), nodo, v.texto(), resp.texto(),
                                       str(escalon)]).encode()).hexdigest()[:16]
    return InformeLaplace("SOLVED", nodo, v.texto(), polos, (_TerminoNumerico(resp),), resp.texto(),
                          inicial, final, comprobacion, sello=sello, traza=traza, digest=digest,
                          exacto=False)


def condiciones_previas(circuito: Circuit, traza: Traza | None = None) -> dict:
    """`v_C(0⁻)` e `i_L(0⁻)` del régimen permanente **previo** (§4.8 paso 2).

    Un solo almacenador (con dos, el régimen permanente previo no se mide
    elemento a elemento: se dan las condiciones a mano). El condensador abierto
    ve su `V_th` y la bobina en corto su `I_N`, ambos del motor certificado.
    """
    from academic_core.domain.circuits.thevenin import (
        TheveninPort, analyze_norton, analyze_thevenin,
    )
    from academic_core.domain.circuits.thevenin.result import (
        EquivalentStatus,
    )
    traza = Traza() if traza is None else traza
    guardan = [c for c in circuito.components if c.type.upper() in ("C", "L")]
    if not guardan:
        raise EntradaInvalida("no hay C ni L: no hay condiciones que calcular")
    if len(guardan) > 1:
        raise UnsupportedElementError(
            f"hay {', '.join(sorted(c.ref for c in guardan))}: dos "
            f"almacenadores es orden 2; da las condiciones iniciales a mano")
    c = guardan[0]
    base = _sin_elemento(circuito, c.ref)
    a, b = c.pins["1"], c.pins["2"]
    if c.type.upper() == "C":
        res = analyze_thevenin(base, TheveninPort(a, b))
        if res.status not in (EquivalentStatus.SOLVED, EquivalentStatus.VERIFIED):
            raise UnsupportedElementError(
                f"sin régimen previo para {c.ref}: {res.status.value} "
                f"({'; '.join(res.diagnostics)})")
        traza.anade("SOLVE", "LAPLACE", f"permanente previo: {c.ref} abierto",
                    despues=f"v_C(0⁻) = Vth = {res._v_th_exact} V",
                    motivo="sin corriente por el condensador en DC")
        return {c.ref.upper(): Fraction(res._v_th_exact)}
    res = analyze_norton(base, TheveninPort(a, b))
    if res.status not in (EquivalentStatus.SOLVED, EquivalentStatus.VERIFIED):
        raise UnsupportedElementError(
            f"sin régimen previo para {c.ref}: {res.status.value} "
            f"({'; '.join(res.diagnostics)})")
    traza.anade("SOLVE", "LAPLACE", f"permanente previo: {c.ref} en corto",
                despues=f"i_L(0⁻) = In = {res._i_n_exact} A",
                motivo="sin tensión en la bobina en DC")
    return {c.ref.upper(): Fraction(res._i_n_exact)}


def resolver_laplace_con_diodos(circuito: Circuit, nodo: str, modelos: dict,
                                condiciones=None, traza: Traza | None = None,
                                numerico: bool = False) -> InformeLaplace:
    """L7 (2026-11-09, duodécima tanda): el circuito transformado con diodos a tramos.

    Con diodos la red es lineal solo mientras ningún diodo cambia de estado. Se
    decide con el transitorio con diodos (`transitorio_ondas.a_tramos` con
    ``modelos``) sobre un tramo **sin final** desde las ``condiciones`` iniciales
    (fuentes como escalón en t = 0, igual que `resolver_laplace`): si da **un solo
    segmento con la cola certificada** (ninguna holgura vuelve a cruzar su umbral,
    `cruces.Holgura.cola`), los diodos quedan fijos en ese estado para todo t ≥ 0
    y V(s) es la del equivalente lineal (`tramos._equivalente`) por
    `resolver_laplace`. Si algún diodo cambia (o la cola no se decide), V(s) no es
    una sola función racional: se rehúsa con el instante y los estados (falla
    cerrado). Sin almacenadores, el estado es el del DC a tramos.

    El estado se decide con el motor numérico a 50 cifras (cruces por bisección y
    cotas de la cola); V(s), x(t) y el sello, los de `resolver_laplace`."""
    import dataclasses
    from academic_core.domain.circuits.circuits.tramos import _equivalente, solve_piecewise
    from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo
    from academic_core.domain.circuits.circuits.transitorio_ondas import a_tramos
    traza = Traza() if traza is None else traza
    if not modelos:
        raise EntradaInvalida("sin diodos: usa `resolver_laplace`")
    modelos = {str(r).upper(): m for r, m in modelos.items()}
    alm = [c.ref.upper() for c in circuito.components if c.type.upper() in ("C", "L")]
    ini = {str(k).upper(): Fraction(v) for k, v in (condiciones or {}).items()}
    if alm:
        vals = {r: ini.get(r, Fraction(0)) for r in alm}
        sol = a_tramos([Tramo(circuito, Fraction(0), None)], alm[0],
                       EstadoInicial("valores", valores=vals), traza, modelos=modelos)
        primero = sol.tramos[0]
        if len(sol.tramos) != 1 or primero.t_fin is not None:
            despues = sol.tramos[1].estados if len(sol.tramos) > 1 else None
            raise EntradaInvalida(
                f"los diodos cambian de estado en t = {primero.t_fin} s ({primero.estados}"
                + (f" → {despues}" if despues else ": la cola no se certifica") + "): V(s) no "
                "es una sola función racional; la transformada como suma de trozos con "
                "retardo la da `laplace_tramos.resolver_laplace_a_tramos` (y x(t), el "
                "transitorio con diodos)")
        estados = dict(primero.estados)
        como = ("un solo segmento sin final del transitorio con diodos, con la cola "
                "certificada")
    else:
        estados = dict(solve_piecewise(circuito, modelos, traza).estados)
        como = "el DC a tramos (sin almacenadores: nada cambia en t > 0)"
    equiv, _sust = _equivalente(circuito, modelos, estados)
    traza.anade("CLASSIFY", "LAPLACE", f"diodos fijos en t ≥ 0: {estados}",
                motivo=f"decidido por {como}; V(s) es la del equivalente lineal")
    inf = resolver_laplace(equiv, nodo, condiciones, True, traza, numerico)
    nota = f"diodos fijos en {estados} para todo t ≥ 0 ({como})"
    return dataclasses.replace(inf, comprobacion=(inf.comprobacion + "; " + nota).strip("; "))
