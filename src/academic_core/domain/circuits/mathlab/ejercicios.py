# SPDX-License-Identifier: MIT
"""ML-10: la plantilla única de ejercicio, su corrector por equivalencia y
el generador sembrado (§7).

Tres decisiones que separan esto de un simple banco de respuestas:

**El corrector compara formas, no textos.** Reutiliza
:func:`verify.check_equivalence` (formas normales exactas) y, solo si eso no
decide, :func:`verify.numeric_agreement` — que **no puede probar una
identidad** y por eso deja el sello en ``solo_numerico`` (§5.3). Se acepta
``2x+2x`` por ``4x`` y ``1/2`` por ``0,5``; no se acepta ``x²`` por ``2x``.

**El generador no escribe la solución: la pide al motor.** Cada constructor
llama a la calculadora real del bloque correspondiente, de modo que la
respuesta del ejercicio viene con el segundo camino del motor, no con una
fórmula escrita a mano en el generador. Un ejercicio generado es, por tanto,
un ejercicio ya verificado; y su enunciado y su solución no pueden
desincronizarse porque salen del mismo paso.

**Nada se corrige por parecido.** Un ejercicio cuya respuesta no es única
(una base ortonormal, un sistema de generadores) se corrige por **propiedad**
—«¿tu matriz da ``AᵀA = I``?»— nunca por su forma (§7, soluciones no únicas).

Todo determinista: el generador es sembrado (``semilla``) y reproduce el
mismo ejercicio, y las pistas son graduadas (de menos a más ayuda).

Spec: MATH_LAB ML-10 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: Veredicto, Ejercicio, corrige, Generador, genera, comprueba_propiedad.
"""

from __future__ import annotations

import dataclasses
import math
import re
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError

#: tipos de entrega de §7
TIPOS = ("expresion", "numero", "matriz", "vector", "conjunto", "grafica",
         "demostracion")


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


# ---------------------------------------------------------------------------
# veredicto
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Veredicto:
    """Qué se responde de una corrección. ``sello`` usa los tres de §5.3."""

    correcto: bool
    metodo: str
    detalle: str
    sello: str = V.VERIFIED
    pistas_usadas: tuple[int, ...] = ()
    evidencia: str = ""   # la prueba usada, si se pidió con ``con_evidencia``

    def texto(self) -> str:
        marca = "✔" if self.correcto else "✘"
        extra = ""
        if self.sello == V.NUMERIC_ONLY:
            extra = " (solo coincidencias numéricas: no prueba la identidad)"
        return f"{marca} {self.metodo}: {self.detalle}{extra}"


# ---------------------------------------------------------------------------
# la plantilla única (§7)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Ejercicio:
    """Enunciado, datos, tipo de entrega, pistas, respaldo y solución.

    Es la plantilla única de §7: los mismos campos valen para un límite, una
    integral, una base ortonormal o una demostración, que es lo que permite
    que el corrector, el generador y la interfaz sean uno solo.
    """

    id: str
    tema: str
    asignatura: str
    tipo: str
    enunciado: str
    datos: dict = field(default_factory=dict)
    solucion: object = None
    pistas: tuple[str, ...] = ()
    respaldo: str = "G"          # E = sale en exámenes reales (§3); P = propuesto por la aplicación
    dificultad: str = "media"     # facil | media | dificil
    grafica: object = None        # C.Graph: la figura esperada, como datos
    solucion_pasos: str = ""      # la solución paso a paso, como texto
    convenciones: tuple[tuple[str, str], ...] = ()
    propiedad: str = ""          # respuesta no única: qué se comprueba (ver ``comprueba_propiedad``)
    origen: tuple | None = None   # (operación, entrada) con que se le pidió al motor
    pide: str = ""               # el encargo sin la fórmula, para cuando se dibuja aparte

    def pistas_hasta(self, n: int) -> tuple[str, ...]:
        if n < 0:
            raise _error("BAD_INPUT", "n ≥ 0")
        return self.pistas[:n]


# ---------------------------------------------------------------------------
# comparación de respuestas por tipo
# ---------------------------------------------------------------------------

_TOL = 1e-9


def _num(x) -> float | None:
    """Lee un número escrito como el escriba el alumno: «1/2», «0,5», «π»."""
    if isinstance(x, (int, float, Fraction)):
        return float(x)
    s = re.sub(r"\bln\s*(\d+)", r"ln(\1)", str(x).strip().replace(",", "."))
    if not s:
        return None
    try:
        return float(Fraction(s))
    except (ValueError, ZeroDivisionError):
        pass
    try:
        return float(s)
    except ValueError:
        pass
    try:                                   # π, e, o «2π/3»: ``evaluate`` da un complejo
        v = mvexpr_evaluacion_especiales.evaluate(mvexpr_parser.parse(s))
    except Exception:
        return None
    if v is None or abs(complex(v).imag) > _TOL * max(1.0, abs(v)):
        return None
    return complex(v).real


