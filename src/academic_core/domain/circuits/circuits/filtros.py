# SPDX-License-Identifier: MIT
"""CI-9 (olas 13 y 16–26): filtros activos (§10.11).

Del pliego de especificaciones a un circuito comprobado:

1. **Prototipo** paso bajo normalizado a `Ωp = 1` (`filtros_aprox.py`):
   Butterworth, Chebyshev I, Chebyshev II, elíptico (Cauer) y Bessel-Thomson,
   como ceros, polos y ganancia de referencia. El orden mínimo sale de la
   selectividad del prototipo `Ωs`.
2. **Transformación de frecuencia** sobre ceros y polos: paso bajo
   `s → s/ωp`, paso alto `s → ωp/s`, paso banda `s → (s² + ω0²)/(B·s)`,
   rechazo de banda `s → B·s/(s² + ω0²)` (`ω0² = ωp1·ωp2`, `B = ωp2 − ωp1`)
   y paso todo `D(−s)/D(s)` con los polos del paso bajo escalado.
3. **Secciones**: polos reales y pares conjugados; los ceros del eje `jω`
   se emparejan con los polos de `Q` más alto a la frecuencia más cercana
   (§10.11), los del origen se reparten, y las secciones se ordenan por `Q`
   creciente.
4. **Topologías** (`filtros_topologias.py`): RC/CR con seguidor, Sallen-Key,
   MFB, Tow-Thomas, KHN con sumador (notch y paso todo) y paso todo de primer
   orden; lo que las etapas no dan en la referencia lo pone una **ganancia
   de ajuste** declarada.
5. **Respuesta**: Bode con la fase y el retardo de grupo **analíticos** (suma
   de los argumentos de cada cero y polo y su derivada), comprobados contra
   la derivada numérica de la fase de `H(jω)`; escalón en paso bajo.
6. **Comprobaciones**: atenuación en los bordes, **muestreo** de las bandas
   de paso y de rechazo (evidencia en los puntos muestreados, no una prueba),
   raíces de numerador y denominador con el motor de control, magnitud del
   producto de las etapas, y el **MNA de alterna** del netlist de cada etapa
   y de la cascada, que solo usa conexiones y valores.
7. **Valores reales** (olas 19 y 20): redondeo a una serie E con la
   especificación recomprobada (y por MNA), sensibilidades de `ω0` y `Q` a
   cada componente con el peor caso lineal para unas tolerancias, y el
   circuito con op-amps de GBW finita (macromodelo de un polo; el segundo
   polo, `ro` y el CMRR son opcionales, olas 20 y 27) resuelto por MNA. Con
   `ro` y más de una etapa, la etapa siguiente carga a la anterior: la
   cascada se resuelve entera, no como producto de etapas aisladas (el
   producto solo vale si cada etapa sale por una fuente ideal).

Todo el cálculo es Decimal con la precisión del contrato; no se usa `float`.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import (
    EntradaInvalida,
    con_precision,
)
from academic_core.domain.circuits.circuits.filtros_aprox import (
    CON_CEROS,
    TIPOS,
    orden_minimo,
    prototipo,
)
from academic_core.domain.circuits.circuits.filtros_topologias import (
    TECNOLOGIAS,
    Etapa,
    OpAmpReal,
    OtaReal,
    componentes_netlist,
    disena_etapa,
    omega0_q,
    tf_de_componentes,
)
from academic_core.domain.circuits.circuits.pasos import Traza
from academic_core.domain.circuits.control.poly import (
    durand_kerner_roots,
    make_polynomial,
)
from academic_core.domain.circuits.control.response import step_response
from academic_core.domain.circuits.control.tf import (
    TransferFunctionTF,
    make_tf,
    series,
)
from academic_core.domain.circuits.math.decimal_complex import DecimalComplex
from academic_core.domain.circuits.math.logarithm import decimal_log10
from academic_core.domain.circuits.math.trig import (
    decimal_atan2,
    decimal_cos,
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)

__all__ = [
    "Etapa",
    "Filtro",
    "PuntoBode",
    "PuntoMna",
    "RESPUESTAS",
    "SERIES_E",
    "Seccion",
    "TIPOS",
    "circuito_etapa",
    "circuito_filtro",
    "contrasta_mna",
    "disena_filtro",
    "normaliza_serie",
    "valores_serie",
]

#: Las respuestas que se resuelven: paso bajo (ola 13), paso alto y paso
#: banda (ola 16), rechazo de banda y paso todo (ola 18).
RESPUESTAS = ("paso_bajo", "paso_alto", "paso_banda", "rechazo_banda",
              "paso_todo")

#: Q máximo de una sección. Por encima de 50 la sección va al biquad de
#: estado; 500 es el tope de esta implementación (no del método).
_Q_MAX = Decimal(500)

#: Tolerancia relativa del contraste por MNA. Los dos caminos son Decimal de
#: 50 cifras con el mismo π; la diferencia medida es del orden de 1e-27.
_TOL_MNA = Decimal("1e-15")

#: Puntos del muestreo de cada banda (escala logarítmica).
_MUESTRAS_BANDA = 40

_DB3 = Decimal("3.0102999566398119521373889472449302676818988146211")
_UNO = Decimal(1)
_CERO = Decimal(0)


# ---------------------------------------------------------------------------
# 0. Helpers numéricos
# ---------------------------------------------------------------------------

def _decimal(valor, que: str) -> Decimal:
    if isinstance(valor, bool):
        raise EntradaInvalida(f"{que} no admite un booleano")
    if isinstance(valor, Decimal):
        salida = valor
    elif isinstance(valor, int):
        salida = Decimal(valor)
    elif isinstance(valor, Fraction):
        salida = Decimal(valor.numerator) / Decimal(valor.denominator)
    elif isinstance(valor, str):
        try:
            salida = Decimal(valor.strip())
        except Exception as exc:  # noqa: BLE001 - el texto se explica
            raise EntradaInvalida(f"{que} no es un número: {valor!r}") from exc
    else:
        try:
            salida = Decimal(str(valor))
        except Exception as exc:  # noqa: BLE001
            raise EntradaInvalida(f"{que} no es un número: {valor!r}") from exc
    if not salida.is_finite():
        raise EntradaInvalida(f"{que} tiene que ser finito, y es {valor!r}")
    return salida


def _positivo(valor, que: str) -> Decimal:
    numero = _decimal(valor, que)
    if numero <= 0:
        raise EntradaInvalida(f"{que} tiene que ser positivo, y es {numero}")
    return numero


def _w(f: Decimal) -> Decimal:
    return Decimal(2) * decimal_pi() * f


def _f(w: Decimal) -> Decimal:
    return w / (Decimal(2) * decimal_pi())


def _db(magnitud: Decimal) -> Decimal:
    if magnitud <= 0:
        return Decimal("-Infinity")
    return Decimal(20) * decimal_log10(magnitud)


def _eval_poly_desc(coefs: tuple, z: DecimalComplex) -> DecimalComplex:
    """Evalúa un polinomio en coeficientes descendentes (Horner)."""
    acc = DecimalComplex(Decimal(0), Decimal(0))
    for coef in coefs:
        acc = acc * z + DecimalComplex(coef, Decimal(0))
    return acc


def _geomspace(low: Decimal, high: Decimal, n: int) -> tuple:
    if n < 1:
        raise EntradaInvalida("la rejilla de Bode necesita al menos un punto")
    if n == 1:
        return (low,)
    ctx = make_context()
    ln_low = ctx.ln(low)
    ln_high = ctx.ln(high)
    paso = ctx.divide(ctx.subtract(ln_high, ln_low), Decimal(n - 1))
    return tuple(ctx.exp(ctx.add(ln_low, ctx.multiply(paso, Decimal(i))))
                 for i in range(n))



# ---------------------------------------------------------------------------
# 1. Series E (IEC 60063)
# ---------------------------------------------------------------------------

_E24 = ("1.0", "1.1", "1.2", "1.3", "1.5", "1.6", "1.8", "2.0", "2.2", "2.4",
        "2.7", "3.0", "3.3", "3.6", "3.9", "4.3", "4.7", "5.1", "5.6", "6.2",
        "6.8", "7.5", "8.2", "9.1")

#: Series admitidas. E6, E12 y E24 son la tabla de la norma (no salen de una
#: fórmula: 2,7, 3,3 o 4,7 no son `10^(i/24)` redondeado); E48 y E96 son
#: `10^(i/N)` redondeado a tres cifras, que en esas dos series coincide con
#: la tabla de la norma; E192 (desde el 2026-11-09), igual salvo i = 185 (9,20).
SERIES_E = ("E6", "E12", "E24", "E48", "E96", "E192")


def valores_serie(serie: str) -> tuple:
    """Las mantisas de una serie E en `[1, 10)`."""
    s = (serie or "").strip().upper()
    if s == "E24":
        return tuple(Decimal(v) for v in _E24)
    if s == "E12":
        return tuple(Decimal(v) for v in _E24[::2])
    if s == "E6":
        return tuple(Decimal(v) for v in _E24[::4])
    if s in ("E48", "E96", "E192"):
        n = int(s[1:])
        ctx = make_context()
        salida = []
        for i in range(n):
            v = ctx.power(Decimal(10), ctx.divide(Decimal(i), Decimal(n)))
            salida.append(v.quantize(Decimal("0.01")))
        if s == "E192":
            salida[185] = Decimal("9.20")      # excepción de la tabla (la fórmula da 9,19)
        return tuple(salida)
    raise EntradaInvalida(f"serie desconocida {serie!r}; las admitidas son "
                          f"{', '.join(SERIES_E)}")


def normaliza_serie(valor: Decimal, serie: str) -> Decimal:
    """El valor de la serie más próximo en escala logarítmica.

    Se compara el cociente `max(v/m, m/v)` (equivale a la distancia en
    logaritmo) con las mantisas de la década y la primera de la siguiente.
    """
    if valor <= 0:
        raise EntradaInvalida(f"solo se normalizan valores positivos: {valor}")
    mantisas = valores_serie(serie)
    exponente = valor.adjusted()
    decada = Decimal(1).scaleb(exponente)
    candidatos = [m * decada for m in mantisas]
    candidatos.append(Decimal(10) * decada)
    candidatos.insert(0, mantisas[-1] * decada / Decimal(10))
    mejor = None
    mejor_cociente = None
    for c in candidatos:
        cociente = max(valor / c, c / valor)
        if mejor_cociente is None or cociente < mejor_cociente:
            mejor, mejor_cociente = c, cociente
    return mejor.normalize()


# ---------------------------------------------------------------------------
# 2. Polinomios desde raíces y transformaciones de frecuencia
# ---------------------------------------------------------------------------

def _limpia(z: DecimalComplex) -> DecimalComplex:
    """Anula las partes que son ruido de redondeo frente al módulo."""
    m = z.modulus()
    if m == 0:
        return z
    umbral = m * Decimal("1e-40")
    re = _CERO if abs(z.re) <= umbral else z.re
    im = _CERO if abs(z.im) <= umbral else z.im
    return DecimalComplex(re, im)


def _poly_de_raices(raices: tuple):
    """`∏(s − r)` mónico con coeficientes reales (raíces cerradas por conjugación)."""
    poli = make_polynomial((_UNO,))
    positivas = 0
    negativas = 0
    for r in raices:
        if r.im == 0:
            poli = poli.multiply(make_polynomial((_UNO, -r.re)))
        elif r.im > 0:
            positivas += 1
            poli = poli.multiply(make_polynomial(
                (_UNO, Decimal(-2) * r.re, r.re * r.re + r.im * r.im)))
        else:
            negativas += 1
    if positivas != negativas:
        raise EntradaInvalida("raíces no cerradas por conjugación")
    return poli


def _raices_cuadratica(b: DecimalComplex, c: Decimal) -> tuple:
    """Raíces de `s² − b·s + c` (b complejo, c real)."""
    dos = DecimalComplex(Decimal(2), _CERO)
    disc = (b * b - DecimalComplex(Decimal(4) * c, _CERO)).sqrt()
    return ((b + disc) / dos, (b - disc) / dos)


def _transforma(respuesta: str, ceros: tuple, polos: tuple, wp: Decimal,
                w0: Decimal | None, b: Decimal | None) -> tuple:
    """Ceros y polos del filtro a partir de los del prototipo (`Ωp = 1`)."""
    escala = DecimalComplex(wp, _CERO)
    n_extra = len(polos) - len(ceros)
    if respuesta == "paso_bajo":
        return (tuple(_limpia(z * escala) for z in ceros),
                tuple(_limpia(p * escala) for p in polos))
    if respuesta == "paso_alto":
        cz = tuple(_limpia(escala / z) for z in ceros)
        cz += (DecimalComplex(_CERO, _CERO),) * n_extra
        return cz, tuple(_limpia(escala / p) for p in polos)
    if respuesta == "paso_todo":
        ps = tuple(_limpia(p * escala) for p in polos)
        return tuple(DecimalComplex(-p.re, p.im) for p in ps), ps
    bb = DecimalComplex(b, _CERO)
    w02 = w0 * w0
    if respuesta == "paso_banda":
        def mapea(r):
            return _raices_cuadratica(r * bb, w02)
        cz = tuple(_limpia(x) for z in ceros for x in mapea(z))
        cz += (DecimalComplex(_CERO, _CERO),) * n_extra
        return cz, tuple(_limpia(x) for p in polos for x in mapea(p))
    if respuesta == "rechazo_banda":
        def mapea(r):
            return _raices_cuadratica(bb / r, w02)
        cz = tuple(_limpia(x) for z in ceros for x in mapea(z))
        for _ in range(n_extra):
            cz += (DecimalComplex(_CERO, w0), DecimalComplex(_CERO, -w0))
        return cz, tuple(_limpia(x) for p in polos for x in mapea(p))
    raise EntradaInvalida(f"respuesta desconocida: {respuesta!r}")


# ---------------------------------------------------------------------------
# 3. Secciones: agrupar polos y emparejar ceros
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Seccion:
    """Una sección ideal: un polo real o un par conjugado, con sus ceros.

    `forma`: `pb`, `pa`, `pbanda`, `notch` o `todo`. `numerador` son los
    coeficientes `(n2, n1, n0)` del numerador sobre el denominador mónico
    `s² + (ω0/Q)·s + ω0²` (en primer orden, `(n1, n0)` sobre `s + ωc`).
    """

    f0: Decimal
    q: Decimal | None
    polos: tuple
    tf: TransferFunctionTF
    ceros: tuple = ()
    forma: str = "pb"
    numerador: tuple = ()
    fz: Decimal | None = None

    @property
    def tipo(self) -> str:
        return "primer orden" if self.q is None else "biquad"


def _w0_q(polos: tuple) -> tuple:
    if len(polos) == 1:
        return -polos[0].re, None
    p1, p2 = polos
    w0 = decimal_sqrt((p1 * p2).re)
    return w0, w0 / (-(p1.re + p2.re))


def _seccion(polos: tuple, ceros: tuple, forma: str) -> Seccion:
    w0, q = _w0_q(polos)
    fz = None
    if q is None:
        if forma == "pb":
            numerador = (_CERO, w0)
        elif forma == "pa":
            numerador = (_UNO, _CERO)
        else:   # todo: (ωc − s)/(s + ωc)
            numerador = (-_UNO, w0)
        num = numerador if numerador[0] != 0 else numerador[1:]
        tf = make_tf(num, (_UNO, w0))
    else:
        if forma == "pb":
            numerador = (_CERO, _CERO, w0 * w0)
        elif forma == "pa":
            numerador = (_UNO, _CERO, _CERO)
        elif forma == "pbanda":
            numerador = (_CERO, w0 / q, _CERO)
        elif forma == "notch":
            wz2 = ceros[0].im * ceros[0].im
            numerador = (_UNO, _CERO, wz2)
            fz = _f(decimal_sqrt(wz2))
        else:   # todo: D(−s)
            numerador = (_UNO, -w0 / q, w0 * w0)
        num = numerador
        while len(num) > 1 and num[0] == 0:
            num = num[1:]
        tf = make_tf(num, (_UNO, w0 / q, w0 * w0))
    return Seccion(f0=_f(w0), q=q, polos=polos, tf=tf, ceros=ceros,
                   forma=forma, numerador=numerador, fz=fz)


def _secciones(ceros: tuple, polos: tuple, respuesta: str) -> tuple:
    """Agrupa los polos en secciones y les asigna los ceros.

    Paso todo: cada sección lleva los ceros espejo de sus polos. En los
    demás: los pares de ceros del eje `jω` van a los biquads de `Q` más alto
    con la frecuencia más cercana (si faltan biquads, se juntan polos reales
    en biquads sobreamortiguados); los ceros del origen se reparten por
    turnos (primero los biquads sin cero, por `Q` decreciente, luego los de
    primer orden), con un máximo de dos por biquad y uno por primer orden.
    """
    reales = sorted((p for p in polos if p.im == 0), key=lambda p: -p.re)
    pares = [(p, p.conjugate()) for p in polos if p.im > 0]
    if respuesta == "paso_todo":
        secciones = [_seccion((p,), (), "todo") for p in reales]
        secciones += [_seccion(par, (), "todo") for par in pares]
        return _ordena(secciones)
    pares_cero = [z for z in ceros if z.im > 0]
    origen = sum(1 for z in ceros if z.re == 0 and z.im == 0)
    otros = [z for z in ceros if z.re != 0]
    if otros:
        raise EntradaInvalida("ceros fuera del eje jω: no se esperan aquí")
    grupos = [list(par) for par in pares]
    while len(pares_cero) > len(grupos):
        if len(reales) < 2:
            raise EntradaInvalida("más pares de ceros que secciones de 2.º orden")
        a = reales.pop(0)
        b = reales.pop(0)
        grupos.append([a, b])
    grupos.sort(key=lambda g: -(_w0_q(tuple(g))[1]))
    asignados = {}
    libres = list(pares_cero)
    for i, grupo in enumerate(grupos):
        if not libres:
            break
        w0, _q = _w0_q(tuple(grupo))
        mejor = min(libres, key=lambda z: abs(z.im - w0))
        libres.remove(mejor)
        asignados[i] = mejor
    capacidad = []
    for i, _grupo in enumerate(grupos):
        capacidad.append(0 if i in asignados else 2)
    capacidad += [1] * len(reales)
    reparto = [0] * len(capacidad)
    while origen > 0:
        avance = False
        for i in range(len(capacidad)):
            if origen == 0:
                break
            if reparto[i] < capacidad[i]:
                reparto[i] += 1
                origen -= 1
                avance = True
        if not avance:
            raise EntradaInvalida("no caben los ceros del origen en las secciones")
    secciones = []
    for i, grupo in enumerate(grupos):
        if i in asignados:
            z = asignados[i]
            secciones.append(_seccion(tuple(grupo), (z, z.conjugate()), "notch"))
        else:
            forma = {0: "pb", 1: "pbanda", 2: "pa"}[reparto[i]]
            cz = (DecimalComplex(_CERO, _CERO),) * reparto[i]
            secciones.append(_seccion(tuple(grupo), cz, forma))
    for j, polo in enumerate(reales):
        n_origen = reparto[len(grupos) + j]
        forma = "pa" if n_origen else "pb"
        cz = (DecimalComplex(_CERO, _CERO),) * n_origen
        secciones.append(_seccion((polo,), cz, forma))
    return _ordena(secciones)


def _ordena(secciones: list) -> tuple:
    """Primer orden primero; después los biquads por `Q` creciente."""
    primeros = [s for s in secciones if s.q is None]
    biquads = sorted((s for s in secciones if s.q is not None), key=lambda s: s.q)
    return tuple(primeros + biquads)


# ---------------------------------------------------------------------------
# 4. El circuito realizado y su contraste por MNA
# ---------------------------------------------------------------------------

def _circuito(etapas: tuple, nombre: str, opamp: OpAmpReal | None = None,
              **opciones):
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import Quantity, parse_unit

    circuito = Circuit(nombre)
    circuito.add(Component("V1", "V", Quantity(_UNO, parse_unit("V")),
                           {"+": "in", "-": "0"}))
    cuenta: dict = {"V": 1}
    entrada = "in"
    for i, etapa in enumerate(etapas, start=1):
        salida = "out" if i == len(etapas) else f"s{i}"
        for componente in componentes_netlist(etapa, etapa.topologia, entrada,
                                              salida, f"e{i}", cuenta, opamp,
                                              **opciones):
            circuito.add(componente)
        entrada = salida
    return circuito


def circuito_etapa(etapa: Etapa, opamp: OpAmpReal | None = None, **opciones):
    """El netlist de una etapa sola, excitada con `V1` entre `in` y tierra.

    `opciones` pasa a `componentes_netlist` (`fuentes`, `registro`).
    """
    return _circuito((etapa,), f"filtro-{etapa.topologia}", opamp, **opciones)


def circuito_cascada(etapas: tuple, opamp: OpAmpReal | None = None, **opciones):
    """El netlist de la cascada de `etapas`, con `opciones` en cada etapa.

    Las etapas comparten el contador de referencias y, si se pasa, el
    `registro` (los op-amps quedan en orden de etapa).
    """
    return _circuito(tuple(etapas), "filtro-cascada", opamp, **opciones)


def circuito_filtro(filtro: "Filtro", opamp: OpAmpReal | None = None):
    """El netlist de la cascada entera (sin la ganancia de ajuste)."""
    return _circuito(filtro.etapas, f"filtro-{filtro.respuesta}", opamp)


@dataclass(frozen=True)
class PuntoMna:
    """Un punto del contraste: la función de diseño frente al MNA."""

    frecuencia: Decimal
    diseno: DecimalComplex | None
    mna: DecimalComplex | None
    error_relativo: Decimal | None
    motivo: str = ""

    @property
    def coincide(self) -> bool:
        return (self.error_relativo is not None
                and self.error_relativo <= _TOL_MNA)


def _a_decimal(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    if isinstance(x, Fraction):
        return Decimal(x.numerator) / Decimal(x.denominator)
    return Decimal(str(x))


def _h_mna(circuito, frecuencias: tuple) -> list:
    """`V(out)/V(in)` por el MNA de alterna; `None` con su motivo si falla."""
    from academic_core.domain.circuits.ac.response import (
        ResponseDefinition, frequency_response, voltage_between,
    )
    from academic_core.domain.circuits.units import Quantity, parse_unit

    hz = parse_unit("Hz")
    definicion = ResponseDefinition(
        "transfer", (voltage_between("in", "0"), voltage_between("out", "0"),
                     "V1"))
    barrido = frequency_response(
        circuito, definicion, [Quantity(f, hz) for f in frecuencias])
    salida = []
    for punto in barrido.points:
        valor = punto.value
        if valor is None or not valor.defined:
            salida.append((None, punto.diagnostic or "sin valor"))
            continue
        fasor = valor.value
        if not isinstance(fasor, DecimalComplex):
            fasor = DecimalComplex(_a_decimal(fasor.re), _a_decimal(fasor.im))
        salida.append((fasor, ""))
    return salida


def _hay_carga(etapas: tuple, opamp: OpAmpReal | None) -> bool:
    """La etapa siguiente carga a la anterior: hay `ro` y más de una etapa.

    Sin `ro`, cada etapa sale por una fuente de tensión ideal (el op-amp `O`
    o la `E` del macromodelo) y la matriz de la cascada es triangular por
    bloques: la cascada es el producto de las etapas y sus frecuencias
    naturales son las de las etapas. Con `ro` eso deja de ser cierto.
    """
    return opamp is not None and opamp.ro is not None and len(etapas) > 1


def _h_etapas_s(etapas: tuple, opamp: OpAmpReal | None,
                frecuencias: tuple, **opciones) -> list:
    """`V(out)/V(in)` de la cascada por el MNA en `s` (`jω`).

    Sin carga entre etapas (`_hay_carga`), el producto de las etapas aisladas
    (rápido). Con `ro` finita, la cascada entera: la etapa siguiente carga la
    salida de la anterior y el producto no es la cascada.
    """
    from academic_core.domain.circuits.circuits.filtros_mna_s import MnaS
    if _hay_carga(etapas, opamp):
        try:
            mna = MnaS(circuito_cascada(etapas, opamp, **opciones))
        except EntradaInvalida as exc:
            return [(None, f"MNA en s: {exc}")] * len(frecuencias)
        salida = []
        for f in frecuencias:
            try:
                x = mna.resuelve(DecimalComplex(_CERO, _w(f)), {"V1": _UNO})
                salida.append((x["out"], ""))
            except EntradaInvalida as exc:
                salida.append((None, f"MNA en s: {exc}"))
        return salida
    productos = [DecimalComplex(_UNO, _CERO)] * len(frecuencias)
    motivos = [""] * len(frecuencias)
    for etapa in etapas:
        try:
            mna = MnaS(circuito_etapa(etapa, opamp, **opciones))
        except EntradaInvalida as exc:
            return [(None, f"MNA en s: {exc}")] * len(frecuencias)
        for i, f in enumerate(frecuencias):
            if productos[i] is None:
                continue
            try:
                x = mna.resuelve(DecimalComplex(_CERO, _w(f)), {"V1": _UNO})
                productos[i] = productos[i] * x["out"]
            except EntradaInvalida as exc:
                productos[i] = None
                motivos[i] = f"MNA en s: {exc}"
    return list(zip(productos, motivos))


def contrasta_mna(circuito, tf: TransferFunctionTF, frecuencias: tuple,
                  factor: Decimal = _UNO) -> tuple:
    """Compara `factor·H_MNA(jω)` con `H(jω)` en cada frecuencia (Hz).

    Falla cerrado: si el MNA no da valor o lanza, el punto no coincide y
    lleva el motivo; nunca se da por bueno.
    """
    try:
        valores = _h_mna(circuito, frecuencias)
    except Exception as exc:  # noqa: BLE001 - el motor lo explica
        return tuple(PuntoMna(f, None, None, None, f"MNA: {exc}")
                     for f in frecuencias)
    puntos = []
    escala = DecimalComplex(factor, _CERO)
    for f, (mna, motivo) in zip(frecuencias, valores):
        diseno = tf.evaluate(DecimalComplex(_CERO, _w(f)))
        if mna is None:
            puntos.append(PuntoMna(f, diseno, None, None, f"MNA: {motivo}"))
            continue
        mna = mna * escala
        referencia = diseno.modulus()
        if referencia == 0:
            puntos.append(PuntoMna(f, diseno, mna, None,
                                   "|H| = 0: no hay error relativo"))
            continue
        error = (mna - diseno).modulus() / referencia
        puntos.append(PuntoMna(f, diseno, mna, error))
    return tuple(puntos)


def _polos_tf(tf: TransferFunctionTF) -> tuple:
    """Raíces del denominador de una sección (orden 1 o 2), en forma cerrada."""
    den = tf.den.coeffs
    if len(den) == 2:
        return (DecimalComplex(-den[1] / den[0], _CERO),)
    a2, a1, a0 = den
    return _raices_cuadratica(DecimalComplex(-a1 / a2, _CERO), a0 / a2)


def frecuencias_naturales(etapa: Etapa, opamp: OpAmpReal | None = None,
                          **opciones):
    """Frecuencias naturales del circuito de una etapa (MNA en `s`).

    `opciones` pasa a `componentes_netlist` (`bias`, `ota_model`). Devuelve
    `(polos, motivo)`; `polos` es `None` si el cálculo no se pudo hacer, con
    el motivo (falla cerrado).
    """
    from academic_core.domain.circuits.circuits.filtros_mna_s import MnaS
    try:
        return MnaS(circuito_etapa(etapa, opamp, **opciones)).polos(
            _w(etapa.f0)), ""
    except EntradaInvalida as exc:
        return None, str(exc)


def _compara_naturales(etapa: Etapa, naturales) -> tuple:
    """`(coincide, error, en_origen)`: los polos de diseño frente a los del
    circuito; los del origen se cuentan aparte (nudo flotante en continua)."""
    if naturales is None:
        return False, None, 0
    en_origen = sum(1 for p in naturales if p.modulus() == 0)
    resto = [p for p in naturales if p.modulus() != 0]
    disenados = _polos_tf(etapa.tf)
    if len(resto) != len(disenados):
        return False, None, en_origen
    escala = max(p.modulus() for p in disenados)
    error = max(min((p - q).modulus() for q in resto) for p in disenados)
    return error <= Decimal("1e-20") * escala, error / escala, en_origen


# ---------------------------------------------------------------------------
# 5. Respuesta: Bode con fase y retardo analíticos
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PuntoBode:
    frecuencia: Decimal
    magnitud_db: Decimal
    fase_deg: Decimal
    retardo_s: Decimal


def _fase(ceros: tuple, polos: tuple, k: Decimal, w: Decimal) -> Decimal:
    """`arg H(jω)` como suma de los argumentos de cada factor (rad).

    Cada `arg(jω − p)` con `p` en el semiplano izquierdo es continuo en ω;
    solo los ceros sobre el eje `jω` dan saltos (de π), que son reales.
    """
    fase = decimal_pi() if k < 0 else _CERO
    for z in ceros:
        fase += decimal_atan2(w - z.im, -z.re)
    for p in polos:
        fase -= decimal_atan2(w - p.im, -p.re)
    return fase


def _retardo(ceros: tuple, polos: tuple, w: Decimal) -> Decimal:
    """`τ(ω) = −dφ/dω = Σ_p (−σp)/(σp² + (ω−βp)²) − Σ_z (−σz)/(σz² + (ω−βz)²)`.

    Un cero sobre el eje jω no aporta (salvo el salto en su frecuencia).
    """
    tau = _CERO
    for p in polos:
        tau += (-p.re) / (p.re * p.re + (w - p.im) * (w - p.im))
    for z in ceros:
        if z.re != 0:
            tau -= (-z.re) / (z.re * z.re + (w - z.im) * (w - z.im))
    return tau


def _respuesta_bode(tf: TransferFunctionTF, ceros: tuple, polos: tuple,
                    k: Decimal, bajo: Decimal, alto: Decimal,
                    puntos: int = 25) -> tuple:
    """Bode de `bajo/100` a `alto·10` con fase y retardo analíticos."""
    frecuencias = _geomspace(bajo / Decimal(100), alto * Decimal(10), puntos)
    grados = Decimal(180) / decimal_pi()
    salida = []
    for f in frecuencias:
        w = _w(f)
        valor = tf.evaluate(DecimalComplex(_CERO, w))
        salida.append(PuntoBode(f, _db(valor.modulus()),
                                _fase(ceros, polos, k, w) * grados,
                                _retardo(ceros, polos, w)))
    return tuple(salida)


def _retardo_numerico(tf: TransferFunctionTF, w: Decimal) -> Decimal:
    """`−Δφ/Δω` con `H(jω)` evaluada a ambos lados (camino independiente)."""
    h = Decimal("1e-12")
    w1 = w * (_UNO - h)
    w2 = w * (_UNO + h)
    cociente = (tf.evaluate(DecimalComplex(_CERO, w2))
                / tf.evaluate(DecimalComplex(_CERO, w1)))
    return -decimal_atan2(cociente.im, cociente.re) / (w2 - w1)


@dataclass(frozen=True)
class MetricasEscalon:
    final: Decimal
    sobreimpulso_pct: Decimal | None
    tiempo_subida: Decimal | None
    tiempo_asentamiento: Decimal | None
    tiempo_pico: Decimal | None
    motivo: str = ""


def _metricas_escalon(tf: TransferFunctionTF, f_min: Decimal) -> MetricasEscalon:
    """Escalón del filtro con el motor `control.response.step_response`."""
    if f_min <= 0:
        f_min = Decimal(1)
    t_final = Decimal(50) / (_w(f_min))
    muestras = 161
    tiempos = tuple(t_final * Decimal(i) / Decimal(muestras - 1)
                    for i in range(muestras))
    final = tf.evaluate(DecimalComplex(Decimal(0), Decimal(0))).re
    try:
        resultado = step_response(tf, tiempos)
    except Exception as exc:  # noqa: BLE001 - el motor de control lo explica
        # El motor de control resuelve el escalón por fracciones parciales y
        # puede rechazar un orden alto por error numérico. El filtro sigue
        # siendo válido; el escalón se declara no disponible en vez de romper
        # el diseño entero o inventar una curva.
        return MetricasEscalon(final, None, None, None, None,
                               motivo=str(exc))
    valores = [Decimal(v) for v in resultado.values]
    if final == 0:
        return MetricasEscalon(final, Decimal(0), None, None, None)
    maximo = max(valores)
    sobre = (maximo / final - Decimal(1)) * Decimal(100)
    if sobre < 0:
        sobre = Decimal(0)

    def cruce(nivel: Decimal) -> Decimal | None:
        for i in range(1, len(valores)):
            if valores[i - 1] < nivel <= valores[i]:
                ancho = valores[i] - valores[i - 1]
                if ancho == 0:
                    return tiempos[i]
                fraccion = (nivel - valores[i - 1]) / ancho
                return tiempos[i - 1] + fraccion * (tiempos[i] - tiempos[i - 1])
        return None

    t10 = cruce(final * Decimal("0.1"))
    t90 = cruce(final * Decimal("0.9"))
    subida = None if t10 is None or t90 is None else t90 - t10
    pico = tiempos[valores.index(maximo)] if maximo != final else None
    banda = abs(final) * Decimal("0.02")
    ultimo_fuera = None
    for i, valor in enumerate(valores):
        if abs(valor - final) > banda:
            ultimo_fuera = i
    asentamiento = (None if ultimo_fuera is None
                    else tiempos[min(ultimo_fuera + 1, len(tiempos) - 1)])
    return MetricasEscalon(final, sobre, subida, asentamiento, pico)


def predistorsiona(f: Decimal, fclk: Decimal) -> Decimal:
    """`f' = (fclk/π)·tan(π·f/fclk)`: la frecuencia analógica que la bilineal
    `s = 2·fclk·(z−1)/(z+1)` lleva a `f` (ola 22)."""
    ang = decimal_pi() * f / fclk
    return fclk / decimal_pi() * decimal_sin(ang) / decimal_cos(ang)


def _analiza_sc(etapas, fclk, tf, ajuste_con_signo, r, bordes_paso,
                bordes_rechazo, paso, rechazo, limite_paso: Decimal,
                as_db: Decimal, modo: str, q_inj=None, gbw=None) -> dict:
    """Respuesta exacta del filtro conmutado (`filtros_sc`) y sus filas.

    Bordes y bandas son los **pedidos** (sin predistorsionar). En modo
    `bilineal` la referencia es `H(z) = H_a(s(z))`, que en `z = e^{jωT}`
    vale `H_a(j·2π·f')` con `f'` la frecuencia predistorsionada; en modo
    `equivalente`, la propia `H_a(jω)` (el error del reloj se ve tal cual).

    `q_inj` (culombios por interruptor) y `gbw` (Hz) son las dos no
    idealidades de primer orden de `filtros_sc`: la inyección de carga solo
    desplaza la continua, y la GBW limita el asentamiento de cada fase.
    """
    from academic_core.domain.circuits.circuits.filtros_sc import (
        alfa_asentamiento, estabilidad_sc, offset_sc, red_de_etapas,
        respuesta_sc,
    )
    filas = [_fila("SC · fclk", fclk, "Hz", "reloj (dato)"),
             _fila("SC · diseño", modo, "",
                   "bilineal predistorsionada (exacto en z)" if modo == "bilineal"
                   else "R = 1/(fclk·C) sobre el diseño continuo (sin predistorsión)")]
    verificacion = []
    nyquist = fclk / Decimal(2)
    try:
        red = red_de_etapas(etapas, q_inyeccion=q_inj, gbw=gbw)
    except EntradaInvalida as exc:
        verificacion.append(("el circuito conmutado se puede analizar", False, str(exc)))
        return {"filas": filas, "verificacion": verificacion, "ajuste": None}
    capacidades = [c for _a, _b, c in red.condensadores]
    if red.retardo:
        filas.append(_fila("SC · retardo entre etapas", red.retardo, "periodos",
                           "muestreo y retención ideal entre secciones (z⁻¹ cada "
                           "uno): no cambia el módulo"))
    filas.append(_fila("SC · dispersión de capacidades",
                       max(capacidades) / min(capacidades), "",
                       "C mayor / C menor (lo que cuesta en área)"))

    def recorta(intervalos):
        salida = []
        for bajo, alto in intervalos:
            alto = min(alto, nyquist * Decimal("0.999"))
            if alto > bajo:
                salida.append((bajo, alto))
        return salida

    paso_sc, rechazo_sc = recorta(paso), recorta(rechazo)
    puntos_paso = [f for b, a in paso_sc for f in _geomspace(b, a, 20)]
    puntos_rech = [f for b, a in rechazo_sc for f in _geomspace(b, a, 20)]
    if r == "paso_todo":
        base = bordes_paso[0] if bordes_paso else etapas[0].f0
        puntos_paso = list(_geomspace(base / 10, min(base * 10, nyquist * Decimal("0.999")),
                                      20))
    bordes = [f for f in (*bordes_paso, *bordes_rechazo) if f < nyquist]
    todos = tuple(bordes) + tuple(puntos_paso) + tuple(puntos_rech)

    def ideal(f):
        fa = predistorsiona(f, fclk) if modo == "bilineal" else f
        valor = tf.evaluate(DecimalComplex(_CERO, _w(fa)))
        if red.retardo:
            # z^(−retardo): el muestreo entre etapas (módulo 1).
            ang = -_w(f) * Decimal(red.retardo) / fclk
            valor = valor * DecimalComplex(decimal_cos(ang), decimal_sin(ang))
        return valor

    try:
        respuesta = respuesta_sc(red, fclk, todos)
        polos_z = estabilidad_sc(red, fclk)
    except EntradaInvalida as exc:
        verificacion.append(("el circuito conmutado se puede analizar", False, str(exc)))
        return {"filas": filas, "verificacion": verificacion, "ajuste": None}
    if q_inj is not None:
        filas.append(_fila("SC · inyección de carga por interruptor", q_inj, "C",
                           "±q/2 en cada placa al abrir (modelo simétrico de "
                           "primer orden; el signo es convención)"))
        desvio, motivo = offset_sc(red, fclk)
        if desvio is None:
            filas.append(_fila("SC · desviación de continua por inyección",
                               "no definida", "", motivo))
        else:
            filas.append(_fila("SC · desviación de continua por inyección",
                               desvio, "V", motivo))
        sin_inj = respuesta_sc(red_de_etapas(etapas, gbw=gbw), fclk, todos)
        error_inj = max((x - y).modulus() for x, y in zip(respuesta, sin_inj))
        escala_inj = max((y.modulus() for y in sin_inj), default=_CERO)
        verificacion.append((
            "la inyección de carga no cambia H(z): es un término afín, solo "
            "desplaza la continua",
            error_inj <= Decimal("1e-40") * max(escala_inj, _UNO),
            f"diferencia máxima = {error_inj} en {len(todos)} frecuencias"))
    if gbw is not None:
        alfa = alfa_asentamiento(red, fclk)
        filas.append(_fila("SC · GBW del op-amp", gbw, "Hz",
                           "dato: un polo por fase, sin slew"))
        filas.append(_fila("SC · asentamiento por fase", alfa, "",
                           "α = 1 − exp(−π·GBW/fclk); 1 = asentamiento completo"))
        h_continua = respuesta_sc(red_de_etapas(etapas), fclk, (Decimal(0),))[0]
        h_gbw = respuesta_sc(red, fclk, (Decimal(0),))[0]
        error_dc = abs(h_gbw.modulus() - h_continua.modulus())
        verificacion.append((
            "la GBW finita no cambia la ganancia de continua: el retardo de "
            "asentamiento escala A, B y O por el mismo α",
            error_dc <= Decimal("1e-30") * max(h_continua.modulus(), _UNO),
            f"|H(0)| con GBW = {h_gbw.modulus()}, sin GBW = "
            f"{h_continua.modulus()}; diferencia = {error_dc}"))
    referencias = [ideal(f) for f in todos]
    if modo == "bilineal":
        # La ganancia que falta: el cociente en el punto de la banda de paso
        # con más módulo; tiene que ser real y la misma en todas partes.
        k = max(range(len(todos)), key=lambda i: referencias[i].modulus())
        cociente = referencias[k] / respuesta[k]
        ajuste_sc = cociente.re
        escala = max(x.modulus() for x in referencias)
        error = max((respuesta[i] * DecimalComplex(ajuste_sc, _CERO)
                     - referencias[i]).modulus() for i in range(len(todos))) / escala
        verificacion.append((
            "el circuito conmutado reproduce H(z) = H(s) por la bilineal "
            "(predistorsionada), con una ganancia real",
            error <= Decimal("1e-30")
            and abs(cociente.im) <= Decimal("1e-30") * abs(cociente.re),
            f"error relativo máximo = {error} en {len(todos)} frecuencias; "
            f"ganancia = {ajuste_sc}"))
        filas.append(_fila("SC · ganancia de ajuste", abs(ajuste_sc), "",
                           "lo que las secciones SC no dan; no se dibuja"))
    else:
        ajuste_sc = ajuste_con_signo
    factor = DecimalComplex(ajuste_sc, _CERO)
    aten = [-_db((h * factor).modulus()) for h in respuesta]
    n_bp = len([f for f in bordes_paso if f < nyquist])
    n_b = len(bordes)
    indices_paso = list(range(n_bp)) + list(range(n_b, n_b + len(puntos_paso)))
    desviacion = max((abs(aten[i] + _db(_atenuacion_tf_jw(tf, todos[i])))
                      for i in indices_paso), default=_CERO)
    filas.append(_fila(
        "SC · desviación en la banda de paso frente al continuo sin reloj",
        desviacion, "dB",
        "el efecto del reloj: con la bilineal es la compresión de frecuencias "
        "(los bordes caen en su sitio); con R = 1/(fclk·C) baja como f0/fclk"))
    for f, a in zip(bordes, aten):
        filas.append(_fila(f"SC · atenuación en {f:.6g} Hz", a, "dB",
                           "cargas por fases, z = e^(jωT)"))
    for f in bordes_rechazo:
        alias = fclk - f
        (h_alias,) = respuesta_sc(red, fclk, (alias,))
        filas.append(_fila(
            f"SC · alias: atenuación en fclk − {f:.6g} = {alias:.6g} Hz",
            -_db((h_alias * factor).modulus()), "dB",
            "la misma que en el borde: una señal ahí se pliega a la banda; "
            "hace falta un antialiasing continuo delante"))
    if r == "paso_todo":
        ok = all(abs(a) <= Decimal("0.1") for a in aten)
        texto = f"|H| dentro de ±0,1 dB: máx |aten| = {max(abs(a) for a in aten)} dB"
        nombre = "el paso todo conmutado mantiene |H| ≈ 1 (±0,1 dB) hasta fclk/2"
    else:
        en_paso = aten[:n_bp] + aten[n_b:n_b + len(puntos_paso)]
        en_rech = aten[n_bp:n_b] + aten[n_b + len(puntos_paso):]
        tol = Decimal("1e-7")
        ap = max(en_paso) if en_paso else None
        as_ = min(en_rech) if en_rech else None
        texto = f"paso: máx {ap} dB; rechazo: mín {as_} dB (muestreo hasta fclk/2)"
        nombre = ("el circuito conmutado (cargas por fases) cumple Ap y As en los "
                  "bordes pedidos y el muestreo hasta fclk/2")
        ok = (ap is not None and as_ is not None
              and ap <= limite_paso + tol and as_ >= as_db - tol)
    verificacion.append((nombre, ok, texto))
    radio = max((p.modulus() for p in polos_z), default=_CERO)
    verificacion.append((
        "el circuito conmutado es estable (polos en z dentro del círculo unidad)",
        radio < 1, f"|z| máx = {radio}"))
    return {"filas": filas, "verificacion": verificacion, "ajuste": ajuste_sc}


def _analiza_lc(proto, r, fp, f0, ancho, r0, tf, frecuencias) -> dict:
    """Escalera LC (`filtros_lc`), su netlist y el contraste por MNA."""
    from academic_core.domain.circuits.circuits.filtros_lc import (
        circuito_escalera, desnormaliza, factor_terminaciones,
        sintetiza_escalera,
    )
    filas = []
    verificacion = []
    if r == "paso_todo":
        filas.append(_fila("Escalera LC", "no se ofrece", "",
                           "un paso todo pasivo necesita una celosía, no una escalera"))
        return {"filas": filas, "verificacion": verificacion}
    try:
        escalera = sintetiza_escalera(proto)
    except EntradaInvalida as exc:
        filas.append(_fila("Escalera LC", "no se ofrece", "", str(exc)))
        return {"filas": filas, "verificacion": verificacion}
    w0 = None if f0 is None else _w(f0)
    b = None if ancho is None else _w(ancho)
    ramas, rs, rl = desnormaliza(escalera, r, _w(fp), w0, b, r0)
    circuito = circuito_escalera(ramas, rs, rl)
    filas.append(_fila("Escalera LC · Rs", rs, "Ω", "R0, fuente"))
    filas.append(_fila("Escalera LC · RL", rl, "Ω",
                       "resto de la fracción continua (≠ Rs si |S11(0)| ≠ 0)"))
    for i, (_posicion, tipo, valores) in enumerate(escalera.ramas, start=1):
        if tipo == "tanque":
            texto = ("tanque L∥C en serie (L, C): cero de transmisión en "
                     f"Ω = {_UNO / decimal_sqrt(valores[0] * valores[1]):.10g}")
        else:
            texto = "C en paralelo" if tipo == "C" else "L en serie"
        filas.append(_fila(f"Escalera LC · g{i} normalizado",
                           ", ".join(f"{v:.10g}" for v in valores), "", texto))
    for comp in circuito.components:
        if comp.type in ("L", "C"):
            filas.append(_fila(f"Escalera LC · {comp.ref}", comp.value.to_base(),
                               "H" if comp.type == "L" else "F",
                               f"entre {comp.pins['1']} y {comp.pins['2']}"))
    positivos = all(v > 0 for _p, _t, valores in escalera.ramas for v in valores)
    verificacion.append(("la escalera LC tiene todos sus elementos positivos",
                         positivos and escalera.carga > 0,
                         f"{len(escalera.ramas)} ramas; carga normalizada "
                         f"{escalera.carga}"))
    factor = factor_terminaciones(rs, rl)
    puntos = contrasta_mna(circuito, tf, frecuencias, factor=factor)
    peor = max((p.error_relativo for p in puntos if p.error_relativo is not None),
               default=None)
    verificacion.append((
        "la escalera LC resuelta por MNA reproduce H(s) (con el factor "
        "2·√(Rs/RL) de las terminaciones)",
        all(p.coincide for p in puntos),
        f"error relativo máximo = {peor}"))
    return {"filas": filas, "verificacion": verificacion}


def _optimiza_rechazo(fp1, fs1, fs2, fp2) -> tuple:
    """Bordes de paso del rechazo de banda que maximizan `Ωs` (ola 25).

    Con centro `f0` y ancho `B`, `Ω(f) = B·f/|f0² − f²|`. Para cada `f0` el
    mayor `B` que deja `Ω ≤ 1` en `fp1` y `fp2` es `mín |f0² − fp²|/fp`, y la
    selectividad es `B·mín fs/|f0² − fs²|`. Se busca el `f0` óptimo en
    `(fs1, fs2)` (rejilla y sección áurea; lo que salga se comprueba luego
    igual que cualquier diseño) y se devuelven los bordes donde `Ω = 1`:
    quedan **dentro** de los pedidos (`fp1' ≥ fp1`, `fp2' ≤ fp2`), así que la
    banda de paso pedida queda cubierta. Es lo que hace `scipy.signal.buttord`
    al mover los bordes de paso.
    """
    def b_max(f0):
        return min(abs(f0 * f0 - p * p) / p for p in (fp1, fp2))

    def selectividad(f0):
        return b_max(f0) * min(f / abs(f0 * f0 - f * f) for f in (fs1, fs2))

    rejilla = _geomspace(fs1 * Decimal("1.000001"), fs2 * Decimal("0.999999"), 400)
    mejor = max(range(len(rejilla)), key=lambda i: selectividad(rejilla[i]))
    a = rejilla[max(mejor - 1, 0)]
    b = rejilla[min(mejor + 1, len(rejilla) - 1)]
    oro = (decimal_sqrt(Decimal(5)) - 1) / 2
    for _ in range(120):
        c = b - oro * (b - a)
        d = a + oro * (b - a)
        if selectividad(c) >= selectividad(d):
            b = d
        else:
            a = c
    f0 = (a + b) / 2
    if selectividad(f0) < selectividad(decimal_sqrt(fp1 * fp2)):
        f0 = decimal_sqrt(fp1 * fp2)
    ancho = b_max(f0)
    raiz = decimal_sqrt(ancho * ancho + 4 * f0 * f0)
    nuevo1 = (raiz - ancho) / 2
    nuevo2 = (raiz + ancho) / 2
    # El redondeo no puede sacar los bordes fuera de los pedidos.
    return max(nuevo1, fp1), min(nuevo2, fp2)


def _monte_carlo(etapas, muestras: int, semilla: int, distribucion: str,
                 tolerancias: dict, ajuste: Decimal, bordes_paso, bordes_rechazo,
                 paso, rechazo, limite_paso: Decimal, as_db: Decimal,
                 sensibilidades: tuple) -> dict:
    """Rendimiento por Monte Carlo sembrado (ola 26).

    Cada componente se multiplica por `1 + δ`: `δ` uniforme en `±tol` o
    normal con `σ = tol/3`. Cada muestra se juzga en los bordes y en 10
    puntos por banda (muestreo). Comprobación del propio Monte Carlo: la
    desviación típica de `Δf0/f0` de la primera etapa frente a la lineal
    `√(Σ (S^ω0·σ)²)`, dentro de `±3/√(2N)` relativo (error típico de una
    desviación típica muestral).
    """
    import random
    rng = random.Random(semilla)
    puntos_p = list(bordes_paso) + [f for b, a in paso for f in _geomspace(b, a, 10)]
    puntos_r = list(bordes_rechazo) + [f for b, a in rechazo for f in _geomspace(b, a, 10)]
    tol = Decimal("1e-7")
    buenas = 0
    peor_p = _CERO
    peor_r = None
    desv_f0 = []
    for _ in range(muestras):
        producto = None
        for k, etapa in enumerate(etapas):
            valores = {}
            for nombre, valor, _u in etapa.componentes:
                t = tolerancias.get(nombre[0], _CERO)
                if distribucion == "normal":
                    delta = Decimal(repr(rng.gauss(0.0, 1.0))) * t / 3
                else:
                    delta = Decimal(repr(rng.uniform(-1.0, 1.0))) * t
                valores[nombre] = valor * (_UNO + delta)
            tf_k = tf_de_componentes(etapa.topologia, valores, etapa.extra)
            if k == 0:
                desv_f0.append(omega0_q(tf_k)[0] / omega0_q(etapa.tf)[0] - _UNO)
            producto = tf_k if producto is None else series(producto, tf_k)
        h = make_tf(tuple(ajuste * x for x in producto.num.coeffs), producto.den.coeffs)
        ap = max((_atenuacion(h, f) for f in puntos_p), default=_CERO)
        as_ = min((_atenuacion(h, f) for f in puntos_r), default=None)
        peor_p = max(peor_p, ap)
        if as_ is not None:
            peor_r = as_ if peor_r is None else min(peor_r, as_)
        if ap <= limite_paso + tol and (as_ is None or as_ >= as_db - tol):
            buenas += 1
    rendimiento = Decimal(buenas) / Decimal(muestras)
    media = sum(desv_f0, _CERO) / len(desv_f0)
    desviacion = decimal_sqrt(sum(((x - media) ** 2 for x in desv_f0), _CERO)
                              / (len(desv_f0) - 1))
    factor = Decimal(3) if distribucion == "normal" else decimal_sqrt(Decimal(3))
    lineal = decimal_sqrt(sum(((s.s_w0 * tolerancias.get(s.componente[0], _CERO)
                                / factor) ** 2 for s in sensibilidades if s.etapa == 1),
                              _CERO))
    banda = Decimal(3) / decimal_sqrt(Decimal(2 * muestras))
    filas = [
        _fila("Monte Carlo · muestras", muestras, "", f"semilla {semilla}, {distribucion}"),
        _fila("Monte Carlo · rendimiento", rendimiento, "",
              "fracción que cumple Ap y As (bordes y 10 puntos por banda)"),
        _fila("Monte Carlo · peor atenuación en la banda de paso", peor_p, "dB", "muestreo"),
        _fila("Monte Carlo · σ(Δf0/f0) de la etapa 1", desviacion, "",
              f"lineal: {lineal}"),
    ]
    if peor_r is not None:
        filas.append(_fila("Monte Carlo · peor atenuación en la banda de rechazo",
                           peor_r, "dB", "muestreo"))
    ok = lineal == 0 or abs(desviacion / lineal - _UNO) <= banda
    verificacion = [(
        "Monte Carlo: la dispersión de f0 de la etapa 1 coincide con la "
        "predicción lineal (±3/√(2N))", ok,
        f"σ muestral = {desviacion}; σ lineal = {lineal}; banda relativa ±{banda}")]
    return {"filas": filas, "verificacion": verificacion}


def _demuestra_bandas(tf, r, fp, fs, fp2, fs2, limite_paso, as_db) -> tuple:
    """Sturm (`filtros_prueba`) en las bandas enteras, hasta 0 e infinito."""
    from academic_core.domain.circuits.circuits.filtros_prueba import (
        prueba_banda,
    )
    paso = {"paso_bajo": ((_CERO, fp),), "paso_alto": ((fp, None),),
            "paso_banda": ((fp, fp2),),
            "rechazo_banda": ((_CERO, fp), (fp2, None))}[r]
    rechazo = {"paso_bajo": ((fs, None),), "paso_alto": ((_CERO, fs),),
               "paso_banda": ((_CERO, fs), (fs2, None)),
               "rechazo_banda": ((fs, fs2),)}[r]

    def junta(intervalos, limite, como):
        resultados = [prueba_banda(tf, a, b, limite, como) for a, b in intervalos]
        return (all(x[0] for x in resultados),
                " | ".join(x[2] for x in resultados))

    ok_p, texto_p = junta(paso, limite_paso, "max")
    ok_r, texto_r = junta(rechazo, as_db, "min")
    return ok_p, texto_p, ok_r, texto_r


def _atenuacion_tf_jw(tf: TransferFunctionTF, f: Decimal) -> Decimal:
    """`|H(j2πf)|` (sin pasar a dB)."""
    return tf.evaluate(DecimalComplex(_CERO, _w(f))).modulus()


# ---------------------------------------------------------------------------
# 6. El diseño completo
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Sensibilidad:
    """`S^ω0_x` y `S^Q_x` de un componente de una etapa."""

    etapa: int
    componente: str
    s_w0: Decimal
    s_q: Decimal | None


@dataclass(frozen=True)
class Filtro:
    """Un filtro sintetizado y realizado.

    Bordes: en paso bajo y paso alto, `fp` y `fs`; en paso banda
    `fs < fp < fp2 < fs2`; en rechazo de banda `fp < fs < fs2 < fp2` (`fp`/
    `fp2` siempre los de paso). `orden` es el de `H(s)` (el doble del
    prototipo en paso banda y rechazo) y `orden_prototipo` el del paso bajo.
    """

    tipo: str
    orden: int
    fp: Decimal
    fs: Decimal
    ap_db: Decimal
    as_db: Decimal
    ap_real: Decimal
    as_real: Decimal
    ganancia: Decimal
    polos: tuple
    secciones: tuple
    etapas: tuple
    tf: TransferFunctionTF
    tf_realizado: TransferFunctionTF
    bode: tuple
    metricas: MetricasEscalon
    filas: tuple
    verificacion: tuple
    pasos: tuple
    convencion: str
    motivo: str = ""
    respuesta: str = "paso_bajo"
    orden_prototipo: int = 0
    fp2: Decimal | None = None
    fs2: Decimal | None = None
    f0: Decimal | None = None
    ancho_banda: Decimal | None = None
    ajuste: Decimal = _UNO
    inversiones: int = 0
    mna_etapas: tuple = ()
    mna_cascada: tuple = ()
    ceros: tuple = ()
    sensibilidades: tuple = ()
    etapas_serie: tuple = ()
    gbw_real: tuple = ()

    @property
    def magnitudes(self) -> dict:
        return {fila[0]: fila[1] for fila in self.filas}


def _fila(nombre: str, valor, unidad: str, de_donde: str) -> tuple:
    return (nombre, valor, unidad, de_donde)


def _traza(traza: Traza | None, pasos: tuple) -> None:
    if traza is None:
        return
    for fase, metodo, regla, despues, motivo in pasos:
        traza.anade(fase, metodo, regla, despues=despues, motivo=motivo)


_ALIAS_TIPO = {
    "butterworth": "butterworth",
    "chebyshev": "chebyshev1",
    "cheby1": "chebyshev1",
    "chebyshev1": "chebyshev1",
    "chebyshevi": "chebyshev1",
    "cheby2": "chebyshev2",
    "chebyshev2": "chebyshev2",
    "chebyshevii": "chebyshev2",
    "chebyshevinverso": "chebyshev2",
    "eliptico": "eliptico",
    "elíptico": "eliptico",
    "cauer": "eliptico",
    "elliptic": "eliptico",
    "bessel": "bessel",
    "besselthomson": "bessel",
}

_ALIAS_RESPUESTA = {
    "pasobajo": "paso_bajo", "pb": "paso_bajo", "lowpass": "paso_bajo",
    "pasoalto": "paso_alto", "pa": "paso_alto", "highpass": "paso_alto",
    "pasobanda": "paso_banda", "bandpass": "paso_banda",
    "rechazobanda": "rechazo_banda", "rechazodebanda": "rechazo_banda",
    "rechazo": "rechazo_banda", "eliminabanda": "rechazo_banda",
    "bandstop": "rechazo_banda", "notch": "rechazo_banda",
    "pasotodo": "paso_todo", "allpass": "paso_todo", "todo": "paso_todo",
}

_NOMBRE_RESPUESTA = {
    "paso_bajo": "paso bajo",
    "paso_alto": "paso alto",
    "paso_banda": "paso banda",
    "rechazo_banda": "rechazo de banda",
    "paso_todo": "paso todo",
}

_NOMBRE_TECNOLOGIA = {
    "rc": "RC activo con op-amps",
    "ota": "gm-C: OTA ideales (fuentes G) y un seguidor por etapa",
    "gic": "GIC de Antoniou: bobina a tierra simulada o FDNR de Bruton",
    "sc": "condensadores conmutados (R = 1/(fclk·C)), simulados por cargas",
}

_NOMBRE_TIPO = {
    "butterworth": "Butterworth",
    "chebyshev1": "Chebyshev I",
    "chebyshev2": "Chebyshev II",
    "eliptico": "elíptico (Cauer)",
    "bessel": "Bessel-Thomson",
}


def _normaliza(texto: str) -> str:
    return ((texto or "").strip().lower().replace("-", "").replace("_", "")
            .replace(" ", ""))


def _atenuacion(tf: TransferFunctionTF, f: Decimal) -> Decimal:
    """Atenuación en dB respecto de 1 (el máximo normalizado de la banda)."""
    return -_db(tf.evaluate(DecimalComplex(_CERO, _w(f))).modulus())


def _bandas(r: str, fp, fs, fp2, fs2) -> tuple:
    """Intervalos (Hz) de las bandas de paso y de rechazo que se muestrean."""
    mil = Decimal(1000)
    if r == "paso_bajo":
        return ((fp / mil, fp),), ((fs, fs * mil),)
    if r == "paso_alto":
        return ((fp, fp * mil),), ((fs / mil, fs),)
    if r == "paso_banda":
        return ((fp, fp2),), ((fs / mil, fs), (fs2, fs2 * mil))
    if r == "rechazo_banda":
        return ((fp / mil, fp), (fp2, fp2 * mil)), ((fs, fs2),)
    return (), ()


def _muestreo(tf, intervalos) -> tuple:
    """`(mín, máx)` de la atenuación en los puntos muestreados (y los puntos)."""
    puntos = []
    for bajo, alto in intervalos:
        puntos.extend(_geomspace(bajo, alto, _MUESTRAS_BANDA))
    atenuaciones = [_atenuacion(tf, f) for f in puntos]
    return min(atenuaciones), max(atenuaciones), len(puntos)


def _lider(tf: TransferFunctionTF) -> Decimal:
    return tf.num.coeffs[0] / tf.den.coeffs[0]


def _sensibilidades(etapas: tuple) -> tuple:
    """`S^ω0_x = (x/ω0)·∂ω0/∂x` y `S^Q_x` por diferencia central relativa.

    Con 50 cifras, un paso relativo de `1e-20` deja un error de truncamiento
    del orden de `1e-40` y uno de redondeo del orden de `1e-30`.
    """
    h = Decimal("1e-20")
    salida = []
    for i, etapa in enumerate(etapas, start=1):
        valores = etapa.magnitudes
        for nombre in valores:
            mas = dict(valores)
            menos = dict(valores)
            mas[nombre] = valores[nombre] * (_UNO + h)
            menos[nombre] = valores[nombre] * (_UNO - h)
            w_mas, q_mas = omega0_q(tf_de_componentes(etapa.topologia, mas,
                                                      etapa.extra))
            w_menos, q_menos = omega0_q(tf_de_componentes(etapa.topologia,
                                                          menos, etapa.extra))
            w0, q = omega0_q(etapa.tf)
            s_w = (w_mas - w_menos) / (Decimal(2) * h * w0)
            s_q = (None if q is None
                   else (q_mas - q_menos) / (Decimal(2) * h * q))
            salida.append(Sensibilidad(i, nombre, s_w, s_q))
    return tuple(salida)


def vecinos_serie(valor: Decimal, serie: str) -> tuple:
    """El valor de la serie inmediatamente por debajo y por encima de `valor`
    (el mismo dos veces si `valor` ya es de la serie)."""
    mantisas = valores_serie(serie)
    decada = Decimal(1).scaleb(valor.adjusted())
    candidatos = ([mantisas[-1] * decada / 10]
                  + [m * decada for m in mantisas] + [10 * decada])
    debajo = max(c for c in candidatos if c <= valor)
    encima = min(c for c in candidatos if c >= valor)
    return debajo.normalize(), encima.normalize()


def _rasgos(tf: TransferFunctionTF) -> tuple:
    """`(ω0, Q, ωz)` de una sección (`ωz` solo si el numerador es `s² + ωz²`)."""
    w0, q = omega0_q(tf)
    num = tf.num.coeffs
    wz = None
    if len(num) == 3 and num[1] == 0 and num[0] != 0 and num[2] / num[0] > 0:
        wz = decimal_sqrt(num[2] / num[0])
    return w0, q, wz


def _etapa_con(etapa: Etapa, valores: dict) -> Etapa:
    componentes = tuple((n, valores[n], u) for n, _v, u in etapa.componentes)
    tf = tf_de_componentes(etapa.topologia, valores, etapa.extra)
    w0, q = omega0_q(tf)
    return Etapa(etapa.topologia, _f(w0), q, componentes, tf, (),
                 forma=etapa.forma, fz=etapa.fz, extra=etapa.extra)


def _etapa_redondeada(etapa: Etapa, serie_r: str | None,
                      serie_c: str | None, optima: bool = False) -> Etapa:
    """Los componentes llevados a su serie E.

    Sin `optima`, cada uno al valor más próximo. Con `optima` (ola 26), se
    prueban todas las combinaciones del vecino de abajo y el de arriba de
    cada componente (`2^k`, `k ≤ 12`) y se queda la que menos desvía `ω0`,
    `Q` y el cero `ωz` (el mayor de `|ln(x'/x)|`). Es una búsqueda exhaustiva
    en ese conjunto finito, no sobre toda la serie.
    """
    def serie_de(nombre):
        # Las transconductancias (G) no tienen serie normalizada.
        return {"R": serie_r, "C": serie_c}.get(nombre[0])

    cercanos = {n: (v if serie_de(n) is None else normaliza_serie(v, serie_de(n)))
                for n, v, _u in etapa.componentes}
    libres = [n for n, v, _u in etapa.componentes
              if serie_de(n) is not None and len(set(vecinos_serie(v, serie_de(n)))) == 2]
    if not optima or not libres or len(libres) > 12:
        return _etapa_con(etapa, cercanos)
    objetivo = _rasgos(etapa.tf)
    ctx = make_context()

    def coste(valores):
        rasgos = _rasgos(tf_de_componentes(etapa.topologia, valores, etapa.extra))
        peor = _CERO
        for a, b in zip(rasgos, objetivo):
            if a is None or b is None:
                continue
            peor = max(peor, abs(ctx.ln(a / b)))
        return peor

    opciones = {n: vecinos_serie(v, serie_de(n)) for n, v, _u in etapa.componentes
                if n in libres}
    mejor, mejor_coste = cercanos, coste(cercanos)
    import itertools
    for eleccion in itertools.product((0, 1), repeat=len(libres)):
        valores = dict(cercanos)
        for nombre, k in zip(libres, eleccion):
            valores[nombre] = opciones[nombre][k]
        c = coste(valores)
        if c < mejor_coste:
            mejor, mejor_coste = valores, c
    return _etapa_con(etapa, mejor)


def _coste_cascada(lista, etapas_ref, bordes_paso, bordes_rechazo,
                   limite_paso, as_d) -> tuple:
    """`(violación de la especificación, desviación de rasgos)` del filtro entero.

    La violación es `max(0, Ap real − Ap pedida) + max(0, As pedida − As real)`
    en los bordes; la desviación es el mayor `|ln(x'/x)|` de `ω0`, `Q` y `ωz`
    de cada sección. Se comparan lexicográficamente: primero la especificación
    del filtro completo, después parecerse al diseño nominal.
    """
    prod = lista[0].tf
    for etapa in lista[1:]:
        prod = series(prod, etapa.tf)
    maxp = max((_atenuacion(prod, f) for f in bordes_paso), default=_CERO)
    minr = min((_atenuacion(prod, f) for f in bordes_rechazo), default=as_d)
    viol = (max(_CERO, maxp - limite_paso)
            + max(_CERO, as_d - minr))
    ctx = make_context()
    desv = _CERO
    for etapa, ref in zip(lista, etapas_ref):
        for a, b in zip(_rasgos(etapa.tf), _rasgos(ref.tf)):
            if a is None or b is None:
                continue
            desv = max(desv, abs(ctx.ln(a / b)))
    return viol, desv


def _etapas_serie_global(etapas_serie, etapas_ref, serie_r, serie_c,
                         bordes_paso, bordes_rechazo, limite_paso, as_d,
                         pasadas: int = 3):
    """Descenso coordenado sobre **todo** el filtro (ola 27).

    Parte de la serie E por sección y prueba, componente a componente, sus
    dos vecinos; acepta el cambio solo si mejora el coste del filtro entero
    (primero la especificación en los bordes, después los rasgos). Nunca
    empeora el coste de partida. No es exhaustivo: no promete el óptimo
    global ni que la especificación se cumpla si el punto de partida no la
    cumple.
    """
    def serie_de(nombre):
        return {"R": serie_r, "C": serie_c}.get(nombre[0])

    actual = list(etapas_serie)
    mejor = _coste_cascada(actual, etapas_ref, bordes_paso, bordes_rechazo,
                           limite_paso, as_d)
    for _ in range(pasadas):
        cambio = False
        for i, etapa in enumerate(actual):
            valores = {n: v for n, v, _u in etapa.componentes}
            for nombre, _v, _u in etapa.componentes:
                serie = serie_de(nombre)
                if serie is None:
                    continue
                debajo, encima = vecinos_serie(valores[nombre], serie)
                for candidato in (debajo, encima):
                    if candidato == valores[nombre]:
                        continue
                    prueba = dict(valores)
                    prueba[nombre] = candidato
                    lista = actual[:i] + [_etapa_con(etapa, prueba)] + actual[i + 1:]
                    coste = _coste_cascada(lista, etapas_ref, bordes_paso,
                                           bordes_rechazo, limite_paso, as_d)
                    if coste < mejor:
                        actual, mejor = lista, coste
                        valores = prueba
                        cambio = True
        if not cambio:
            break
    return tuple(actual)


def _disena_filtro(tipo: str, fp, ap_db, fs, as_db, n=None,
                   gbw=None, c=Decimal("10e-9"),
                   traza: Traza | None = None, respuesta: str = "paso_bajo",
                   fp2=None, fs2=None, alta_q: str = "mfb",
                   serie_r: str | None = None, serie_c: str | None = None,
                   tol_r=Decimal("0.01"), tol_c=Decimal("0.05"),
                   a0=Decimal("1e5"), tecnologia: str = "rc",
                   tol_g=Decimal("0.05"), fclk=None,
                   sc_modo: str = "bilineal", lc: bool = False,
                   r0=Decimal(1000), f2=None, vin_pico=Decimal(1), sr=None,
                   vsat=None, vos=None, ib=None, en=None,
                   temperatura=Decimal(300), optimiza_bordes: bool = False,
                   retardo=None, serie_optima: bool = False,
                   serie_global: bool = False,
                   monte_carlo=None, semilla=1,
                   distribucion: str = "uniforme",
                   in_noise=None, cmrr=None, ro=None,
                   ota_ro=None, ota_gbw=None, ota_sr=None, ota_vsat=None,
                   q_inj=None) -> Filtro:
    t = _normaliza(tipo)
    if t not in _ALIAS_TIPO:
        raise EntradaInvalida(
            f"tipo de filtro desconocido {tipo!r}; los admitidos son "
            f"{', '.join(TIPOS)}")
    t = _ALIAS_TIPO[t]
    r = _normaliza(respuesta)
    if r not in _ALIAS_RESPUESTA:
        raise EntradaInvalida(
            f"respuesta desconocida {respuesta!r}; las admitidas son "
            f"{', '.join(RESPUESTAS)}")
    r = _ALIAS_RESPUESTA[r]
    retardo_d = None
    if retardo is not None:
        if r != "paso_todo":
            raise EntradaInvalida("el retardo objetivo solo se ofrece en paso todo")
        retardo_d = _positivo(retardo, "retardo")
        fp = Decimal(1) if fp is None else fp     # se recalcula con el retardo
    fp_d = _positivo(fp, "fp")
    if r == "paso_todo":
        fs_d = _positivo(fs, "fs") if fs is not None else fp_d
        ap_d = _positivo(ap_db, "Ap") if ap_db is not None else _UNO
        as_d = _positivo(as_db, "As") if as_db is not None else Decimal(40)
    else:
        fs_d = _positivo(fs, "fs")
        ap_d = _positivo(ap_db, "Ap")
        as_d = _positivo(as_db, "As")
        if as_d <= ap_d:
            raise EntradaInvalida(
                f"As tiene que ser mayor que Ap ({as_d} ≤ {ap_d})")
    fp2_d = fs2_d = None
    if r == "paso_bajo" and fs_d <= fp_d:
        raise EntradaInvalida(f"fs tiene que ser mayor que fp ({fs_d} ≤ {fp_d})")
    if r == "paso_alto" and fs_d >= fp_d:
        raise EntradaInvalida(
            f"en paso alto fs tiene que ser menor que fp ({fs_d} ≥ {fp_d})")
    if r in ("paso_banda", "rechazo_banda"):
        if fp2 is None or fs2 is None:
            raise EntradaInvalida(
                f"el {_NOMBRE_RESPUESTA[r]} necesita los dos bordes de paso "
                "(fp, fp2) y los dos de rechazo (fs, fs2)")
        fp2_d = _positivo(fp2, "fp2")
        fs2_d = _positivo(fs2, "fs2")
        if r == "paso_banda" and not fs_d < fp_d < fp2_d < fs2_d:
            raise EntradaInvalida(
                "en paso banda tiene que ser fs < fp < fp2 < fs2 "
                f"({fs_d}, {fp_d}, {fp2_d}, {fs2_d})")
        if r == "rechazo_banda" and not fp_d < fs_d < fs2_d < fp2_d:
            raise EntradaInvalida(
                "en rechazo de banda tiene que ser fp < fs < fs2 < fp2 "
                f"({fp_d}, {fs_d}, {fs2_d}, {fp2_d})")
    c_d = _positivo(c, "C")
    if c_d < Decimal("1e-15") or c_d > Decimal("1e-3"):
        raise EntradaInvalida(f"C = {c_d} F queda fuera de [1 fF, 1 mF]")
    if n is None:
        n_d = None
    else:
        n_dec = _decimal(n, "n")
        if n_dec != n_dec.to_integral_value():
            raise EntradaInvalida(f"n tiene que ser entero, y es {n_dec}")
        n_d = int(n_dec)
    gbw_d = None if gbw is None else _positivo(gbw, "GBW")
    f2_d = None if f2 is None else _positivo(f2, "f2 (segundo polo)")
    vin_d = _positivo(vin_pico, "Vp")
    sr_d = None if sr is None else _positivo(sr, "SR")
    vsat_d = None if vsat is None else _positivo(vsat, "Vsat")
    vos_d = None if vos is None else abs(_decimal(vos, "Vos"))
    ib_d = None if ib is None else abs(_decimal(ib, "Ib"))
    en_d = None if en is None else abs(_decimal(en, "en"))
    in_d = None if in_noise is None else abs(_decimal(in_noise, "in"))
    cmrr_d = None if cmrr is None else _positivo(cmrr, "CMRR")
    ro_d = None if ro is None else _positivo(ro, "ro")
    ota_ro_d = None if ota_ro is None else _positivo(ota_ro, "ro del OTA")
    ota_gbw_d = None if ota_gbw is None else _positivo(ota_gbw, "GBW del OTA")
    ota_sr_d = None if ota_sr is None else _positivo(ota_sr, "SR del OTA")
    ota_vsat_d = (None if ota_vsat is None
                  else _positivo(ota_vsat, "Vsat del OTA"))
    temp_d = _positivo(temperatura, "temperatura")
    gbw_ignorada = gbw_d is not None and _normaliza(tecnologia) == "sc"
    gbw_sc = gbw_d if gbw_ignorada else None
    if gbw_ignorada:
        # En un SC la GBW actúa en el asentamiento de cada fase, no en una
        # respuesta continua: el macromodelo no aplica (se usa el modelo de
        # `filtros_sc` y se dice en una fila).
        gbw_d = None
    a0_d = _positivo(a0, "A0")
    tol_r_d = _decimal(tol_r, "tolerancia de R")
    tol_c_d = _decimal(tol_c, "tolerancia de C")
    tol_g_d = _decimal(tol_g, "tolerancia de gm")
    tecnologia = _normaliza(tecnologia) or "rc"
    if tecnologia not in TECNOLOGIAS:
        raise EntradaInvalida(
            f"tecnología desconocida {tecnologia!r}; las admitidas son "
            f"{', '.join(TECNOLOGIAS)}")
    if (ota_ro_d is not None or ota_gbw_d is not None) and tecnologia != "ota":
        raise EntradaInvalida(
            "ro y GBW del OTA solo se aplican con tecnologia = 'ota'")
    if (ota_sr_d is not None or ota_vsat_d is not None) and tecnologia != "ota":
        raise EntradaInvalida(
            "SR y Vsat del OTA solo se aplican con tecnologia = 'ota'")
    if tecnologia == "ota":
        # El OTA no es un op-amp real: sus límites de salida se piden con
        # `ota_sr`/`ota_vsat`, y el modelo gm-C no incluye offset ni ruido de
        # entrada. Rechazarlos evita filas que afirmen cero por no modelarse.
        if sr_d is not None or vsat_d is not None:
            raise EntradaInvalida(
                "con tecnologia = 'ota' usa ota_sr y ota_vsat: el OTA no es "
                "un op-amp real")
        if any(x is not None for x in (vos_d, ib_d, en_d, in_d)):
            raise EntradaInvalida(
                "el modelo del OTA no incluye offset ni ruido de entrada: "
                "quita vos, ib, en e in_noise")
    # Op-amp real: el macromodelo existe si se pide GBW, ro o CMRR. Sin GBW
    # explícita se usa una muy alta (el polo no se nota) y se declara.
    pide_opamp = gbw_d is not None or ro_d is not None or cmrr_d is not None
    opamp = (OpAmpReal(a0_d, gbw_d if gbw_d is not None else Decimal("1e12"),
                       f2_d, ro_d, cmrr_d) if pide_opamp else None)
    ota_model = (OtaReal(ota_ro_d, ota_gbw_d)
                 if ota_ro_d is not None or ota_gbw_d is not None else None)
    fclk_d = None
    if tecnologia == "sc":
        if fclk is None:
            raise EntradaInvalida(
                "los condensadores conmutados necesitan la frecuencia de reloj fclk")
        fclk_d = _positivo(fclk, "fclk")
        mayor_f = max(x for x in (fp_d, fs_d, _decimal(fp2, "fp2") if fp2 is not None
                                  else None, _decimal(fs2, "fs2") if fs2 is not None
                                  else None) if x is not None)
        if fclk_d <= 2 * mayor_f:
            raise EntradaInvalida(
                f"fclk = {fclk_d} Hz no supera el doble de la mayor frecuencia de "
                f"la especificación ({mayor_f} Hz): Nyquist")
        if serie_r is not None or serie_c is not None:
            raise EntradaInvalida(
                "en condensadores conmutados las capacidades se fijan por "
                "cociente; el redondeo a una serie E no aplica")
    q_inj_d = None if q_inj is None else abs(_decimal(q_inj, "carga inyectada"))
    if q_inj_d is not None and tecnologia != "sc":
        raise EntradaInvalida(
            "la inyección de carga solo se modela en condensadores conmutados")
    if tol_r_d < 0 or tol_c_d < 0 or tol_g_d < 0:
        raise EntradaInvalida("las tolerancias no pueden ser negativas")
    if sc_modo not in ("bilineal", "equivalente"):
        raise EntradaInvalida(f"sc_modo desconocido {sc_modo!r}: bilineal o equivalente")
    # En SC exacto el diseño continuo se hace con los bordes predistorsionados
    # para que la bilineal los lleve a su sitio; se guardan los pedidos.
    originales = (fp_d, fs_d, fp2_d, fs2_d)
    bilineal = fclk_d is not None and sc_modo == "bilineal"
    if bilineal:
        fp_d, fs_d = predistorsiona(fp_d, fclk_d), predistorsiona(fs_d, fclk_d)
        if fp2_d is not None:
            fp2_d = predistorsiona(fp2_d, fclk_d)
            fs2_d = predistorsiona(fs2_d, fclk_d)
    for serie in (serie_r, serie_c):
        if serie is not None:
            valores_serie(serie)
    if r == "paso_todo" and t in CON_CEROS:
        raise EntradaInvalida(
            "el paso todo se construye con los polos de una aproximación sin "
            "ceros (Butterworth, Chebyshev I o Bessel)")

    ctx = make_context()
    bordes_pedidos = (fp_d, fp2_d)
    if optimiza_bordes:
        if r != "rechazo_banda":
            raise EntradaInvalida("optimiza_bordes solo se ofrece en rechazo de banda")
        fp_d, fp2_d = _optimiza_rechazo(fp_d, fs_d, fs2_d, fp2_d)
    if retardo_d is not None:
        if n_d is None:
            raise EntradaInvalida("el paso todo con retardo objetivo necesita n")
        proto_1 = prototipo(t, n_d, ap_d, as_d, None)
        tau_1 = Decimal(2) * sum(((-_UNO / p).re for p in proto_1.polos), _CERO)
        # τ(0) escala como 1/ωp: ωp = τ_1/τ0.
        fp_d = tau_1 / (retardo_d * Decimal(2) * decimal_pi())
    # Selectividad del prototipo paso bajo (Ωp = 1).
    f0_d = ancho_d = None
    if r == "paso_bajo":
        omega_s = fs_d / fp_d
    elif r == "paso_alto":
        omega_s = fp_d / fs_d
    elif r == "paso_todo":
        omega_s = None
    else:
        f02 = ctx.multiply(fp_d, fp2_d)
        f0_d = decimal_sqrt(f02, ctx)
        ancho_d = ctx.subtract(fp2_d, fp_d)
        if r == "paso_banda":
            omega_s = min(ctx.divide(abs(f * f - f02), ancho_d * f)
                          for f in (fs_d, fs2_d))
        else:
            # Un borde de rechazo en el propio centro tiene Ω infinito: no limita.
            omega_s = min(ctx.divide(ancho_d * f, abs(f02 - f * f))
                          for f in (fs_d, fs2_d) if f * f != f02)
        if omega_s <= 1:
            raise EntradaInvalida(
                f"la selectividad del prototipo es Ωs = {omega_s} ≤ 1: los "
                "bordes de rechazo no quedan fuera de la banda de paso")

    n_exacto = None
    if n_d is None:
        if r == "paso_todo":
            raise EntradaInvalida("el paso todo no tiene orden mínimo: da n")
        n_d, n_exacto = orden_minimo(t, ap_d, as_d, omega_s)
        if n_d is None:
            raise EntradaInvalida(
                "Bessel no tiene fórmula cerrada de orden por Ap/As; da n "
                "explícito (por ejemplo, 4)")
    if n_d < 1:
        raise EntradaInvalida(f"el orden tiene que ser ≥ 1, y es {n_d}")
    if n_d > 12:
        raise EntradaInvalida(
            f"n = {n_d} supera el máximo (12): más secciones "
            "exigen una puerta propia")

    proto = prototipo(t, n_d, ap_d, as_d, omega_s)
    ganancia = proto.ganancia
    ceros, polos = _transforma(
        r, proto.ceros, proto.polos, _w(fp_d),
        None if f0_d is None else _w(f0_d),
        None if ancho_d is None else _w(ancho_d))
    num_monico = _poly_de_raices(ceros)
    den_monico = _poly_de_raices(polos)
    tf_monica = make_tf(num_monico.coeffs, den_monico.coeffs)
    # Ganancia K de H = K·N/D: la del prototipo en su referencia.
    if r == "paso_alto":
        k_ideal = ganancia
    elif r == "paso_banda":
        k_ideal = ganancia / tf_monica.evaluate(DecimalComplex(_CERO, _w(f0_d))).re
    else:
        k_ideal = ganancia / tf_monica.evaluate(DecimalComplex(_CERO, _CERO)).re
    tf = make_tf(tuple(k_ideal * x for x in num_monico.coeffs), den_monico.coeffs)
    orden_total = len(polos)

    secciones = _secciones(ceros, polos, r)
    q_maxima = max((s.q for s in secciones if s.q is not None), default=None)
    if q_maxima is not None and q_maxima > _Q_MAX:
        raise EntradaInvalida(
            f"Q = {q_maxima} supera el máximo de esta implementación "
            f"({_Q_MAX}); la sensibilidad a los componentes lo haría "
            "irrealizable con tolerancias reales")
    etapas = tuple(
        disena_etapa(s.forma, s.f0, s.q, c_d, alta_q=alta_q,
                     numerador=s.numerador if s.q is not None else None,
                     fz=s.fz, tecnologia=tecnologia, fclk=fclk_d,
                     sc_modo=sc_modo)
        for s in secciones)
    producto = etapas[0].tf
    for etapa in etapas[1:]:
        producto = series(producto, etapa.tf)
    inversiones = sum(1 for etapa in etapas if etapa.invierte)
    ajuste_con_signo = _lider(tf) / _lider(producto)
    ajuste = abs(ajuste_con_signo)
    tf_realizado = make_tf(tuple(ajuste * x for x in producto.num.coeffs),
                           producto.den.coeffs)

    # Bordes, Bode y escalón.
    if r == "paso_bajo":
        bajo, alto = fp_d, fs_d
        bordes_paso, bordes_rechazo = (fp_d,), (fs_d,)
        frecuencias = (fp_d, fs_d, fp_d * Decimal(3))
    elif r == "paso_alto":
        bajo, alto = fs_d, fp_d
        bordes_paso, bordes_rechazo = (fp_d,), (fs_d,)
        frecuencias = (fp_d, fs_d, fs_d / Decimal(3))
    elif r == "paso_banda":
        bajo, alto = fs_d, fs2_d
        bordes_paso, bordes_rechazo = (fp_d, fp2_d), (fs_d, fs2_d)
        frecuencias = (fs_d, fp_d, f0_d, fp2_d, fs2_d)
    elif r == "rechazo_banda":
        bajo, alto = fp_d, fp2_d
        bordes_paso, bordes_rechazo = (fp_d, fp2_d), (fs_d, fs2_d)
        # El centro es un cero exacto: no hay error relativo que medir.
        frecuencias = (fp_d, fs_d, fs2_d, fp2_d, fp_d / Decimal(10))
    else:
        bajo, alto = fp_d, fp_d
        bordes_paso, bordes_rechazo = (), ()
        frecuencias = (fp_d / Decimal(10), fp_d, fp_d * Decimal(3))
    bode = _respuesta_bode(tf, ceros, polos, k_ideal, bajo, alto)
    if r == "paso_bajo":
        f_minima = min(s.f0 for s in secciones)
        metricas = _metricas_escalon(tf, f_minima)
    else:
        metricas = MetricasEscalon(
            _CERO, None, None, None, None,
            motivo=("no aplica: el sobreimpulso, la subida y el asentamiento "
                    f"son métricas de un paso bajo; en {_NOMBRE_RESPUESTA[r]} "
                    "no se miden"))
    if bordes_paso:
        ap_real = max(_atenuacion(tf, f) for f in bordes_paso)
        as_real = min(_atenuacion(tf, f) for f in bordes_rechazo)
    else:
        ap_real = as_real = _CERO
    paso, rechazo = _bandas(r, fp_d, fs_d, fp2_d, fs2_d)

    necesidad = error_gbw = None
    if gbw_d is not None:
        necesidad = _CERO
        error_gbw = _CERO
        for etapa in etapas:
            q_e = etapa.q if etapa.q is not None else _UNO
            necesidad = max(necesidad, Decimal(20) * etapa.f0 * q_e)
            error_gbw = max(error_gbw, etapa.f0 * q_e / gbw_d)

    # MNA: cada etapa con su netlist y la cascada entera.
    mna_etapas = tuple(
        contrasta_mna(circuito_etapa(etapa), etapa.tf, frecuencias)
        for etapa in etapas)
    if bilineal:
        # El netlist SC es su equivalente continuo: se contrasta con el
        # producto de sus etapas; el filtro de verdad es H(z) (más abajo).
        mna_cascada = contrasta_mna(_circuito(etapas, f"filtro-{r}"), producto,
                                    frecuencias)
    else:
        mna_cascada = contrasta_mna(_circuito(etapas, f"filtro-{r}"), tf,
                                    frecuencias, factor=ajuste_con_signo)

    # Valores reales: sensibilidades, serie E y GBW finita.
    sensibilidades = _sensibilidades(etapas)
    etapas_serie = ()
    serie_resumen = None
    if serie_r is not None or serie_c is not None:
        etapas_serie = tuple(_etapa_redondeada(e, serie_r, serie_c, serie_optima)
                             for e in etapas)
        if serie_global and bordes_paso:
            limite = _DB3 if t == "bessel" else ap_d
            candidatas = []
            for base_optima in (False, True):
                inicio = tuple(_etapa_redondeada(e, serie_r, serie_c,
                                                 base_optima) for e in etapas)
                candidatas.append(_etapas_serie_global(
                    inicio, etapas, serie_r, serie_c, bordes_paso,
                    bordes_rechazo, limite, as_d))
            etapas_serie = min(
                candidatas,
                key=lambda g: _coste_cascada(list(g), etapas, bordes_paso,
                                             bordes_rechazo, limite, as_d))
        prod_serie = etapas_serie[0].tf
        for etapa in etapas_serie[1:]:
            prod_serie = series(prod_serie, etapa.tf)
        tf_serie = make_tf(tuple(ajuste_con_signo * x
                                 for x in prod_serie.num.coeffs),
                           prod_serie.den.coeffs)
        mna_serie = contrasta_mna(_circuito(etapas_serie, "filtro-serie"),
                                  tf_serie, frecuencias,
                                  factor=ajuste_con_signo)
        if bordes_paso:
            serie_resumen = (
                max(_atenuacion(tf_serie, f) for f in bordes_paso),
                min(_atenuacion(tf_serie, f) for f in bordes_rechazo),
                _muestreo(tf_serie, paso), _muestreo(tf_serie, rechazo),
                mna_serie)
        else:
            serie_resumen = (None, None, None, None, mna_serie)
    # El netlist «real» añade la polarización del FDNR y, si se pidió, el
    # modelo no ideal del OTA. La H(s) de diseño (y su MNA de contraste) no
    # los lleva: son correcciones declaradas del circuito físico.
    opciones_reales = {"bias": True}
    if ota_model is not None:
        opciones_reales["ota_model"] = ota_model
    gbw_real = ()
    if opamp is not None or ota_model is not None:
        puntos_gbw = list(bordes_paso) + list(bordes_rechazo)
        for bajo_b, alto_b in paso:
            tope = min(alto_b, bajo_b * Decimal(10)) if r != "paso_bajo" else alto_b
            puntos_gbw.extend(_geomspace(bajo_b, tope, 7))
        if r == "paso_todo":
            puntos_gbw = list(_geomspace(fp_d / Decimal(10), fp_d * Decimal(10), 9))
        # Sin ro, cada etapa sale por una fuente controlada ideal (E del
        # macromodelo) y la cascada es el producto de las etapas (MNA en s,
        # rápido); con ro, la cascada entera (la etapa siguiente carga). En
        # los bordes, la cascada entera con el motor de alterna contrasta los
        # dos caminos.
        reales = _h_etapas_s(etapas, opamp, tuple(puntos_gbw), **opciones_reales)
        gbw_real = tuple(
            (f, None if h is None
             else -_db((h * DecimalComplex(ajuste_con_signo, _CERO))
                       .modulus()), motivo)
            for f, (h, motivo) in zip(puntos_gbw, reales))
        bordes_gbw = tuple(bordes_paso) + tuple(bordes_rechazo)
        if not bordes_gbw:
            bordes_gbw = (fp_d,)
        try:
            cascada_ac = _h_mna(
                _circuito(etapas, f"filtro-{r}-gbw", opamp, **opciones_reales),
                bordes_gbw)
        except Exception as exc:  # noqa: BLE001 - se declara
            cascada_ac = [(None, f"MNA: {exc}")] * len(bordes_gbw)
        por_etapas = _h_etapas_s(etapas, opamp, bordes_gbw, **opciones_reales)
        gbw_contraste = []
        for (h_ac, m_ac), (h_s, m_s) in zip(cascada_ac, por_etapas):
            if h_ac is None or h_s is None:
                gbw_contraste.append((None, m_ac or m_s))
            else:
                gbw_contraste.append(((h_ac - h_s).modulus() / h_s.modulus(), ""))

    # Condensadores conmutados: la red con interruptores, por cargas.
    sc_info = None
    if fclk_d is not None:
        o_fp, o_fs, o_fp2, o_fs2 = originales
        if r in ("paso_bajo", "paso_alto"):
            o_paso, o_rech = (o_fp,), (o_fs,)
        elif r in ("paso_banda", "rechazo_banda"):
            o_paso, o_rech = (o_fp, o_fp2), (o_fs, o_fs2)
        else:
            o_paso, o_rech = (o_fp,), ()
        o_bandas = _bandas(r, o_fp, o_fs, o_fp2, o_fs2)
        sc_info = _analiza_sc(etapas, fclk_d, tf, ajuste_con_signo, r,
                              o_paso, o_rech, *o_bandas,
                              _DB3 if t == "bessel" else ap_d, as_d, sc_modo,
                              q_inj=q_inj_d, gbw=gbw_sc)

    # Monte Carlo de tolerancias (ola 26).
    mc_info = None
    if monte_carlo is not None:
        muestras = int(_decimal(monte_carlo, "muestras de Monte Carlo"))
        if muestras < 10 or muestras > 100000:
            raise EntradaInvalida("Monte Carlo: entre 10 y 100 000 muestras")
        if distribucion not in ("uniforme", "normal"):
            raise EntradaInvalida("distribución: uniforme o normal")
        if fclk_d is not None or r == "paso_todo":
            mc_info = {"filas": [_fila("Monte Carlo", "no se ofrece", "",
                                       "ni en condensadores conmutados ni en paso todo")],
                       "verificacion": []}
        else:
            nominales = etapas_serie or etapas
            mc_info = _monte_carlo(
                nominales, muestras, int(semilla), distribucion,
                {"R": tol_r_d, "C": tol_c_d, "G": tol_g_d}, ajuste_con_signo,
                bordes_paso, bordes_rechazo, paso, rechazo,
                _DB3 if t == "bessel" else ap_d, as_d,
                sensibilidades if not etapas_serie else _sensibilidades(etapas_serie))

    # Op-amp real y límites del OTA: excursión, slew rate, offset y ruido
    # (olas 24, 27, 29, 30 y 31). La lectura real usa un netlist aparte.
    op_info = None
    pide_op = any(x is not None for x in (sr_d, vsat_d, vos_d, ib_d, en_d,
                                          in_d, ota_sr_d, ota_vsat_d))
    if pide_op and fclk_d is None:
        from academic_core.domain.circuits.circuits.filtros_opamp import (
            analiza_opamps,
        )
        rejilla = _geomspace(bajo / Decimal(100), alto * Decimal(10), 60)
        op_info = analiza_opamps(etapas, circuito_etapa, rejilla,
                                 ajuste=ajuste, vin_pico=vin_d, vos=vos_d,
                                 ib=ib_d, en=en_d, in_noise=in_d,
                                 temperatura=temp_d, bias=True,
                                 ota_model=ota_model, opamp=opamp,
                                 circuito_cascada=circuito_cascada)

    # Escalera LC doblemente terminada (contraste pasivo).
    lc_info = None
    if lc:
        lc_info = _analiza_lc(proto, r, fp_d, f0_d, ancho_d,
                              _positivo(r0, "R0"), tf, frecuencias)

    # ---------------- Filas ----------------
    referencia = {
        "paso_bajo": ("Ganancia en continua", "H(0)"),
        "paso_alto": ("Ganancia a alta frecuencia", "H(∞)"),
        "paso_banda": ("Ganancia en el centro", "H(jω0)"),
        "rechazo_banda": ("Ganancia en continua", "H(0) = H(∞)"),
        "paso_todo": ("Módulo", "|H(jω)| = 1"),
    }[r]
    filas = [
        _fila("Solver", "CI-AN-FILT", "", "§10.11 (olas 13 y 16–26)"),
        _fila("Tipo", t, "", _NOMBRE_TIPO[t]),
        _fila("Respuesta", _NOMBRE_RESPUESTA[r], "",
              "paso bajo / alto / banda / rechazo / todo"),
        _fila("Tecnología", tecnologia, "", _NOMBRE_TECNOLOGIA[tecnologia]),
        _fila("Orden", orden_total, "",
              ("mínimo por Ap y As" if n_exacto is not None
               else "dado por el usuario")
              if r not in ("paso_banda", "rechazo_banda")
              else "2·n del prototipo"),
    ]
    if r in ("paso_banda", "rechazo_banda"):
        filas.append(_fila("Orden del prototipo", n_d, "",
                           "mínimo por Ap y As" if n_exacto is not None
                           else "dado por el usuario"))
        nombres = (("fs1", fs_d), ("fp1", fp_d), ("fp2", fp2_d), ("fs2", fs2_d))
        if r == "rechazo_banda":
            nombres = (("fp1", fp_d), ("fs1", fs_d), ("fs2", fs2_d), ("fp2", fp2_d))
        filas.extend(_fila(nombre, valor, "Hz", "especificación")
                     for nombre, valor in nombres)
        filas.extend([
            _fila("f0", f0_d, "Hz", "√(fp1·fp2), centro geométrico"),
            _fila("Ancho de banda B", ancho_d, "Hz", "fp2 − fp1"),
            _fila("Q del filtro", f0_d / ancho_d, "", "f0/B"),
        ])
    elif r == "paso_todo":
        filas.append(_fila("fp", fp_d, "Hz", "escala de los polos"))
    else:
        filas.extend([_fila("fp", fp_d, "Hz", "especificación"),
                      _fila("fs", fs_d, "Hz", "especificación")])
    if r != "paso_todo":
        filas.extend([_fila("Ap pedido", ap_d, "dB", "especificación"),
                      _fila("As pedido", as_d, "dB", "especificación")])
        if r != "paso_bajo":
            filas.append(_fila(
                "Ωs del prototipo", omega_s, "",
                {"paso_alto": "fp/fs",
                 "paso_banda": "min |f² − f0²|/(B·f) en fs1 y fs2",
                 "rechazo_banda": "min B·f/|f0² − f²| en fs1 y fs2"}[r]))
        if proto.omega_s is not None and t == "eliptico":
            filas.append(_fila("Ωs efectivo del prototipo", proto.omega_s, "",
                               "ecuación del grado: As exacto ahí (≤ Ωs)"))
        filas.extend([
            _fila("Atenuación en fp", ap_real, "dB",
                  "la mayor en los bordes de paso"),
            _fila("Atenuación en fs", as_real, "dB",
                  "la menor en los bordes de rechazo"),
            _fila("Ganancia máxima", _UNO, "", "normalizada"),
        ])
    filas.append(_fila(referencia[0], ganancia if r != "paso_todo" else _UNO,
                       "", referencia[1]))
    if n_exacto is not None:
        filas.append(_fila("n mínimo exacto", n_exacto, "",
                           "fórmula de la aproximación"))
    if q_maxima is not None:
        filas.append(_fila("Q máximo", q_maxima, "", "sección más selectiva"))
    if ceros:
        filas.append(_fila("Ceros", len(ceros), "",
                           "en el eje jω y en el origen"))
    if r == "paso_todo":
        filas.append(_fila("Retardo de grupo en continua", _retardo(
            ceros, polos, _CERO), "s", "2·Σ(−1/p): el doble que el paso bajo"))
    if ganancia != 1 and r in ("paso_bajo", "paso_alto"):
        filas.append(_fila("Atenuador de entrada", ganancia, "",
                           "1/√(1+ε²): normaliza el máximo de banda"))
    if not bilineal and (abs(ajuste - ganancia) > Decimal("1e-30") * max(_UNO, ganancia)
                         or r not in ("paso_bajo", "paso_alto")):
        filas.append(_fila("Ganancia de ajuste", ajuste, "",
                           "lo que las etapas no dan en la referencia; "
                           "no se dibuja"))
    if optimiza_bordes:
        filas.append(_fila("fp1 pedida", bordes_pedidos[0], "Hz", "especificación"))
        filas.append(_fila("fp2 pedida", bordes_pedidos[1], "Hz", "especificación"))
        filas.append(_fila("Bordes de paso optimizados", f"{fp_d} – {fp2_d}", "Hz",
                           "maximizan Ωs; quedan dentro de los pedidos, que "
                           "siguen cubiertos"))
    if retardo_d is not None:
        filas.append(_fila("Retardo objetivo en continua", retardo_d, "s",
                           "fija fp: τ(0) ∝ 1/ωp"))
    if tecnologia == "gic":
        sin_gic = [i for i, e in enumerate(etapas, start=1)
                   if e.q is not None and not e.topologia.startswith("gic")]
        if sin_gic:
            filas.append(_fila(
                "Etapas sin realización GIC", ", ".join(map(str, sin_gic)), "",
                "notch con ωz ≠ ω0 o paso todo: no hay GIC de un nudo para "
                "ese numerador; van por KHN"))
    if inversiones:
        filas.append(_fila("Etapas inversoras", inversiones, "",
                           "la fase lleva 180° más si el número es impar"))
    if metricas.motivo:
        filas.append(_fila("Escalón", "no aplica" if r != "paso_bajo"
                           else "no disponible", "", metricas.motivo))
    for i, etapa in enumerate(etapas, start=1):
        filas.append(_fila(f"Etapa {i} · topología", etapa.topologia, "",
                           "RC/CR, Sallen-Key, MFB, Tow-Thomas, KHN o paso todo"))
        filas.append(_fila(f"Etapa {i} · f0", etapa.f0, "Hz", "polo(s)"))
        if etapa.q is not None:
            filas.append(_fila(f"Etapa {i} · Q", etapa.q, "", "polo(s)"))
        if etapa.fz is not None:
            filas.append(_fila(f"Etapa {i} · fz", etapa.fz, "Hz", "cero en jω"))
        filas.extend(
            _fila(f"Etapa {i} · {nombre}", valor, unidad, "componente")
            for nombre, valor, unidad in etapa.componentes)
    # Sensibilidades y peor caso lineal.
    for i, etapa in enumerate(etapas, start=1):
        propias = [s for s in sensibilidades if s.etapa == i]
        tolerancia = {"R": tol_r_d, "C": tol_c_d, "G": tol_g_d}
        dw = sum(abs(s.s_w0) * tolerancia[s.componente[0]] for s in propias)
        filas.append(_fila(f"Etapa {i} · Δf0/f0 peor caso", dw, "",
                           f"Σ|S^ω0|·tol (R ±{tol_r_d}, C ±{tol_c_d}, "
                           f"gm ±{tol_g_d}), lineal"))
        if etapa.q is not None:
            dq = sum(abs(s.s_q) * tolerancia[s.componente[0]] for s in propias)
            filas.append(_fila(f"Etapa {i} · ΔQ/Q peor caso", dq, "",
                               "Σ|S^Q|·tol, lineal"))
    if etapas_serie:
        for i, (etapa, redondeada) in enumerate(zip(etapas, etapas_serie),
                                                start=1):
            filas.append(_fila(f"Serie · etapa {i} · f0", redondeada.f0, "Hz",
                               f"con valores {serie_r or '-'} / {serie_c or '-'}"))
            if redondeada.q is not None:
                filas.append(_fila(f"Serie · etapa {i} · Q", redondeada.q, "",
                                   "con valores de la serie"))
            filas.extend(
                _fila(f"Serie · etapa {i} · {nombre}", valor, unidad,
                      "valor de la serie")
                for nombre, valor, unidad in redondeada.componentes)
        if serie_resumen[0] is not None:
            filas.append(_fila("Serie · atenuación en fp", serie_resumen[0],
                               "dB", "la mayor en los bordes de paso"))
            filas.append(_fila("Serie · atenuación en fs", serie_resumen[1],
                               "dB", "la menor en los bordes de rechazo"))
    if sc_info is not None:
        filas.extend(sc_info["filas"])
    if lc_info is not None:
        filas.extend(lc_info["filas"])
    if mc_info is not None:
        filas.extend(mc_info["filas"])
    if pide_op and fclk_d is not None:
        filas.append(_fila("Op-amp real (SR, offset, ruido)", "no se modela", "",
                           "en condensadores conmutados no aplica el análisis "
                           "continuo"))
    if op_info is not None:
        etiqueta_op = "OTA" if tecnologia == "ota" else "Op-amp real"
        filas.append(_fila(f"{etiqueta_op} · Vp de entrada", vin_d, "V",
                           "senoide (dato)"))
        exactas = {e for e, _a, _f in op_info.excursion_exacta}
        # Con el modelo no ideal del OTA o el macromodelo del op-amp la salida
        # real puede superar a la de diseño: se conserva también la muestra de
        # `out` como contraste.
        conservar_out = ((tecnologia == "ota" and ota_model is not None)
                         or (tecnologia != "ota" and opamp is not None))
        for etapa_i, nudo, amp, f in op_info.excursion:
            if nudo == "out" and etapa_i in exactas and not conservar_out:
                continue
            filas.append(_fila(f"{etiqueta_op} · excursión etapa {etapa_i} ({nudo})",
                               amp, "V", f"máximo muestreado, en {f:.5g} Hz"))
        for etapa_i, amp, f in op_info.excursion_exacta:
            filas.append(_fila(
                f"{etiqueta_op} · excursión etapa {etapa_i} (out, exacta)",
                amp, "V", f"máximo exacto de la H(s) de diseño, en {f:.5g} Hz"))
        for etapa_i, amp, f in op_info.excursion_real:
            filas.append(_fila(
                f"{etiqueta_op} · excursión etapa {etapa_i} (out, exacta real)",
                amp, "V", f"máximo exacto del netlist real, en {f:.5g} Hz"))
        filas.append(_fila(
            f"{etiqueta_op} · slew rate necesario", op_info.sr_necesario, "V/s",
            "exacto en la salida de cada etapa cuando se certifica; muestreo "
            "en el resto y en los nudos internos"
            + (f"; real = {op_info.sr_real} V/s" if op_info.sr_real is not None
               else "")
            + (f" ({op_info.exacto_motivo})" if op_info.exacto_motivo else "")
            + (f" ({op_info.real_motivo})" if op_info.real_motivo else "")))
        if vos_d is not None or ib_d is not None:
            filas.append(_fila(f"{etiqueta_op} · offset a la salida (peor caso)",
                               op_info.offset if op_info.offset is not None
                               else "no definido", "V",
                               op_info.offset_motivo or
                               f"Σ|contribuciones| con Vos = {vos_d} V, Ib = {ib_d} A"))
        if en_d is not None or in_d is not None:
            densidad_fp = min(op_info.ruido_densidad,
                              key=lambda x: abs(x[0] - fp_d))
            fuentes = []
            if en_d is not None:
                fuentes.append(f"en = {en_d} V/√Hz")
            if in_d is not None:
                fuentes.append(f"in = {in_d} A/√Hz")
            filas.append(_fila(f"{etiqueta_op} · ruido en {densidad_fp[0]:.5g} Hz",
                               densidad_fp[1], "V/√Hz",
                               ", ".join(fuentes) + f" y 4kTR a {temp_d} K"))
            filas.append(_fila(f"{etiqueta_op} · ruido eficaz a la salida",
                               op_info.ruido_rms, "V", op_info.ruido_motivo))
    if gbw_ignorada:
        filas.append(_fila("GBW", "asentamiento por fase", "",
                           "en condensadores conmutados la GBW no es un polo "
                           "continuo: limita el asentamiento de cada fase "
                           "(α = 1 − exp(−π·GBW/fclk), ver fila SC)"))
    if bilineal:
        o_fp, o_fs, o_fp2, o_fs2 = originales
        for nombre, pedida, usada in (("fp", o_fp, fp_d), ("fs", o_fs, fs_d),
                                      ("fp2", o_fp2, fp2_d), ("fs2", o_fs2, fs2_d)):
            if pedida is not None and r != "paso_todo" or nombre == "fp":
                filas.append(_fila(f"{nombre} predistorsionada", usada, "Hz",
                                   f"(fclk/π)·tan(π·{pedida}/fclk): el prototipo "
                                   "continuo se diseña ahí"))
    if gbw_d is not None:
        filas.append(_fila("GBW necesaria", necesidad, "Hz",
                           "20·f0·Q de la sección más exigente"))
        filas.append(_fila("GBW disponible", gbw_d, "Hz", "dato"))
        filas.append(_fila("Margen GBW", gbw_d / necesidad, "", "GBW/necesidad"))
        filas.append(_fila("Desplazamiento estimado por GBW", error_gbw, "",
                           "≈f0·Q/GBW (regla práctica), no simulación"))
        partes = ["polo dominante por GBW"]
        if opamp is not None and opamp.f2 is not None:
            partes.append(f"segundo polo en {opamp.f2} Hz")
        if opamp is not None and opamp.ro is not None:
            partes.append(f"ro = {opamp.ro} Ω (la cascada se resuelve entera: "
                          "la etapa siguiente carga)" if len(etapas) > 1
                          else f"ro = {opamp.ro} Ω")
        if opamp is not None and opamp.cmrr is not None:
            partes.append(f"CMRR = {opamp.cmrr}")
        filas.append(_fila("Op-amp real · A0", a0_d, "",
                           "macromodelo en el MNA: " + ", ".join(partes)))
        desviaciones = [abs(aten - _atenuacion(tf, f))
                        for f, aten, _m in gbw_real if aten is not None]
        if desviaciones:
            filas.append(_fila("Op-amp real · desviación máxima frente al ideal",
                               max(desviaciones), "dB",
                               "en los bordes y la banda de paso muestreada"))
        for f, aten, motivo in gbw_real:
            filas.append(_fila(f"Op-amp real · atenuación en {f:.6g} Hz",
                               aten if aten is not None else "sin valor",
                               "dB", motivo or "MNA con GBW finita"))

    # ---------------- Verificación ----------------
    verificacion = []
    if n_exacto is not None:
        verificacion.append((
            "el orden es el mínimo que cumple las dos atenuaciones",
            n_d == int(n_exacto.to_integral_value(rounding="ROUND_CEILING")),
            f"n exacto = {n_exacto}; n = {n_d}"))
    tol = Decimal("1e-7")
    if r != "paso_todo":
        aten_paso = [_atenuacion(tf, f) for f in bordes_paso]
        if t == "bessel":
            ok_paso = all(abs(a - _DB3) <= tol for a in aten_paso)
            regla = "= 3,0103 dB (Bessel)"
        elif t == "chebyshev2":
            ok_paso = all(a <= ap_d + tol for a in aten_paso)
            regla = f"≤ {ap_d} dB (Chebyshev II: As exacto en fs)"
        else:
            ok_paso = all(abs(a - ap_d) <= tol for a in aten_paso)
            regla = f"= {ap_d} dB"
        verificacion.append((
            "la atenuación en fp es la pedida", ok_paso,
            "; ".join(f"|H(j2π·{f})| = −{a} dB"
                      for f, a in zip(bordes_paso, aten_paso)) + f"; {regla}"))
        aten_rechazo = [_atenuacion(tf, f) for f in bordes_rechazo]
        verificacion.append((
            "la atenuación en fs alcanza As",
            all(a >= as_d - tol for a in aten_rechazo),
            "; ".join(f"|H(j2π·{f})| = −{a} dB"
                      for f, a in zip(bordes_rechazo, aten_rechazo))
            + f"; se pedía ≥ {as_d} dB"))
        _minp, maxp, np_ = _muestreo(tf, paso)
        limite_paso = _DB3 if t == "bessel" else ap_d
        verificacion.append((
            "en la banda de paso muestreada la atenuación no pasa de Ap",
            maxp <= limite_paso + tol,
            f"máximo = {maxp} dB en {np_} puntos (muestreo: evidencia en esos "
            "puntos, no prueba)"))
        minr, _maxr, nr_ = _muestreo(tf, rechazo)
        verificacion.append((
            "en la banda de rechazo muestreada la atenuación alcanza As",
            minr >= as_d - tol,
            f"mínimo = {minr} dB en {nr_} puntos (muestreo: evidencia en esos "
            "puntos, no prueba)"))
        ok_p, texto_p, ok_r, texto_r = _demuestra_bandas(
            tf, r, fp_d, fs_d, fp2_d, fs2_d, limite_paso, as_d)
        verificacion.append((
            "demostrado en toda la banda de paso: la atenuación no pasa de Ap "
            "(Sturm, exacto)", ok_p, texto_p))
        verificacion.append((
            "demostrado en toda la banda de rechazo: la atenuación alcanza As "
            "(Sturm, exacto)", ok_r, texto_r))
    else:
        desviacion = max(abs(tf.evaluate(DecimalComplex(_CERO, _w(f))).modulus()
                             - _UNO)
                         for f in _geomspace(fp_d / Decimal(1000),
                                             fp_d * Decimal(1000), 60))
        verificacion.append((
            "el módulo es 1 en todas las frecuencias muestreadas",
            desviacion <= Decimal("1e-30"),
            f"máx ||H|−1| = {desviacion} en 60 puntos de fp/1000 a 1000·fp"))
        verificacion.append((
            "cada cero es el espejo de un polo",
            all(any((z - DecimalComplex(-p.re, p.im)).modulus()
                    <= Decimal("1e-40") * p.modulus() for p in polos)
                for z in ceros),
            f"{len(ceros)} ceros en −p̄"))
    verificacion.append((
        "todos los polos están en el semiplano izquierdo",
        all(p.re < 0 for p in polos),
        f"Re(p) < 0 para los {len(polos)} polos"))
    # Raíces del denominador y del numerador con el motor de control, sobre
    # el polinomio en z = s/ωref (con los polos a miles de rad/s y agrupados,
    # Durand-Kerner sin escalar tardaba decenas de segundos).
    w_ref = _w(f0_d if f0_d is not None else fp_d)

    def raices_escaladas(coefs: tuple) -> tuple:
        escalados = tuple(coef / ctx.power(w_ref, k)
                          for k, coef in enumerate(coefs))
        resultado = durand_kerner_roots(make_polynomial(escalados))
        if resultado.status != "completed":
            return None
        return tuple(raiz * DecimalComplex(w_ref, _CERO)
                     for raiz in resultado.roots)

    def distancia(objetivo: tuple, halladas: tuple | None) -> Decimal | None:
        if halladas is None:
            return None
        return max((min((x - y).modulus() for y in halladas) for x in objetivo),
                   default=_CERO)

    escala_polos = max(p.modulus() for p in polos)
    d_polos = distancia(polos, raices_escaladas(tf.den.coeffs))
    verificacion.append((
        "las raíces del denominador coinciden con los polos sintetizados",
        d_polos is not None and d_polos <= Decimal("1e-12") * escala_polos,
        f"error máximo = {d_polos} rad/s"))
    finitos = tuple(z for z in ceros if z.modulus() != 0)
    if finitos:
        coefs = tf.num.coeffs
        while coefs and coefs[-1] == 0:
            coefs = coefs[:-1]
        d_ceros = distancia(finitos, raices_escaladas(coefs))
        verificacion.append((
            "las raíces del numerador coinciden con los ceros sintetizados",
            d_ceros is not None
            and d_ceros <= Decimal("1e-12") * max(z.modulus() for z in finitos),
            f"error máximo = {d_ceros} rad/s"))
    error_db = _CERO
    for f in frecuencias:
        ideal = tf.evaluate(DecimalComplex(_CERO, _w(f))).modulus()
        real = tf_realizado.evaluate(DecimalComplex(_CERO, _w(f))).modulus()
        if ideal > 0 and real > 0:
            error_db = max(error_db, abs(_db(ideal) - _db(real)))
    if not bilineal:
        # En SC exacto las secciones son H(z), no H(s): su contraste va en z.
        verificacion.append((
            "la topología realizada reproduce la magnitud ideal "
            "(con el atenuador o el ajuste declarados)",
            error_db <= tol,
            f"error máximo = {error_db} dB en "
            + ", ".join(str(f) for f in frecuencias) + " Hz"))
    peor_etapa = max((p.error_relativo for puntos in mna_etapas
                      for p in puntos if p.error_relativo is not None),
                     default=None)
    fallos_etapa = [p.motivo for puntos in mna_etapas for p in puntos
                    if not p.coincide]
    verificacion.append((
        "cada etapa: su netlist resuelta por MNA reproduce su H(s)",
        not fallos_etapa and bool(mna_etapas),
        (f"error relativo máximo = {peor_etapa}; tolerancia {_TOL_MNA}"
         if not fallos_etapa else
         f"{len(fallos_etapa)} punto(s) no coinciden"
         + (f": {fallos_etapa[0]}" if fallos_etapa[0] else ""))))
    peor_cascada = max((p.error_relativo for p in mna_cascada
                        if p.error_relativo is not None), default=None)
    fallos_cascada = [p for p in mna_cascada if not p.coincide]
    verificacion.append((
        "la cascada entera (equivalente continuo del SC) resuelta por MNA "
        "reproduce el producto de sus etapas" if bilineal else
        "la cascada entera resuelta por MNA reproduce el H(s) ideal",
        not fallos_cascada,
        (f"error relativo máximo = {peor_cascada} con ajuste "
         f"{ajuste_con_signo} ({inversiones} etapa(s) inversora(s))"
         if not fallos_cascada else
         f"{len(fallos_cascada)} punto(s) no coinciden"
         + (f": {fallos_cascada[0].motivo}" if fallos_cascada[0].motivo
            else f"; error máximo = {peor_cascada}"))))
    # Frecuencias naturales de cada etapa con op-amp ideal: deben ser los
    # polos de su H(s) (y, en el FDNR, un polo en el origen declarado).
    naturales_ok = True
    peor_natural = _CERO
    detalle_naturales = []
    for i, etapa in enumerate(etapas, start=1):
        polos_i, motivo_i = frecuencias_naturales(etapa)
        ok_i, err_i, origen_i = _compara_naturales(etapa, polos_i)
        permitido = 1 if etapa.topologia == "gic-pb" else 0
        ok_i = ok_i and origen_i <= permitido
        naturales_ok = naturales_ok and ok_i
        if err_i is not None:
            peor_natural = max(peor_natural, err_i)
        if not ok_i:
            detalle_naturales.append(f"etapa {i}: {motivo_i or 'no coinciden'}")
        elif origen_i:
            detalle_naturales.append(
                f"etapa {i}: más un polo en el origen (nudo sin camino de "
                "continua del FDNR)")
    verificacion.append((
        "cada etapa: las frecuencias naturales de su circuito (MNA en s) son "
        "los polos de su H(s)",
        naturales_ok,
        f"error relativo máximo = {peor_natural}"
        + ("; " + "; ".join(detalle_naturales) if detalle_naturales else "")))
    verificacion.append((
        "el retardo de grupo es no negativo",
        all(p.retardo_s >= 0 for p in bode),
        "fórmula analítica de polos y ceros"))
    diferencias = []
    for f in (fp_d, (bajo * alto).sqrt(), alto):
        w = _w(f)
        if any(abs(z.im - w) <= w * Decimal("1e-6") for z in ceros):
            continue
        analitico = _retardo(ceros, polos, w)
        numerico = _retardo_numerico(tf, w)
        diferencias.append(abs(analitico - numerico) / max(abs(analitico),
                                                           Decimal("1e-30")))
    verificacion.append((
        "el retardo analítico coincide con la derivada numérica de la fase",
        bool(diferencias) and max(diferencias) <= Decimal("1e-15"),
        f"diferencia relativa máxima = {max(diferencias) if diferencias else None}"))
    # Sensibilidades: homogeneidad (ω0 ∝ 1/(R·C), Q sin dimensiones).
    sumas_ok = True
    detalle_sumas = []
    for i, etapa in enumerate(etapas, start=1):
        propias = [s for s in sensibilidades if s.etapa == i]
        # ω0 ∝ 1/(R·C) y ∝ gm/C: escalar todas las R (o todas las C) por λ
        # divide ω0 por λ; escalar todas las gm lo multiplica.
        hay_r = any(s.componente.startswith("R") for s in propias)
        hay_g = any(s.componente.startswith("G") for s in propias)
        sr = sum(s.s_w0 for s in propias if s.componente.startswith("R"))
        sc = sum(s.s_w0 for s in propias if s.componente.startswith("C"))
        sg = sum(s.s_w0 for s in propias if s.componente.startswith("G"))
        # En un SC ω0 depende de cocientes de capacidades y de fclk:
        # escalar todas las C no la cambia.
        objetivo_c = 0 if etapa.topologia in ("sc-1", "sc-biquad") else -1
        ok = (abs(sc - objetivo_c) <= Decimal("1e-15")
              and (not hay_r or abs(sr + 1) <= Decimal("1e-15"))
              and (not hay_g or abs(sg - 1) <= Decimal("1e-15")))
        if etapa.q is not None:
            for letra in ("R", "C", "G"):
                suma_q = sum(s.s_q for s in propias
                             if s.componente.startswith(letra))
                ok = ok and abs(suma_q) <= Decimal("1e-15")
        sumas_ok = sumas_ok and ok
        detalle_sumas.append(
            f"etapa {i}: ΣS^ω0_C = {sc:.3}"
            + (f", ΣS^ω0_R = {sr:.3}" if hay_r else "")
            + (f", ΣS^ω0_G = {sg:.3}" if hay_g else ""))
    verificacion.append((
        "las sensibilidades cumplen la homogeneidad (ΣS^ω0_R = ΣS^ω0_C = −1, "
        "ΣS^ω0_G = +1, ΣS^Q = 0)",
        sumas_ok, "; ".join(detalle_sumas)))
    if serie_resumen is not None:
        mna_serie = serie_resumen[4]
        verificacion.append((
            "con valores de la serie, el netlist resuelto por MNA reproduce "
            "su H(s)",
            all(p.coincide for p in mna_serie),
            f"{len(mna_serie)} frecuencias"))
        if serie_resumen[0] is not None:
            _mp, maxp_s, _n1 = serie_resumen[2]
            minr_s, _mr, _n2 = serie_resumen[3]
            limite_paso = _DB3 if t == "bessel" else ap_d
            verificacion.append((
                "con valores de la serie se sigue cumpliendo Ap y As "
                "(bordes y muestreo)",
                maxp_s <= limite_paso + tol and minr_s >= as_d - tol,
                f"paso: máx {maxp_s} dB; rechazo: mín {minr_s} dB"))
            ok_ps, texto_ps, ok_rs, texto_rs = _demuestra_bandas(
                tf_serie, r, fp_d, fs_d, fp2_d, fs2_d, limite_paso, as_d)
            verificacion.append((
                "con valores de la serie, demostrado en todas las bandas "
                "(Sturm, exacto)", ok_ps and ok_rs,
                f"paso: {texto_ps}; rechazo: {texto_rs}"))
        if serie_global and bordes_paso:
            limite_g = _DB3 if t == "bessel" else ap_d
            base_g = tuple(_etapa_redondeada(e, serie_r, serie_c, serie_optima)
                           for e in etapas)
            c_base = _coste_cascada(list(base_g), etapas, bordes_paso,
                                    bordes_rechazo, limite_g, as_d)
            c_glob = _coste_cascada(list(etapas_serie), etapas, bordes_paso,
                                    bordes_rechazo, limite_g, as_d)
            verificacion.append((
                "la búsqueda global de la serie E no empeora el coste del "
                "filtro entero (violación de Ap/As en los bordes)",
                c_glob <= c_base,
                f"por sección: {c_base}; global: {c_glob}; es un descenso "
                "coordenado, no una prueba de optimalidad global"))
    if opamp is not None or ota_model is not None:
        if gbw_d is not None:
            verificacion.append((
                "la GBW disponible cubre 20·f0·Q",
                gbw_d >= necesidad,
                f"GBW = {gbw_d} Hz; necesaria = {necesidad} Hz"))
            verificacion.append((
                "el desplazamiento estimado por GBW es ≤ 5 %",
                error_gbw <= Decimal("0.05"),
                f"≈f0·Q/GBW = {error_gbw} (regla práctica, no simulación)"))
        sin_valor = [f for f, aten, _m in gbw_real if aten is None]
        if r == "paso_todo":
            ok_real = not sin_valor and all(
                abs(aten) <= Decimal("0.1") for _f2, aten, _m in gbw_real)
            texto = "|H| dentro de ±0,1 dB de fp/10 a 10·fp"
        else:
            n_paso = len(bordes_paso)
            n_rech = len(bordes_rechazo)
            paso_real = [a for i, (_f2, a, _m) in enumerate(gbw_real)
                         if (i < n_paso or i >= n_paso + n_rech) and a is not None]
            rech_real = [a for i, (_f2, a, _m) in enumerate(gbw_real)
                         if n_paso <= i < n_paso + n_rech and a is not None]
            limite_paso = _DB3 if t == "bessel" else ap_d
            ok_real = (not sin_valor
                       and all(a <= limite_paso + tol for a in paso_real)
                       and all(a >= as_d - tol for a in rech_real))
            texto = (f"paso: máx {max(paso_real) if paso_real else None} dB; "
                     f"rechazo: mín {min(rech_real) if rech_real else None} dB")
        errores_c = [e for e, _m in gbw_contraste if e is not None]
        verificacion.append((
            "con op-amps reales, la cascada por el motor de alterna coincide "
            + ("con el MNA en s de la cascada entera (ro: hay carga entre "
               "etapas)" if _hay_carga(etapas, opamp)
               else "con el producto de las etapas (MNA en s)"),
            len(errores_c) == len(gbw_contraste)
            and max(errores_c) <= _TOL_MNA,
            f"error relativo máximo = {max(errores_c) if errores_c else None} "
            f"en {len(gbw_contraste)} borde(s)"))
        estables = True
        detalle_estab = []
        peor_re = None
        # Sin carga, las frecuencias naturales de la cascada son las de las
        # etapas (matriz triangular por bloques); con ro, las de la cascada
        # entera, que se calculan como una sola «etapa».
        if _hay_carga(etapas, opamp):
            from academic_core.domain.circuits.circuits.filtros_mna_s import (
                MnaS,
            )

            def _naturales_cascada():
                try:
                    return MnaS(circuito_cascada(etapas, opamp,
                                                 **opciones_reales)).polos(
                        _w(min(e.f0 for e in etapas))), ""
                except EntradaInvalida as exc:
                    return None, str(exc)
            grupos = [("cascada", _naturales_cascada)]
        else:
            grupos = [(f"etapa {i}",
                       lambda etapa=etapa: frecuencias_naturales(
                           etapa, opamp, **opciones_reales))
                      for i, etapa in enumerate(etapas, start=1)]
        for nombre_g, calcula in grupos:
            polos_i, motivo_i = calcula()
            if polos_i is None:
                estables = False
                detalle_estab.append(f"{nombre_g}: {motivo_i}")
                continue
            re_max = max(p.re for p in polos_i)
            peor_re = re_max if peor_re is None else max(peor_re, re_max)
            if re_max >= 0:
                estables = False
                detalle_estab.append(
                    f"{nombre_g}: Re(p) máx = {re_max} rad/s"
                    + (" (polo en el origen: nudo sin camino de continua)"
                       if re_max == 0 else ""))
        verificacion.append((
            "con el modelo real (macromodelo del op-amp, OTA no ideal y "
            "polarización del FDNR), cada etapa es estable",
            estables,
            f"Re(p) máx = {peor_re} rad/s"
            + ("; " + "; ".join(detalle_estab) if detalle_estab else "")))
        etiqueta_real = (("con op-amps de GBW finita (un polo, MNA) se sigue "
                          "cumpliendo la especificación" if opamp.f2 is None
                          else "con op-amps de GBW finita y segundo polo (MNA) "
                          "se sigue cumpliendo la especificación")
                         if opamp is not None else
                         "con OTA no ideal (ro, GBW) se sigue cumpliendo la "
                         "especificación")
        verificacion.append((
            etiqueta_real,
            ok_real,
            texto + (f"; {len(sin_valor)} punto(s) sin valor" if sin_valor
                     else "")))

    if sc_info is not None:
        verificacion.extend(sc_info["verificacion"])
    if lc_info is not None:
        verificacion.extend(lc_info["verificacion"])
    if mc_info is not None:
        verificacion.extend(mc_info["verificacion"])
    if op_info is not None:
        etiqueta_op = "OTA" if tecnologia == "ota" else "op-amp"
        sr_lim = ota_sr_d if tecnologia == "ota" else sr_d
        vsat_lim = ota_vsat_d if tecnologia == "ota" else vsat_d
        if sr_lim is not None:
            detalle_sr = f"SR = {sr_lim} V/s; necesario = {op_info.sr_necesario} V/s"
            if op_info.sr_exacto is not None:
                detalle_sr += f"; diseño = {op_info.sr_exacto} V/s"
            if op_info.sr_real is not None:
                detalle_sr += f"; real = {op_info.sr_real} V/s"
            verificacion.append((
                f"el slew rate del {etiqueta_op} cubre el necesario (exacto en "
                "la salida de cada etapa cuando se certifica; muestreo en el "
                "resto)",
                sr_lim >= op_info.sr_necesario,
                detalle_sr + (f" ({op_info.real_motivo})"
                              if op_info.real_motivo else "")))
        if vsat_lim is not None:
            mayor = max((a for _e, _n, a, _f in op_info.excursion),
                        default=_CERO)
            mayor = max([mayor] + [a for _e, a, _f in op_info.excursion_exacta])
            mayor = max([mayor] + [a for _e, a, _f in op_info.excursion_real])
            sujeto = "del OTA" if tecnologia == "ota" else "de op-amp"
            verificacion.append((
                f"ninguna salida {sujeto} pasa de Vsat (exacto en la salida de "
                "cada etapa cuando se certifica; muestreo en el resto y en los "
                "nudos internos)",
                mayor <= vsat_lim, f"máximo = {mayor} V; Vsat = {vsat_lim} V"))

    transformacion = {
        "paso_bajo": "s → s/ωp",
        "paso_alto": "s → ωp/s",
        "paso_banda": "s → (s² + ω0²)/(B·s)",
        "rechazo_banda": "s → B·s/(s² + ω0²)",
        "paso_todo": "D(−s)/D(s)",
    }[r]
    pasos = (
        ("ASSUME", f"filtro {_NOMBRE_RESPUESTA[r]} y topologías ideales",
         "op-amp ideal, componentes sin tolerancia, sin carga a la salida",
         f"{_NOMBRE_TIPO[t]} de orden {orden_total}"),
        ("SOLVE", "orden y prototipo",
         f"fórmula de la aproximación con Ωs = {omega_s}; transformación "
         f"{transformacion}",
         f"n = {n_d}; {len(polos)} polos y {len(ceros)} ceros"),
        ("SOLVE", "secciones y componentes",
         "ceros jω a los polos de Q alto más cercanos; Sallen-Key si Q≤10, "
         f"{alta_q} si 10<Q≤50, biquad de estado si Q>50; KHN para notch y "
         "paso todo",
         f"{len(secciones)} secciones, Q máxima = {q_maxima}"),
        ("SOLVE", "respuesta",
         "H(jω); fase y retardo analíticos"
         + (" y escalón" if r == "paso_bajo" else ""),
         f"Ap real = {ap_real} dB; As real = {as_real} dB"),
        ("VERIFY", "segundo camino",
         "raíces, muestreo de bandas, magnitud de las etapas y MNA del "
         "circuito (cada etapa y la cascada)",
         f"MNA etapas = {peor_etapa}; MNA cascada = {peor_cascada}"),
    )
    _traza(traza, pasos)

    comun = (
        "Las secciones se ordenan con los polos reales primero y los biquads "
        "por Q creciente; los ceros del eje jω van a los polos de Q más alto "
        "con la frecuencia más cercana. Sallen-Key paso bajo usa R1=R2 y "
        "ganancia unidad; MFB paso bajo, R1=R2=R3 y ganancia −1; Sallen-Key "
        "paso alto, C1=C2; MFB paso alto, C1=C2=C3 y ganancia −1; MFB paso "
        "banda, C1=C2 y −min(1, Q²) en su centro; Tow-Thomas, C1=C2 y R "
        "iguales con R2 = Q·R; KHN, integradores iguales y un sumador que "
        "forma el numerador (notch, paso todo). Por encima de Q = 50 la "
        f"sección va al biquad de estado; entre 10 y 50, a «{alta_q}». Los "
        "polos reales llevan RC o CR con seguidor. Las etapas inversoras "
        "giran la fase 180° sin cambiar la magnitud. Lo que las etapas no "
        "dan en la referencia lo pone una ganancia de ajuste declarada. Las "
        "comprobaciones son el motor de control (raíces, evaluate"
        + (" y step_response" if r == "paso_bajo" else "")
        + "), el muestreo de las bandas (evidencia en los puntos, no prueba) "
        "y el MNA de alterna del circuito realizado (cada etapa y la "
        "cascada). Las sensibilidades son derivadas numéricas sobre la H(s) "
        "escrita con los componentes; el peor caso es la suma lineal "
        "Σ|S|·tol. Con GBW se resuelve el circuito con op-amps de uno o dos "
        "polos (A0, GBW, f2, y opcionales ro y CMRR) y se comprueba su "
        "estabilidad por las frecuencias naturales; la excursión y el slew "
        "rate son exactos en la salida de cada etapa (raíces de la derivada "
        "de |H(jω)|²) cuando la guarda los certifica, y muestreados en el "
        "resto y en los nudos internos. El offset (Vos, Ib) "
        "y el ruido (en, in, 4kTR) se calculan con op-amps ideales salvo la "
        "fuente estudiada; el ruido se integra por trapecios. La polarización "
        "del FDNR da camino de continua al nudo que antes quedaba flotante. "
        "Tecnologías: RC activo, OTA (gm-C) con seguidor y modelo opcional "
        "ro/GBW, GIC de Antoniou (el notch con ωz ≠ ω0 y el paso todo van por "
        "KHN) y condensadores conmutados (interruptores y op-amps ideales, "
        "entrada muestreada y mantenida, un muestreo entre etapas; sin "
        "inyección de carga ni GBW). La escalera LC es un contraste pasivo "
        "doblemente terminado. Las bandas se demuestran enteras por Sturm "
        "sobre |H|² con 1e-20 dB de margen; el Monte Carlo es muestral y la "
        "serie E es por sección (o, con `serie_global`, un descenso "
        "coordenado sobre el filtro entero que nunca empeora el coste de "
        "partida, sin prometer el óptimo global).")
    especificos = {
        "paso_bajo": (
            "filtro paso bajo normalizado: fp es la frecuencia de paso (en "
            "Bessel, el punto de −3,01 dB), fs la de rechazo, Ap el rizado "
            "máximo y As la atenuación mínima. Butterworth escala los polos "
            "para que en fp la atenuación sea Ap; Chebyshev I y el elíptico "
            "normalizan el máximo de la banda a 1 (en orden par eso deja "
            "H(0)=1/√(1+ε²) y un atenuador de entrada); Chebyshev II tiene As "
            "exacto en fs y una atenuación ≤ Ap en fp; el elíptico tiene Ap "
            "exacto en fp y As exacto en un Ωs efectivo ≤ fs/fp; Bessel se "
            "escala a −3,01 dB en fp, no usa Ap y no promete As a fs. "),
        "paso_alto": (
            "filtro paso alto por la transformación s → ωp/s del prototipo "
            "paso bajo (Ωp = 1): fp es la frecuencia de paso, fs < fp la de "
            "rechazo y Ωs = fp/fs. La ganancia de referencia es H(∞) = H_LP(0). "
            "Con un op-amp real el paso alto deja de pasar por encima de su "
            "GBW. "),
        "paso_banda": (
            "filtro paso banda por la transformación s → (s² + ω0²)/(B·s) del "
            "prototipo paso bajo (Ωp = 1): fp1 y fp2 son los bordes de paso, "
            "fs1 y fs2 los de rechazo; ω0 = √(ωp1·ωp2) y B = ωp2 − ωp1. Ωs es "
            "el menor de |f² − f0²|/(B·f) en los dos bordes de rechazo. El "
            "orden de H(s) es 2n y la ganancia de referencia es H(jω0) = "
            "H_LP(0). La transformación no conserva el retardo plano de "
            "Bessel. "),
        "rechazo_banda": (
            "filtro de rechazo de banda por la transformación s → B·s/(s² + "
            "ω0²) del prototipo paso bajo (Ωp = 1): fp1 < fs1 < fs2 < fp2; "
            "ω0 = √(ωp1·ωp2) con los bordes de paso y B = ωp2 − ωp1; Ωs es el "
            "menor de B·f/|f0² − f²| en fs1 y fs2 (no se optimizan los bordes "
            "de paso como hace scipy.signal.buttord, así que el orden puede "
            "ser mayor). Cada sección es un notch con su cero en ±jω0 (o en "
            "los ceros transformados de Chebyshev II y elíptico), realizado "
            "con un KHN. H(0) = H(∞) = H_LP(0). "),
        "paso_todo": (
            "filtro paso todo D(−s)/D(s) con los polos del paso bajo de la "
            "aproximación elegida escalado a fp (en Bessel, el retardo más "
            "plano): |H| = 1 y el retardo de grupo es el doble que el del "
            "paso bajo. Ap, As y fs no intervienen. Primer orden con un "
            "op-amp; segundo orden con un KHN. "),
    }
    convencion = especificos[r] + comun
    return Filtro(
        tipo=t, orden=orden_total, fp=fp_d, fs=fs_d, ap_db=ap_d, as_db=as_d,
        ap_real=ap_real, as_real=as_real, ganancia=ganancia,
        polos=polos, secciones=secciones, etapas=etapas, tf=tf,
        tf_realizado=tf_realizado, bode=bode, metricas=metricas,
        filas=tuple(filas), verificacion=tuple(verificacion), pasos=pasos,
        convencion=convencion, respuesta=r, orden_prototipo=n_d,
        fp2=fp2_d, fs2=fs2_d, f0=f0_d, ancho_banda=ancho_d, ajuste=ajuste,
        inversiones=inversiones, mna_etapas=mna_etapas,
        mna_cascada=mna_cascada, ceros=ceros, sensibilidades=sensibilidades,
        etapas_serie=etapas_serie, gbw_real=gbw_real)


def disena_filtro(tipo: str, fp, ap_db, fs, as_db, n=None, **opciones) -> Filtro:
    """Diseña un filtro del §10.11.

    `tipo`: `butterworth`, `chebyshev1`, `chebyshev2`, `eliptico` o
    `bessel`. Frecuencias en Hz; `ap_db` y `as_db` en dB. `n` es el orden
    del **prototipo** (vacío = mínimo; Bessel y paso todo lo exigen).

    Opciones (todas con nombre):

    - `respuesta`: `paso_bajo`, `paso_alto`, `paso_banda`, `rechazo_banda`
      o `paso_todo`; `fp2`/`fs2` son los segundos bordes.
    - `tecnologia`: `rc` (op-amps, por defecto), `ota` (gm-C) o `gic`.
    - `c`: capacidad de referencia; `alta_q`: topología de `10 < Q ≤ 50`
      (`mfb`, `khn` o `tow-thomas`).
    - `gbw` (Hz) y `a0`: activan la regla `20·f0·Q`, el MNA con op-amps
      reales y su estabilidad; `f2` (segundo polo), `ro` y `cmrr` completan
      el macromodelo.
    - `serie_r`/`serie_c`: redondeo a una serie E con la especificación
      recomprobada; `serie_optima` busca los vecinos por sección y
      `serie_global` hace un descenso coordenado sobre el filtro entero.
      `tol_r`/`tol_c`/`tol_g` (fracciones): peor caso lineal.
    - `in_noise` (A/√Hz) añade la corriente de ruido; `ota_ro`/`ota_gbw`
      activan el modelo no ideal del OTA. Con `tecnologia` `ota`,
      `ota_sr` (V/s) y `ota_vsat` (V) verifican slew y excursión del OTA;
      el offset y el ruido de entrada no están modelados en gm-C.
    - `fclk` (Hz) y `sc_modo` (`bilineal`/`equivalente`) para `tecnologia`
      `sc`; `q_inj` (culombios por interruptor) añade la inyección de carga
      y `gbw` pasa a limitar el asentamiento de cada fase (`α`), no a ser un
      polo continuo.
    - `traza`: la traza de pasos.
    """
    with con_precision():
        return _disena_filtro(tipo, fp, ap_db, fs, as_db, n=n, **opciones)
