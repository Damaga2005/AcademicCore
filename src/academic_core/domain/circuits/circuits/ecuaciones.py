# SPDX-License-Identifier: MIT
"""CI-0 (Anexo A): el catálogo de ecuaciones con unidades y validez.

Cada ley o relación del laboratorio es **un dato**, no código disperso: id,
nombre, expresión, dimensiones de cada variable, dimensión de salida,
condición de validez, método alterno de verificación, dual, asignatura y
origen. Al arrancar (y en la suite) el catálogo **se autovalida**: cada
entrada evaluable se evalúa en sus puntos de prueba con el motor real de
``engineering.equations`` y tiene que dar la dimensión declarada y el valor
esperado. Añadir una relación con dimensiones incoherentes hace fallar la
validación, igual que las leyes de Boole en Diseño Digital.

Dos honestidades que este fichero no esconde:

1. **Nombres que chocan con unidades.** El motor da prioridad a las
   variables del entorno sobre los símbolos de unidad, así que ``Q = C * V``
   funciona si se le pasan ``C`` y ``V``. Pero al *leer* la expresión, ``C``
   parece un culombio y ``V`` un voltio, y la lista de variables sale vacía.
   Por eso aquí las variables llevan nombres de varias letras (``C1``,
   ``Vc``, ``Tper``, ``nide``): lo que se lee es lo que se evalúa, y la
   comprobación de «variables declaradas = variables usadas» muerde de
   verdad. Los dos nombres de una letra que se probaron y chocaron
   (``nn`` es una unidad, ``s`` es el segundo) están documentados donde
   corresponde y no se usan.
2. **Lo no evaluable se declara, no se finge.** Hay relaciones del Anexo A
   que el motor de ecuaciones no puede evaluar: sumas sobre N ramas (KCL,
   KVL), derivadas temporales, fasores complejos, dimensiones compuestas sin
   símbolo (``A/V²``, ``F/m``) o procedimientos (Routh). Esas entradas van
   con ``evaluable=False``, el motivo escrito y el responsable (el motor o
   la fase que las cubre). Una entrada no evaluable con puntos de prueba, o
   una evaluable sin ellos, hace fallar la validación: ni lo uno ni lo otro
   se deja pasar en silencio. Los límites que sí cayeron (π como constante
   del motor; kelvin, K/W y V/s en unidades) convirtieron sus entradas en
   evaluables; los complejos se quedan donde están por arquitectura (los
   verifica su motor en los tests, no este).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.engineering.equations import (
    EquationError, evaluate, parse_equation,
)
from academic_core.domain.engineering.units import (
    DIM_NAMES, UnitError, parse_quantity, parse_unit,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida

#: versión del catálogo (cambia si cambia una expresión o un punto de prueba)
CATALOGO_VERSION = "circuits-ecuaciones/1.0"

#: tolerancia relativa por defecto al comparar un punto de prueba. Con
#: aritmética racional el residuo de una entrada exacta es cero; la holgura
#: existe para las transcendentes (exp, log, sqrt), que el motor calcula con
#: unas 28 cifras. 1e-9 deja pasar el redondeo honesto y caza cualquier ley
#: mal aplicada, que se desvía en tanto por ciento.
TOL_DEFECTO = Decimal("1e-9")


@dataclass(frozen=True)
class PuntoPrueba:
    """Un caso numérico: entradas como las escribe un estudiante y lo esperado."""

    entradas: dict  # nombre -> "valor unidad", p. ej. {"R1": "1 kohm"}
    esperado: str   # "valor unidad", p. ej. {"1 ms"}
    tol: str = "1e-9"


@dataclass(frozen=True)
class EcuacionCatalogo:
    """Una ley o relación del Anexo A, como dato validable."""

    id: str              # "ec:<nombre>", estable, nunca se reutiliza
    nombre: str
    expresion: str       # la que evalúa engineering.equations
    entradas: dict = field(default_factory=dict)  # nombre -> unidad esperada
    salida_dim: str = ""      # valor de DIM_NAMES ("voltage", ...)
    validez: str = ""         # condición bajo la que la fórmula vale
    metodo_alt: str = ""      # el segundo camino, escrito
    fuente: str = ""          # asignatura: "CCE", "AC", "DE", ...
    evaluable: bool = True
    motivo_no_evaluable: str = ""
    generalidad: str = "general"  # "general" o "caso" (instancia de una ley N-aria)
    ley: str | None = None        # ley padre si es "caso"
    dual: str | None = None       # id de la entrada dual, si la hay
    origen: str = "nuevo"         # "nuevo" | "f6:<clave>" | "f8a:<id>"
    puntos: tuple = ()


_CATALOGO: dict[str, EcuacionCatalogo] = {}


def registra(e: EcuacionCatalogo) -> EcuacionCatalogo:
    if e.id in _CATALOGO:
        raise EntradaInvalida(f"ecuación duplicada: {e.id}")
    _CATALOGO[e.id] = e
    return e


def todas() -> dict[str, EcuacionCatalogo]:
    return dict(_CATALOGO)


def nombres() -> list[str]:
    return sorted(_CATALOGO)


def evaluables() -> dict[str, EcuacionCatalogo]:
    return {k: v for k, v in _CATALOGO.items() if v.evaluable}


def busca(id: str) -> EcuacionCatalogo:
    try:
        return _CATALOGO[id]
    except KeyError:
        # sugerencia por fragmentos: «divisor-tenson» no contiene a
        # «ec:divisor-tension», pero «divisor» sí acerca a los dos divisores.
        import re
        fragmentos = [f for f in re.split(r"[^a-z0-9]+", id.lower())
                      if len(f) >= 4]
        vistas: list[str] = []
        for f in fragmentos:
            vistas.extend(k for k in _CATALOGO if f in k and k not in vistas)
        pista = (", ".join(vistas[:5]) if vistas
                 else ", ".join(nombres()[:5]))
        raise EntradaInvalida(
            f"no hay ninguna ecuación llamada {id!r}; "
            f"parecidas o primeras: {pista}") from None


def _rel(a: Decimal, b: Decimal) -> Decimal:
    if a == b == 0:
        return Decimal(0)
    escala = max(abs(a), abs(b))
    if escala == 0:
        return Decimal(0)
    return abs(a - b) / escala


def valida(e: EcuacionCatalogo) -> list[str]:
    """Comprueba una entrada y devuelve sus fallos (vacío = válida)."""
    fallos: list[str] = []
    if not e.id.startswith("ec:"):
        fallos.append(f"{e.id}: el id tiene que empezar por «ec:»")
    for campo in ("nombre", "expresion", "salida_dim", "validez",
                  "metodo_alt", "fuente"):
        if campo == "expresion" and not e.evaluable:
            continue  # lo procedimental (Routh, Barkhausen...) no es fórmula
        if not getattr(e, campo):
            fallos.append(f"{e.id}: el campo «{campo}» está vacío")
    if e.salida_dim and e.evaluable and e.salida_dim not in set(DIM_NAMES.values()):
        fallos.append(f"{e.id}: dimensión de salida desconocida "
                      f"{e.salida_dim!r}")
    if not e.expresion:
        # Sin expresión solo vale lo no evaluable y procedimental (Routh,
        # Barkhausen...): un procedimiento no es una fórmula.
        if e.evaluable:
            return fallos + [f"{e.id}: evaluable sin expresión"]
    else:
        try:
            ec = parse_equation(e.expresion)
        except (EquationError, UnitError) as exc:
            return fallos + [f"{e.id}: la expresión no se entiende: {exc}"]
    if e.generalidad not in ("general", "caso"):
        fallos.append(f"{e.id}: generalidad {e.generalidad!r}; "
                      f"«general» o «caso»")
    if e.generalidad == "caso" and not e.ley:
        fallos.append(f"{e.id}: una instancia «caso» declara su ley padre")
    if e.dual is not None and e.dual not in _CATALOGO:
        # el dual puede registrarse después; se comprueba en valida_todo
        pass
    if not e.evaluable:
        if not e.motivo_no_evaluable:
            fallos.append(f"{e.id}: no evaluable sin motivo escrito")
        if e.puntos:
            fallos.append(f"{e.id}: no evaluable con puntos de prueba: "
                          f"o se evalúa o no se evalúa")
        return fallos
    # -- evaluable: tiene que demostrarlo -----------------------------------
    if e.motivo_no_evaluable:
        fallos.append(f"{e.id}: evaluable con motivo de no evaluable: sobra")
    if not e.puntos:
        fallos.append(f"{e.id}: evaluable sin puntos de prueba")
        return fallos
    if set(ec.variables) != set(e.entradas):
        fallos.append(
            f"{e.id}: la expresión usa {sorted(ec.variables)} y se declaran "
            f"{sorted(e.entradas)}")
    dims_esperadas: dict[str, object] = {}
    for nombre, unidad in e.entradas.items():
        try:
            dims_esperadas[nombre] = parse_unit(unidad).dimension
        except UnitError as exc:
            fallos.append(f"{e.id}: la unidad de {nombre} no existe: {exc}")
    for i, p in enumerate(e.puntos):
        if set(p.entradas) != set(e.entradas):
            fallos.append(f"{e.id} punto {i}: pide {sorted(p.entradas)} y la "
                          f"entrada declara {sorted(e.entradas)}")
            continue
        entorno = {}
        for nombre, texto in p.entradas.items():
            try:
                entorno[nombre] = parse_quantity(texto)
            except (UnitError, ValueError) as exc:
                fallos.append(f"{e.id} punto {i}: {nombre} no se entiende "
                              f"({texto!r}): {exc}")
                break
            if (nombre in dims_esperadas
                    and entorno[nombre].dimension != dims_esperadas[nombre]):
                fallos.append(
                    f"{e.id} punto {i}: {nombre} mide "
                    f"{entorno[nombre].dim_name} y se esperaba la dimensión "
                    f"de {e.entradas[nombre]!r}")
        else:
            try:
                valor = evaluate(ec, entorno)
            except (EquationError, UnitError, ArithmeticError) as exc:
                fallos.append(f"{e.id} punto {i}: al evaluar: {exc}")
                continue
            if valor.dim_name != e.salida_dim:
                fallos.append(
                    f"{e.id} punto {i}: sale en {valor.dim_name} y se "
                    f"declaró {e.salida_dim}")
                continue
            try:
                ref = parse_quantity(p.esperado)
            except (UnitError, ValueError) as exc:
                fallos.append(f"{e.id} punto {i}: lo esperado no se entiende "
                              f"({p.esperado!r}): {exc}")
                continue
            if ref.dimension != valor.dimension:
                fallos.append(
                    f"{e.id} punto {i}: lo esperado mide {ref.dim_name} y el "
                    f"cálculo da {valor.dim_name}")
                continue
            try:
                tol = Decimal(p.tol)
            except ArithmeticError:
                fallos.append(f"{e.id} punto {i}: tolerancia mala {p.tol!r}")
                continue
            if _rel(valor.to_base(), ref.to_base()) > tol:
                fallos.append(
                    f"{e.id} punto {i}: da {valor.to_base()} y se esperaba "
                    f"{ref.to_base()} (tol {tol})")
    return fallos


def valida_todo() -> list[str]:
    """Valida el catálogo entero. Vacío = el catálogo arranca."""
    fallos: list[str] = []
    for e in _CATALOGO.values():
        fallos.extend(valida(e))
    for e in _CATALOGO.values():
        if e.dual is not None and e.dual not in _CATALOGO:
            fallos.append(f"{e.id}: su dual {e.dual!r} no existe")
    return fallos


def _p(entradas: dict, esperado: str, tol: str = "1e-9") -> PuntoPrueba:
    return PuntoPrueba(entradas, esperado, tol)


def _ec(id: str, nombre: str, expresion: str, entradas: dict, salida_dim: str,
        validez: str, metodo_alt: str, fuente: str, puntos: tuple,
        generalidad: str = "general", ley: str | None = None,
        dual: str | None = None, origen: str = "nuevo") -> EcuacionCatalogo:
    return registra(EcuacionCatalogo(
        id=f"ec:{id}", nombre=nombre, expresion=expresion, entradas=entradas,
        salida_dim=salida_dim, validez=validez, metodo_alt=metodo_alt,
        fuente=fuente, evaluable=True, generalidad=generalidad, ley=ley,
        dual=dual, origen=origen, puntos=puntos))


def _doc(id: str, nombre: str, expresion: str, salida_dim: str, validez: str,
         metodo_alt: str, fuente: str, motivo: str,
         generalidad: str = "general", ley: str | None = None,
         dual: str | None = None) -> EcuacionCatalogo:
    """Una relación del Anexo A que el motor no evalúa: documentada con su
    motivo y su responsable, sin puntos de prueba que finjan evaluarla."""
    return registra(EcuacionCatalogo(
        id=f"ec:{id}", nombre=nombre, expresion=expresion, entradas={},
        salida_dim=salida_dim, validez=validez, metodo_alt=metodo_alt,
        fuente=fuente, evaluable=False, motivo_no_evaluable=motivo,
        generalidad=generalidad, ley=ley, dual=dual, origen="documentada"))


# ---------------------------------------------------------------------------
# A.1 Circuitos básicos y teoría de circuitos
# ---------------------------------------------------------------------------

_ec("ohm-v", "Ley de Ohm (tensión)", "V = I1 * R1",
    {"I1": "A", "R1": "ohm"}, "voltage",
    "resistencia lineal; convención pasiva",
    "recircular por I = V/R con los mismos datos", "CCE",
    (_p({"I1": "1 A", "R1": "4.7 ohm"}, "4.7 V"),
     _p({"I1": "2 mA", "R1": "1 kohm"}, "2 V")),
    dual="ec:ohm-i", origen="f6:ohm-v")

_ec("ohm-i", "Ley de Ohm (corriente)", "I = V1 / R1",
    {"V1": "V", "R1": "ohm"}, "current",
    "resistencia lineal; R1 ≠ 0; convención pasiva",
    "recircular por V = I·R con los mismos datos", "CCE",
    (_p({"V1": "5 V", "R1": "1 kohm"}, "5 mA"),),
    dual="ec:ohm-v", origen="f6:ohm-i")

_ec("ohm-r", "Ley de Ohm (resistencia)", "R = V1 / I1",
    {"V1": "V", "I1": "A"}, "resistance",
    "resistencia lineal; I1 ≠ 0",
    "potencia disipada como segundo camino", "CCE",
    (_p({"V1": "12 V", "I1": "3 A"}, "4 ohm"),),
    origen="f6:ohm-r")

_ec("potencia-vi", "Potencia absorbida", "P = V1 * I1",
    {"V1": "V", "I1": "A"}, "power",
    "convención pasiva: P > 0 absorbe, P < 0 entrega",
    "recalcular por otra pareja (V, R) o (I, R)", "CCE",
    (_p({"V1": "12 V", "I1": "1.5 A"}, "18 W"),),
    origen="f6:power-vi")

_ec("potencia-i2r", "Potencia en R (por corriente)", "P = I1 ** 2 * R1",
    {"I1": "A", "R1": "ohm"}, "power",
    "resistencia ideal; convención pasiva",
    "recalcular por P = V·I", "CCE",
    (_p({"I1": "2 A", "R1": "10 ohm"}, "40 W"),),
    origen="f6:power-i2r")

_ec("potencia-v2r", "Potencia en R (por tensión)", "P = V1 ** 2 / R1",
    {"V1": "V", "R1": "ohm"}, "power",
    "resistencia ideal; R1 ≠ 0; convención pasiva",
    "recalcular por P = V·I", "CCE",
    (_p({"V1": "12 V", "R1": "100 ohm"}, "1.44 W"),),
    origen="f6:power-v2r")

_ec("serie-par", "Serie de dos resistencias", "Req = R1 + R2",
    {"R1": "ohm", "R2": "ohm"}, "resistance",
    "mismo camino de corriente; sin ramas intermedias",
    "MNA del lazo", "CCE",
    (_p({"R1": "100 ohm", "R2": "220 ohm"}, "320 ohm"),),
    generalidad="caso", ley="law:series-resistors",
    origen="f8a:equation:series-resistors-pair")

_ec("paralelo-par", "Paralelo de dos resistencias",
    "Req = (R1 * R2) / (R1 + R2)",
    {"R1": "ohm", "R2": "ohm"}, "resistance",
    "misma tensión en ambas; R1 + R2 ≠ 0",
    "MNA de los dos nodos", "CCE",
    (_p({"R1": "4 kohm", "R2": "4 kohm"}, "2 kohm"),),
    generalidad="caso", ley="law:parallel-resistors",
    origen="f8a:equation:parallel-resistors-pair")

_ec("divisor-tension", "Divisor de tensión", "Vout = Vin * R2 / (R1 + R2)",
    {"Vin": "V", "R1": "ohm", "R2": "ohm"}, "voltage",
    "sin carga (Iout ≈ 0); R1 + R2 ≠ 0",
    "MNA de 2 nodos", "CCE",
    (_p({"Vin": "12 V", "R1": "2 kohm", "R2": "4 kohm"}, "8 V"),),
    generalidad="caso", ley="law:voltage-divider",
    dual="ec:divisor-corriente",
    origen="f8a:equation:voltage-divider-pair")

_ec("divisor-corriente", "Divisor de corriente",
    "I1 = Itot * R2 / (R1 + R2)",
    {"Itot": "A", "R1": "ohm", "R2": "ohm"}, "current",
    "ramas en paralelo; Itot conocida",
    "MNA de los dos nodos", "CCE",
    (_p({"Itot": "9 mA", "R1": "2 kohm", "R2": "4 kohm"}, "6 mA"),),
    generalidad="caso", ley="law:current-divider",
    dual="ec:divisor-tension",
    origen="f8a:equation:current-divider-pair")

_ec("delta-y", "Transformación Δ→Y (una rama)",
    "Ra = Rab * Rac / (Rab + Rbc + Rac)",
    {"Rab": "ohm", "Rbc": "ohm", "Rac": "ohm"}, "resistance",
    "red pasiva de tres nodos",
    "resistencia vista entre cada par de terminales", "AC",
    (_p({"Rab": "30 ohm", "Rbc": "30 ohm", "Rac": "30 ohm"}, "10 ohm"),),
    dual="ec:y-delta")

_ec("y-delta", "Transformación Y→Δ (un lado)",
    "Rab = (Ra * Rb + Rb * Rc + Rc * Ra) / Rc",
    {"Ra": "ohm", "Rb": "ohm", "Rc": "ohm"}, "resistance",
    "red pasiva de tres nodos; Rc ≠ 0",
    "resistencia vista entre cada par de terminales", "AC",
    (_p({"Ra": "10 ohm", "Rb": "10 ohm", "Rc": "10 ohm"}, "30 ohm"),),
    dual="ec:delta-y")

_ec("thevenin-rth", "Resistencia de Thevenin", "Rth = Vth / In",
    {"Vth": "V", "In": "A"}, "resistance",
    "red lineal; In ≠ 0 (cortocircuito medible)",
    "equivalente Norton y barrido de carga", "CCE",
    (_p({"Vth": "12 V", "In": "3 A"}, "4 ohm"),))

_ec("thevenin-carga", "Tensión sobre la carga (Thevenin)",
    "Vcarga = Vth * Rl / (Rth + Rl)",
    {"Vth": "V", "Rth": "ohm", "Rl": "ohm"}, "voltage",
    "red lineal; carga resistiva",
    "divisor recalculado por Norton", "CCE",
    (_p({"Vth": "8 V", "Rth": "4 ohm", "Rl": "4 ohm"}, "4 V"),))

_ec("millman-2", "Millman de dos ramas",
    "Vm = (V1 * G2 + V2 * G1) / (G1 + G2)",
    {"V1": "V", "V2": "V", "G1": "S", "G2": "S"}, "voltage",
    "ramas fuente + resistencia en paralelo; G1 + G2 ≠ 0",
    "MNA del nodo común", "AC",
    (_p({"V1": "12 V", "V2": "6 V", "G1": "1 mS", "G2": "1 mS"}, "9 V"),))

_ec("pmax", "Máxima transferencia de potencia",
    "Pmax = Vth ** 2 / (4 * Rth)",
    {"Vth": "V", "Rth": "ohm"}, "power",
    "carga resistiva con RL = Rth; con reactancia, ZL = Zth*",
    "barrido de RL alrededor de Rth", "CCE",
    (_p({"Vth": "12 V", "Rth": "4 ohm"}, "9 W"),))

_ec("puente-equilibrio", "Equilibrio del puente de Wheatstone",
    "ratio = (R1 * R4) / (R2 * R3)",
    {"R1": "ohm", "R2": "ohm", "R3": "ohm", "R4": "ohm"},
    "dimensionless",
    "puente de cuatro brazos; equilibrado exactamente cuando ratio == 1",
    "MNA: tensión nula en la diagonal", "CCE",
    (_p({"R1": "4 ohm", "R2": "6 ohm", "R3": "4 ohm", "R4": "6 ohm"}, "1"),),
    origen="f8a:equation:bridge-balance")

_ec("energia-condensador", "Energía del condensador",
    "Ecap = 0.5 * C1 * Vc ** 2",
    {"C1": "F", "Vc": "V"}, "energy",
    "condensador lineal",
    "fórmula inversa (carga desde energía)", "CCE",
    (_p({"C1": "100 uF", "Vc": "10 V"}, "5 mJ"),),
    origen="f6:energy-cap")

_ec("energia-bobina", "Energía de la bobina", "Eind = 0.5 * L1 * I1 ** 2",
    {"L1": "H", "I1": "A"}, "energy",
    "bobina lineal sin saturación",
    "fórmula inversa", "CCE",
    (_p({"L1": "1 mH", "I1": "2 A"}, "2 mJ"),),
    origen="f6:energy-ind")

_ec("carga-condensador", "Carga del condensador", "Qc = C1 * Vc",
    {"C1": "F", "Vc": "V"}, "charge",
    "condensador lineal",
    "energía como segundo camino", "CCE",
    (_p({"C1": "10 uF", "Vc": "5 V"}, "50 uC"),),
    origen="f6:charge-qcv")

_ec("frecuencia-periodo", "Frecuencia y periodo", "f = 1 / Tper",
    {"Tper": "s"}, "frequency",
    "señal periódica; Tper ≠ 0",
    "ida y vuelta (periodo desde frecuencia)", "CCE",
    (_p({"Tper": "20 ms"}, "50 Hz"),),
    origen="f6:freq-period")

_ec("mutua-m", "Inductancia mutua", "M = k * sqrt(L1 * L2)",
    {"k": "1", "L1": "H", "L2": "H"}, "inductance",
    "0 ≤ k ≤ 1; acoplo sin saturación",
    "fórmula inversa (k desde M medida)", "AC",
    (_p({"k": "0.9", "L1": "1 mH", "L2": "4 mH"}, "1.8 mH"),))

# ---------------------------------------------------------------------------
# A.2 Transitorios y respuesta en el tiempo
# ---------------------------------------------------------------------------

_ec("tau-rc", "Constante de tiempo RC", "tau = R1 * C1",
    {"R1": "ohm", "C1": "F"}, "time",
    "primer orden; R vista por el condensador",
    "integración numérica del escalón", "AC",
    (_p({"R1": "1 kohm", "C1": "1 uF"}, "1 ms"),))

_ec("tau-rl", "Constante de tiempo RL", "tau = L1 / R1",
    {"L1": "H", "R1": "ohm"}, "time",
    "primer orden; R1 ≠ 0",
    "integración numérica del escalón", "AC",
    (_p({"L1": "1 H", "R1": "1 kohm"}, "1 ms"),))

_ec("subida-10-90", "Tiempo de subida 10–90 %", "tr = 2.2 * tau",
    {"tau": "s"}, "time",
    "primer orden; escalón ideal",
    "integración numérica", "AC",
    (_p({"tau": "1 ms"}, "2.2 ms"),))

_ec("establecimiento-1", "Establecimiento al 1 %", "ts = 4.6 * tau",
    {"tau": "s"}, "time",
    "primer orden; escalón ideal",
    "integración numérica", "AC",
    (_p({"tau": "1 ms"}, "4.6 ms"),))

_ec("rc-escalon", "RC a escalón (respuesta completa)",
    "v = Vinf * (1 - exp(0 - t / tau))",
    {"Vinf": "V", "t": "s", "tau": "s"}, "voltage",
    "escalón ideal; condensador descargado en t = 0; sin carga",
    "integración numérica (mna/transient.py); coincide con el canónico "
    "rc_escalon", "AC",
    (_p({"Vinf": "5 V", "t": "1 ms", "tau": "1 ms"},
        "3.1606027941427884 V", "1e-9"),))

_ec("w0-lc", "Pulsación propia LC", "w0 = 1 / sqrt(L1 * C1)",
    {"L1": "H", "C1": "F"}, "frequency",
    "sin pérdidas; para f0 en Hz falta 2π (ver ec:resonancia-f0-hz)",
    "periodo medido en simulación transitoria", "AC",
    (_p({"L1": "1 H", "C1": "1 F"}, "1 Hz"),))

_ec("q-serie", "Q de resonancia serie", "Qs = sqrt(L1 / C1) / R1",
    {"L1": "H", "C1": "F", "R1": "ohm"}, "dimensionless",
    "serie RLC; no confundir con el paralelo (E-09)",
    "ancho de banda por barrido de |Z|", "AC",
    (_p({"L1": "1 H", "C1": "1 uF", "R1": "100 ohm"}, "10"),))

_ec("q-paralelo", "Q de resonancia paralelo", "Qp = R1 * sqrt(C1 / L1)",
    {"R1": "ohm", "C1": "F", "L1": "H"}, "dimensionless",
    "paralelo RLC; no confundir con el serie (E-09)",
    "ancho de banda por barrido de |Z|", "AC",
    (_p({"R1": "100 ohm", "C1": "1 uF", "L1": "1 H"}, "0.1"),))

# ---------------------------------------------------------------------------
# A.3 Régimen sinusoidal y potencia
# ---------------------------------------------------------------------------

_ec("v-eficaz-seno", "Valor eficaz de la senoide", "Vrms = Vp / sqrt(2)",
    {"Vp": "V"}, "voltage",
    "senoide pura; convención valor_efectivo = V_ef",
    "integración numérica del periodo", "AC",
    (_p({"Vp": "10 V"}, "7.0710678118654755 V", "1e-9"),))

_ec("ganancia-db", "Ganancia en decibelios", "GdB = 20 * log10(Av)",
    {"Av": "1"}, "dimensionless",
    "Av > 0; convención db = 20log10 (amplitud)",
    "ida y vuelta (razón desde dB)", "AC",
    (_p({"Av": "10"}, "20"),))

_ec("linea-estrella", "Tensión de línea en estrella", "Vl = Vf * sqrt(3)",
    {"Vf": "V"}, "voltage",
    "trifásica equilibrada en Y",
    "fasores de las tres fases", "AC",
    (_p({"Vf": "230 V"}, "398.3716857408418 V", "1e-9"),))

_ec("potencia-trifasica", "Potencia trifásica equilibrada",
    "P = S3 * Vl * Il * fp",
    {"S3": "1", "Vl": "V", "Il": "A", "fp": "1"}, "power",
    "trifásica equilibrada; S3 = √3 pasado como dato (el motor no liga "
    "√3 a su origen: viene de ec:linea-estrella); fp = cos φ",
    "suma por fase", "AC",
    (_p({"S3": "1.7320508075688772", "Vl": "400 V", "Il": "10 A",
         "fp": "0.8"}, "5542.562584715419 W", "1e-9"),))

# ---------------------------------------------------------------------------
# A.4 Laplace, Bode y control (lo evaluable con este motor)
# ---------------------------------------------------------------------------

_ec("lazo-t", "Ganancia de lazo cerrado", "T = Gol / (1 + Gol * Hfb)",
    {"Gol": "1", "Hfb": "1"}, "dimensionless",
    "modelo de lazo con Gol y Hfb constantes en la frecuencia de estudio "
    "(se escriben así porque «G» es giga y «H» el henrio)",
    "simulación del lazo", "SC",
    (_p({"Gol": "100", "Hfb": "0.1"}, "9.090909090909092", "1e-9"),))

# ---------------------------------------------------------------------------
# A.5 Dispositivos y semiconductores (lo evaluable sin modelo de CI-9)
# ---------------------------------------------------------------------------

_ec("shockley", "Diodo de Shockley", "Id = Is * (exp(Vd / (nide * Vt)) - 1)",
    {"Is": "A", "Vd": "V", "nide": "1", "Vt": "V"}, "current",
    "polarización directa; temperatura constante (Vt dada); "
    "nide es el factor de idealidad (se escribe así porque «nn» es una "
    "unidad y «n» sola se confunde con el prefijo)",
    "Newton y bisección (mna/diode.py)", "DE",
    (_p({"Is": "1 pA", "Vd": "0.1 V", "nide": "1", "Vt": "25.85 mV"},
        "46.86918383178328 pA", "1e-9"),))

_ec("bjt-ic-activa", "Colector del BJT en activa", "Ic = beta * Ib",
    {"beta": "1", "Ib": "A"}, "current",
    "activa: se comprueba VCE > VCEsat como hipótesis (no evaluada aquí)",
    "MNA no lineal (mna/bjt.py)", "DE",
    (_p({"beta": "100", "Ib": "10 uA"}, "1 mA"),))

_ec("union-pn-vbi", "Potencial built-in de la unión",
    "Vbi = Vt * log(Na * Nd / (ni * ni))",
    {"Vt": "V", "Na": "1", "Nd": "1", "ni": "1"}, "voltage",
    "unión abrupta en equilibrio; Na, Nd y ni en las mismas unidades de "
    "concentración (adimensionales aquí porque units.py no trae cm⁻³)",
    "fórmulas cruzadas (anchura de zona)", "DE",
    (_p({"Vt": "25.85 mV", "Na": "1e16", "Nd": "1e16", "ni": "1e10"},
        "0.714261895846753 V", "1e-9"),))

_ec("miller-entrada", "Capacidad Miller a la entrada", "Cm = C1 * (1 - Av)",
    {"C1": "F", "Av": "1"}, "capacitance",
    "banda media; |Av| >> 1",
    "polos por MNA AC", "CA",
    (_p({"C1": "10 pF", "Av": "-100"}, "1010 pF"),))

# ---------------------------------------------------------------------------
# A.6 Analógico, ruido y conversión
# ---------------------------------------------------------------------------

_ec("gbw-polo", "Ancho de banda por GBW", "fc = GBW / Av",
    {"GBW": "Hz", "Av": "1"}, "frequency",
    "un polo dominante; ganancia en lazo cerrado",
    "respuesta H(jw) numérica", "CA",
    (_p({"GBW": "1 MHz", "Av": "10"}, "100 kHz"),))

_ec("friis-cascada", "Friis de tres etapas",
    "Ftot = F1 + (F2 - 1) / G1 + (F3 - 1) / (G1 * G2)",
    {"F1": "1", "F2": "1", "F3": "1", "G1": "1", "G2": "1"},
    "dimensionless",
    "factores y ganancias lineales (no dB); etapas adaptadas",
    "cascada numérica por etapas", "CA",
    (_p({"F1": "2", "F2": "4", "F3": "8", "G1": "10", "G2": "10"},
        "2.37"),))

_ec("adc-lsb", "LSB del convertidor", "LSB = Vfs / 2 ** Nbits",
    {"Vfs": "V", "Nbits": "1"}, "voltage",
    "sin saturación; fondo de escala declarado",
    "cuantización simulada", "CA",
    (_p({"Vfs": "5 V", "Nbits": "10"}, "4.8828125 mV"),))

_ec("adc-sqnr", "SQNR ideal del ADC", "SQNR = 6.02 * Nbits + 1.76",
    {"Nbits": "1"}, "dimensionless",
    "cuantización uniforme; entrada a fondo de escala; resultado en dB",
    "cuantización simulada", "CA",
    (_p({"Nbits": "10"}, "61.96"),))

_ec("rizado-rectificador", "Rizado con filtro por condensador",
    "Vr = Ic / (friz * C1)",
    {"Ic": "A", "friz": "Hz", "C1": "F"}, "voltage",
    "onda completa; C grande (descarga casi lineal)",
    "simulación transitoria del rectificador", "DE",
    (_p({"Ic": "100 mA", "friz": "100 Hz", "C1": "1000 uF"}, "1 V"),))

# ---------------------------------------------------------------------------
# A.7 Alta frecuencia (lo evaluable sin complejos)
# ---------------------------------------------------------------------------

_ec("adaptacion-lambda4", "Adaptador λ/4", "Zt = sqrt(Z0 * Zl)",
    {"Z0": "ohm", "Zl": "ohm"}, "resistance",
    "línea λ/4 a la frecuencia de diseño; cargas reales",
    "Gamma de entrada nula tras adaptar", "RF",
    (_p({"Z0": "50 ohm", "Zl": "100 ohm"}, "70.71067811865476 ohm",
        "1e-9"),))

_ec("roe-gamma", "ROE desde el módulo de Γ",
    "ROE = (1 + modG) / (1 - modG)",
    {"modG": "1"}, "dimensionless",
    "modG = |Γ| < 1 (ROE < 1 es imposible, E-15)",
    "pérdida de retorno como segundo camino", "RF",
    (_p({"modG": "0.5"}, "3"),))

# ---------------------------------------------------------------------------
# A.8 Energía
# ---------------------------------------------------------------------------

_ec("buck-ccm", "Reductor en CCM", "Vo = D * Vi",
    {"D": "1", "Vi": "V"}, "voltage",
    "conducción continua; régimen permanente (voltios-segundo nulo)",
    "balance voltios-segundo", "PEE",
    (_p({"D": "0.5", "Vi": "12 V"}, "6 V"),))

_ec("boost-ccm", "Elevador en CCM", "Vob = Vi / (1 - D)",
    {"D": "1", "Vi": "V"}, "voltage",
    "conducción continua; D < 1; régimen permanente",
    "balance voltios-segundo", "PEE",
    (_p({"D": "0.5", "Vi": "12 V"}, "24 V"),))

_ec("rizado-l-buck", "Rizado de corriente en el buck",
    "dIl = (Vi - Vo) * D / (L1 * fsw)",
    {"Vi": "V", "Vo": "V", "D": "1", "L1": "H", "fsw": "Hz"}, "current",
    "buck en CCM (se escribe «fsw» porque «fs» es el femtosegundo)",
    "simulación conmutada", "PEE",
    (_p({"Vi": "12 V", "Vo": "6 V", "D": "0.5", "L1": "100 uH",
         "fsw": "100 kHz"}, "0.3 A"),))

_ec("trafo-tension", "Tensión del transformador ideal",
    "V2 = V1 * n2 / n1",
    {"V1": "V", "n2": "1", "n1": "1"}, "voltage",
    "ideal: sin pérdidas, sin dispersión, sin saturación",
    "impedancia reflejada como segundo camino", "CCE",
    (_p({"V1": "230 V", "n2": "10", "n1": "100"}, "23 V"),))

_ec("trafo-z-reflejada", "Impedancia reflejada", "Zref = Z1 * (n1 / n2) ** 2",
    {"Z1": "ohm", "n1": "1", "n2": "1"}, "resistance",
    "ideal; carga lineal",
    "relación de tensiones como segundo camino", "CCE",
    (_p({"Z1": "8 ohm", "n1": "10", "n2": "1"}, "800 ohm"),))

# ---------------------------------------------------------------------------
# A.9 Medida
# ---------------------------------------------------------------------------

_ec("gum-tipo-a", "Incertidumbre tipo A", "u = sdesv / sqrt(nmuestras)",
    {"sdesv": "V", "nmuestras": "1"}, "voltage",
    "n medidas independientes; se escribe «sdesv» porque «s» es el segundo",
    "Monte Carlo (Suplemento 1 de la GUM)", "SM",
    (_p({"sdesv": "20 mV", "nmuestras": "4"}, "10 mV"),))

_ec("gum-tipo-b-rect", "Tipo B rectangular", "ub = semi / sqrt(3)",
    {"semi": "V"}, "voltage",
    "distribución rectangular de semiancho dado (resolución, tolerancia)",
    "Monte Carlo", "SM",
    (_p({"semi": "1 mV"}, "0.5773502691896258 mV", "1e-9"),))

# ---------------------------------------------------------------------------
# Relaciones documentadas: existen en el Anexo A pero este motor no las
# evalúa. Cada una dice por qué y quién la cubre. Ninguna lleva puntos de
# prueba: un número sin motor detrás sería decoración.
# ---------------------------------------------------------------------------

_doc("ley-kcl", "KCL (ejemplo de 3 ramas)", "Isale = I1 + I2", "current",
     "parámetros concentrados; convenio de signos declarado (ejemplo: I1 e "
     "I2 entran, Isale sale)",
     "segundo camino: balance de potencias", "CCE",
     "la ley suma un número arbitrario de ramas y no tiene forma de aridad "
     "fija en el motor (ver law:series-resistors y el invariante 1). La "
     "comprueba invariantes.kcl sobre corrientes ya conocidas.",
     generalidad="caso", ley="law:kcl")

_doc("ley-kvl", "KVL (ejemplo de 2 tramos)", "Vfuente = V1 + V2", "voltage",
     "sin flujo magnético variable externo; sentido de recorrido declarado",
     "segundo camino: KCL + balance", "CCE",
     "la ley suma un lazo de longitud arbitraria: sin forma de aridad fija. "
     "La comprueba invariantes.kvl.",
     generalidad="caso", ley="law:kvl")

_doc("tellegen", "Teorema de Tellegen (ejemplo de 2 ramas)",
     "Pgen = P1 + P2", "power",
     "cualquier red; convención pasiva en todas las ramas",
     "KCL y KVL por separado", "CCE",
     "conservación sobre potencias ya calculadas, no cantidad a despejar. "
     "La comprueba invariantes.balance_potencias (sin id de ley propia en "
     "electronics: es general y no instancia).")

_doc("superposicion", "Superposición (ejemplo de 2 fuentes)",
     "Vout = Va + Vb", "voltage",
     "red lineal; las dependientes NO se anulan (trampa E-03)",
     "MNA del circuito completo", "AC",
     "requiere resolver N circuitos y sumar: es un procedimiento del solver, "
     "no una fórmula. Llega con CI-1.")

_doc("reciprocidad", "Reciprocidad", "dif = z12 - z21", "dimensionless",
     "red pasiva lineal",
     "parámetros S como segundo camino", "AC",
     "igualdad entre dos cálculos independientes, no fórmula a evaluar. La "
     "comprueba invariantes.reciproca.")

_doc("condensador-dif", "Condensador (forma diferencial)",
     "ival = C1 * dvdt", "current",
     "parámetros concentrados",
     "energía y carga como segundo camino", "CCE",
     "necesita la derivada temporal, que la aporta el transitorio y no este "
     "motor (dvdt sería aquí un número sin origen). La cubre el transitorio "
     "numérico (mna/transient.py) desde CI-2.")

_doc("bobina-dif", "Bobina (forma diferencial)", "vval = L1 * didt",
     "voltage", "sin saturación",
     "energía y flujo como segundo camino", "CCE",
     "como la del condensador: sin derivada temporal en este motor.")

_doc("acoplo-tension-mutua", "Tensión con acoplo mutuo",
     "v1 = L1 * didt1 + M * didt2", "voltage",
     "0 ≤ k ≤ 1; signo según los puntos de acoplo",
     "medida de M en cortocircuito", "AC",
     "derivada temporal más convenio de signos de los puntos: doble motivo "
     "para no evaluarla aquí. El módulo de M sí se evalúa (ec:mutua-m).")

_doc("mos-saturacion", "MOSFET en saturación",
     "Id = 0.5 * Kn * (Vgs - Vth) ** 2 * (1 + lam * Vds)", "current",
     "saturación: Vds ≥ Vov; convención de Kn declarada (Anexo C: con o sin "
     "el 1/2 según el libro)",
     "MNA no lineal (mna/mosfet.py)", "DE",
     "Kn lleva A/V² y units.py no tiene ese símbolo compuesto. Llega con "
     "CI-9, que trae los modelos.")

_doc("mos-triodo", "MOSFET en triodo",
     "Id = Kn * ((Vgs - Vth) * Vds - Vds ** 2 / 2)", "current",
     "triodo: Vds < Vov; misma convención de Kn",
     "MNA no lineal", "DE",
     "como la de saturación: dimensión compuesta sin símbolo.")

_doc("efecto-cuerpo", "Efecto cuerpo del MOS",
     "Vth = Vth0 + gam * (sqrt(dosphi + Vsb) - sqrt(dosphi))", "voltage",
     "Vsb ≥ 0",
     "medida de Vth frente a Vsb", "DE",
     "sqrt sobre tensiones: la dimensión no es un cuadrado exacto y el motor "
     "lo rechaza (con razón). Llega con CI-9.")

_doc("zona-carga-w", "Anchura de la zona de carga espacial",
     "W = sqrt(Kw * (Vbi - Vd))", "length",
     "unión abrupta; Vd < Vbi",
     "capacidad de unión como segundo camino", "DE",
     "Kw esconde permitividad en F/m y concentraciones en cm⁻³: dos símbolos "
     "compuestos que units.py no trae. Llega con CI-9.")

_doc("c-union", "Capacidad de la unión", "Cj = Cj0 / (1 - Vd / Vbi) ** mexp",
     "capacitance", "Vd < Vbi; mexp según el perfil (1/2 abrupta, 1/3 lineal)",
     "medida C-V", "DE",
     "exponente no entero sobre una magnitud con dimensión: el motor exige "
     "exponente adimensional sobre base adimensional. Llega con CI-9.")

_ec("termica-tj", "Temperatura de unión", "Tj = Tamb + Pdis * Rth",
    {"Tamb": "K", "Pdis": "W", "Rth": "K/W"}, "temperature",
    "régimen permanente; Rth serie unión-ambiente; solo K absoluto "
    "(sin Celsius: lleva offset, no factor; se escribe «Tamb» porque "
    "«Ta» se lee como tera-amperio)",
    "medida con sensor", "PEE",
    (_p({"Tamb": "300 K", "Pdis": "10 W", "Rth": "5 K/W"}, "350 K"),))

_ec("slew-fmax", "Frecuencia máxima por slew-rate",
    "fmax = SR / (2 * pi * Vp)",
    {"SR": "V/s", "Vp": "V"}, "frequency",
    "gran señal; senoide",
    "medida del SR en el osciloscopio", "CA",
    (_p({"SR": "1 MV/s", "Vp": "10 V"}, "15915.49430918953357688837634 Hz",
        "1e-9"),))

_ec("resonancia-f0-hz", "Resonancia en Hz",
    "f0 = 1 / (2 * pi * sqrt(L1 * C1))",
    {"L1": "H", "C1": "F"}, "frequency",
    "sin pérdidas; pi es constante del motor (E-05: no confundir ω con f)",
    "barrido de |Z|", "AC",
    (_p({"L1": "1 H", "C1": "1 F"}, "0.1591549430918953357688837634 Hz",
        "1e-9"),))

_doc("fasor-zl", "Impedancia inductiva", "Zl = jud * w * Lind", "resistance",
     "régimen sinusoidal; convención exponencial = e^{+jwt}",
     "impedancia constitutiva del motor AC (verificada en tests: 1 mH a "
     "1 kHz da j·2π con fase +90°)", "AC",
     "necesita complejos: jud ocupa el lugar de j, que no existe en este "
     "motor. La cubre ac/impedance.py (EXISTE).")

_doc("fasor-zc", "Impedancia capacitiva", "Zc = 1 / (jud * w * Cval)",
     "resistance",
     "régimen sinusoidal; misma convención",
     "impedancia constitutiva del motor AC (verificada en tests: 1 µF a "
     "1 kHz da −j·159.15 con fase −90°)", "AC",
     "como la inductiva: sin complejos aquí.")

_doc("potencia-compleja-s", "Potencia compleja (módulo)",
     "Smod = Vrms * Irms", "power",
     "senoidal; convención valor_efectivo y pasiva",
     "ac/power.py con fasores en fase (verificado en tests: P=10, Q=0, "
     "pf=1)", "AC",
     "el módulo se escribe; el conjugado complejo lo pone ac/power.py "
     "(EXISTE).")

_doc("smith-gamma", "Coeficiente de reflexión",
     "Gc = (Zl - Z0) / (Zl + Z0)", "dimensionless",
     "|Γ| < 1 en pasivas; impedancia de referencia declarada (50 Ω)",
     "rf/smith.py con valores reales (verificado en tests: 100/50 da 1/3 "
     "con vuelta exacta)", "RF",
     "impedancias complejas. La cubre rf/smith.py (EXISTE); el módulo real "
     "sí se evalúa (ec:roe-gamma).")

_doc("parametros-s", "Parámetros S (2 puertos)",
     "b1 = S11 * a1 + S12 * a2", "power",
     "lineal; referencia declarada",
     "reconversión S↔Z", "RF",
     "matrices complejas (ejemplo de una sola onda). Las cubre "
     "rf/sparams.py (EXISTE, parcial).")

_doc("gum-propagacion", "Propagación GUM (2 variables)",
     "uc2 = (c1 * u1) ** 2 + (c2 * u2) ** 2", "voltage",
     "linealidad local; covarianzas declaradas si las hay",
     "Monte Carlo (Suplemento 1)", "SM",
     "necesita derivadas parciales (ci = df/dxi). La cubre metrology/gum.py "
     "(EXISTE).")

_doc("routh", "Criterio de Routh-Hurwitz", "", "dimensionless",
     "polinomio característico con coeficientes reales",
     "raíces numéricas", "SC",
     "procedimiento tabular con casos especiales, no fórmula. Lo cubre "
     "control/stability.py (EXISTE).")

_doc("barkhausen", "Condición de Barkhausen", "", "dimensionless",
     "lazo con no linealidad que fija la amplitud",
     "simulación transitoria del arranque", "CA",
     "criterio de oscilación, no cantidad a despejar. Llega con CI-9 "
     "(osciladores).")

_doc("valor-final-laplace", "Teorema del valor final", "", "voltage",
     "polos en el semiplano izquierdo",
     "simulación del establecimiento", "SC",
     "necesita el límite y los polos. Lo cubre control/ (EXISTE, parcial).")

_doc("trifasica-desequilibrada", "Trifásica desequilibrada", "",
     "voltage",
     "sin hilo de neutro ideal salvo declarado",
     "fasores por fase", "AC",
     "fasores complejos por fase (simétricas). La equilibrada en Y sí se "
     "evalúa (ec:linea-estrella).")

_doc("zener-regulador", "Regulador con zener", "", "current",
     "zener en ruptura; potencias dentro de rango",
     "MNA no lineal", "DE",
     "modelo por tramos con región a comprobar. Llega con CI-9.")

_doc("conmutacion-condicion-inicial", "Conmutación con carga inicial", "",
     "voltage",
     "sin impulsos (sin dirac en la conmutación)",
     "simulación con el estado inicial", "AC",
     "continuidad a imponer antes de resolver, no fórmula (E-19). Llega con "
     "CI-2; ec:rc-escalon cubre el caso descargado.")


__all__ = ["CATALOGO_VERSION", "EcuacionCatalogo", "PuntoPrueba", "registra",
           "todas", "nombres", "evaluables", "busca", "valida", "valida_todo"]