def _expresion(a: str, b: str) -> tuple[bool, str, str, str]:
    """(iguales, método, detalle, sello) por formas normales exactas."""
    ea, eb = mvexpr_parser.parse(a), mvexpr_parser.parse(b)
    iguales, metodo, detalle = V.check_equivalence(ea, eb)
    if iguales:
        return True, metodo, detalle, V.VERIFIED
    ok, metodo_num, detalle_num = V.numeric_agreement(ea, eb)
    if ok:
        # agreeing at sample points is evidence, not proof (§5.3)
        return True, f"{metodo_num} (sin prueba exacta)", f"{metodo_num}: {detalle_num}", \
            V.NUMERIC_ONLY
    return False, metodo, detalle, V.VERIFIED


def _matriz(a, b) -> tuple[bool, str, str]:
    """Elemento a elemento en ℚ: una matriz es una lista de filas."""
    try:
        fa, fb = list(a), list(b)
    except TypeError:
        raise _error("BAD_INPUT", "una matriz es una lista de filas")
    if len(fa) != len(fb):
        return False, "dimensiones", f"{len(fa)} filas frente a {len(fb)}"
    for i, (ra, rb) in enumerate(zip(fa, fb)):
        try:
            la, lb = list(ra), list(rb)
        except TypeError:
            raise _error("BAD_INPUT", f"fila {i} que no es una lista")
        if len(la) != len(lb):
            return False, "dimensiones", f"fila {i}: {len(la)} frente a {len(lb)}"
        for j, (x, y) in enumerate(zip(la, lb)):
            nx, ny = _num(x), _num(y)
            if nx is None or ny is None:
                return False, "no numérico", f"posición ({i}, {j}): «{x}» o «{y}»"
            if abs(nx - ny) > _TOL * max(1.0, abs(nx), abs(ny)):
                return False, "elemento a elemento", f"({i}, {j}): {nx:g} ≠ {ny:g}"
    return True, "elemento a elemento", "todas las entradas coinciden"


def _elementos(x) -> list[float]:
    """Los valores de «1; 2», «x = 1, x = 2», «{1, 2}» o una lista."""
    if isinstance(x, str):
        dentro = re.sub(r"^\s*[\[{(](.*)[\]})]\s*$", r"\1", x) if re.match(r"\s*[\[{]", x) else x
        dentro = dentro.replace("'", "").replace('"', "")
        x = [t.split("=")[-1] for t in dentro.split(";" if ";" in dentro else ",") if t.strip()]
    nums = [_num(v) for v in (x if isinstance(x, (list, tuple, set, frozenset)) else [x])]
    if None in nums:
        raise _error("BAD_INPUT", "algún valor del conjunto no es un número")
    out: list[float] = []
    for v in sorted(nums):
        if not out or abs(v - out[-1]) > _TOL * max(1.0, abs(v)):
            out.append(v)
    return out


def _conjunto(a, b) -> tuple[bool, str, str]:
    """Los mismos valores, sin importar el orden ni las repeticiones."""
    na, nb = _elementos(a), _elementos(b)
    if len(na) == len(nb) and all(abs(x - y) <= _TOL * max(1.0, abs(x), abs(y)) for x, y in zip(na, nb)):
        return True, "conjuntos", "mismos elementos"
    bien = sum(any(abs(x - y) <= _TOL * max(1.0, abs(x), abs(y)) for y in nb) for x in na)
    return False, "conjuntos", f"{bien} de {len(na)} valores son solución; hay {len(nb)}"


def corrige(ex: Ejercicio, respuesta, *, con_evidencia: bool = False) -> Veredicto:
    """Corrige por equivalencia (§7) y devuelve el veredicto con su sello.

    ``con_evidencia`` devuelve además la prueba que se usó, para que el
    estudiante vea *por qué* se acepta: la forma normal común o las muestras.
    """
    v = _corrige(ex, respuesta)
    if not con_evidencia:
        return v
    if ex.tipo in ("expresion", "demostracion") and not ex.propiedad:
        ea, eb = mvexpr_parser.parse(str(respuesta)), mvexpr_parser.parse(str(ex.solucion))
        prueba = (f"respuesta en forma canónica: {mvexpr_presentacion.text(ea)}; solución: {mvexpr_presentacion.text(eb)}; "
                  f"{v.metodo}: {v.detalle}")
    else:
        prueba = f"{v.metodo}: {v.detalle}"
    return dataclasses.replace(v, evidencia=prueba)


