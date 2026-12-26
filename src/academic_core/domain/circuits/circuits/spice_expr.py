# SPDX-License-Identifier: MIT
"""CI-5 (Anexo B.6, §7.14): expresiones de `.param` y `{…}` sin `eval`.

Analizador descendente propio para lo que el subconjunto B.6 admite en un
valor SPICE: números con sufijo SPICE (`4k7`, `2meg`, `1e-3`), nombres de
parámetro, `+ - * /`, potencia (`**` o `^`), paréntesis y una **lista
blanca** de funciones. Lo demás se rechaza con su motivo (§7.14: los
modelos de fabricante son datos no confiables; nunca se evalúan).

Aritmética: `Decimal` con 50 cifras. `+ - * /` y potencias enteras son
exactas dentro de esa precisión; `sqrt`, `exp`, `ln`/`log`, `log10` y las
potencias no enteras las calcula `Decimal` (correctamente redondeadas a la
precisión del contexto). No hay trigonométricas: `Decimal` no las tiene y
no se aproximan en silencio; se rechazan como función fuera de la lista.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.errors import limite_superado

#: funciones admitidas (nombre en minúsculas → aridad)
FUNCIONES = {"sqrt": 1, "abs": 1, "exp": 1, "ln": 1, "log": 1, "log10": 1,
             "min": 2, "max": 2, "pow": 2, "pwr": 2}

#: constantes con nombre (insensibles a caja)
CONSTANTES = {"pi": Decimal("3.1415926535897932384626433832795028841971693993751")}

PRECISION = 50
#: tope de la cadena de una expresión (§19.2: 4 096 caracteres; antes 2 000, CI-16 E9,
#: 2026-11-23) y de la profundidad de paréntesis
MAX_LONGITUD = 4096
MAX_PROFUNDIDAD = 64

_SUF = (("MEG", Decimal(10) ** 6), ("MIL", Decimal("25.4e-6")),
        ("T", Decimal(10) ** 12), ("G", Decimal(10) ** 9),
        ("K", Decimal(10) ** 3), ("M", Decimal(10) ** -3),
        ("U", Decimal(10) ** -6), ("N", Decimal(10) ** -9),
        ("P", Decimal(10) ** -12), ("F", Decimal(10) ** -15))

_TOKEN = re.compile(
    r"\s*(?:"
    r"(?P<num>\d+[A-Za-zµ]+\d+(?![A-Za-z0-9_])"
    r"|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?[A-Za-zµ]*)"
    r"|(?P<id>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<op>\*\*|[-+*/^(),])"
    r")")


def _numero(tok: str) -> Decimal:
    mi = re.fullmatch(r"(\d+)([A-Za-zµ]+)(\d+)", tok)
    if mi and mi.group(2).upper() != "E":  # infijo 4k7 / 2M2 / 47R5 (E sola = exponente: 1e16)
        letras = mi.group(2).replace("\u00b5", "u").upper()
        factor = Decimal(1) if letras == "R" else next(
            (f for s, f in _SUF if s == letras and s != "MIL"), None)
        if factor is None:
            raise EntradaInvalida(f"sufijo SPICE malo en la expresión: {tok!r}")
        return Decimal(f"{mi.group(1)}.{mi.group(3)}") * factor
    m = re.fullmatch(r"((?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)([A-Za-zµ]*)", tok)
    if not m:
        raise EntradaInvalida(f"número SPICE malo en la expresión: {tok!r}")
    base = Decimal(m.group(1))
    cola = m.group(2).replace("\u00b5", "u").upper()
    if not cola:
        return base
    for suf, factor in _SUF:
        if cola.startswith(suf):
            return base * factor          # lo que sigue es unidad (se ignora, como SPICE)
    return base                           # `5V`, `10ohm`: la letra es unidad


def _tokens(texto: str) -> list[tuple[str, str]]:
    out, pos = [], 0
    texto = texto.strip().replace("\u03bc", "\u00b5")
    while pos < len(texto):
        m = _TOKEN.match(texto, pos)
        if not m or m.end() == pos:
            resto = texto[pos:].strip()
            if not resto:
                break
            raise EntradaInvalida(
                f"carácter no admitido en la expresión: {resto[:12]!r}")
        pos = m.end()
        for tipo in ("num", "id", "op"):
            if m.group(tipo) is not None:
                out.append((tipo, m.group(tipo)))
                break
    return out


class _Parser:
    def __init__(self, toks, entorno):
        self.toks = toks
        self.i = 0
        self.entorno = entorno
        self.prof = 0

    def ver(self):
        return self.toks[self.i] if self.i < len(self.toks) else ("fin", "")

    def toma(self, valor=None):
        t = self.ver()
        if valor is not None and t[1] != valor:
            raise EntradaInvalida(f"se esperaba {valor!r} y hay {t[1] or 'fin'!r}")
        self.i += 1
        return t

    def expr(self):
        v = self.termino()
        while self.ver()[1] in ("+", "-"):
            op = self.toma()[1]
            w = self.termino()
            v = v + w if op == "+" else v - w
        return v

    def termino(self):
        v = self.unario()
        while self.ver()[1] in ("*", "/"):
            op = self.toma()[1]
            w = self.unario()
            if op == "/":
                if w == 0:
                    raise EntradaInvalida("división por cero en la expresión")
                v = v / w
            else:
                v = v * w
        return v

    def unario(self):
        if self.ver()[1] in ("+", "-"):
            op = self.toma()[1]
            v = self.unario()
            return -v if op == "-" else v
        return self.potencia()

    def potencia(self):
        base = self.atomo()
        if self.ver()[1] in ("**", "^"):
            self.toma()
            exp = self.unario()          # asociativa por la derecha
            return _pot(base, exp)
        return base

    def atomo(self):
        tipo, valor = self.ver()
        if tipo == "num":
            self.toma()
            return _numero(valor)
        if valor == "(":
            self.prof += 1
            if self.prof > MAX_PROFUNDIDAD:
                raise EntradaInvalida("expresión con demasiados paréntesis anidados")
            self.toma()
            v = self.expr()
            self.toma(")")
            self.prof -= 1
            return v
        if tipo == "id":
            self.toma()
            nombre = valor.lower()
            if self.ver()[1] == "(":
                if nombre not in FUNCIONES:
                    raise EntradaInvalida(
                        f"función {valor!r} fuera de la lista blanca "
                        f"({', '.join(sorted(FUNCIONES))})")
                self.toma("(")
                args = [self.expr()]
                while self.ver()[1] == ",":
                    self.toma()
                    args.append(self.expr())
                self.toma(")")
                if len(args) != FUNCIONES[nombre]:
                    raise EntradaInvalida(
                        f"{valor} pide {FUNCIONES[nombre]} argumento(s), "
                        f"recibe {len(args)}")
                return _funcion(nombre, args)
            if nombre in self.entorno:
                return self.entorno[nombre]
            if nombre in CONSTANTES:
                return CONSTANTES[nombre]
            raise EntradaInvalida(f"parámetro {valor!r} no definido")
        raise EntradaInvalida(f"expresión incompleta cerca de {valor or 'el final'!r}")


def _pot(base: Decimal, exp: Decimal) -> Decimal:
    if exp == exp.to_integral_value() and abs(exp) <= 1000:
        if base == 0 and exp < 0:
            raise EntradaInvalida("0 elevado a un exponente negativo")
        return base ** int(exp)
    if base <= 0:
        raise EntradaInvalida("potencia no entera de una base ≤ 0")
    return (base.ln() * exp).exp()


def _funcion(nombre: str, args: list) -> Decimal:
    x = args[0]
    if nombre == "sqrt":
        if x < 0:
            raise EntradaInvalida("sqrt de un número negativo")
        return x.sqrt()
    if nombre == "abs":
        return abs(x)
    if nombre == "exp":
        if x > 1000:
            raise EntradaInvalida("exp fuera de rango (argumento > 1000)")
        return x.exp()
    if nombre in ("ln", "log"):
        # en ngspice `log` es el logaritmo natural (como `ln`)
        if x <= 0:
            raise EntradaInvalida(f"{nombre} de un número ≤ 0")
        return x.ln()
    if nombre == "log10":
        if x <= 0:
            raise EntradaInvalida("log10 de un número ≤ 0")
        return x.log10()
    if nombre == "min":
        return min(args)
    if nombre == "max":
        return max(args)
    return _pot(args[0], args[1])          # pow / pwr


def evalua(texto: str, entorno: dict | None = None) -> Decimal:
    """Valor de una expresión B.6 con los parámetros de `entorno`.

    `entorno` lleva nombres en minúsculas → `Decimal`. Lanza
    `EntradaInvalida` con el motivo ante cualquier cosa fuera de la lista.
    """
    t = (texto or "").strip()
    if t[:1] in ("{", "'") and t[-1:] in ("}", "'"):
        t = t[1:-1].strip()
    if not t:
        raise EntradaInvalida("expresión vacía")
    if len(t) > MAX_LONGITUD:
        raise limite_superado(EntradaInvalida(
            f"expresión demasiado larga (más de {MAX_LONGITUD} caracteres)"))
    with localcontext() as ctx:
        ctx.prec = PRECISION
        try:
            p = _Parser(_tokens(t), entorno or {})
            v = p.expr()
            if p.i != len(p.toks):
                raise EntradaInvalida(f"sobra {p.ver()[1]!r} en la expresión {t!r}")
            return +v
        except (InvalidOperation, OverflowError) as exc:
            raise EntradaInvalida(f"expresión fuera de rango: {t!r}") from exc


_ASIGNA = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(\{[^}]*\}|'[^']*'|[^\s{}']+)")


def asignaciones(linea: str) -> list[tuple[str, str]]:
    """Los pares `nombre=expr` de una línea `.param` (en orden)."""
    cuerpo = linea.strip()[len(".param"):]
    return [(m.group(1), m.group(2)) for m in _ASIGNA.finditer(cuerpo)]


def resuelve_parametros(pares: list[tuple[str, str]],
                        base: dict | None = None) -> tuple[dict, list]:
    """Evalúa todos los `.param` en cualquier orden (como SPICE).

    Devuelve `(entorno, errores)`: los que no se pueden evaluar (ciclo,
    nombre sin definir, función prohibida) van a `errores` con su motivo y
    no entran en el entorno. Redefinir un nombre: gana la última (aviso).
    `base` (nombres en minúsculas → `Decimal`) son los valores ya conocidos
    de fuera (los globales, para los parámetros de una hoja); un par de
    `pares` con el mismo nombre los tapa.
    """
    definiciones: dict[str, str] = {}
    errores: list[tuple[str, str]] = []
    for nombre, expr in pares:
        clave = nombre.lower()
        if clave in definiciones:
            errores.append((nombre, f"redefinido: vale la última ({expr})"))
        definiciones[clave] = expr
    entorno: dict[str, Decimal] = {k: v for k, v in (base or {}).items()
                                   if k not in definiciones}
    pendientes = dict(definiciones)
    while pendientes:
        avance = False
        motivos: dict[str, str] = {}
        for clave, expr in list(pendientes.items()):
            try:
                entorno[clave] = evalua(expr, entorno)
            except EntradaInvalida as exc:
                motivos[clave] = str(exc)
                continue
            del pendientes[clave]
            avance = True
        if not avance:
            for clave, motivo in motivos.items():
                if "no definido" in motivo and any(
                        f"'{o}'" in motivo.lower() for o in pendientes):
                    motivo = f"dependencia circular o sin resolver ({motivo})"
                errores.append((clave, motivo))
            break
    return entorno, errores


__all__ = ["CONSTANTES", "FUNCIONES", "asignaciones", "evalua", "resuelve_parametros"]
