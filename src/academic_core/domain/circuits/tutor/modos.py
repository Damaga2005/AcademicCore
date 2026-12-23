# SPDX-License-Identifier: MIT
"""CI-14 (§16.4): modos didácticos sobre resoluciones DC del laboratorio.

| modo | función |
|---|---|
| estudio («predice y corrige») | ``preguntas_de`` / ``evalua``: pregunta antes de revelar y explica la diferencia |
| asistido («aplica tú el paso») | ``SesionAsistida``: el alumno elige método y da cada incógnita; cada paso se valida por equivalencia numérica con la referencia |
| pista graduada | ``pista`` / ``factor_maestria``: dirección, valor intermedio, solución, con penalización |
| «qué pasaría si» | ``que_pasaria_si``: sensibilidad **analítica** del motor (no se recalcula de memoria) + comprobación exacta |
| «encuentra el error» | ``desafio_error`` / ``evalua_error``: una resolución con un error plantado del catálogo de §15.4.5 |
| comparación de métodos | ``compara_metodos``: mismo circuito por cada método aplicable, con el motivo de los que no |

Alcance: **resoluciones DC lineales** (``circuits/solver.resolver_dc``). Los modos de predicción y de
pista funcionan con cualquier ``InformeDC``; ``que_pasaria_si`` y ``compara_metodos`` necesitan el
``Circuit``. No hay modos sobre transitorio, AC ni dispositivos no lineales (declarado en el gate).
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from academic_core.domain.circuits.exercises import mistakes as M
from academic_core.domain.circuits.exercises.respuesta import RespuestaIlegible, lee
from academic_core.domain.circuits.tutor.explicable import _dec, muestra

TOL_REL = Fraction(1, 100)            # 1 % para las predicciones numéricas
TOL_ABS = Fraction(1, 10**12)         # y un suelo absoluto para valores casi nulos
MAX_PREGUNTAS = 12
#: multiplicador de la nota de maestría según la pista más profunda usada. Es una **decisión de
#: diseño** (el spec pide «penalización» sin cifra), no una medida validada con alumnos.
PENALIZACION_PISTA = {0: Decimal("1"), 1: Decimal("0.8"), 2: Decimal("0.5"), 3: Decimal("0")}


class ModoInvalido(ValueError):
    pass


def _nivel_valido(n, permitidos) -> bool:
    """Entero estricto: ``True == 1`` en Python, y un booleano no es un nivel."""
    return isinstance(n, int) and not isinstance(n, bool) and n in permitidos


# ===================================================================================== estudio

@dataclass(frozen=True)
class Pregunta:
    id: str
    tipo: str                 # numero | opcion
    enunciado: str
    unidad: str = ""
    opciones: tuple = ()
    correcta: str = ""        # valor exacto (numero) o la opción correcta
    explicacion: str = ""     # qué dice la traza y en qué paso
    paso: int | None = None   # paso de la traza que lo explica


@dataclass(frozen=True)
class Evaluacion:
    ok: bool
    estado: str               # correcto | incorrecto | ilegible | dimension | sin_respuesta
    explicacion: str
    error_tipico: str | None = None


def _paso_de(inf_pasos, texto: str):
    for k, p in enumerate(inf_pasos, start=1):
        if texto in (p.despues or "") or texto in (p.antes or ""):
            return k
    return None


#: 2026-11-28: unidades de los resultados sobre los que se pregunta o se planta un error; antes
#: solo V y A (DC lineal). «» = resultado adimensional de una calculadora (ζ, ganancia…).
UNIDADES_PREGUNTA = ("V", "A", "W", "var", "Ω", "ohm", "Hz", "s", "F", "H", "S", "rad", "")


def _preguntable(r) -> bool:
    """Un resultado numérico finito, con unidad conocida, que no sea la referencia de tierra."""
    if r.unidad not in UNIDADES_PREGUNTA or r.nombre.endswith("(0)"):
        return False
    d = _dec(r.valor)
    return d is not None and d.is_finite()


def preguntas_de(explicable, limite: int = 8) -> tuple:
    """Preguntas de predicción de una resolución: el método (si la traza eligió uno de DC), las
    incógnitas numéricas y las hipótesis ya decididas. Desde el 2026-11-28 vale para cualquier
    ``Explicable`` (transitorio, fasores, calculadoras), no solo ``InformeDC``. Orden y contenido
    deterministas."""
    from academic_core.domain.circuits.circuits.selector import METODOS
    if not 1 <= limite <= MAX_PREGUNTAS:
        raise ModoInvalido(f"limite entre 1 y {MAX_PREGUNTAS}")
    out = []
    eleccion = next((p for p in explicable.pasos if p.fase == "CHOOSE_METHOD"), None)
    if eleccion is not None and explicable.metodo in METODOS:
        out.append(Pregunta("metodo", "opcion", "¿Qué método elige el motor para este circuito?",
                            "", tuple(METODOS), explicable.metodo,
                            f"{eleccion.motivo}" + (f" — descarta: {eleccion.motivo_no}" if eleccion.motivo_no else ""),
                            eleccion.n))
    for h, est in explicable.hipotesis:
        if est in ("CONFIRMADA", "REFUTADA"):
            out.append(Pregunta(f"hip{len(out)}", "opcion", f"¿Se confirma esta hipótesis: «{h}»?", "",
                                ("sí", "no"), "sí" if est == "CONFIRMADA" else "no",
                                f"La traza la deja {est}.", None))
    for r in explicable.resultados:
        if _preguntable(r):
            n = _paso_de(explicable.pasos, r.nombre)
            sin_u = "" if r.unidad else (" (el motor no declara su unidad: escribe solo el número, "
                                         "en unidades SI)")
            out.append(Pregunta(f"num:{r.nombre}", "numero", f"¿Cuánto vale {r.nombre}?{sin_u}", r.unidad, (),
                                r.valor, f"El motor da {r.nombre} = {r.mostrar}.", n))
    return tuple(out[:limite])


def _a_fraccion(d: Decimal) -> Fraction:
    return Fraction(d)


def evalua(p: Pregunta, respuesta) -> Evaluacion:
    """Compara la predicción con el motor y **explica la diferencia**. Para las numéricas lee la
    respuesta como el corrector de CI-13 (prefijos, coma decimal, ``×10^n``), comprueba la unidad y
    busca un error típico (``mistakes.CATALOGO``) que explique la desviación."""
    if respuesta is None or (isinstance(respuesta, str) and not respuesta.strip()):
        return Evaluacion(False, "sin_respuesta", f"Sin respuesta. {p.explicacion}")
    if p.tipo == "opcion":
        if not isinstance(respuesta, str):
            return Evaluacion(False, "ilegible", "La respuesta debe ser una de las opciones.")
        r = respuesta.strip()
        if r not in p.opciones:
            return Evaluacion(False, "ilegible", f"Opción desconocida; las opciones son {', '.join(p.opciones)}.")
        ok = r == p.correcta
        return Evaluacion(ok, "correcto" if ok else "incorrecto",
                          ("Correcto. " if ok else f"No: la respuesta es «{p.correcta}». ") + p.explicacion)
    try:
        leida = lee(str(respuesta))
    except RespuestaIlegible as e:
        return Evaluacion(False, "ilegible", f"No se pudo leer tu respuesta: {e}")
    if leida.especial is not None:
        return Evaluacion(False, "dimension", "Se esperaba una magnitud eléctrica (V o A).")
    if leida.unidad is not None and leida.unidad.base not in (p.unidad, "1"):
        return Evaluacion(False, "dimension",
                          f"Has dado una magnitud en {leida.unidad.base}; se pedía {p.unidad}.")
    ref = Decimal(p.correcta)
    dado = leida.a_base()
    fr, fd = _a_fraccion(ref), _a_fraccion(dado)
    if abs(fd - fr) <= max(TOL_REL * abs(fr), TOL_ABS):
        return Evaluacion(True, "correcto", "Correcto. " + p.explicacion)
    # ¿qué error típico explica la desviación?
    for e in M.CATALOGO:
        if "dc" not in e.tipos:
            continue
        try:
            candidato = _a_fraccion(M.aplica(e, ref))
        except Exception:  # noqa: BLE001
            continue
        if abs(fd - candidato) <= max(TOL_REL * abs(candidato), TOL_ABS):
            return Evaluacion(False, "incorrecto", f"No coincide con el motor ({p.explicacion}). {e.mensaje}.", e.id)
    rel = (abs(fd - fr) / abs(fr)) if fr != 0 else None
    cola = f" Difieres un {float(rel) * 100:.3g} % del valor del motor." if rel is not None else ""
    return Evaluacion(False, "incorrecto", f"No coincide con el motor. {p.explicacion}{cola}")


@dataclass
class SesionEstudio:
    """Predice y corrige: una pregunta cada vez; el valor del motor no se revela antes de responder."""

    preguntas: tuple
    respuestas: dict = field(default_factory=dict)
    evaluaciones: dict = field(default_factory=dict)

    @property
    def actual(self):
        for p in self.preguntas:
            if p.id not in self.respuestas:
                return p
        return None

    def enunciado_actual(self):
        """Solo enunciado y opciones: **sin** la respuesta correcta ni la explicación."""
        p = self.actual
        return None if p is None else {"id": p.id, "tipo": p.tipo, "enunciado": p.enunciado,
                                        "unidad": p.unidad, "opciones": list(p.opciones)}

    def responde(self, texto) -> Evaluacion:
        p = self.actual
        if p is None:
            raise ModoInvalido("no quedan preguntas")
        ev = evalua(p, texto)
        self.respuestas[p.id] = texto
        self.evaluaciones[p.id] = ev
        return ev

    def resumen(self) -> dict:
        n_ok = sum(1 for e in self.evaluaciones.values() if e.ok)
        return {"preguntas": len(self.preguntas), "respondidas": len(self.evaluaciones),
                "correctas": n_ok, "terminada": self.actual is None}


# ===================================================================================== asistido

class SesionAsistida:
    """«Aplica tú el paso»: el alumno elige el método y da cada incógnita; cada una se valida por
    equivalencia numérica con la solución del motor. No revela el valor hasta acertar o pedir pista."""

    def __init__(self, circuito, informe=None):
        from academic_core.domain.circuits.circuits.solver import resolver_dc
        self.circuito = circuito
        self.informe = informe or resolver_dc(circuito)
        self._ref = {k: Fraction(v) for k, v in self.informe.solucion.tensiones.items()
                     if k != "0"}
        self._ref.update({f"I({k})": Fraction(v) for k, v in self.informe.solucion.corrientes.items()})
        self._ref = {(k if k.startswith("I(") else f"V({k})"): v for k, v in self._ref.items()}
        self._unidades = {k: ("A" if k.startswith("I(") else "V") for k in self._ref}
        self.orden = sorted(self._ref)
        self.hechas: dict = {}
        self.desvios: list = []
        self.metodo_elegido = None
        self._validos = None

    @classmethod
    def desde_explicable(cls, explicable) -> "SesionAsistida":
        """Crea una sesión asistida paso a paso desde cualquier ``Explicable``
        (transitorio, fasores, calculadoras, etc.), no solo DC lineal."""
        self = cls.__new__(cls)
        self.circuito = None
        self.informe = explicable
        self._ref = {}
        self._unidades = {}
        for r in explicable.resultados:
            if _preguntable(r):
                d = _dec(r.valor)
                if d is not None:
                    self._ref[r.nombre] = Fraction(d)
                    self._unidades[r.nombre] = r.unidad
        if not self._ref:
            raise ModoInvalido("el explicable no tiene incógnitas numéricas para el modo asistido")
        self.orden = list(self._ref)
        self.hechas = {}
        self.desvios = []
        self.metodo_elegido = explicable.metodo
        self._validos = (explicable.metodo,) if explicable.metodo else ()
        return self

    # -- método --
    def metodos_validos(self) -> tuple:
        """Métodos que resuelven este circuito **y dan la misma solución exacta** que la del motor."""
        if self._validos is None:
            from academic_core.domain.circuits.circuits.selector import METODOS
            from academic_core.domain.circuits.circuits.solver import resolver_dc
            ok = []
            for m in METODOS:
                try:
                    i = resolver_dc(self.circuito, metodo=m)
                except Exception:  # noqa: BLE001 - un método que no aplica no es válido
                    continue
                if i.solucion.tensiones == self.informe.solucion.tensiones:
                    ok.append(m)
            self._validos = tuple(ok)
        return self._validos

    def elige_metodo(self, metodo: str) -> Evaluacion:
        v = self.metodos_validos()
        self.metodo_elegido = metodo
        if metodo in v:
            extra = "" if metodo == self.informe.metodo else (
                f" (el motor eligió {self.informe.metodo}, pero {metodo} también resuelve este circuito)")
            return Evaluacion(True, "correcto", f"Válido: {metodo} resuelve este circuito.{extra}")
        return Evaluacion(False, "incorrecto", f"{metodo!r} no resuelve este circuito (o no da la "
                          f"misma solución); métodos válidos: {', '.join(v)}.")

    # -- pasos --
    @property
    def siguiente(self):
        for k in self.orden:
            if k not in self.hechas:
                return k
        return None

    def paso(self, valor) -> Evaluacion:
        """Valida el valor de la **siguiente** incógnita."""
        k = self.siguiente
        if k is None:
            raise ModoInvalido("ya están todas las incógnitas")
        unidad = self._unidades.get(k, "A" if k.startswith("I(") else "V")
        ref = self._ref[k]
        p = Pregunta(f"num:{k}", "numero", k, unidad, (), str(_dec(ref)), "", None)
        ev = evalua(p, valor)
        if ev.ok:
            self.hechas[k] = valor
            return Evaluacion(True, "correcto", f"✔ {k} correcto.")
        if ev.estado in ("ilegible", "dimension", "sin_respuesta"):
            return Evaluacion(False, ev.estado, ev.explicacion)      # no es un desvío numérico
        self.desvios.append((k, str(valor)))
        # no se revela el valor: solo a qué patrón de error se parece, si a alguno
        extra = f" {ev.explicacion.split('. ')[-1]}" if ev.error_tipico else ""
        return Evaluacion(False, ev.estado, f"Te desvías en {k}.{extra}".strip(), ev.error_tipico)

    def resumen(self) -> dict:
        return {"incognitas": len(self.orden), "hechas": len(self.hechas),
                "desvios": len(self.desvios), "terminada": self.siguiente is None,
                "metodo_elegido": self.metodo_elegido}


# ===================================================================================== pista

@dataclass(frozen=True)
class Pista:
    nivel: int
    texto: str
    penalizacion: Decimal


def pista(explicable, nivel: int) -> Pista:
    """1 dirección (el porqué del método, sin valores), 2 valor intermedio (la primera incógnita),
    3 solución (todos los resultados). Cada nivel penaliza la maestría (``factor_maestria``)."""
    if not _nivel_valido(nivel, (1, 2, 3)):
        raise ModoInvalido("el nivel de pista es 1, 2 o 3")
    if nivel == 1:
        e = next((p for p in explicable.pasos if p.fase == "CHOOSE_METHOD"), None)
        t = (f"Mira cómo se elige el método: {e.motivo}." if e is not None and e.motivo
             else "Clasifica el circuito (nodos, ramas, fuentes) antes de elegir método.")
    elif nivel == 2:
        r = next((r for r in explicable.resultados if r.unidad in ("V", "A") and not r.nombre.endswith("(0)")), None)
        t = f"El primer valor intermedio es {r.nombre} = {r.mostrar}." if r else "No hay valor intermedio."
    else:
        t = "Solución: " + "; ".join(f"{r.nombre} = {r.mostrar}" for r in explicable.resultados if r.mostrar) + "."
    return Pista(nivel, t, PENALIZACION_PISTA[nivel])


def efecto_pista(nivel: int, acierto) -> tuple:
    """Qué hace una pista con la evidencia de ese objetivo: ``(veredicto para F10, factor de
    puntuación)``. ``MasteryService`` actualiza con peso fijo (no tiene gancho de peso), así que la
    penalización **real** sobre la maestría es quitar el veredicto, no escalarlo:

    - 0: sin pista, nada cambia.
    - 1 (dirección): el veredicto se mantiene; solo la puntuación informada se multiplica por 0.8.
    - 2 (valor intermedio): un **acierto** deja de contar (``None``: sin veredicto, sin masa); un
      fallo sigue contando (fallar con ayuda es evidencia real). Puntuación × 0.5.
    - 3 (solución): ni acierto ni fallo cuentan (``None``). Puntuación 0.
    Decisión de diseño, no validada con alumnos."""
    if not _nivel_valido(nivel, (0, 1, 2, 3)):
        raise ModoInvalido("nivel de pista: 0 (ninguna), 1, 2 o 3")
    if nivel == 0:
        return acierto, PENALIZACION_PISTA[0]
    if nivel == 1:
        return acierto, PENALIZACION_PISTA[1]
    if nivel == 2:
        return (None if acierto else acierto), PENALIZACION_PISTA[2]
    return None, PENALIZACION_PISTA[3]


def factor_maestria(niveles_usados) -> Decimal:
    """Multiplicador de la nota de maestría: el de la pista más profunda usada (0 = ninguna).
    La pista 3 enseña la solución: no da evidencia (factor 0, «sin veredicto, sin masa»)."""
    usados = list(niveles_usados)
    if any(not _nivel_valido(n, (1, 2, 3)) for n in usados):
        raise ModoInvalido("niveles de pista: 1, 2 o 3")
    return PENALIZACION_PISTA[max(usados)] if usados else PENALIZACION_PISTA[0]


# ===================================================================================== qué pasaría si

@dataclass(frozen=True)
class QueSi:
    componente: str
    campo: str
    observable: str
    valor_nominal: Decimal
    valor_nuevo: Decimal
    y_nominal: Decimal
    y_nuevo: Decimal           # recalculado **exacto** con el motor
    derivada: Decimal          # ∂y/∂p analítica
    sensibilidad_normalizada: Decimal    # (p/y)·∂y/∂p
    y_lineal: Decimal          # y + (∂y/∂p)·Δp: lo que predice la sensibilidad
    error_lineal: Decimal      # |y_nuevo − y_lineal|
    texto: str


def que_pasaria_si(circuito, componente: str, factor=None, valor=None, observable: str = "OUT") -> QueSi:
    """Cambia un dato y enseña la variación con la **sensibilidad analítica** del motor
    (``mna/sensitivity``: sin diferencias finitas) y la contrasta con el recálculo exacto."""
    import copy
    import dataclasses
    from academic_core.domain.circuits.mna.analysis import OBS_NODE_VOLTAGE, ObservableSpec, ParamAddress
    from academic_core.domain.circuits.mna.sensitivity import (
        SensitivityConfig, SensitivityStatus, solve_dc_sensitivity,
    )
    from academic_core.domain.circuits.units import Quantity
    if (factor is None) == (valor is None):
        raise ModoInvalido("da `factor` o `valor`, uno de los dos")
    comp = next((c for c in circuito.components if c.ref.upper() == str(componente).upper()), None)
    if comp is None or comp.value is None:
        raise ModoInvalido(f"el componente {componente!r} no existe o no tiene valor")
    obs = ObservableSpec(OBS_NODE_VOLTAGE, observable)
    cfg = SensitivityConfig((ParamAddress(comp.ref, "value"),), (obs,), True)
    r0 = solve_dc_sensitivity(circuito, cfg)
    if r0.status is not SensitivityStatus.COMPLETED:
        raise ModoInvalido(f"el motor no pudo calcular la sensibilidad: {'; '.join(r0.diagnostics)}")
    clave = f"node_voltage:{observable}"
    o = r0.observables[clave]
    y0 = Decimal(o["value"])
    s = o["sensitivities"][f"{comp.ref.upper()}.value"]
    d, sn = Decimal(s["derivative"]), Decimal(s["normalized"])
    p0 = Decimal(r0.nominal[f"{comp.ref.upper()}.value"])
    try:
        p1 = p0 * Decimal(str(factor)) if factor is not None else Decimal(str(valor))
    except InvalidOperation:
        raise ModoInvalido("factor o valor ilegibles") from None
    if not p1.is_finite() or p1 <= 0:
        raise ModoInvalido("el valor nuevo debe ser positivo")
    c2 = copy.deepcopy(circuito)
    for k, x in enumerate(c2.components):
        if x.ref == comp.ref:
            c2.components[k] = dataclasses.replace(x, value=Quantity(p1 / comp.value.unit.factor, comp.value.unit))
    r1 = solve_dc_sensitivity(c2, cfg)
    if r1.status is not SensitivityStatus.COMPLETED:
        raise ModoInvalido(f"el circuito modificado no se resuelve: {'; '.join(r1.diagnostics)}")
    y1 = Decimal(r1.observables[clave]["value"])
    yl = y0 + d * (p1 - p0)
    unidad = "V"
    txt = (f"Si {comp.ref.upper()} pasa de {muestra(p0)} a {muestra(p1)}: V({observable}) pasa de "
           f"{muestra(y0, unidad)} a {muestra(y1, unidad)}. La sensibilidad normalizada es "
           f"{muestra(sn)}; la sensibilidad predice {muestra(yl, unidad)} (error de la aproximación "
           f"lineal {muestra(abs(y1 - yl), unidad)}).")
    return QueSi(comp.ref.upper(), "value", observable, p0, p1, y0, y1, d, sn, yl, abs(y1 - yl), txt)


# ===================================================================================== encuentra el error

@dataclass(frozen=True)
class Desafio:
    lineas: tuple             # texto de cada línea de la resolución
    indice: int               # línea con el error (0-based)
    error_id: str             # id del catálogo
    mensaje: str
    correcta: str             # lo que debería decir la línea
    digest: str


def desafio_error(explicable, semilla) -> Desafio:
    """Resolución con **un** error plantado (de ``mistakes.CATALOGO``, tipo ``dc``). Determinista
    por (traza, semilla). Solo se planta en una incógnita no nula y de modo que el valor cambie
    más allá de la tolerancia: un error indetectable no es un desafío."""
    import hashlib
    cand = [r for r in explicable.resultados if _preguntable(r) and _dec(r.valor) != Decimal(0)]
    if len(cand) < 2:
        raise ModoInvalido("hacen falta al menos dos incógnitas no nulas")
    rng = random.Random(f"{explicable.digest}/{semilla}")
    idx = rng.randrange(len(cand))
    cat = [e for e in M.CATALOGO if "dc" in e.tipos]
    err = cat[rng.randrange(len(cat))]
    objetivo = cand[idx]
    ref = Decimal(objetivo.valor)
    malo = M.aplica(err, ref)
    if malo == ref:
        raise ModoInvalido("el error no cambia el valor")
    lineas = []
    for k, r in enumerate(cand):
        v = malo if k == idx else Decimal(r.valor)
        lineas.append(f"{r.nombre} = {muestra(v, r.unidad)}")
    h = hashlib.sha256(f"{explicable.digest}/{semilla}/{idx}/{err.id}".encode()).hexdigest()[:16]
    return Desafio(tuple(lineas), idx, err.id, err.mensaje,
                   f"{objetivo.nombre} = {objetivo.mostrar}", h)


def evalua_error(d: Desafio, indice, causa: str | None = None) -> Evaluacion:
    """¿Localizó el alumno la línea? Si además da la causa (id del catálogo), se comprueba."""
    if isinstance(indice, bool) or not isinstance(indice, int) or not 0 <= indice < len(d.lineas):
        return Evaluacion(False, "ilegible", f"Elige una línea entre 0 y {len(d.lineas) - 1}.")
    if indice != d.indice:
        return Evaluacion(False, "incorrecto", f"La línea {indice} está bien. Sigue buscando.")
    if causa is not None and causa != d.error_id:
        return Evaluacion(True, "correcto", f"Encontraste la línea, pero la causa es «{d.error_id}»: "
                          f"{d.mensaje}. La línea correcta es: {d.correcta}.", d.error_id)
    return Evaluacion(True, "correcto", f"✔ Era la línea {indice}. {d.mensaje}. Correcta: {d.correcta}.", d.error_id)


# ===================================================================================== comparación de métodos

@dataclass(frozen=True)
class FilaMetodo:
    metodo: str
    aplica: bool
    coste: int | None
    pasos: int | None
    motivo: str               # por qué no aplica, o la razón con la que se elegiría
    sello: str = ""


@dataclass(frozen=True)
class Comparacion:
    filas: tuple
    mas_corto: str | None
    elegido_por_el_motor: str
    coinciden: bool           # todos los que aplican dan la misma solución exacta
    texto: str


def compara_metodos(circuito, objetivo: str = "DC_OP") -> Comparacion:
    """Resuelve el mismo circuito por **cada** método y compara. «Más corto» = menor coste (nº de
    incógnitas del selector) y, a igualdad, menos pasos; es una comparación **entre los métodos que
    aplican**, no una afirmación de optimalidad absoluta."""
    from academic_core.domain.circuits.circuits.selector import METODOS
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    auto = resolver_dc(circuito, objetivo)
    filas, soluciones = [], {}
    for m in METODOS:
        if m in ("THEVENIN", "NORTON"):
            filas.append(FilaMetodo(m, False, None, None, "necesita un bipolo con puerto (objetivo THEVENIN/NORTON)"))
            continue
        try:
            i = resolver_dc(circuito, objetivo, metodo=m)
        except Exception as e:  # noqa: BLE001 - un método que no aplica da su motivo
            motivo = re.split(r"\. Propongo", str(e).split("\n")[0])[0]
            motivo = re.sub(rf"^{m} no aplica:\s*", "", motivo)
            filas.append(FilaMetodo(m, False, None, None, motivo[:300]))
            continue
        paso = next((p for p in i.traza.pasos if p.fase == "CHOOSE_METHOD"), None)
        coste = None
        if paso is not None:
            mm = re.search(r"coste\s+(\d+)", paso.regla)
            coste = int(mm.group(1)) if mm else None
        soluciones[m] = i.solucion.tensiones
        filas.append(FilaMetodo(m, True, coste, len(i.traza.pasos),
                                (paso.motivo if paso is not None else ""),
                                i.sello.veredicto if i.sello else ""))
    aplican = [f for f in filas if f.aplica]
    coinciden = len({tuple(sorted((k, str(v)) for k, v in s.items())) for s in soluciones.values()}) <= 1
    mejor = None
    if aplican:
        # menor coste (nº de incógnitas); a igualdad, menos pasos; a igualdad, el que eligió el motor
        clave = lambda f: (f.coste if f.coste is not None else 10**9,  # noqa: E731
                           f.pasos if f.pasos is not None else 10**9,
                           0 if f.metodo == auto.metodo else 1, f.metodo)
        mejor = min(aplican, key=clave).metodo
    lin = [f"Comparación de métodos para {objetivo}:"]
    for f in filas:
        if f.aplica:
            lin.append(f"- {f.metodo}: aplica, coste {f.coste}, {f.pasos} pasos ({f.sello}).")
        else:
            lin.append(f"- {f.metodo}: no aplica — {f.motivo}")
    lin.append(f"El motor elige {auto.metodo}; el de menor coste (nº de incógnitas; a igualdad, menos "
               f"pasos) entre los que aplican es {mejor}.")
    lin.append("Todos los que aplican dan la misma solución exacta." if coinciden else
               "⚠ Los métodos NO dan la misma solución: hay un defecto, no se muestra como válido.")
    return Comparacion(tuple(filas), mejor, auto.metodo, coinciden, "\n".join(lin))


# ===================================================================================== retroceder y cambiar un valor

@dataclass(frozen=True)
class Propagacion:
    cambios: tuple            # ((nombre, antes, después), …) solo de lo que cambió
    explicable: object        # la resolución nueva
    texto: str


def propaga(circuito, cambios: dict) -> Propagacion:
    """§16.3: «retroceder a un paso y cambiar un valor para ver qué se propaga» = **reejecutar** la
    resolución DC con el valor nuevo y comparar resultado a resultado. ``cambios``: ``{ref: valor}``
    (texto con unidad, p. ej. ``"2.2k"``). Solo circuitos DC lineales; las calculadoras y las trazas E0
    se reejecutan con ``propaga_productor``."""
    import copy
    import dataclasses
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.tutor.explicable import desde_informe_dc
    from academic_core.domain.circuits.units import UnitError, parse_quantity
    if not isinstance(cambios, dict) or not cambios:
        raise ModoInvalido("da al menos un cambio {ref: valor}")
    c2 = copy.deepcopy(circuito)
    for ref, txt in cambios.items():
        k = next((i for i, x in enumerate(c2.components) if x.ref.upper() == str(ref).upper()), None)
        if k is None or c2.components[k].value is None:
            raise ModoInvalido(f"el componente {ref!r} no existe o no tiene valor")
        try:
            q = parse_quantity(str(txt).replace(",", "."))
        except (UnitError, ValueError):
            # sin unidad o con RKM («4k7»): se lee con la unidad del componente, como las calculadoras
            from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, magnitud
            try:
                q = magnitud(str(txt), c2.components[k].value.unit.display, str(ref))
            except (EntradaInvalida, UnitError, ValueError) as e:
                raise ModoInvalido(f"valor de {ref}: {e}") from None
        if q.dimension != c2.components[k].value.dimension and not any(q.dimension):
            from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, magnitud
            try:                                   # «2200» sin unidad: en la del componente
                q = magnitud(str(txt), c2.components[k].value.unit.display, str(ref))
            except (EntradaInvalida, UnitError, ValueError) as e:
                raise ModoInvalido(f"valor de {ref}: {e}") from None
        if q.dimension != c2.components[k].value.dimension or q.to_base() <= 0:
            raise ModoInvalido(f"el valor de {ref} debe tener la misma dimensión y ser positivo")
        c2.components[k] = dataclasses.replace(c2.components[k], value=q)
    antes = desde_informe_dc(resolver_dc(circuito))
    despues = desde_informe_dc(resolver_dc(c2))
    a = {r.nombre: r for r in antes.resultados}
    cambia = tuple((r.nombre, a[r.nombre].mostrar, r.mostrar) for r in despues.resultados
                   if r.nombre in a and a[r.nombre].valor != r.valor)
    cab = ", ".join(f"{k} = {v}" for k, v in cambios.items())
    cuerpo = "; ".join(f"{n}: {x} → {y}" for n, x, y in cambia) or "ningún resultado cambia"
    return Propagacion(cambia, despues, f"Con {cab}: {cuerpo}.")


def propaga_productor(productor, entradas: dict, cambios: dict, a_explicable) -> Propagacion:
    """§16.3 fuera de DC lineal: **reejecuta el productor de la traza** (una calculadora
    ``calc_*``, un productor de traza E0 o cualquier función que devuelva algo explicable) con las
    ``entradas`` de la resolución mostrada y con ``cambios`` encima, y compara resultado a
    resultado. ``a_explicable`` lleva lo que devuelve el productor a ``Explicable`` (el servicio le
    pasa el suyo). Solo se pueden cambiar entradas que la resolución declaró (una clave nueva se
    rehúsa: no se adivina qué parámetro es). El tutor no calcula: todo valor nuevo sale del
    productor."""
    if not callable(productor):
        raise ModoInvalido("el productor de la traza debe ser una función")
    if not isinstance(entradas, dict) or not isinstance(cambios, dict) or not cambios:
        raise ModoInvalido("da las entradas de la resolución y al menos un cambio {entrada: valor}")
    nuevas = sorted(set(cambios) - set(entradas))
    if nuevas:
        raise ModoInvalido(f"{', '.join(map(str, nuevas))}: no es una entrada de esta resolución "
                           f"(las entradas son {', '.join(map(str, entradas))})")
    try:
        antes = a_explicable(productor(**entradas))
    except Exception as e:  # noqa: BLE001 - el productor falla cerrado; se dice por qué
        raise ModoInvalido(f"la resolución original no se reproduce: {e}") from None
    try:
        despues = a_explicable(productor(**{**entradas, **cambios}))
    except Exception as e:  # noqa: BLE001
        raise ModoInvalido(f"con {', '.join(f'{k} = {v}' for k, v in cambios.items())} el motor no "
                           f"resuelve: {e}") from None
    a = {r.nombre: r for r in antes.resultados}
    d = {r.nombre: r for r in despues.resultados}
    cambia = [(n, a[n].mostrar, r.mostrar) for n, r in d.items() if n in a and a[n].valor != r.valor]
    cambia += [(n, "—", r.mostrar) for n, r in d.items() if n not in a]
    cambia += [(n, r.mostrar, "—") for n, r in a.items() if n not in d]
    cab = ", ".join(f"{k} = {v}" for k, v in cambios.items())
    cuerpo = "; ".join(f"{n}: {x} → {y}" for n, x, y in cambia) or "ningún resultado cambia"
    sello = "" if despues.verificada else " ⚠ la resolución nueva no está verificada por el motor."
    return Propagacion(tuple(cambia), despues, f"Con {cab}: {cuerpo}.{sello}")


def cambia_convencion(productor, entradas: dict, parametro: str, valor, a_explicable) -> Propagacion:
    """Anexo C: «al cambiar una convención, el sistema **recalcula** y muestra la **diferencia**
    (con valor eficaz, …)». Se reejecuta el productor con su parámetro de convención cambiado
    (``propaga_productor``) y se exige que las **convenciones declaradas** de la resolución nueva
    sean otras: si el productor no declara la convención o la deja igual, se rehúsa (no se
    convierte nada a mano ni en silencio)."""
    if not isinstance(parametro, str) or not parametro:
        raise ModoInvalido("nombra el parámetro de convención del productor")
    p = propaga_productor(productor, entradas, {parametro: valor}, a_explicable)
    antes = dict(a_explicable(productor(**entradas)).convenciones)
    despues = dict(p.explicable.convenciones)
    distintas = {k: (antes.get(k, "—"), v) for k, v in despues.items() if antes.get(k) != v}
    if not despues:
        raise ModoInvalido("esta resolución no declara convenciones: no hay qué cambiar")
    if not distintas:
        raise ModoInvalido(f"con {parametro} = {valor} las convenciones declaradas no cambian "
                           f"({', '.join(f'{k} = {v}' for k, v in despues.items())})")
    cab = "; ".join(f"{k}: {a} → {b}" for k, (a, b) in sorted(distintas.items()))
    cuerpo = p.texto.split(": ", 1)[1] if ": " in p.texto else p.texto
    return Propagacion(p.cambios, p.explicable, f"Convención {cab}. Recalculado: {cuerpo}")