def _corrige(ex: Ejercicio, respuesta) -> Veredicto:
    if ex.tipo not in TIPOS:
        raise _error("BAD_INPUT", f"tipo de entrega desconocido: {ex.tipo}")
    if respuesta is None or (isinstance(respuesta, str) and not respuesta.strip()):
        raise _error("BAD_INPUT", "respuesta vacía")
    if ex.propiedad:
        return comprueba_propiedad(ex.propiedad, respuesta, ex)
    if ex.tipo == "expresion":
        ok, metodo, detalle, sello = _expresion(str(respuesta), str(ex.solucion))
        return Veredicto(ok, metodo, detalle, sello)
    if ex.tipo == "demostracion":
        # se corrige la igualdad que hay que demostrar, no su redacción
        ok, metodo, detalle, sello = _expresion(str(respuesta), str(ex.solucion))
        return Veredicto(ok, "identidad " + metodo, detalle, sello)
    if ex.tipo == "numero":
        nv, ne = _num(respuesta), _num(ex.solucion)
        if nv is None or ne is None:
            raise _error("BAD_INPUT", "respuesta o solución no numérica")
        if abs(nv - ne) <= _TOL * max(1.0, abs(nv), abs(ne)):
            return Veredicto(True, "valor", f"{nv:g} = {ne:g}")
        return Veredicto(False, "valor", f"{nv:g} ≠ {ne:g}")
    if ex.tipo in ("matriz", "vector"):
        ok, metodo, detalle = _matriz(respuesta, ex.solucion)
        return Veredicto(ok, metodo, detalle)
    if ex.tipo == "conjunto":
        ok, metodo, detalle = _conjunto(respuesta, ex.solucion)
        return Veredicto(ok, metodo, detalle)
    if ex.tipo == "grafica":
        # una gráfica no se corrige: se comprueba que la describe (§6). La
        # comparación real es contra la serie esperada, y sin datos no hay
        # nada que decir: se pide la figura, no se corrige texto.
        raise _no("una gráfica no se corrige por texto: se compara su "
                  "descripción y sus puntos de control")
    raise _error("BAD_INPUT", f"tipo sin corrector: {ex.tipo}")


# ---------------------------------------------------------------------------
# generador sembrado (§7: por tema y dificultad, con solución incluida)
# ---------------------------------------------------------------------------


class Generador:
    """Determinista: la misma ``semilla`` da el mismo ejercicio."""

    def __init__(self, semilla: int = 1):
        self.semilla = int(semilla)

    def _azar(self, a: int, b: int, k: int = 0) -> int:
        """Entero en [a, b], determinista y con mezcla de bits.

        No basta con ``semilla·C + k·D`` módulo el rango: si dos claves se
        separan un múltiplo del rango, salían **iguales** (con cuatro datos en
        [1, 6] bastaba para que la matriz saliera siempre singular y el
        ejercicio, degenerado). Aquí el cambio de clave se propaga a todos los
        bits antes de reducir.
        """
        n = b - a + 1
        x = (self.semilla * 2654435761 + (k + 1) * 374761393) & 0xFFFFFFFF
        x = ((x ^ (x >> 15)) * 2246822519) & 0xFFFFFFFF
        x = ((x ^ (x >> 13)) * 3266489917) & 0xFFFFFFFF
        x ^= x >> 16
        return a + x % n


#: intentos antes de rendirse con un tema
INTENTOS = 12


def _reintenta(tema: str, semilla: int, dif: str, fab, vale):
    """Genera hasta que el ejercicio esté **bien planteado**.

    Un ejercicio degenerado (un determinante 0, un límite que «no existe»)
    no es un ejercicio: es ruido con la misma forma. En vez de emitirlo —que
    es lo que haría un generador que no mira lo que ha generado— se prueba
    con otro(parameters) y, si tras varios intentos no sale uno sano, se
    dice con el motivo en vez de fingir que sí.
    """
    for intento in range(INTENTOS):
        g = Generador(semilla + 1_000_003 * intento)     # lejos de las semillas vecinas
        try:
            ex = fab(g, dif)
        except (ValidationError, UnsupportedError):
            continue        # datos degenerados (vectores ligados…): otro intento
        if vale(ex):
            return ex
    raise _no(f"«{tema}»: con la semilla {semilla} no sale un ejercicio "
              f"planteado tras {INTENTOS} intentos; se cambian los parámetros "
              f"a mano en vez de dar uno degenerado")


# --- generadores por tema; la solución la pide el motor, no la escribe ---

def _lim_potencia(g: Generador, dif: str) -> Ejercicio:
    """(x^a − b^a)/(x − b) = a·b^(a−1), bien planteado para cualquier b.

    Antes era (x^a − 1)/(x − b), que solo da 0/0 cuando b = 1: con cualquier
    otro b el numerador no se anula, el límite no existe y el bucle de
    reintentos lo tiraba. Por eso el tema solo producía cuatro enunciados.
    """
    from academic_core.domain.circuits.mathlab import limites_motor
    a = g._azar(2, 5, 1)
    b = g._azar(1, 5, 2)
    expr = f"(x^{a}-{b ** a})/(x-{b})"
    t = Trace()
    r = limites_motor.limite(mvexpr_parser.parse(expr), "x", str(b), trace=t)
    return Ejercicio(
        id="lim-potencia", tema="limites", asignatura="Cálculo",
        tipo="expresion", respaldo="E", dificultad=dif,
        enunciado=f"Calcula el límite de {expr} cuando x → {b}.",
        datos={"expr": expr, "a": a, "b": b},
        origen=("limite", {"expr": expr, "var": "x", "punto": str(b)}), pide="Calcula el límite.",
        solucion=r.valor,
        pistas=(f"sale 0/0: es la derivada de x^{a} en x = {b}",
                f"factoriza x^{a} − {b ** a} como diferencia de potencias",
                f"al cancelar queda una suma de {a} términos, cada uno {b}^{a - 1}"),
        solucion_pasos=t.render(),
    )


