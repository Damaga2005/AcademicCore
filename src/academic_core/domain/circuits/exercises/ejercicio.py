# SPDX-License-Identifier: MIT
"""Ejercicio ``circuits-exercise/1`` (Anexo B.2): el subconjunto de este trozo.

Se admite un ejercicio con ``datos`` (magnitudes con unidad) y una lista de
``objetivos`` **numéricos** encadenados. Cada objetivo da su referencia por
una ``formula`` del lenguaje cerrado de `equations` (sin ``eval``) sobre los
datos y los objetivos **anteriores**, por un ``esperado`` literal, o por las
dos cosas. Con las dos, son dos caminos: si no coinciden dentro de la
tolerancia, el ejercicio se rehúsa al cargar (salvo que declare ``erratum``),
porque una clave de respuestas que se contradice no puede corregir a nadie.

Campos de un objetivo::

    {"id": "a", "tipo": "numerico", "magnitud": "Rth", "unidad": "ohm",
     "tipo_magnitud": "dc", "tol": "1%", "puntos": 3,
     "formula": "Rth = R1*R2/(R1+R2)", "esperado": "2 kohm",
     "arrastre": true, "respaldo": {"Vth": "5 V"}, "signo_libre": false,
     "cifras": 3, "pista": "…", "erratum": {"oficial", "correcto", "causa"}}

Todo lo que no se reconoce se rehúsa (``EjercicioInvalido``): un campo mal
escrito no se ignora en silencio.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from academic_core.domain.circuits.equations import (
    EquationError, evaluate, parse_equation,
)
from academic_core.domain.circuits.exercises import mistakes as M
from academic_core.domain.circuits.exercises import tipos as T
from academic_core.domain.circuits.exercises.respuesta import (
    UNO, RespuestaIlegible, lee,
)
from academic_core.domain.circuits.exercises.tolerancias import (
    ESPECIAL_DE, POR_DEFECTO, Tolerancia, ToleranciaInvalida, lee_tolerancia,
)
from academic_core.domain.circuits.units import (
    DIMENSIONLESS, Quantity, UnitError, parse_quantity, parse_unit,
)

FORMATO = "circuits-exercise/1"
TIPOS_ADMITIDOS = ("numerico",) + T.TIPOS

_CAMPOS_EJERCICIO = {"format", "id", "tipo", "bloque", "asignatura", "origen",
                     "enunciado", "datos", "convencion", "objetivos",
                     "errores_tipicos", "dificultad", "semilla", "arrastre",
                     "credito_arrastre", "solucion", "esquema", "restricciones"}
_CAMPOS_OBJETIVO = {"id", "tipo", "magnitud", "unidad", "tipo_magnitud", "tol",
                    "puntos", "formula", "esperado", "arrastre", "respaldo",
                    "signo_libre", "cifras", "pista", "erratum"}
_CAMPOS_ERROR = {"id", "objetivo", "formula", "valor", "mensaje"}
_NOMBRE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class EjercicioInvalido(ValueError):
    pass


@dataclass(frozen=True)
class ErrorDelEjercicio:
    id: str
    objetivo: str
    valor: Decimal           # en la base del objetivo
    mensaje: str


@dataclass(frozen=True)
class Objetivo:
    id: str
    magnitud: str
    unidad: str              # texto de unidad del sistema, "dB" o "°"
    especial: str | None     # "dB" | "deg" | None
    dimension: tuple
    tipo_magnitud: str
    tolerancia: Tolerancia
    puntos: Decimal
    referencia: Decimal      # en la base del objetivo (SI, dB o grados)
    formula: object | None   # Equation
    arrastre: bool
    respaldo: dict           # nombre -> Quantity
    signo_libre: bool
    cifras: int | None
    pista: str
    oficial: Decimal | None  # erratum: valor oficial (equivocado)
    causa_erratum: str

    @property
    def ciclica(self) -> bool:
        return self.especial == "deg"

    def muestra(self, valor: Decimal) -> str:
        """Valor (en base) escrito en la unidad del objetivo, 4 cifras."""
        if self.especial == "dB":
            return f"{_redondea(valor)} dB"
        if self.especial == "deg":
            return f"{_redondea(valor)}°"
        u = parse_unit(self.unidad) if self.unidad != "1" else UNO
        return Quantity(valor / u.factor, u).format(4)


def _redondea(v: Decimal) -> str:
    t = Quantity(v, UNO).format(4).strip()
    return t[:-2] if t.endswith(" 1") else t       # `format` añade el símbolo de la unidad «1»


@dataclass(frozen=True)
class Ejercicio:
    id: str
    enunciado: str
    datos: dict              # nombre -> Quantity
    objetivos: tuple         # Objetivo, en orden
    errores: tuple           # ErrorDelEjercicio
    credito_arrastre: Decimal
    digest: str
    crudo: dict = field(repr=False, compare=False, default_factory=dict)

    @property
    def puntos(self) -> Decimal:
        return sum((o.puntos for o in self.objetivos), Decimal(0))

    def objetivo(self, id_: str) -> Objetivo:
        for o in self.objetivos:
            if o.id == id_:
                return o
        raise KeyError(id_)


def canonico(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      default=str)


def _sobran(d: dict, admitidos: set, donde: str) -> None:
    extra = set(d) - admitidos
    if extra:
        raise EjercicioInvalido(f"{donde}: campos desconocidos {sorted(extra)}")


def _decimal_positivo(v, donde: str) -> Decimal:
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        raise EjercicioInvalido(f"{donde}: número ilegible {v!r}") from None
    if not d.is_finite() or d <= 0:
        raise EjercicioInvalido(f"{donde}: debe ser positivo")
    return d


def _dimension_de(unidad: str, especial: str | None) -> tuple:
    if especial is not None:
        return DIMENSIONLESS
    if unidad == "1":
        return DIMENSIONLESS
    try:
        return parse_unit(unidad).dimension
    except (UnitError, ValueError):
        raise EjercicioInvalido(f"unidad desconocida {unidad!r}") from None


def _a_base_objetivo(texto: str, especial: str | None, dimension: tuple, donde: str) -> Decimal:
    """Un valor escrito por el autor del ejercicio, en la base del objetivo."""
    try:
        r = lee(texto)
    except RespuestaIlegible as e:
        raise EjercicioInvalido(f"{donde}: {e}") from None
    if especial is not None:
        if r.especial not in (especial, None):
            raise EjercicioInvalido(f"{donde}: se esperaba {especial}")
        return r.valor
    if r.especial is not None:
        raise EjercicioInvalido(f"{donde}: unidad {r.especial} fuera de lugar")
    if r.unidad is None:
        if dimension != DIMENSIONLESS:
            raise EjercicioInvalido(f"{donde}: el valor necesita unidad")
        return r.valor
    if r.unidad.dimension != dimension:
        raise EjercicioInvalido(f"{donde}: dimensión distinta de la del objetivo")
    return r.a_base()


def _quantity_de(valor_base: Decimal, unidad: str, especial: str | None) -> Quantity:
    """La magnitud que entra en las fórmulas siguientes (en SI base)."""
    if especial is not None or unidad == "1":
        return Quantity(valor_base, UNO)
    u = parse_unit(unidad)
    base = parse_unit(u.base) if u.base != "1" else UNO
    return Quantity(valor_base, base)


def _evalua(eq, env: dict, donde: str) -> Quantity:
    falta = [v for v in eq.variables if v not in env]
    if falta:
        raise EjercicioInvalido(f"{donde}: la fórmula usa {falta}, que no son datos "
                                "ni objetivos anteriores")
    try:
        return evaluate(eq, env)
    except (EquationError, UnitError, ArithmeticError) as e:
        raise EjercicioInvalido(f"{donde}: la fórmula no se puede evaluar ({e})") from None


def _nets_del_esquema(e):
    """Nombres de nodo del circuito adjunto (``None`` si no hay). Solo se llama con un esquema
    que ya validó `_valida_esquema`."""
    if e is None:
        return None
    if e.lstrip().startswith("{"):
        from academic_core.domain.circuits.circuits.schematic import SchematicDoc
        return set(SchematicDoc.from_json(e).to_circuit().nets)
    from academic_core.domain.circuits.circuits.spice import parse_spice
    return set(parse_spice(e)[0].nets)


def _valida_esquema(e) -> None:
    """El circuito adjunto (§15.1): netlist SPICE con título o esquema ``circuits/1``. Se rehúsa
    lo que el laboratorio no lee entero (no se adjunta un circuito que luego no abre)."""
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    if not isinstance(e, str) or not e.strip() or len(e) > 200000:
        raise EjercicioInvalido("esquema: texto no vacío de hasta 200000 caracteres")
    try:
        if e.lstrip().startswith("{"):
            from academic_core.domain.circuits.circuits.schematic import SchematicDoc
            doc = SchematicDoc.from_json(e)
            problemas = doc.valida()
            if problemas:
                raise EjercicioInvalido("esquema inválido: " + "; ".join(problemas[:3]))
            if not doc.to_circuit().components:
                raise EjercicioInvalido("esquema sin componentes")
        else:
            from academic_core.domain.circuits.circuits.spice import parse_spice
            _c, inf = parse_spice(e)
            if not _c.components:
                raise EjercicioInvalido("esquema sin componentes")
            if inf.ignoradas:
                raise EjercicioInvalido("esquema: líneas que el lector SPICE no trae: "
                                        + "; ".join(str(x) for x in inf.ignoradas[:3]))
    except EjercicioInvalido:
        raise
    except (EntradaInvalida, ValueError, KeyError, TypeError) as ex:
        raise EjercicioInvalido(f"esquema ilegible: {ex}") from None


def carga(crudo: dict) -> Ejercicio:
    """Valida un ejercicio B.2 y calcula su solución de referencia."""
    if not isinstance(crudo, dict):
        raise EjercicioInvalido("el ejercicio debe ser un objeto")
    _sobran(crudo, _CAMPOS_EJERCICIO, "ejercicio")
    if crudo.get("format") != FORMATO:
        raise EjercicioInvalido(f"formato distinto de {FORMATO!r}")
    id_ = crudo.get("id")
    if not isinstance(id_, str) or not id_:
        raise EjercicioInvalido("falta el id")
    if "esquema" in crudo:
        _valida_esquema(crudo["esquema"])
    if "restricciones" in crudo:
        from academic_core.domain.circuits.exercises import restricciones as RS
        try:
            RS.valida(crudo["restricciones"], _nets_del_esquema(crudo.get("esquema")))
        except RS.RestriccionInvalida as e:
            raise EjercicioInvalido(str(e)) from None
    arrastre_def = crudo.get("arrastre", False)
    if not isinstance(arrastre_def, bool):
        raise EjercicioInvalido("arrastre debe ser true/false")
    try:
        credito = Decimal(str(crudo.get("credito_arrastre", "1")))
    except InvalidOperation:
        raise EjercicioInvalido("credito_arrastre ilegible") from None
    if not credito.is_finite() or not (0 <= credito <= 1):
        raise EjercicioInvalido("credito_arrastre debe estar en [0, 1]")

    datos: dict = {}
    for nombre, texto in (crudo.get("datos") or {}).items():
        if not _NOMBRE.match(nombre):
            raise EjercicioInvalido(f"nombre de dato inválido {nombre!r}")
        try:
            datos[nombre] = parse_quantity(str(texto).replace(",", "."))
        except (UnitError, ValueError) as e:
            raise EjercicioInvalido(f"dato {nombre}: {e}") from None

    objetivos_crudos = crudo.get("objetivos")
    if not isinstance(objetivos_crudos, list) or not objetivos_crudos:
        raise EjercicioInvalido("hacen falta objetivos")
    env = dict(datos)
    objetivos = []
    vistos_id: set = set()
    for k, o in enumerate(objetivos_crudos):
        donde = f"objetivo {o.get('id', k)!r}" if isinstance(o, dict) else f"objetivo {k}"
        if not isinstance(o, dict):
            raise EjercicioInvalido(f"{donde}: debe ser un objeto")
        oid = o.get("id")
        if not isinstance(oid, str) or not oid or oid in vistos_id:
            raise EjercicioInvalido(f"{donde}: id ausente o repetido")
        vistos_id.add(oid)
        tipo = o.get("tipo", "numerico")
        if tipo not in TIPOS_ADMITIDOS:
            raise EjercicioInvalido(f"{donde}: tipo {tipo!r} no admitido todavía "
                                    f"(solo {TIPOS_ADMITIDOS})")
        if tipo != "numerico":
            base = {"id": oid, "puntos": _decimal_positivo(o.get("puntos", 1), f"{donde}: puntos"),
                    "pista": str(o.get("pista", ""))}
            try:
                objetivos.append(T.carga(tipo, o, base, env, id_, donde))
            except T._Invalido as e:
                raise EjercicioInvalido(str(e)) from None
            continue
        _sobran(o, _CAMPOS_OBJETIVO, donde)
        mag = o.get("magnitud")
        if not isinstance(mag, str) or not _NOMBRE.match(mag):
            raise EjercicioInvalido(f"{donde}: magnitud debe ser un nombre de variable")
        if mag in env:
            raise EjercicioInvalido(f"{donde}: la magnitud {mag!r} ya existe")
        tm = o.get("tipo_magnitud", "dc")
        if tm not in POR_DEFECTO:
            raise EjercicioInvalido(f"{donde}: tipo_magnitud {tm!r} desconocido")
        especial = ESPECIAL_DE.get(tm)
        unidad = o.get("unidad", {"dB": "dB", "deg": "°"}.get(especial, ""))
        if especial is not None:
            esperado_u = {"dB": ("dB",), "deg": ("°", "deg")}[especial]
            if unidad not in esperado_u:
                raise EjercicioInvalido(f"{donde}: un objetivo {tm!r} va en {esperado_u[0]}")
        elif not isinstance(unidad, str) or not unidad:
            raise EjercicioInvalido(f"{donde}: falta la unidad (\"1\" si no tiene)")
        dim = _dimension_de(unidad, especial)
        try:
            tol = lee_tolerancia(o.get("tol", ""), tm)
        except ToleranciaInvalida as e:
            raise EjercicioInvalido(f"{donde}: {e}") from None
        if tol.dimension is not None and tol.dimension != dim:
            raise EjercicioInvalido(f"{donde}: la tolerancia tiene otra dimensión")
        puntos = _decimal_positivo(o.get("puntos", 1), f"{donde}: puntos")

        formula = None
        de_formula = None
        if "formula" in o:
            try:
                formula = parse_equation(str(o["formula"]))
            except EquationError as e:
                raise EjercicioInvalido(f"{donde}: fórmula ilegible ({e})") from None
            if formula.output != mag:
                raise EjercicioInvalido(f"{donde}: la fórmula debe dar {mag!r}")
            q = _evalua(formula, env, donde)
            if q.dimension != dim:
                raise EjercicioInvalido(f"{donde}: la fórmula da {q.dim_name}, "
                                        f"no la dimensión de {unidad!r}")
            de_formula = q.to_base()

        erratum = o.get("erratum")
        oficial = None
        causa = ""
        if erratum is not None:
            if not isinstance(erratum, dict) or set(erratum) != {"oficial", "correcto", "causa"}:
                raise EjercicioInvalido(f"{donde}: erratum necesita oficial, correcto y causa")
            oficial = _a_base_objetivo(str(erratum["oficial"]), especial, dim, f"{donde}: oficial")
            literal = _a_base_objetivo(str(erratum["correcto"]), especial, dim, f"{donde}: correcto")
            causa = str(erratum["causa"])
            if "esperado" in o:
                raise EjercicioInvalido(f"{donde}: con erratum, el valor va en 'correcto'")
        elif "esperado" in o:
            literal = _a_base_objetivo(str(o["esperado"]), especial, dim, f"{donde}: esperado")
        else:
            literal = None
        if literal is None and de_formula is None:
            raise EjercicioInvalido(f"{donde}: hace falta formula o esperado")
        if literal is not None and de_formula is not None and not tol.acepta(
                literal, de_formula, ciclica=especial == "deg"):
            raise EjercicioInvalido(
                f"{donde}: la fórmula da {de_formula} y el esperado {literal}: "
                "los dos caminos no coinciden")
        referencia = de_formula if de_formula is not None else literal
        if tol.relativa is not None and referencia == 0 and tol.relativa > 0:
            raise EjercicioInvalido(f"{donde}: tolerancia relativa con referencia nula; "
                                    "declara una absoluta")
        if oficial is not None and tol.acepta(oficial, referencia, ciclica=especial == "deg"):
            raise EjercicioInvalido(f"{donde}: el oficial del erratum coincide con el correcto")

        arrastre = o.get("arrastre", arrastre_def)
        if not isinstance(arrastre, bool):
            raise EjercicioInvalido(f"{donde}: arrastre debe ser true/false")
        respaldo = {}
        for n, txt in (o.get("respaldo") or {}).items():
            if n not in env or n in datos:
                raise EjercicioInvalido(f"{donde}: respaldo de {n!r}, que no es un objetivo anterior")
            try:
                rq = parse_quantity(str(txt).replace(",", "."))
            except (UnitError, ValueError) as e:
                raise EjercicioInvalido(f"{donde}: respaldo {n}: {e}") from None
            if rq.dimension != env[n].dimension:
                raise EjercicioInvalido(f"{donde}: respaldo {n} con otra dimensión")
            respaldo[n] = rq
        if respaldo and formula is None:
            raise EjercicioInvalido(f"{donde}: el respaldo necesita la fórmula")
        if respaldo and not set(respaldo) <= set(formula.variables):
            raise EjercicioInvalido(f"{donde}: respaldo de magnitudes que la fórmula no usa")
        signo_libre = o.get("signo_libre", False)
        if not isinstance(signo_libre, bool):
            raise EjercicioInvalido(f"{donde}: signo_libre debe ser true/false")
        cifras = o.get("cifras")
        if cifras is not None and (not isinstance(cifras, int) or isinstance(cifras, bool)
                                   or not 1 <= cifras <= 12):
            raise EjercicioInvalido(f"{donde}: cifras debe ser un entero de 1 a 12")

        env[mag] = _quantity_de(referencia, unidad if especial is None else "1", especial)
        objetivos.append(Objetivo(
            id=oid, magnitud=mag, unidad=unidad, especial=especial, dimension=dim,
            tipo_magnitud=tm, tolerancia=tol, puntos=puntos, referencia=referencia,
            formula=formula, arrastre=arrastre, respaldo=respaldo,
            signo_libre=signo_libre, cifras=cifras, pista=str(o.get("pista", "")),
            oficial=oficial, causa_erratum=causa))

    por_id = {o.id: o for o in objetivos}
    errores = []
    ids_err: set = set()
    for e in crudo.get("errores_tipicos") or []:
        if not isinstance(e, dict):
            raise EjercicioInvalido("error típico: debe ser un objeto")
        _sobran(e, _CAMPOS_ERROR, "error típico")
        eid = e.get("id")
        if not isinstance(eid, str) or not eid or eid in ids_err:
            raise EjercicioInvalido("error típico: id ausente o repetido")
        if any(eid == g.id for g in M.CATALOGO):
            raise EjercicioInvalido(f"error típico {eid!r}: id del catálogo genérico")
        ids_err.add(eid)
        obj = por_id.get(e.get("objetivo"))
        if obj is not None and not isinstance(obj, Objetivo):
            raise EjercicioInvalido(f"error típico {eid!r}: solo para objetivos numéricos")
        if obj is None:
            raise EjercicioInvalido(f"error típico {eid!r}: objetivo desconocido")
        if ("formula" in e) == ("valor" in e):
            raise EjercicioInvalido(f"error típico {eid!r}: formula o valor, uno de los dos")
        if "formula" in e:
            try:
                eq = parse_equation(str(e["formula"]))
            except EquationError as ex:
                raise EjercicioInvalido(f"error típico {eid!r}: {ex}") from None
            q = _evalua(eq, env, f"error típico {eid!r}")
            if q.dimension != obj.dimension:
                raise EjercicioInvalido(f"error típico {eid!r}: dimensión distinta")
            valor = q.to_base()
        else:
            valor = _a_base_objetivo(str(e["valor"]), obj.especial, obj.dimension,
                                     f"error típico {eid!r}")
        mensaje = e.get("mensaje")
        if not isinstance(mensaje, str) or not mensaje:
            raise EjercicioInvalido(f"error típico {eid!r}: falta el mensaje")
        errores.append(ErrorDelEjercicio(eid, obj.id, valor, mensaje))

    digest = "sha256:" + hashlib.sha256(canonico(crudo).encode()).hexdigest()
    return Ejercicio(id=id_, enunciado=str(crudo.get("enunciado", "")), datos=datos,
                     objetivos=tuple(objetivos), errores=tuple(errores),
                     credito_arrastre=credito, digest=digest, crudo=crudo)
