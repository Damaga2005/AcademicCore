# SPDX-License-Identifier: MIT
"""CI-13 ola 2: tipos de pregunta distintos de ``numerico`` (§15.1).

- ``expresion``: fórmula simbólica. Equivalencia **demostrada** por forma
  normal (`symbolic.normal.equivalent`, suficiente y no necesaria) o, si no,
  **evidencia numérica** en 7 puntos sembrados (§15.4.1.6) con el evaluador
  certificado. Si no hay 7 puntos donde las dos expresiones se puedan
  evaluar, el paso queda ``no_verificado``: sin puntos y para revisión.
- ``incertidumbre``: ``x ± U unidad, k = n``. Valor, ``U`` y ``k`` por
  separado (40/40/20 %) y la presentación del Anexo C (2 cifras de ``U`` si
  la primera es 1 o 2; si no, 1; el valor al mismo decimal que ``U``).
- ``valores-normalizados``: el alumno elige valores de una serie E y se
  **valida la especificación** (§15.10): cada valor en su serie y cada
  condición (fórmula del lenguaje cerrado con mínimo y/o máximo) cumplida.
  El ejercicio debe traer un ``ejemplo`` que la cumpla; sin él se rehúsa.
- ``region-de-trabajo``: estado de cada diodo o transistor, con crédito
  parcial por dispositivo. La **comprobación de consistencia** (que el estado
  de la clave lo confirme un motor) no se hace aquí: la clave es literal.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from academic_core.domain.circuits.equations import (
    EquationError, evaluate, parse_equation,
)
from academic_core.domain.circuits.exercises.respuesta import (
    RespuestaIlegible, cuenta_cifras, lee,
)
from academic_core.domain.circuits.exercises.tolerancias import (
    ToleranciaInvalida, lee_tolerancia,
)
from academic_core.domain.circuits.symbolic import expr as SX
from academic_core.domain.circuits.symbolic import normal as SN
from academic_core.domain.circuits.symbolic import numeric as SNUM
from academic_core.domain.circuits.units import (
    DIMENSIONLESS, Quantity, UnitError, parse_unit,
)
from academic_core.errors import AcademicCoreError

TIPOS = ("expresion", "incertidumbre", "valores-normalizados", "region-de-trabajo", "circuito",
         "seleccion-metodo", "verdadero-falso-justificado", "funcion-transferencia",
         "grafica-asintotica", "grafica", "trazado", "etiquetado-de-esquema")

#: Estados que añade esta ola.
NO_VERIFICADO = "no_verificado"

PUNTOS_EXPRESION = 7
_INTENTOS = 40
_ACUERDO = Decimal("1e-20")       # relativo: el evaluador trabaja con ≥ 28 cifras
_SEP_LISTA = re.compile(r"[;\n]")


class _Invalido(ValueError):
    """La convierte `ejercicio.carga` en EjercicioInvalido."""


@dataclass(frozen=True)
class Contraejemplo:
    """Primer punto donde la red del alumno difiere de la de referencia (§15.4.3.4)."""
    tipo: str        # dc | ac | dc_nl | ss | tran
    entrada: str     # descripción del punto (p. ej. "Vin = 3 V", "t = 0.5 ms")
    nodo: str
    esperado: str
    dado: str


@dataclass(frozen=True)
class Resultado:
    estado: str
    fraccion: Fraction            # de los puntos del objetivo
    notas: tuple = ()
    esperado: str = ""
    contraejemplo: Contraejemplo | None = None


# ---------------------------------------------------------------------------
# utilidades
# ---------------------------------------------------------------------------

def _sobran(o: dict, admitidos: set, donde: str) -> None:
    extra = set(o) - admitidos
    if extra:
        raise _Invalido(f"{donde}: campos desconocidos {sorted(extra)}")


def _norm_texto(t: str) -> str:
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t.replace("_", " ").replace("-", " ")).strip()


def _num(txt: str, donde: str) -> Decimal:
    t = txt.strip()
    if "," in t:
        if "." in t or t.count(",") > 1:
            raise RespuestaIlegible(f"{donde}: separador decimal ambiguo en {txt!r}")
        t = t.replace(",", ".")
    try:
        d = Decimal(t)
    except InvalidOperation:
        raise RespuestaIlegible(f"{donde}: número ilegible {txt!r}") from None
    if not d.is_finite():
        raise RespuestaIlegible(f"{donde}: número no finito")
    return d


def _pares(texto: str, sep_kv: str) -> list:
    """``"a = 1; b = 2"`` → [("a", "1"), ("b", "2")]."""
    out = []
    for trozo in _SEP_LISTA.split(texto):
        if not trozo.strip():
            continue
        for s in sep_kv:
            if s in trozo:
                k, _, v = trozo.partition(s)
                out.append((k.strip(), v.strip()))
                break
        else:
            raise RespuestaIlegible(f"falta '{sep_kv[0]}' en {trozo.strip()!r}")
    return out


# ---------------------------------------------------------------------------
# expresion
# ---------------------------------------------------------------------------

def _puntos_sembrados(semilla: str, variables: tuple):
    """Puntos racionales en [1/2, 11/2] para cada variable, de un SHA-256 (sin
    azar global: mismo ejercicio, mismos puntos)."""
    for i in range(_INTENTOS):
        h = hashlib.sha256(f"{semilla}/{i}".encode()).digest()
        yield {v: Decimal(1) / 2 + Decimal(int.from_bytes(h[2 * j:2 * j + 2], "big") % 1000) / 200
               for j, v in enumerate(variables)}


def _acuerdan(a: Decimal, b: Decimal) -> bool:
    return abs(a - b) <= _ACUERDO * max(Decimal(1), abs(a))


def _lee_expr(texto: str, donde: str):
    try:
        return SX.parse(texto)
    except AcademicCoreError as e:
        raise RespuestaIlegible(f"{donde}: {e}") from None


@dataclass(frozen=True)
class ObjetivoExpresion:
    id: str
    puntos: Decimal
    pista: str
    esperado: object               # Expr
    variables: tuple
    definiciones: tuple            # ((nombre, Expr), ...)
    semilla: str
    tipo: str = "expresion"

    def corrige(self, texto, _env) -> Resultado:
        esp = SX.text(self.esperado)
        try:
            dado = _lee_expr(texto, "expresión")
        except RespuestaIlegible as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        for nombre, valor in self.definiciones:
            dado = SX.substitute(dado, nombre, valor)
        ajenos = SNUM.symbols(dado) - set(self.variables)
        if ajenos:
            return Resultado("incorrecto", Fraction(0),
                             (f"usa {', '.join(sorted(ajenos))}, que no está en el enunciado",), esp)
        for var in self.variables:
            try:
                if SN.equivalent(dado, self.esperado, var):
                    return Resultado("correcto", Fraction(1),
                                     ("equivalencia demostrada por forma normal",), esp)
            except (AcademicCoreError, ArithmeticError, RecursionError):
                continue
        validos = 0
        for punto in _puntos_sembrados(self.semilla, self.variables):
            ve = SNUM.value(self.esperado, punto)
            vg = SNUM.value(dado, punto)
            if ve is None or vg is None:
                continue
            if not _acuerdan(ve, vg):
                donde = ", ".join(f"{k} = {v}" for k, v in sorted(punto.items()))
                return Resultado("incorrecto", Fraction(0),
                                 (f"no coincide en {donde}: se esperaba {ve:.6g}, da {vg:.6g}",), esp)
            validos += 1
            if validos == PUNTOS_EXPRESION:
                return Resultado("correcto", Fraction(1), (
                    f"coincide en {PUNTOS_EXPRESION} puntos sembrados "
                    "(evidencia numérica, no demostración)",), esp)
        return Resultado(NO_VERIFICADO, Fraction(0), (
            f"solo {validos} puntos evaluables de {_INTENTOS}: no se puede decidir; "
            "queda para revisión",), esp)


def _carga_expresion(o: dict, base: dict, ej_id: str, donde: str) -> ObjetivoExpresion:
    _sobran(o, {"id", "tipo", "puntos", "pista", "esperado", "variables", "definiciones"}, donde)
    variables = o.get("variables")
    if (not isinstance(variables, list) or not variables
            or not all(isinstance(v, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", v)
                       for v in variables) or len(set(variables)) != len(variables)):
        raise _Invalido(f"{donde}: variables debe ser una lista de nombres distintos")
    try:
        esperado = _lee_expr(str(o.get("esperado", "")), f"{donde}: esperado")
    except RespuestaIlegible as e:
        raise _Invalido(str(e)) from None
    if not SNUM.symbols(esperado) <= set(variables):
        raise _Invalido(f"{donde}: el esperado usa símbolos que no son variables")
    defs = []
    for n, txt in (o.get("definiciones") or {}).items():
        if n in variables or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n):
            raise _Invalido(f"{donde}: definición {n!r} inválida o es una variable")
        try:
            e = _lee_expr(str(txt), f"{donde}: definición {n}")
        except RespuestaIlegible as ex:
            raise _Invalido(str(ex)) from None
        if not SNUM.symbols(e) <= set(variables):
            raise _Invalido(f"{donde}: la definición {n} usa símbolos que no son variables")
        defs.append((n, e))
    semilla = f"{ej_id}/{base['id']}"
    validos = sum(1 for p in _puntos_sembrados(semilla, tuple(variables))
                  if SNUM.value(esperado, p) is not None)
    if validos < PUNTOS_EXPRESION:
        raise _Invalido(f"{donde}: el esperado solo se evalúa en {validos} puntos de prueba")
    return ObjetivoExpresion(base["id"], base["puntos"], base["pista"], esperado,
                             tuple(variables), tuple(defs), semilla)


# ---------------------------------------------------------------------------
# incertidumbre
# ---------------------------------------------------------------------------

_NUMTXT = r"[+-]?[0-9]+(?:[.,][0-9]+)?|[+-]?[.,][0-9]+"
_K = re.compile(r"^(.*?)\s*(?:[;,(]\s*)?\bk\s*=\s*(" + _NUMTXT + r")\s*\)?\s*$", re.S)
_PM = re.compile(r"^\(?\s*(" + _NUMTXT + r")\s*(?:±|\+-|\+/-)\s*(" + _NUMTXT + r")\s*\)?\s*(.*?)\s*$")


@dataclass(frozen=True)
class Incierta:
    valor: Decimal      # en base
    u: Decimal          # en base
    k: Decimal | None
    texto_valor: str
    texto_u: str
    unidad: object


def lee_incierta(texto: str) -> Incierta:
    if not isinstance(texto, str) or not texto.strip() or len(texto) > 80:
        raise RespuestaIlegible("respuesta vacía o demasiado larga")
    t = texto.strip().replace("−", "-")
    k = None
    m = _K.match(t)
    if m:
        t, k = m.group(1).strip().rstrip(",;").strip(), _num(m.group(2), "k")
    m = _PM.match(t)
    if not m:
        raise RespuestaIlegible("se espera «x ± U unidad, k = n»")
    tv, tu, resto = m.groups()
    v, u = _num(tv, "valor"), _num(tu, "U")
    if u < 0:
        raise RespuestaIlegible("U negativa")
    unidad = None
    if resto:
        try:
            unidad = parse_unit(resto)
        except (UnitError, ValueError):
            raise RespuestaIlegible(f"unidad desconocida {resto!r}") from None
    f = unidad.factor if unidad is not None else Decimal(1)
    return Incierta(v * f, u * f, k, tv.replace(",", "."), tu.replace(",", "."), unidad)


def _decimales(txt: str) -> int:
    return len(txt.partition(".")[2])


def presentacion(texto_valor: str, texto_u: str) -> list:
    """Problemas de presentación según el Anexo C (lista vacía si está bien)."""
    out = []
    cifras = cuenta_cifras(texto_u)
    primera = next((c for c in texto_u.lstrip("+-") if c in "123456789"), None)
    if primera is not None:
        pide = 2 if primera in "12" else 1
        if cifras != pide:
            out.append(f"U con {cifras} cifras; se dan {pide} si la primera es "
                       f"{'1 o 2' if pide == 2 else 'mayor que 2'}")
    if _decimales(texto_valor) != _decimales(texto_u):
        out.append("el valor no está redondeado al mismo decimal que U")
    return out


@dataclass(frozen=True)
class ObjetivoIncertidumbre:
    id: str
    puntos: Decimal
    pista: str
    unidad: str
    dimension: tuple
    valor: Decimal
    u: Decimal
    k: Decimal
    tol_valor: object
    tol_u: object
    exige_presentacion: bool
    tipo: str = "incertidumbre"
    texto_valor: str = ""     # como lo escribió el autor: conserva los ceros de la presentación
    texto_u: str = ""

    def _muestra(self) -> str:
        un = parse_unit(self.unidad) if self.unidad != "1" else None
        f = un.factor if un else Decimal(1)
        if self.texto_valor and self.texto_u:
            s = f"{self.texto_valor} ± {self.texto_u}"
        else:
            s = f"{(self.valor / f).normalize():f} ± {(self.u / f).normalize():f}"
        return f"{s} {un.display if un else ''}, k = {self.k.normalize():f}".replace(" ,", ",")

    def corrige(self, texto, _env) -> Resultado:
        esp = self._muestra()
        try:
            r = lee_incierta(texto)
        except RespuestaIlegible as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        notas = []
        if r.unidad is None:
            if self.dimension != DIMENSIONLESS:
                f = parse_unit(self.unidad).factor
                r = Incierta(r.valor * f, r.u * f, r.k, r.texto_valor, r.texto_u, None)
                notas.append(f"sin unidad; se supone {parse_unit(self.unidad).display}")
        elif r.unidad.dimension != self.dimension:
            return Resultado("dimension", Fraction(0), ("unidad de otra dimensión",), esp)
        frac = Fraction(0)
        if self.tol_valor.acepta(r.valor, self.valor):
            frac += Fraction(2, 5)
        else:
            notas.append("valor central fuera de tolerancia")
        u_ok = self.tol_u.acepta(r.u, self.u)
        prob = presentacion(r.texto_valor, r.texto_u)
        notas.extend(prob)
        if u_ok and not (prob and self.exige_presentacion):
            frac += Fraction(2, 5)
        elif not u_ok:
            notas.append("U fuera de tolerancia")
        if r.k is None:
            notas.append("falta el factor de cobertura k")
        elif r.k == self.k:
            frac += Fraction(1, 5)
        else:
            notas.append(f"k = {r.k} ; se pedía k = {self.k}")
        estado = "correcto" if frac == 1 else "incorrecto" if frac == 0 else "parcial"
        return Resultado(estado, frac, tuple(notas), esp)


def _es_decimal(t: str) -> bool:
    return re.fullmatch(r"[+-]?\d+(?:\.\d+)?", t) is not None


def _lee_qty_autor(txt: str, dim: tuple, donde: str) -> Decimal:
    try:
        r = lee(str(txt))
    except RespuestaIlegible as e:
        raise _Invalido(f"{donde}: {e}") from None
    if r.especial is not None:
        raise _Invalido(f"{donde}: unidad especial fuera de lugar")
    d = r.unidad.dimension if r.unidad is not None else DIMENSIONLESS
    if d != dim:
        raise _Invalido(f"{donde}: dimensión distinta de la del objetivo")
    return r.a_base()


def _carga_incertidumbre(o: dict, base: dict, donde: str) -> ObjetivoIncertidumbre:
    _sobran(o, {"id", "tipo", "puntos", "pista", "unidad", "esperado", "U", "k", "tol",
                "tol_valor", "exige_presentacion"}, donde)
    unidad = o.get("unidad")
    if not isinstance(unidad, str) or not unidad:
        raise _Invalido(f"{donde}: falta la unidad")
    try:
        dim = parse_unit(unidad).dimension if unidad != "1" else DIMENSIONLESS
    except (UnitError, ValueError):
        raise _Invalido(f"{donde}: unidad desconocida") from None
    valor = _lee_qty_autor(o.get("esperado", ""), dim, f"{donde}: esperado")
    u = _lee_qty_autor(o.get("U", ""), dim, f"{donde}: U")
    if u <= 0:
        raise _Invalido(f"{donde}: U debe ser positiva")
    try:
        k = Decimal(str(o.get("k", "")))
    except InvalidOperation:
        raise _Invalido(f"{donde}: k ilegible") from None
    if not k.is_finite() or k <= 0:
        raise _Invalido(f"{donde}: k debe ser positivo")
    try:
        tol_u = lee_tolerancia(o.get("tol", ""), "incertidumbre")
        tol_v = lee_tolerancia(o.get("tol_valor", "1%"), "dc")
    except ToleranciaInvalida as e:
        raise _Invalido(f"{donde}: {e}") from None
    for t in (tol_u, tol_v):
        if t.dimension is not None and t.dimension != dim:
            raise _Invalido(f"{donde}: tolerancia de otra dimensión")
    if valor == 0 and tol_v.relativa:
        raise _Invalido(f"{donde}: tolerancia relativa con valor nulo")
    exige = o.get("exige_presentacion", False)
    if not isinstance(exige, bool):
        raise _Invalido(f"{donde}: exige_presentacion debe ser true/false")
    tv = str(o.get("esperado", "")).strip().replace(",", ".").split()[0]
    tu = str(o.get("U", "")).strip().replace(",", ".").split()[0]
    mismo_prefijo = unidad != "1" and parse_unit(unidad).factor == 1 or unidad == "1"
    return ObjetivoIncertidumbre(base["id"], base["puntos"], base["pista"], unidad, dim,
                                 valor, u, k, tol_v, tol_u, exige,
                                 texto_valor=tv if mismo_prefijo and _es_decimal(tv) else "",
                                 texto_u=tu if mismo_prefijo and _es_decimal(tu) else "")


# ---------------------------------------------------------------------------
# valores-normalizados
# ---------------------------------------------------------------------------

def _series():
    from academic_core.domain.circuits.circuits.sintesis import SERIES_E
    return SERIES_E


def en_serie(valor: Decimal, serie: str) -> bool:
    """¿``valor`` (> 0) es un valor de la serie (cualquier década)? Exacto."""
    if valor <= 0:
        return False
    x = Fraction(valor)
    while x >= 100:
        x /= 10
    while x < 10:
        x *= 10
    return x in {Fraction(m) for m in _series()[serie]}


@dataclass(frozen=True)
class Condicion:
    formula: object
    minimo: Decimal | None
    maximo: Decimal | None
    texto: str


@dataclass(frozen=True)
class ObjetivoNormalizados:
    id: str
    puntos: Decimal
    pista: str
    componentes: tuple    # ((nombre, unidad, dimension, serie), ...)
    condiciones: tuple    # Condicion
    tipo: str = "valores-normalizados"

    def _valores(self, texto: str) -> dict:
        pares = _pares(texto, "=:")
        nombres = [n for n, *_ in self.componentes]
        vistos = {}
        for n, v in pares:
            if n not in nombres:
                raise RespuestaIlegible(f"{n!r} no es un componente que se pida")
            if n in vistos:
                raise RespuestaIlegible(f"{n} aparece dos veces")
            vistos[n] = lee(v)
        falta = [n for n in nombres if n not in vistos]
        if falta:
            raise RespuestaIlegible(f"falta {', '.join(falta)}")
        return vistos

    def evalua(self, valores: dict, env: dict) -> list:
        """Notas de lo que no se cumple (vacía si se cumple todo). ``valores``:
        nombre → valor en base."""
        notas = []
        for n, _u, _dim, serie in self.componentes:
            if not en_serie(valores[n], serie):
                notas.append(f"{n} = {valores[n].normalize():f} no es un valor de la serie {serie}")
        if notas:
            return notas
        e = dict(env)
        for n, u, _dim, _s in self.componentes:
            un = parse_unit(u)
            e[n] = Quantity(valores[n] / un.factor, un)
        for c in self.condiciones:
            try:
                v = evaluate(c.formula, e).to_base()
            except (EquationError, UnitError, ArithmeticError) as ex:
                notas.append(f"{c.texto}: no se puede evaluar ({ex})")
                continue
            if (c.minimo is not None and v < c.minimo) or (c.maximo is not None and v > c.maximo):
                notas.append(f"{c.formula.output} = {v:.6g} no cumple {c.texto}")
        return notas

    def corrige(self, texto, env) -> Resultado:
        esp = "; ".join(c.texto for c in self.condiciones)
        try:
            leidos = self._valores(texto)
        except RespuestaIlegible as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        valores = {}
        for n, u, dim, _s in self.componentes:
            r = leidos[n]
            if r.especial is not None or (r.unidad is not None and r.unidad.dimension != dim):
                return Resultado("dimension", Fraction(0), (f"{n}: unidad de otra dimensión",), esp)
            if r.unidad is None and not r.prefijo:
                valores[n] = r.valor * parse_unit(u).factor
            else:
                valores[n] = r.a_base()
        notas = self.evalua(valores, env)
        if notas:
            return Resultado("incorrecto", Fraction(0), tuple(notas), esp)
        return Resultado("correcto", Fraction(1), ("cumple la especificación",), esp)


def _carga_normalizados(o: dict, base: dict, env: dict, donde: str) -> ObjetivoNormalizados:
    _sobran(o, {"id", "tipo", "puntos", "pista", "componentes", "condiciones", "ejemplo"}, donde)
    comps = []
    crudos = o.get("componentes")
    if not isinstance(crudos, dict) or not crudos:
        raise _Invalido(f"{donde}: hacen falta componentes")
    for n, spec in crudos.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", n) or n in env:
            raise _Invalido(f"{donde}: componente {n!r} inválido o ya es un dato")
        if not isinstance(spec, dict) or set(spec) - {"unidad", "serie"}:
            raise _Invalido(f"{donde}: componente {n}: {{unidad, serie}}")
        serie = str(spec.get("serie", "E12")).upper()
        if serie not in _series():
            raise _Invalido(f"{donde}: serie {serie!r} desconocida")
        u = spec.get("unidad")
        try:
            dim = parse_unit(u).dimension
        except (UnitError, ValueError, TypeError):
            raise _Invalido(f"{donde}: componente {n}: unidad desconocida") from None
        comps.append((n, u, dim, serie))
    conds = []
    for c in o.get("condiciones") or []:
        if not isinstance(c, dict) or set(c) - {"formula", "min", "max"} or "formula" not in c:
            raise _Invalido(f"{donde}: condición {{formula, min?, max?}}")
        try:
            eq = parse_equation(str(c["formula"]))
        except EquationError as e:
            raise _Invalido(f"{donde}: condición ilegible ({e})") from None
        libres = set(eq.variables) - set(env) - {n for n, *_ in comps}
        if libres:
            raise _Invalido(f"{donde}: la condición usa {sorted(libres)}")
        lim = {}
        for k in ("min", "max"):
            if k in c:
                try:
                    lim[k] = lee(str(c[k]))
                except RespuestaIlegible as e:
                    raise _Invalido(f"{donde}: límite {k}: {e}") from None
        if not lim:
            raise _Invalido(f"{donde}: una condición necesita min o max")
        texto = " ".join(f"{k} {c[k]}" for k in ("min", "max") if k in c)
        conds.append(Condicion(eq, lim["min"].a_base() if "min" in lim else None,
                               lim["max"].a_base() if "max" in lim else None,
                               f"{eq.output} ∈ [{c.get('min', '−∞')}, {c.get('max', '+∞')}]"
                               if texto else ""))
        if "min" in lim and "max" in lim and conds[-1].minimo > conds[-1].maximo:
            raise _Invalido(f"{donde}: min > max")
    if not conds:
        raise _Invalido(f"{donde}: hacen falta condiciones")
    obj = ObjetivoNormalizados(base["id"], base["puntos"], base["pista"], tuple(comps), tuple(conds))
    ejemplo = o.get("ejemplo")
    if not isinstance(ejemplo, str):
        raise _Invalido(f"{donde}: falta un ejemplo que cumpla la especificación")
    res = obj.corrige(ejemplo, env)
    if res.estado != "correcto":
        raise _Invalido(f"{donde}: el ejemplo no cumple la especificación: {'; '.join(res.notas)}")
    return obj


# ---------------------------------------------------------------------------
# region-de-trabajo
# ---------------------------------------------------------------------------

_SINONIMOS = {
    "bjt": {"corte": "corte", "off": "corte", "activa": "activa", "activa directa": "activa",
            "zona activa": "activa", "zad": "activa", "saturacion": "saturacion", "sat": "saturacion",
            "inversa": "inversa", "activa inversa": "inversa", "zona activa inversa": "inversa"},
    "mos": {"corte": "corte", "off": "corte", "subumbral": "corte", "saturacion": "saturacion",
            "sat": "saturacion", "activa": "saturacion", "ohmica": "ohmica",
            "zona ohmica": "ohmica", "triodo": "ohmica", "lineal": "ohmica"},
    "diodo": {"on": "on", "conduce": "on", "directa": "on", "conduccion": "on",
              "off": "off", "corte": "off", "no conduce": "off", "bloqueo": "off",
              "inversa": "off"},
}
_SINONIMOS["zener"] = dict(_SINONIMOS["diodo"], ruptura="ruptura", zener="ruptura",
                           avalancha="ruptura", **{"zona zener": "ruptura"})
_ANOTA = {("mos", "activa"): "en el MOS, «activa» se lee como saturación"}


@dataclass(frozen=True)
class ObjetivoRegion:
    id: str
    puntos: Decimal
    pista: str
    dispositivos: tuple    # ((ref, clase, estado), ...)
    tipo: str = "region-de-trabajo"

    def corrige(self, texto, _env) -> Resultado:
        esp = "; ".join(f"{r}: {e}" for r, _c, e in self.dispositivos)
        try:
            pares = _pares(texto if isinstance(texto, str) else "", ":=")
        except RespuestaIlegible as e:
            return Resultado("ilegible", Fraction(0), (str(e),), esp)
        dados = {}
        for ref, est in pares:
            if ref in dados:
                return Resultado("ilegible", Fraction(0), (f"{ref} aparece dos veces",), esp)
            dados[ref] = est
        refs = {r for r, *_ in self.dispositivos}
        notas = [f"{r} no es un dispositivo del circuito" for r in sorted(set(dados) - refs)]
        bien = 0
        for ref, clase, estado in self.dispositivos:
            if ref not in dados:
                notas.append(f"{ref}: sin respuesta")
                continue
            palabra = _norm_texto(dados[ref])
            leido = _SINONIMOS[clase].get(palabra)
            if leido is None:
                notas.append(f"{ref}: no se entiende «{dados[ref]}»")
                continue
            if (clase, palabra) in _ANOTA:
                notas.append(f"{ref}: {_ANOTA[(clase, palabra)]}")
            if leido == estado:
                bien += 1
            else:
                notas.append(f"{ref}: {leido}, no {estado}")
        frac = Fraction(bien, len(self.dispositivos))   # lo ajeno se anota, no resta
        estado = "correcto" if frac == 1 else "incorrecto" if frac == 0 else "parcial"
        return Resultado(estado, frac, tuple(notas), esp)


def _carga_region(o: dict, base: dict, donde: str) -> ObjetivoRegion:
    _sobran(o, {"id", "tipo", "puntos", "pista", "dispositivos", "circuito", "modelos"}, donde)
    crudos = o.get("dispositivos")
    if not isinstance(crudos, dict) or not crudos:
        raise _Invalido(f"{donde}: hacen falta dispositivos")
    disp = []
    for ref, spec in crudos.items():
        if not isinstance(spec, dict) or set(spec) != {"clase", "estado"}:
            raise _Invalido(f"{donde}: dispositivo {ref}: {{clase, estado}}")
        clase = spec["clase"]
        if clase not in _SINONIMOS:
            raise _Invalido(f"{donde}: clase {clase!r} desconocida")
        estado = _SINONIMOS[clase].get(_norm_texto(str(spec["estado"])))
        if estado is None or estado != _norm_texto(str(spec["estado"])):
            raise _Invalido(f"{donde}: estado {spec['estado']!r} no canónico para {clase}")
        disp.append((ref, clase, estado))
    if "modelos" in o and "circuito" not in o:
        raise _Invalido(f"{donde}: modelos sin circuito")
    if "circuito" in o:
        _comprueba_region(o, disp, donde)
    return ObjetivoRegion(base["id"], base["puntos"], base["pista"], tuple(disp))


def _comprueba_region(o: dict, disp: list, donde: str) -> None:
    """Consistencia de la clave con el motor de diodos a tramos (§15.1): la
    red SPICE del ejercicio se resuelve y el estado de cada diodo tiene que ser
    el de la clave **y único** (con empate o sin solución, el ejercicio se
    rehúsa). Solo diodos y Zener: para BJT/MOS no hay motor aquí y se rehúsa."""
    from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
    from academic_core.domain.circuits.circuits.spice import parse_spice
    from academic_core.domain.circuits.circuits.tramos import (
        ModeloDiodo, ModeloInconsistente, solve_piecewise,
    )
    if any(c not in ("diodo", "zener") for _r, c, _e in disp):
        raise _Invalido(f"{donde}: la comprobación con el motor solo existe para diodos y Zener")
    txt = o["circuito"]
    if not isinstance(txt, str) or not txt.strip():
        raise _Invalido(f"{donde}: circuito debe ser una red SPICE (la primera línea es el título)")
    mod_crudos = o.get("modelos") or {}
    if not isinstance(mod_crudos, dict) or set(mod_crudos) - {r for r, *_ in disp}:
        raise _Invalido(f"{donde}: modelos de dispositivos que no están en la lista")
    try:
        circuito, inf = parse_spice(txt)
        if inf.ignoradas:
            raise _Invalido(f"{donde}: el lector SPICE ignora líneas de la red: {inf.ignoradas}")
        modelos = {}
        for ref, clase, _e in disp:
            m = dict(mod_crudos.get(ref) or {})
            kind = m.pop("kind", "ZENER" if clase == "zener" else "VGAMMA")
            kw = {k: Fraction(str(v)) for k, v in m.items() if k in ("vgamma", "rs", "vz")}
            if set(m) - {"vgamma", "rs", "vz"}:
                raise _Invalido(f"{donde}: modelo de {ref}: campos desconocidos")
            modelos[ref] = ModeloDiodo(ref, kind, **kw)
        sol = solve_piecewise(circuito, modelos, exhaustivo=True)
    except (EntradaInvalida, ModeloInconsistente, ValueError, ZeroDivisionError) as e:
        if isinstance(e, _Invalido):
            raise
        raise _Invalido(f"{donde}: el motor no resuelve la red ({e})") from None
    nombre = {"ON": "on", "OFF": "off", "BRK": "ruptura"}
    if sol.alternativas:
        raise _Invalido(f"{donde}: la red admite más de un estado consistente; la clave no es única")
    for ref, _c, estado in disp:
        if nombre[sol.estados[ref]] != estado:
            raise _Invalido(f"{donde}: la clave dice {ref} {estado} y el motor da "
                            f"{nombre[sol.estados[ref]]}")


# ---------------------------------------------------------------------------

def carga(tipo: str, o: dict, base: dict, env: dict, ej_id: str, donde: str):
    if tipo == "expresion":
        return _carga_expresion(o, base, ej_id, donde)
    if tipo == "incertidumbre":
        return _carga_incertidumbre(o, base, donde)
    if tipo == "valores-normalizados":
        return _carga_normalizados(o, base, env, donde)
    if tipo == "region-de-trabajo":
        return _carga_region(o, base, donde)
    if tipo == "circuito":
        from academic_core.domain.circuits.exercises import circuito
        return circuito.carga(o, base, donde)
    if tipo == "seleccion-metodo":
        from academic_core.domain.circuits.exercises import discretos
        return discretos._carga_metodo(o, base, donde)
    if tipo == "verdadero-falso-justificado":
        from academic_core.domain.circuits.exercises import discretos
        return discretos._carga_vf(o, base, donde)
    if tipo == "funcion-transferencia":
        from academic_core.domain.circuits.exercises import transferencia
        return transferencia.carga(o, base, donde)
    if tipo in ("grafica-asintotica", "grafica", "trazado", "etiquetado-de-esquema"):
        from academic_core.domain.circuits.exercises import graficas
        return graficas.carga(tipo, o, base, donde)
    raise _Invalido(f"{donde}: tipo {tipo!r}")  # pragma: no cover