def _lim_trig(g: Generador, dif: str) -> Ejercicio:
    """(1 − cos(a·x))/x² = a²/2: el único límite notable que no es un cociente de potencias."""
    from academic_core.domain.circuits.mathlab import limites_motor
    a = g._azar(2, 6, 3)
    expr = f"(1-cos({a}*x))/(x^2)"
    t = Trace()
    r = limites_motor.limite(mvexpr_parser.parse(expr), "x", "0", trace=t)
    return Ejercicio(
        id="lim-trig", tema="limites", asignatura="Cálculo",
        tipo="expresion", respaldo="E", dificultad=dif,
        enunciado=f"Calcula el límite de {expr} cuando x → 0.",
        datos={"expr": expr, "a": a, "b": 0},
        origen=("limite", {"expr": expr, "var": "x", "punto": "0"}), pide="Calcula el límite.",
        solucion=r.valor,
        pistas=("sustituye: sale 0/0, con el numerador de segundo orden",
                "usa 1 − cos u ~ u²/2 en el origen",
                f"el límite es {a}²/2"),
        solucion_pasos=t.render(),
    )


def _lim_seno(g: Generador, dif: str) -> Ejercicio:
    """sen(a·x)/(a·x) = 1: sale 0/0 y se resuelve con el límite fundamental."""
    from academic_core.domain.circuits.mathlab import limites_motor
    a = g._azar(2, 8, 4)
    expr = f"sen({a}*x)/({a}*x)"
    t = Trace()
    r = limites_motor.limite(mvexpr_parser.parse(expr), "x", "0", trace=t)
    return Ejercicio(
        id="lim-seno", tema="limites", asignatura="Cálculo",
        tipo="expresion", respaldo="E", dificultad=dif,
        enunciado=f"Calcula el límite de {expr} cuando x → 0.",
        datos={"expr": expr, "a": a, "b": 0},
        origen=("limite", {"expr": expr, "var": "x", "punto": "0"}), pide="Calcula el límite.",
        solucion=r.valor,
        pistas=("sustituye: sale 0/0",
                "es el límite fundamental del seno, sen u/u → 1",
                f"con u = {a}·x el factor {a} se cancela y el límite es 1"),
        solucion_pasos=t.render(),
    )


def _lim_exp(g: Generador, dif: str) -> Ejercicio:
    """(exp(a·x) − 1)/x = a: el derivada de la exponencial en el origen."""
    from academic_core.domain.circuits.mathlab import limites_motor
    a = g._azar(2, 6, 5)
    expr = f"(exp({a}*x)-1)/x"
    t = Trace()
    r = limites_motor.limite(mvexpr_parser.parse(expr), "x", "0", trace=t)
    return Ejercicio(
        id="lim-exp", tema="limites", asignatura="Cálculo",
        tipo="expresion", respaldo="E", dificultad=dif,
        enunciado=f"Calcula el límite de {expr} cuando x → 0.",
        datos={"expr": expr, "a": a, "b": 0},
        origen=("limite", {"expr": expr, "var": "x", "punto": "0"}), pide="Calcula el límite.",
        solucion=r.valor,
        pistas=("sustituye: sale 0/0",
                "es la derivada de exp(a·x) en x = 0, por definición de derivada",
                f"el límite es {a}"),
        solucion_pasos=t.render(),
    )


def _lim_log(g: Generador, dif: str) -> Ejercicio:
    """ln(1 + a·x)/x = a: el mismo procedimiento, con el logaritmo."""
    from academic_core.domain.circuits.mathlab import limites_motor
    a = g._azar(2, 7, 6)
    expr = f"ln(1+{a}*x)/x"
    t = Trace()
    r = limites_motor.limite(mvexpr_parser.parse(expr), "x", "0", trace=t)
    return Ejercicio(
        id="lim-log", tema="limites", asignatura="Cálculo",
        tipo="expresion", respaldo="E", dificultad=dif,
        enunciado=f"Calcula el límite de {expr} cuando x → 0.",
        datos={"expr": expr, "a": a, "b": 0},
        origen=("limite", {"expr": expr, "var": "x", "punto": "0"}), pide="Calcula el límite.",
        solucion=r.valor,
        pistas=("sustituye: sale 0/0",
                "es la derivada de ln(1 + u) en u = 0, por definición de derivada",
                f"el límite es {a}"),
        solucion_pasos=t.render(),
    )


#: una forma distinta por semilla. Todas bien planteadas: si el numerador no se
#: anula en el punto, el ejercicio no es un límite notable sino una discontinuidad.
_FORMAS_LIMITE = (_lim_potencia, _lim_trig, _lim_seno, _lim_exp, _lim_log)


def _g_limite(g: Generador, dif: str) -> Ejercicio:
    """Una forma por semilla, todas resueltas por el motor de límites."""
    return _FORMAS_LIMITE[g._azar(0, len(_FORMAS_LIMITE) - 1, 9)](g, dif)


def _limite_vale(ex: Ejercicio) -> bool:
    """El límite notable existe siempre: si el motor dice que no, es otro caso."""
    return ex.solucion not in ("no existe", "+8", "-8", "8")


