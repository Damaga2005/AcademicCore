# SPDX-License-Identifier: MIT
"""MATH_LAB ML-0: the stable contract of §5.9, shared with the other labs.

The contract
------------

One entry point, no Qt (§1.2 principle 5)::

    calcular(operacion, entrada, convenciones, nivel, semilla, limites) -> Resultado

Any laboratory — signals, circuits, the digital lab, or a future phase of this
one — calls that. No laboratory calls a screen.

:func:`registrar` adds an **operation**; :func:`registrar_verificador` adds a
**verification plug-in**, which is how another lab lends its engine as a second
path (CIRCUITS_LAB registers ``ac/bode.py`` to check a Bode, per §5.9).

The result
----------

:class:`Resultado` carries exactly the six things §5.9 promises:

1. the **exact value** and, when asked, an approximation with its error;
2. the **step trace** (versioned, serialisable, three detail levels);
3. the **verification seal**;
4. the **graph described as data** — never an image, so another lab can draw it
   its own way;
5. the **conventions used**;
6. the **hypotheses checked**, with a verdict for each.

A version number travels with it. A change that is not backward compatible
increments it, and a consumer that declares the version it was built against is
refused rather than fed a trace it cannot read.

Honesty rules encoded here
--------------------------

- An operation that cannot answer **exactly** does not silently approximate: it
  returns the numeric value *and* says so in ``sello`` and in an ``aviso`` step
  («no sé darte una solución exacta» is the §5.4 message);
- a missing verification plug-in **lowers the seal** to ``solo_numerico``
  instead of hiding the gap;
- the time/size limits of §5.4 are parameters, so a caller can bound a call.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: error, unsupported, ConvencionConjunto, Serie, Serie3D, Malla3D, Graph, Resultado, Limites, Peticion, registrar, registrar_verificador, withdraw_verificador, verificadores, operaciones, texto_complejo, Cancelador, calcular, comprobar_version, validar_forma.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from fractions import Fraction
from typing import Callable

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import (
    PASO,
    TRACE_VERSION,
    Trace,
)
from academic_core.errors import UnsupportedError, ValidationError

#: contract version (§5.9). Consumers declare the one they were built against.
CONTRACT_VERSION = "1.0"

#: message of §5.4, used when no exact method is found
NO_EXACT = "no sé darte una solución exacta"


def error(reason: str, message: str) -> ValidationError:
    """A D2 validation error with this laboratory's reason code.

    Public because the calculators of §8.3 live in a sibling module and must
    report a bad request the same way the contract does.
    """
    return ValidationError(f"{reason}: {message}")


def unsupported(message: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {message}")


# ---------------------------------------------------------------------------
# conventions (§5.11)
# ---------------------------------------------------------------------------

#: the conventions a calculation may depend on, and their allowed values
CONVENTIONS: dict[str, tuple[str, ...]] = {
    "valor_efectivo": ("V_ef", "pico"),
    "signo_exponencial": ("e^{+jwt}", "e^{-iwt}"),
    "db": ("20log10", "10log10"),
    "desviacion_tipica": ("n", "n-1"),
    "chauvenet": ("fijo_3", "clasico"),
    "frecuencia": ("f", "omega"),
    "frecuencia_digital": ("F", "k"),
    "correlacion": ("energia", "potencia"),
    "resto_division": ("no_negativo", "con_signo"),
    "base_logaritmos": ("log2", "ln", "log10"),
    "finanzas": ("nominal", "efectiva"),
    "potencial": ("V_inf_0", "otra"),
}


@dataclass(frozen=True)
class ConvencionConjunto:
    """The conventions an exercise declares, printed with its answer (§5.11)."""

    valores: tuple[tuple[str, str], ...] = ()

    @classmethod
    def of(cls, **kwargs: str) -> "ConvencionConjunto":
        for name, value in kwargs.items():
            if name not in CONVENTIONS:
                raise error("BAD_CONVENTION", f"convención desconocida: {name}")
            if value not in CONVENTIONS[name]:
                raise error(
                    "BAD_CONVENTION",
                    f"«{name}» admite {', '.join(CONVENTIONS[name])}; se dio {value!r}",
                )
        return cls(tuple(sorted(kwargs.items())))

    def get(self, name: str, default: str = "") -> str:
        for key, value in self.valores:
            if key == name:
                return value
        return default

    def as_lines(self) -> list[str]:
        return [f"{k} = {v}" for k, v in self.valores]


# ---------------------------------------------------------------------------
# graph described as data (§5.9: never an image)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Serie:
    """One polyline in a graph, as data."""

    name: str
    xs: tuple[float, ...]
    ys: tuple[float, ...]
    discontinuities: tuple[int, ...] = ()  # indices where the curve is broken


@dataclass(frozen=True)
class Serie3D:
    """One 3D polyline in a graph, as data (a parametrized curve sampled)."""

    name: str
    xs: tuple[float, ...]
    ys: tuple[float, ...]
    zs: tuple[float, ...]
    discontinuities: tuple[int, ...] = ()


@dataclass(frozen=True)
class Malla3D:
    """A parametric surface patch as a grid, as data.

    ``nu × nv`` points row-major over (u, v); a quad with any non-finite corner
    is not drawn. Normals and shading are the viewer's job (painting math, not
    engine data): what the engine guarantees is that finite points lie on r(u,v).
    """

    name: str
    nu: int
    nv: int
    puntos: tuple[tuple[float, float, float], ...] = ()


@dataclass(frozen=True)
class Graph:
    """A graph described as data, with the text alternative of §6."""

    series: tuple[Serie, ...] = ()
    x_label: str = ""
    y_label: str = ""
    description: str = ""  # required: accessibility, §6
    series3d: tuple[Serie3D, ...] = ()
    mallas: tuple[Malla3D, ...] = ()
    zonas: tuple[Serie, ...] = ()  # recintos que se colorean: cada uno, su contorno

    def describe(self) -> str:
        head = self.description or "gráfica"
        for s in self.series:
            if not s.ys:
                continue
            lo, hi = min(s.ys), max(s.ys)
            head += f"; «{s.name}» va de {lo:.6g} a {hi:.6g} en {len(s.ys)} puntos"
        for s in self.series3d:
            xs = [p for p in s.xs if p == p]
            head += f"; curva «{s.name}» en {len(xs)} puntos 3D"
        for m in self.mallas:
            validos = sum(1 for p in m.puntos if all(c == c for c in p))
            head += f"; superficie «{m.name}» en malla {m.nu}×{m.nv} ({validos} puntos)"
        return head


# ---------------------------------------------------------------------------
# the result
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Resultado:
    """What every calculator returns, whatever the laboratory that called it."""

    operacion: str
    #: printable exact value: a string, a number, or a mapping of them
    exacto: object | None = None
    #: the same value as an expression, when there is one, so a caller can send
    #: it to another calculator (§8.1 «enviar el resultado a otra calculadora»)
    exacto_expr: object | None = None
    aproximado: complex | None = None
    error_acotado: float | None = None
    cifras: int = 6
    traza: Trace = field(default_factory=Trace)
    sello: V.Seal = V.Seal(V.NUMERIC_ONLY, "sin comprobar", "")
    grafica: Graph | None = None
    convenciones: ConvencionConjunto = ConvencionConjunto()
    hipotesis: tuple[tuple[str, str], ...] = ()
    version: str = CONTRACT_VERSION
    avisos: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.sello.verdict != V.DISCREPANT

    def como_texto(self) -> str:
        """The whole result as plain text: copy/paste and cross-lab hand-off."""
        lines = [f"operación: {self.operacion}", f"versión del contrato: {self.version}"]
        if self.exacto is not None:
            lines.append(f"exacto: {_format_exact(self.exacto)}")
        if self.aproximado is not None:
            lines.append(f"aproximado: {_format_complex(self.aproximado, self.cifras)}")
        if self.error_acotado is not None:
            lines.append(f"error acotado: {self.error_acotado:.3g}")
        lines.append(f"sello: {self.sello.as_text()}")
        for name, verdict in self.hipotesis:
            lines.append(f"hipótesis: {name} -> {verdict}")
        for line in self.convenciones.as_lines():
            lines.append(f"convención: {line}")
        for aviso in self.avisos:
            lines.append(f"aviso: {aviso}")
        if self.grafica is not None:
            lines.append(f"gráfica: {self.grafica.describe()}")
        rendered = self.traza.render()
        if rendered:
            lines.append("pasos:")
            lines.append(rendered)
        return "\n".join(lines)


def _format_exact(value: object) -> str:
    if isinstance(value, expresiones_ast.Expr):
        return mvexpr_presentacion.pretty(value)
    if isinstance(value, Fraction):
        return str(value)
    if isinstance(value, dict):
        return ", ".join(f"{k}: {_format_exact(v)}" for k, v in sorted(value.items()))
    if isinstance(value, (list, tuple)):
        return ", ".join(_format_exact(v) for v in value)
    return str(value)


def _format_complex(value: complex, digits: int) -> str:
    return texto_complejo(value, digits, "i")


# ---------------------------------------------------------------------------
# limits (§5.4, §5.5)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Limites:
    """Bounds a caller can impose; every one is checked, never assumed."""

    max_pasos: int = 2000
    max_muestras: int = 512
    timeout_segundos: float | None = None

    def validar(self, pasos: int, muestras: int) -> None:
        if pasos > self.max_pasos:
            raise error("EXPRESSION_LIMIT", f"más de {self.max_pasos} pasos")
        if muestras > self.max_muestras:
            raise error("EXPRESSION_LIMIT", f"más de {self.max_muestras} muestras")


@dataclass(frozen=True)
class Peticion:
    """A typed call: what to compute, under which conventions."""

    operacion: str
    entrada: object
    convenciones: ConvencionConjunto = ConvencionConjunto()
    nivel: str = PASO
    semilla: int = V.SAMPLE_SEED
    limites: Limites = Limites()
    cifras: int = 6

    def validar(self) -> None:
        if self.nivel not in ("resumen", "paso", "detallado"):
            raise error("BAD_LEVEL", f"nivel de detalle desconocido: {self.nivel!r}")


peticion = Peticion


# ---------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------

_operaciones: dict[str, Callable[[Peticion], Resultado]] = {}
_verificadores: dict[str, Callable[[Resultado], tuple[bool, str] | None]] = {}
#: the operations each plug-in checks (None = every operation)
_ambito: dict[str, frozenset[str] | None] = {}


def registrar(nombre: str, funcion: Callable[[Peticion], Resultado]) -> None:
    """Register an operation. Re-registering a name is refused, not silent."""
    if nombre in _operaciones:
        raise error("DUPLICATE", f"la operación «{nombre}» ya existe")
    _operaciones[nombre] = funcion


def registrar_verificador(laboratorio: str,
                          funcion: Callable[[Resultado], tuple[bool, str] | None],
                          operaciones: tuple[str, ...] | None = None) -> None:
    """Register another lab's engine as an independent second path (§5.9).

    ``operaciones`` limits it to the operations it knows how to check (CIRCUITS_LAB's
    Bode checker has nothing to say about a derivative). The function may also
    return ``None`` for «does not apply to this result».
    """
    _verificadores[laboratorio] = funcion
    _ambito[laboratorio] = None if operaciones is None else frozenset(operaciones)


def withdraw_verificador(laboratorio: str) -> None:
    _verificadores.pop(laboratorio, None)
    _ambito.pop(laboratorio, None)


def verificadores() -> tuple[str, ...]:
    return tuple(sorted(_verificadores))


def operaciones() -> tuple[str, ...]:
    return tuple(sorted(_operaciones))


def texto_complejo(z, cifras: int = 6, unidad: str = "j") -> str:
    """«0.5 − 0.2j», «−0.2», «0»: sin «+0j» y con el ruido de redondeo a 0."""
    z = complex(z)
    tol = 1e-12 * max(1.0, abs(z))
    re_, im_ = (0.0 if abs(z.real) < tol else z.real), (0.0 if abs(z.imag) < tol else z.imag)
    if im_ == 0:
        return f"{re_ + 0.0:.{cifras}g}"
    if re_ == 0:
        return f"{im_:.{cifras}g}{unidad}"
    return f"{re_:.{cifras}g} {'−' if im_ < 0 else '+'} {abs(im_):.{cifras}g}{unidad}"


class _Interrupcion(BaseException):
    """Se inyecta en el hilo del cálculo; hereda de BaseException para que los
    ``except Exception`` de respaldo del motor no se la traguen."""


class Cancelador:
    """Detiene un :func:`calcular` en curso desde otro hilo (botón «Cancelar»,
    o el plazo de ``Limites.timeout_segundos``). El motor es Python puro, así que
    la excepción asíncrona llega en la siguiente instrucción de bytecode."""

    def __init__(self) -> None:
        import threading

        self._cerrojo = threading.Lock()
        self._hilo: int | None = None
        self.cancelado = False
        self.motivo = "cancelado"

    def _entrar(self) -> None:
        import threading

        with self._cerrojo:
            self._hilo = threading.get_ident()
            if self.cancelado:
                raise _Interrupcion()

    def _salir(self) -> None:
        import ctypes

        with self._cerrojo:
            hilo, self._hilo = self._hilo, None
        if hilo is not None:  # una inyección que llegó tarde no debe saltar fuera
            ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(hilo), None)

    def cancelar(self, motivo: str = "cancelado") -> None:
        import ctypes

        with self._cerrojo:
            self.cancelado, self.motivo = True, motivo
            if self._hilo is not None:
                ctypes.pythonapi.PyThreadState_SetAsyncExc(
                    ctypes.c_ulong(self._hilo), ctypes.py_object(_Interrupcion))


def calcular(peticion: Peticion, cancelador: Cancelador | None = None) -> Resultado:
    """:func:`_calcular` bajo el plazo de ``peticion.limites`` y un cancelador opcional."""
    plazo = peticion.limites.timeout_segundos
    if cancelador is None and not plazo:
        return _calcular(peticion)
    import threading

    cancelador = cancelador or Cancelador()
    temporizador = None
    if plazo:
        temporizador = threading.Timer(
            plazo, cancelador.cancelar, (f"más de {plazo:g} s de cálculo",))
        temporizador.daemon = True
    try:
        try:
            cancelador._entrar()
            if temporizador is not None:
                temporizador.start()
            return _calcular(peticion)
        finally:
            if temporizador is not None:
                temporizador.cancel()
            cancelador._salir()
    except _Interrupcion:
        raise error("TIMEOUT", f"cálculo detenido: {cancelador.motivo}") from None


def _calcular(peticion: Peticion) -> Resultado:
    """The one entry point of §5.9.

    ``peticion`` is validated, dispatched, and the result is passed through the
    registered verification plug-ins. A plug-in that disagrees does not replace
    the result: it downgrades the seal to ``discrepa`` and the discrepancy is
    recorded, so the caller cannot present it as correct (§5.3).
    """
    peticion.validar()
    funcion = _operaciones.get(peticion.operacion)
    if funcion is None:
        raise unsupported(
            f"operación «{peticion.operacion}» no registrada "
            f"(disponibles: {', '.join(operaciones()) or 'ninguna'})"
        )
    from academic_core.domain.circuits.mathlab import letra_de_la_funcion

    entrada, aviso = letra_de_la_funcion.prepara(peticion.operacion, peticion.entrada)
    if entrada is not peticion.entrada:
        peticion = replace(peticion, entrada=entrada)
    from academic_core.domain.circuits.mathlab import datos_posibles

    datos_posibles.revisa(peticion.operacion, peticion.entrada)
    try:
        resultado = funcion(peticion)
        if aviso:
            resultado = replace(resultado, avisos=(*resultado.avisos, aviso))
    except KeyError as exc:
        # una clave que falta en la petición es un error de la petición, no del motor
        if isinstance(peticion.entrada, dict) and exc.args and \
                exc.args[0] not in peticion.entrada:
            raise error("BAD_INPUT", f"falta el dato {exc} en la petición de "
                                     f"«{peticion.operacion}»") from None
        raise
    except (ValueError, TypeError) as exc:
        if _es_dato_mal_escrito(exc):
            raise error("BAD_INPUT", f"un dato de la petición no es un número válido "
                                     f"({exc})") from None
        if isinstance(exc, TypeError) and "NoneType" in str(exc) and _tiene_none(peticion.entrada):
            raise error("BAD_INPUT", "un dato de la petición vale None (vacío)") from None
        if "empty" in str(exc) and _tiene_vacia(peticion.entrada):
            raise error("BAD_INPUT", _FALTA_LISTA.format(peticion.operacion)) from None
        raise
    except (IndexError, ZeroDivisionError):
        # una lista que falta llega como [] y revienta al indexarla o promediarla
        if _tiene_vacia(peticion.entrada):
            raise error("BAD_INPUT", _FALTA_LISTA.format(peticion.operacion)) from None
        raise
    except AttributeError as exc:
        if not isinstance(peticion.entrada, dict) and "has no attribute 'get'" in str(exc):
            raise error("BAD_INPUT", f"«{peticion.operacion}» espera sus datos como "
                                     f"diccionario, no {type(peticion.entrada).__name__}") from None
        raise
    except OverflowError:
        raise error("BAD_INPUT", "un dato de la petición es demasiado grande para "
                                 "calcular con él") from None
    return _con_plug_ins(resultado, peticion)


#: los mensajes de int(), float() y Fraction() al leer un texto que no es un número
_DATO_MAL_ESCRITO = (
    "invalid literal for int()", "could not convert string to float",
    "Invalid literal for Fraction",
)


_FALTA_LISTA = "faltan datos en la petición de «{}»: hay una lista vacía"


def _tiene_vacia(entrada) -> bool:
    """La petición no trae datos, o trae alguna lista vacía (o la omite y el
    cálculo cae en su ``[]`` por defecto, que la entrada no puede mostrar).

    ponytail: heurística; si la petición trae una lista y omite otra, el ``[]`` por
    defecto de la omitida no se ve y el error sale crudo. Validar en cada cálculo si
    hace falta."""
    if isinstance(entrada, dict):
        return not entrada or any(_tiene_vacia(v) for v in entrada.values()) or \
            not any(isinstance(v, (list, tuple)) for v in entrada.values())
    if isinstance(entrada, (list, tuple)):
        return not entrada or any(_tiene_vacia(v) for v in entrada)
    return False


def _tiene_none(entrada) -> bool:
    if entrada is None:
        return True
    if isinstance(entrada, dict):
        return any(_tiene_none(v) for v in entrada.values())
    if isinstance(entrada, (list, tuple)):
        return any(_tiene_none(v) for v in entrada)
    return False


def _es_dato_mal_escrito(exc: Exception) -> bool:
    """Solo los errores de convertir un dato de la petición (``int("1/2")``,
    ``float(None)``); cualquier otro ValueError o TypeError es un fallo del motor y
    sigue saliendo como tal (barrido de 2026-10-07)."""
    texto = str(exc)
    return any(m in texto for m in _DATO_MAL_ESCRITO)


def _con_plug_ins(resultado: Resultado, peticion: Peticion) -> Resultado:
    """Pass the result through the plug-ins that apply to its operation.

    - one that disagrees makes it ``discrepa`` (the caller cannot present it);
    - one that agrees adds its name to the seal but never upgrades the verdict: a
      numeric-only answer confirmed by another numeric engine is still numeric;
    - one that breaks, or says «does not apply», is a gap, recorded as a warning;
    - with no applicable plug-in, a non-exact seal is lowered with the reason.
    """
    aplicables = [n for n in sorted(_verificadores)
                  if _ambito.get(n) is None or resultado.operacion in _ambito[n]]
    coinciden: list[str] = []
    huecos: list[str] = []
    for nombre in aplicables:
        try:
            veredicto = _verificadores[nombre](resultado)
        except Exception as exc:  # a plug-in that breaks is a gap, not a crash
            huecos.append(f"{nombre}: no se pudo ejecutar ({exc})")
            continue
        if veredicto is None:
            continue
        ok, detalle = veredicto
        if not ok:
            return _con(resultado, sello=V.Seal(V.DISCREPANT, nombre, detalle),
                        avisos=resultado.avisos + tuple(huecos)
                        + (f"{nombre}: discrepa — {detalle}",))
        coinciden.append(f"{nombre}: coincide — {detalle}")
    if not coinciden:
        if resultado.sello.verdict == V.VERIFIED:
            return _con(resultado, avisos=resultado.avisos + tuple(huecos))
        motivo = "no hay ningún verificador externo aplicable"
        return _con(_rebaixar(resultado, motivo), avisos=resultado.avisos + tuple(huecos))
    sello = resultado.sello
    return _con(resultado,
                sello=V.Seal(sello.verdict, sello.method or "varios motores",
                             "; ".join([sello.detail] * bool(sello.detail) + coinciden)),
                avisos=resultado.avisos + tuple(huecos))


def _con(resultado: Resultado, **cambios) -> Resultado:
    import dataclasses

    return dataclasses.replace(resultado, version=CONTRACT_VERSION, **cambios)


def _rebaixar(resultado: Resultado, motivo: str) -> Resultado:
    """Lower the seal honestly instead of pretending (§5.9)."""
    if resultado.sello.verdict == V.DISCREPANT:
        return resultado
    return Resultado(
        operacion=resultado.operacion,
        exacto=resultado.exacto,
        exacto_expr=resultado.exacto_expr,
        aproximado=resultado.aproximado,
        error_acotado=resultado.error_acotado,
        cifras=resultado.cifras,
        traza=resultado.traza,
        sello=V.Seal(V.NUMERIC_ONLY, resultado.sello.method, f"{motivo}; {resultado.sello.detail}"),
        grafica=resultado.grafica,
        convenciones=resultado.convenciones,
        hipotesis=resultado.hipotesis,
        version=CONTRACT_VERSION,
        avisos=resultado.avisos,
    )


def comprobar_version(version: str) -> None:
    """Refuse a consumer built against an incompatible contract."""
    if version.split(".")[0] != CONTRACT_VERSION.split(".")[0]:
        raise error(
            "VERSION_MISMATCH",
            f"el consumidor declara la versión {version} y este motor habla la "
            f"{CONTRACT_VERSION}",
        )


def validar_forma(resultado: Resultado) -> list[str]:
    """The contract test of §5.9: what a consumer lab checks — the SHAPE of the
    result (version, seal, trace kinds, serialisable trace), never its text.
    Returns the list of problems; empty means the result honours the contract."""
    from academic_core.domain.circuits.mathlab.trace import KINDS

    problemas = []
    if not isinstance(resultado, Resultado):
        return ["no es un Resultado"]
    if resultado.version.split(".")[0] != CONTRACT_VERSION.split(".")[0]:
        problemas.append(f"versión {resultado.version}")
    if resultado.sello.verdict not in (V.VERIFIED, V.NUMERIC_ONLY, V.DISCREPANT):
        problemas.append(f"sello desconocido {resultado.sello.verdict!r}")
    if resultado.exacto is None and resultado.aproximado is None:
        problemas.append("sin valor exacto ni aproximado")
    if resultado.aproximado is not None and resultado.sello.verdict == V.VERIFIED \
            and resultado.exacto is None:
        problemas.append("un valor solo aproximado no puede estar «verificado»")
    if not len(resultado.traza):
        problemas.append("traza vacía")
    for paso in resultado.traza:
        if paso.kind not in KINDS:
            problemas.append(f"paso de tipo desconocido {paso.kind!r}")
    texto = resultado.traza.to_text()
    if Trace.from_text(texto).to_text() != texto:
        problemas.append("la traza no sobrevive a serializar y leer")
    for nombre, valor in resultado.convenciones.valores:
        if nombre not in CONVENTIONS or valor not in CONVENTIONS[nombre]:
            problemas.append(f"convención inválida {nombre} = {valor}")
    return problemas


#: what a consumer must declare
VERSION_PUBLICA = CONTRACT_VERSION
VERSION_TRAZA = TRACE_VERSION
