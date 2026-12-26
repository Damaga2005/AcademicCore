# SPDX-License-Identifier: MIT
"""Lee la ecuación de una onda ya escrita, «0,02·sen(4πt − 2πx)», y la compara con y = A·sen(ωt ∓ kx + φ).

Lo de dentro del seno se lee como un polinomio de primer grado en x y t; si no lo es, o si la ecuación es otra cosa (dos senos multiplicados,
una exponencial), se rechaza diciéndolo. Un número puede llevar su unidad: «x/28 cm», «10 cm⁻¹».
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from academic_core.domain.circuits.physics.contrato import ValidationError

_LARGO = {"m": 1.0, "dm": 0.1, "cm": 0.01, "mm": 1e-3, "km": 1e3, "µm": 1e-6, "μm": 1e-6, "nm": 1e-9}
_TIEMPO = {"s": 1.0, "ms": 1e-3, "µs": 1e-6, "μs": 1e-6}
_UNIDAD = {**_LARGO, **_TIEMPO}
_NUM = r"\d+(?:[.,]\d+)?"
_ALTO = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
#: lo que puede ser cada trozo; las unidades van antes que las letras porque «ms» no es m·s
_TROZO = re.compile(rf"""\s*(?:(?P<num>{_NUM})|(?P<trig>seno|sen|sin|coseno|cos)(?![a-z])|(?P<pi>π|pi(?![a-z]))|(?P<alto>[⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)|(?P<pot>\^|\*\*)
    |(?P<rad>rad(?:ianes)?(?![a-z]))|(?P<uni>(?:dm|cm|mm|km|µm|μm|nm|ms|µs|μs|m|s)(?![a-zA-Zµμ]))|(?P<grado>°)|(?P<letra>[xt])|(?P<signo>[-−–+*·×/()\[\]])|(?P<otro>\S))""", re.X | re.I)


@dataclass(frozen=True)
class OndaLeida:
    amplitud: float                                         # sin signo, en metros
    pulsacion: float
    numero_onda: float
    fase: float                                             # la de y = A·sen(ωt ∓ kx + φ), entre −π y π
    hacia: str                                              # «+x» o «-x»
    fin: int                                                # dónde acaba la ecuación dentro del texto
    cruda: tuple[float, bool, float, float, float]          # tal como está escrita: amplitud con su signo, si es un coseno, término suelto, el de x y el de t

    def altura(self, x: float, t: float) -> float:
        """La elongación con la ecuación tal como se dio, sin pasarla a la forma general."""
        a, coseno, c, kx, wt = self.cruda
        return a * (math.cos if coseno else math.sin)(c + kx * x + wt * t)


def _motivo(por: str) -> Exception:
    return ValidationError(f"BAD_INPUT: {por}")


class _Lector:
    """De izquierda a derecha, con las cuentas ya hechas: cada valor es (término suelto, el que lleva x, el que lleva t)."""

    def __init__(self, texto: str) -> None:
        self.texto = texto
        self.trozos = [(m.lastgroup or "otro", m[m.lastgroup or 0], m.end()) for m in _TROZO.finditer(texto)]
        self.i = 0

    def mira(self) -> tuple[str, str]:
        return self.trozos[self.i][:2] if self.i < len(self.trozos) else ("fin", "")

    def toma(self) -> tuple[str, str]:
        que = self.mira()
        self.i += 1
        return que

    def fin(self) -> int:
        return self.trozos[self.i - 1][2] if self.i else 0

    def suma(self) -> tuple[float, float, float]:
        total = (0.0, 0.0, 0.0)
        signo = 1.0
        if self.mira()[1] in ("-", "−", "–", "+"):
            signo = 1.0 if self.toma()[1] == "+" else -1.0
        while True:
            v = self.producto()
            total = (total[0] + signo * v[0], total[1] + signo * v[1], total[2] + signo * v[2])
            if self.mira()[1] not in ("-", "−", "–", "+"):
                return total
            signo = 1.0 if self.toma()[1] == "+" else -1.0

    def producto(self) -> tuple[float, float, float]:
        v = self.factor()
        while True:
            clase, que = self.mira()
            if que == "/":
                self.toma()
                d = self.factor()
                if d[1] or d[2]:
                    raise _motivo("en la ecuación, x y t no pueden estar dividiendo")
                if not d[0]:
                    raise _motivo("en la ecuación se divide entre cero")
                v = (v[0] / d[0], v[1] / d[0], v[2] / d[0])
            elif que in ("*", "·", "×") or clase in ("num", "pi", "letra") or que in ("(", "["):
                if que in ("*", "·", "×"):
                    self.toma()
                    if self.mira()[0] == "trig":            # «2·cos(…)»: el punto es de lo que sigue
                        return v
                v = self._por(v, self.factor())
            else:
                return v

    @staticmethod
    def _por(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
        if (a[1] or a[2]) and (b[1] or b[2]):
            raise _motivo("en la ecuación, x y t tienen que ir sumadas, no multiplicadas")
        n, v = (a[0], b) if not (a[1] or a[2]) else (b[0], a)
        return (n * v[0], n * v[1], n * v[2])

    def factor(self) -> tuple[float, float, float]:
        clase, que = self.toma()
        if clase == "num":
            v = (float(que.replace(",", ".")), 0.0, 0.0)
        elif clase == "pi":
            v = (math.pi, 0.0, 0.0)
        elif clase == "letra":
            v = (0.0, 1.0, 0.0) if que.lower() == "x" else (0.0, 0.0, 1.0)
        elif que in ("(", "["):
            v = self.suma()
            if self.toma()[1] not in (")", "]"):
                raise _motivo("falta cerrar un paréntesis en la ecuación")
        elif clase == "signo" and que in ("-", "−", "–"):    # «10·−3»
            v = self.factor()
            return (-v[0], -v[1], -v[2])
        else:
            raise _motivo(f"no se entiende «{que or 'el final'}» en la ecuación")
        if self.mira()[0] in ("alto", "pot"):
            n = self._exponente()
            if v[1] or v[2]:
                raise _motivo("en la ecuación, x y t no pueden ir elevadas")
            v = (v[0] ** n, 0.0, 0.0)
        if not (v[1] or v[2]):
            v = (v[0] * self.unidad(), 0.0, 0.0)
        return v

    def _exponente(self) -> int:
        clase, que = self.toma()
        if clase == "alto":
            return int(que.translate(_ALTO))
        signo = 1
        dentro = self.mira()[1] == "("
        if dentro:
            self.toma()
        if self.mira()[1] in ("-", "−", "–"):
            self.toma()
            signo = -1
        clase, que = self.toma()
        if clase != "num" or not que.isdigit() or dentro and self.toma()[1] != ")":
            raise _motivo("no se entiende un exponente de la ecuación")
        return signo * int(que)

    def unidad(self) -> float:
        """Lo que hay que multiplicar por la unidad que siga: «cm», «cm⁻¹», «rad/s», «/m», «°»."""
        por, aqui = 1.0, self.i
        if self.mira()[0] == "grado":
            self.toma()
            return math.pi / 180
        hay = self.mira()[0] == "rad"
        if hay:
            self.toma()
        signo = 1
        if self.mira()[1] in ("/", "·", "*") and self.i + 1 < len(self.trozos) and self.trozos[self.i + 1][0] == "uni":
            signo = -1 if self.mira()[1] == "/" else 1
            self.toma()
        if self.mira()[0] == "uni":
            u = _UNIDAD[self.toma()[1].lower()]
            n = self._exponente() if self.mira()[0] in ("alto", "pot") else 1
            por = u ** (signo * n)
        elif not hay:
            self.i = aqui
        return por


def leer_onda(texto: str, metros_y: float = 1.0, metros_x: float = 1.0, segundos: float = 1.0) -> OndaLeida:
    """La ecuación, con lo que valen en el Sistema Internacional las unidades en que van y, x y t cuando no se escriben."""
    if len(texto) > 400:
        raise _motivo("la ecuación es demasiado larga")
    cabeza = re.match(r"\s*(?:[yY]\s*(?:\([^()=]*\))?\s*=)?", texto)
    ini = cabeza.end() if cabeza else 0
    lee = _Lector(texto[ini:])
    escrita = False
    if lee.mira()[0] == "trig":
        amplitud = 1.0
    else:
        signo = 1.0
        if lee.mira()[1] in ("-", "−", "–"):
            lee.toma()
            signo = -1.0
        antes = lee.i
        v = lee.producto()
        escrita = any(c == "uni" for c, _q, _f in lee.trozos[antes:lee.i])
        if v[1] or v[2]:
            raise _motivo("la amplitud no puede depender de x ni de t: así no es una onda que viaja")
        amplitud = signo * v[0]
    clase, trig = lee.toma()
    if clase != "trig":
        raise _motivo("falta el seno o el coseno: la ecuación tiene que ser como 0,02·sen(4πt − 2πx)")
    aqui = lee.i
    if lee.mira()[1] in ("(", "["):                         # «cos(10t + 2x) (SI)»: lo que hay detrás del paréntesis ya no es suyo
        c, kx, wt = lee.factor()
    else:
        c, kx, wt = 0.0, 0.0, 0.0
    if not (kx or wt):
        lee.i = aqui
        c, kx, wt = lee.producto()
    # «… ) cm»: la unidad de la amplitud, detrás
    if not escrita:
        u = re.match(r"\s*\(?\s*(mm|cm|dm|m)\s*\)?(?![\w⁻/·])", texto[ini + lee.fin():])
        if u:
            escrita, amplitud = True, amplitud * _LARGO[u[1].lower()]
            ini += u.end()
    fin = ini + lee.fin()
    if re.match(r"\s*(?:[*·×+(−–-]\s*\(?\s*(?:\d|cos|sen|sin|e\b)|(?:cos|sen|sin)\b)", texto[fin:]):
        raise _motivo("después del seno o el coseno hay más: solo se lee una onda sola que viaja")
    kx, wt = kx / metros_x, wt / segundos
    amplitud *= 1.0 if escrita else metros_y
    if not amplitud:
        raise _motivo("la amplitud es cero")
    if not kx or not wt:
        raise _motivo("dentro del seno o el coseno tienen que estar x y t")
    cruda = (amplitud, trig.lower().startswith("cos"), c, kx, wt)
    fase = c + (math.pi / 2 if trig.lower().startswith("cos") else 0.0)
    if wt < 0:                                              # sen θ = sen(π − θ)
        kx, wt, fase = -kx, -wt, math.pi - fase
    if amplitud < 0:
        amplitud, fase = -amplitud, fase + math.pi
    fase = math.remainder(fase, 2 * math.pi)
    if fase <= -math.pi + 1e-9:
        fase = math.pi
    return OndaLeida(amplitud, wt, abs(kx), 0.0 if abs(fase) < 1e-9 else fase, "-x" if kx > 0 else "+x", fin, cruda)


__all__ = ["OndaLeida", "leer_onda"]