def _g_derivada(g: Generador, dif: str) -> Ejercicio:
    from academic_core.domain.circuits.mathlab import derive_mv as D
    from academic_core.domain.circuits.mathlab import limites_pliega_tasas
    a, n = g._azar(2, 6, 3), g._azar(2, 4, 4)
    expr = f"x^{a}*exp({n}*x)"
    t = Trace()
    d = D.differentiate(mvexpr_parser.parse(expr), "x", t)
    return Ejercicio(
        id="der-prod", tema="derivadas", asignatura="Cálculo",
        tipo="expresion", respaldo="E", dificultad=dif,
        enunciado=f"Deriva f(x) = {expr} respecto de x.",
        datos={"expr": expr},
        origen=("derivar", {"expr": expr, "var": "x"}), pide="Deriva.",
        solucion=mvexpr_presentacion.text(limites_pliega_tasas._limpio(d)),
        pistas=(f"separa en producto: u = x^{a}, v = exp({n}·x)",
                f"u' = {a}·x^{a - 1} y v' = {n}·exp({n}·x)",
                "aplica (uv)' = u'v + uv' y simplifica"),
        solucion_pasos=t.render(),
    )


def _g_integral(g: Generador, dif: str) -> Ejercicio:
    """Integral definida: la pide al motor, con su segundo camino."""
    from academic_core.domain.circuits.mathlab import contrato as C
    a = g._azar(1, 4, 5)
    b = g._azar(1, 3, 6)
    r = C.calcular(C.Peticion("integrar", {"integrando": f"x^{a}", "var": "x",
                                          "desde": "0", "hasta": str(b)}))
    return Ejercicio(
        id="int-def", tema="integrales", asignatura="Cálculo",
        tipo="numero", respaldo="E", dificultad=dif,
        enunciado=f"Calcula ∫₀^{b} x^{a} dx.",
        datos={"integrando": f"x^{a}", "desde": 0, "hasta": b},
        origen=("integrar", {"integrando": f"x^{a}", "var": "x", "desde": "0", "hasta": str(b)}), pide="Calcula la integral.",
        solucion=str(r.exacto),
        pistas=(f"busca la primitiva de x^{a}",
                f"usa la potencia: ∫x^{a}dx = x^(%d)/(%d)" % (a + 1, a + 1),
                f"aplica Barrow entre 0 y {b}"),
        solucion_pasos=r.traza.render(),
    )


def _g_lineal(g: Generador, dif: str) -> Ejercicio:
    """Determinante, resuelto por el motor lineal (no por la fórmula escrita)."""
    from academic_core.domain.circuits.mathlab import lineal_sobre_cuerpo as L
    a = g._azar(1, 6, 7)
    b = g._azar(1, 6, 8)
    c = g._azar(1, 6, 9)
    d = g._azar(1, 6, 10)
    t = Trace()
    det = L.determinante([[a, b], [c, d]], L.cuerpo("Q"), t)
    return Ejercicio(
        id="lin-det", tema="algebra lineal", asignatura="Álgebra Lineal",
        tipo="numero", respaldo="E", dificultad=dif,
        enunciado=f"Calcula el determinante de [[{a}, {b}], [{c}, {d}]].",
        datos={"matriz": [[a, b], [c, d]]},
        origen=("lineal", {"calculo": "determinante", "matriz": [[a, b], [c, d]]}), pide="Calcula el determinante.",
        solucion=str(det),
        pistas=("escribe la primera fila y la segunda",
                "det = a·d − b·c (el segundo producto va con signo menos)",
                f"sustituye: {a}·{d} − {b}·{c}"),
        solucion_pasos=t.render(),
    )


def _det_val(e: Ejercicio) -> bool:
    """Una matriz singular daría un ejercicio trivial (det = 0 siempre)."""
    return e.solucion != "0"


def _g_ecuacion(g: Generador, dif: str) -> Ejercicio:
    from academic_core.domain.circuits.mathlab import contrato as C
    a = g._azar(2, 9, 11)
    b = g._azar(1, 9, 12)
    r = C.calcular(C.Peticion("resolver", f"{a}*x={b}"))
    sols = list(r.exacto) if not isinstance(r.exacto, str) else [r.exacto]
    return Ejercicio(
        id="eq-lin", tema="ecuaciones", asignatura="Cálculo",
        tipo="numero", respaldo="E", dificultad=dif,
        enunciado=f"Resuelve {a}·x = {b}.",
        datos={"a": a, "b": b},
        origen=("resolver", f"{a}*x = {b}"), pide="Resuelve.",
        solucion=str(sols[0]) if len(sols) == 1 else sols,
        pistas=("despeja el factor que multiplica a x",
                f"divide entre {a} por los dos lados",
                f"x = {b}/{a}"),
        solucion_pasos=r.traza.render(),
    )


def _g_espacio(g: Generador, dif: str) -> Ejercicio:
    """Base ortonormal: respuesta NO única, se corrige por propiedad (§7)."""
    from academic_core.domain.circuits.mathlab import gram_schmidt_proyectores
    a, b, c, d = (g._azar(1, 4, 13), g._azar(1, 4, 14),
                  g._azar(1, 4, 15), g._azar(1, 4, 16))
    t = Trace()
    orto = gram_schmidt_proyectores.gram_schmidt([[a, b], [c, d]], trace=t)      # exacta, sin normalizar
    base = []
    for u in orto:
        norma = math.sqrt(float(sum(x * x for x in u)))
        base.append([float(x) / norma for x in u])
    ex = Ejercicio(
        id="esp-orton", tema="espacios vectoriales",
        asignatura="Álgebra Lineal", tipo="matriz", respaldo="E",
        dificultad=dif,
        enunciado=f"Da una base ortonormal de span⟨({a}, {b}), ({c}, {d})⟩.",
        datos={"vectores": [[a, b], [c, d]]},
        solucion=base, propiedad="ortonormal",
        origen=("lineal", {"calculo": "gram_schmidt", "vectores": [[a, b], [c, d]]}),
        pistas=("normaliza el primer vector: u₁ = v₁/|v₁|",
                "proyecta v₂ sobre u₁ y réstalo; normaliza el resultado",
                "se corrige por propiedad: ¿tu matriz cumple Aᵀ·A = I?"),
        solucion_pasos=t.render(),
    )
    # el generador se autocomprueba por la misma propiedad con la que se
    # corrige: si su propia solución no fuera ortonormal, el ejercicio saldría
    # mal, y eso se ve aquí y no cuando un alumno lo entrega
    v = comprueba_propiedad("ortonormal", base)
    if not v.correcto:
        raise _error("INTERNAL", f"la solución generada no es ortonormal: {v.detalle}")
    return ex


def _tra(g: Generador, dif: str, eid: str, f: str, enunciado: str,
         pistas: tuple[str, ...]) -> Ejercicio:
    """Calcula L{f(t)} por el motor y monta el ejercicio. La solución la pide la
    calculadora, no la escribe el generador."""
    from academic_core.domain.circuits.mathlab import contrato as C
    r = C.calcular(C.Peticion("laplace", {"calculo": "directa", "f": f, "var": "t"}))
    # el texto de la calculadora trae la región de convergencia detrás; aquí
    # solo la expresión, que es lo que se pide
    sol = str(r.exacto).split(";")[0].replace("F(s) =", "").strip()
    return Ejercicio(
        id=eid, tema="transformadas", asignatura="EDO y Transformadas",
        tipo="expresion", respaldo="E", dificultad=dif,
        enunciado=enunciado,
        datos={"f": f},
        origen=("laplace", {"calculo": "directa", "f": f, "var": "t"}), pide="Calcula la transformada de Laplace.",
        solucion=sol,
        pistas=pistas,
        solucion_pasos=r.traza.render(),
        grafica=r.grafica,
    )


def _tra_exp(g: Generador, dif: str) -> Ejercicio:
    """L{exp(−a·t)} = 1/(s + a): la exponencial que decae."""
    a = g._azar(1, 4, 17)
    return _tra(g, dif, "tra-lap", f"exp(-{a}*t)",
                f"Calcula la transformada de Laplace de f(t) = exp(−{a}·t).",
                ("usa L{exp(−a·t)}(s) = 1/(s + a)",
                 f"sustituye a = {a} por el valor del enunciado",
                 f"el resultado es 1/(s + {a})"))


def _tra_monomio(g: Generador, dif: str) -> Ejercicio:
    """L{t^n} = n!/s^(n+1): sale derivando n veces respecto de s."""
    n = g._azar(2, 5, 18)
    return _tra(g, dif, "tra-monomio", f"t^{n}",
                f"Calcula la transformada de Laplace de f(t) = t^{n}.",
                ("L{t^n}(s) = n!/s^(n+1), con n! la factorial",
                 "sale derivando n veces respecto de s, no integrando",
                 f"el resultado es {math.factorial(n)}/s^{n + 1}"))


def _tra_seno(g: Generador, dif: str) -> Ejercicio:
    """L{sen(a·t)} = a/(s² + a²): caso particular de L{sen(ωt)}."""
    a = g._azar(2, 5, 19)
    return _tra(g, dif, "tra-seno", f"sen({a}*t)",
                f"Calcula la transformada de Laplace de f(t) = sen({a}·t).",
                ("L{sen(ω·t)}(s) = ω/(s² + ω²)",
                 "sale integrando e^{-s·t}·sen(a·t) por partes dos veces",
                 f"el resultado es {a}/(s² + {a ** 2})"))


def _tra_cos(g: Generador, dif: str) -> Ejercicio:
    """L{cos(a·t)} = s/(s² + a²): la pareja del anterior."""
    a = g._azar(2, 5, 20)
    return _tra(g, dif, "tra-cos", f"cos({a}*t)",
                f"Calcula la transformada de Laplace de f(t) = cos({a}·t).",
                ("L{cos(ω·t)}(s) = s/(s² + ω²)",
                 "sale integrando e^{-s·t}·cos(a·t) por partes",
                 f"el resultado es s/(s² + {a ** 2})"))


def _tra_te(g: Generador, dif: str) -> Ejercicio:
    """L{t·exp(−a·t)} = 1/(s + a)²: la propiedad de la derivada en s."""
    a = g._azar(1, 4, 21)
    return _tra(g, dif, "tra-te", f"t*exp(-{a}*t)",
                f"Calcula la transformada de Laplace de f(t) = t·exp(−{a}·t).",
                ("L{t·f(t)} = −d/ds de L{f(t)}",
                 f"así que es −d/ds de 1/(s + {a}), que da 1/(s + {a})^2",
                 "el motor lo presenta desarrollado, con el cuadrado hecho"))


#: una forma por semilla; antes solo había una, y con cuatro valores de «a».
_FORMAS_TRANSFORMADA = (_tra_exp, _tra_monomio, _tra_seno, _tra_cos, _tra_te)


def _g_transformada(g: Generador, dif: str) -> Ejercicio:
    """Una forma por semilla, todas resueltas por la calculadora de Laplace."""
    return _FORMAS_TRANSFORMADA[g._azar(0, len(_FORMAS_TRANSFORMADA) - 1, 22)](g, dif)


#: qué es un ejercicio **planteado** en cada tema (§7: no valen los
#: degenerados). Todo lo que no esté aquí se considera sano.
_SANO = {
    "limites": _limite_vale,
    "algebra lineal": _det_val,
}

TEMAS: dict[str, dict] = {
    "limites": {"generador": _g_limite, "nivel": "media", "asignatura": "Cálculo"},
    "derivadas": {"generador": _g_derivada, "nivel": "media", "asignatura": "Cálculo"},
    "integrales": {"generador": _g_integral, "nivel": "facil", "asignatura": "Cálculo"},
    "algebra lineal": {"generador": _g_lineal, "nivel": "facil", "asignatura": "Álgebra Lineal"},
    "ecuaciones": {"generador": _g_ecuacion, "nivel": "facil", "asignatura": "Cálculo"},
    "espacios vectoriales": {"generador": _g_espacio, "nivel": "media", "asignatura": "Álgebra Lineal"},
    "transformadas": {"generador": _g_transformada, "nivel": "media", "asignatura": "EDO y Transformadas"},
    "numeros complejos": {"asignatura": "Cálculo"},
    "ecuaciones diferenciales": {"asignatura": "EDO y Transformadas"},
    "varias variables": {"asignatura": "Cálculo Avanzado"},
    "series": {"asignatura": "Cálculo"},
    "probabilidad": {"asignatura": "Probabilidad y Estadística"},
    "aritmetica modular": {"asignatura": "Matemática Discreta"},
}


def _con_forma(forma, tema: str):
    """Pide la solución al motor y la monta; un resultado sin verificar no vale como ejercicio."""
    def fab(g: Generador, dif: str) -> Ejercicio:
        from academic_core.domain.circuits.mathlab import contrato as C
        f = forma(g._azar)
        r = C.calcular(C.Peticion(f.op, f.entrada))
        if r.sello.verdict != V.VERIFIED:
            raise _no("el motor no verifica la solución")
        try:
            solucion = f.lee(r.exacto)
        except (ValueError, IndexError, KeyError, TypeError) as exc:
            raise _no(f"la solución no se puede leer: {r.exacto}") from exc
        return Ejercicio(id=f.id, tema=tema, asignatura=TEMAS[tema]["asignatura"], tipo=f.tipo, respaldo="P", dificultad=dif, enunciado=f.enunciado,
                         datos=f.entrada if isinstance(f.entrada, dict) else {"entrada": f.entrada}, solucion=solucion, pistas=f.pistas,
                         solucion_pasos=r.traza.render(), propiedad=f.propiedad, origen=(f.op, f.entrada), pide=f.pide)
    return fab


def formas(tema: str, dificultad: str) -> list:
    """Los generadores de un tema en una dificultad: los de aquí y los de ``ejercicios_formas``."""
    from academic_core.domain.circuits.mathlab import ejercicios_formas
    propio = [TEMAS[tema]["generador"]] if TEMAS[tema].get("nivel") == dificultad else []
    return propio + [_con_forma(f, tema) for f in ejercicios_formas.FORMAS[tema][dificultad]]


def _planteado(ex: Ejercicio) -> bool:
    """Ni degenerado ni contradictorio: el corrector acepta la solución del motor."""
    if not _SANO.get(ex.tema, lambda e: True)(ex) or (ex.id == "lin-det3" and ex.solucion == "0"):
        return False
    if ex.tipo == "matriz" and ex.propiedad == "ortogonal" and any(all(_num(v) == 0 for v in f) for f in ex.solucion):
        return False                                        # vectores ligados
    return _corrige(ex, ex.solucion).correcto


def genera(tema: str = "limites", dificultad: str = "media",
           semilla: int = 1) -> Ejercicio:
    """Un ejercicio sembrado del tema, con su solución verificada.

    Reintenta con otros parámetros si el primero sale degenerado (§7: mejor
    decirlo que emitir un ejercicio que no tiene sentido).
    """
    if tema not in TEMAS:
        raise _error("BAD_INPUT",
                     f"tema desconocido: {tema}. Hay {', '.join(sorted(TEMAS))}")
    if dificultad not in ("facil", "media", "dificil"):
        raise _error("BAD_INPUT", "dificultad facil, media o dificil")
    todas = formas(tema, dificultad)

    def fab(g: Generador, dif: str) -> Ejercicio:           # las formas se turnan: «otro» no repite la misma si hay más
        return todas[(int(semilla) - 1) % len(todas)](g, dif)
    return _reintenta(tema, int(semilla), dificultad, fab, _planteado)


# ---------------------------------------------------------------------------
# propiedades: corrección de respuestas no únicas (§7)
# ---------------------------------------------------------------------------


def comprueba_propiedad(nombre: str, candidata, ex: Ejercicio | None = None) -> Veredicto:
    """Corrige por propiedad, para lo que no tiene una única respuesta.

    - ``ortonormal``: ``Aᵀ·A = I``.
    - ``ortogonal``: vectores no nulos, perpendiculares dos a dos y del mismo subespacio que ``ex.datos["vectores"]``.
    - ``primitiva``: su derivada es ``ex.datos["expr"]``.
    - ``complejo``: el mismo número una vez operado.
    """
    if nombre == "ortonormal":
        ok, metodo, detalle = _matriz_gram(candidata)
        if not ok:
            return Veredicto(False, "propiedad Aᵀ·A = I", detalle)
        return Veredicto(True, "propiedad Aᵀ·A = I", detalle)
    if nombre == "ortogonal" and ex is not None:
        ok, detalle = _base_ortogonal(candidata, ex.datos["vectores"])
        return Veredicto(ok, "base ortogonal", detalle)
    if nombre == "primitiva" and ex is not None:
        from academic_core.domain.circuits.mathlab import derive_mv
        derivada = mvexpr_presentacion.text(derive_mv.differentiate(mvexpr_parser.parse(re.sub(r"\+\s*C\s*$", "", str(candidata))), "x", Trace()))
        ok, metodo, detalle, sello = _expresion(derivada, str(ex.datos["expr"]))
        return Veredicto(ok, "al derivar tu respuesta, " + ("sale" if ok else "no sale") + " la función", detalle, sello)
    if nombre == "complejo" and ex is not None:
        from academic_core.domain.circuits.mathlab import contrato as C
        r = C.calcular(C.Peticion("complejo", str(candidata).replace("·", "*")))
        ok = str(r.exacto) == str(ex.solucion)
        return Veredicto(ok, "número complejo", f"{r.exacto} {'=' if ok else '≠'} {ex.solucion}" if ok else f"lo que has escrito vale {r.exacto}")
    raise _error("BAD_INPUT", f"propiedad sin comprobador: {nombre}")


def _base_ortogonal(candidata, vectores) -> tuple[bool, str]:
    try:
        filas = [[_num(v) for v in f] for f in candidata]
    except TypeError:
        raise _error("BAD_INPUT", "una base es una lista de vectores") from None
    dados = [[float(v) for v in f] for f in vectores]
    if any(None in f or len(f) != len(dados[0]) for f in filas):
        raise _error("BAD_INPUT", f"cada vector tiene {len(dados[0])} números")
    if len(filas) != len(dados):
        return False, f"hacen falta {len(dados)} vectores"

    def por(u, v):
        return sum(x * y for x, y in zip(u, v))
    for i, u in enumerate(filas):
        if por(u, u) < 1e-18:
            return False, f"el vector {i + 1} es nulo"
        for j in range(i):
            if abs(por(u, filas[j])) > 1e-9 * math.sqrt(por(u, u) * por(filas[j], filas[j])):
                return False, f"los vectores {j + 1} y {i + 1} no son perpendiculares"
    for i, v in enumerate(dados):                           # perpendiculares y tantos como hacen falta: solo queda que generen lo mismo
        resto = [x - sum(por(v, u) / por(u, u) * u[k] for u in filas) for k, x in enumerate(v)]
        if por(resto, resto) > 1e-16 * max(1.0, por(v, v)):
            return False, f"no generan el mismo subespacio: falta el vector {i + 1} del enunciado"
    return True, "perpendiculares dos a dos y del mismo subespacio"


def _matriz_gram(a) -> tuple[bool, str, str]:
    try:
        filas = [[_num(v) for v in f] for f in a]
    except TypeError:
        raise _error("BAD_INPUT", "una matriz es una lista de filas") from None
    if any(None in f for f in filas):
        raise _error("BAD_INPUT", "algún valor de la matriz no es un número")
    n = len(filas)
    if any(len(f) != n for f in filas):
        return False, "propiedad Aᵀ·A = I", "no es una matriz cuadrada"
    cols = [[filas[i][j] for i in range(n)] for j in range(n)]
    for j in range(n):
        for k in range(n):
            p = sum(cols[j][i] * cols[k][i] for i in range(n))
            if abs(p - (1.0 if j == k else 0.0)) > 1e-9:
                return (False, "propiedad Aᵀ·A = I",
                        f"la posición ({j}, {k}) de Aᵀ·A vale {p}")
    return True, "propiedad Aᵀ·A = I", "Aᵀ·A = I"
