# SPDX-License-Identifier: MIT
"""IEEE 754 exacto (§10): half, single, double, bfloat16 y quad, sin ``float``.

Todo se calcula con enteros y ``Fraction``: la conversión decimal → binario parte del valor
**exacto** del decimal escrito («0.1» es 1/10, no el doble más cercano) y la binario →
decimal da la expansión decimal **exacta** (siempre termina: es un racional con potencia de
2 en el denominador).

Redondeo (modo): ``rne`` al más cercano con empates al par (el de por defecto), ``rna`` al más
cercano con empates lejos del cero, ``rtz`` hacia cero, ``rup`` hacia +∞, ``rdn`` hacia −∞.

Formatos: los cinco con nombre y cualquier formato «tipo IEEE» ``eXmY`` (X bits de exponente,
Y de fracción; p. ej. ``e3m4`` para los minifloats de 8 bits de los ejercicios), con las
mismas reglas: sesgo 2^(X−1) − 1, subnormales, ∞ y NaN.

Banderas: inexacto, desbordamiento (overflow), subdesbordamiento (underflow: resultado
«pequeño» y además inexacto), división entre cero y operación inválida. IEEE 754 (§7.5) deja
detectar la pequeñez **antes** de redondear o **después** (redondeando con exponente sin
límite); las dos están (``pequenez="antes"``, la de por defecto, o ``"despues"``, la de x86).
Las operaciones (suma, resta, producto, división) se calculan exactas y se redondean una sola
vez: eso es la semántica de IEEE 754 («correctamente redondeado»).

NaN (§6.2.3): una operación con un NaN de entrada lo **propaga** con su carga (el primer
operando NaN si hay dos; el signo se conserva) y un NaN señalizador sale silenciado (se pone a
1 el primer bit de la fracción) y levanta «inválida». Qué NaN gana con dos de entrada lo elige
``nan_prioridad``: «primero» (el primer operando NaN: x86 SSE, la de por defecto),
«senalizador» (un NaN señalizador gana a uno silencioso y, entre iguales, el primero: AArch64
con FPCR.DN = 0) o «canonico» (no se propaga carga: siempre el NaN por defecto, como RISC-V o
AArch64 con FPCR.DN = 1). Una operación inválida sin NaN de
entrada (∞ − ∞, 0 × ∞, 0 ÷ 0, ∞ ÷ ∞) da el NaN por defecto: silencioso, carga 0 y signo
``nan_defecto``: «+» (0x7FC00000 en single, el de por defecto) o «−» (0xFFC00000, el «real
indefinite» de x86, comprobado en las pruebas contra esta máquina). La norma no fija ni ese
signo ni qué carga gana con dos NaN; aquí queda declarado y elegible.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.digital.calc.comun import (
    Resultado,
    error,
    racional,
    verificar,
)
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import palabra as _palabra
from academic_core.domain.digital.mensajes import registrar

#: nombre → (bits de exponente, bits de fracción)
FORMATOS = {"half": (5, 10), "bfloat16": (8, 7), "single": (8, 23), "double": (11, 52),
            "quad": (15, 112)}
MODOS = ("rne", "rna", "rtz", "rup", "rdn")
PEQUENEZ = ("antes", "despues")
PRIORIDAD_NAN = ("primero", "senalizador", "canonico")

#: títulos, pasos y avisos (DL-13 corte 18): plantillas en español; los valores decimales
#: exactos van como números (la interfaz los escribe con la región), los patrones y las
#: fracciones «a/b», como texto
TEXTOS = {
    "ieee.titulo.decodificar": "{texto} como {nombre}",
    "ieee.titulo.codificar": "{texto} en {nombre} ({modo})",
    "ieee.titulo.operacion": "{a} {op} {b} en {nombre} ({modo})",
    "ieee.campos": "signo {s} | exponente {e} | fracción {f}",
    "ieee.exponente": "campo de exponente = {e}, sesgo = {sesgo}",
    "ieee.normal": "normal: (−1)^{s} × 1.{f}₂ × 2^({e} − {sesgo}) = (−1)^{s} × {sig} × 2^{k}",
    "ieee.subnormal": "subnormal (exponente 0): (−1)^{s} × 0.{f}₂ × 2^{emin}",
    "ieee.clase.+0": "cero positivo",
    "ieee.clase.-0": "cero negativo",
    "ieee.clase.+inf": "+infinito",
    "ieee.clase.-inf": "−infinito",
    "ieee.clase.qnan": "NaN silencioso (primer bit de la fracción 1)",
    "ieee.clase.snan": "NaN señalizador (primer bit de la fracción 0)",
    "ieee.valor_exacto": "valor exacto = {v}",
    "ieee.carga": "carga (payload) del NaN = 0x{carga}",
    "ieee.sin_segundo": "valor especial: sin segundo camino",
    "ieee.cero_exacto": "cero exacto",
    "ieee.magnitud": "|x| = {a} = 1.xxx × 2^{k} (2^{k} ≤ |x| < 2^{k1})",
    "ieee.redondea": "significando × 2^{m} = {escala} no es entero: se redondea ({modo}) a {sig}",
    "ieee.exacto": "significando × 2^{m} = {sig} (exacto)",
    "ieee.desborda_sig": "el redondeo desborda el significando: se desplaza y el exponente sube 1",
    "ieee.underflow": ("pequeño (|x| < 2^{emin}, detectado {pequenez} de redondear) e inexacto: "
                       "underflow"),
    "ieee.a_cero": "demasiado pequeño: se redondea a cero",
    "ieee.subnormal_cod": "subnormal: exponente 0, sin 1 implícito",
    "ieee.overflow_inf": "desbordamiento: el resultado es ±∞",
    "ieee.overflow_max": "desbordamiento con este modo: el mayor finito",
    "ieee.patron_dado": "patrón dado: {clase}; se guarda tal cual",
    "ieee.especial": "valor especial {clase}",
    "ieee.guardado": "valor guardado = {v}",
    "ieee.error_relativo": "error relativo = {err}",
    "ieee.error_relativo_cota": "error relativo = {err} ≤ 2^-{k} si es normal y rne",
    "ieee.banderas": "banderas: {lista}",
    "ieee.metodo.patron": "codificar el valor exacto del patrón da el mismo patrón",
    "ieee.metodo.redondeo": ("el resultado está a un lado u otro del valor exacto según el modo y "
                             "no hay ningún representable más cercano en ese sentido"),
    "ieee.metodo.decodificar": "volver a codificar el valor exacto da el mismo patrón sin redondeo",
    "ieee.metodo.operacion": "propiedad del redondeo frente al resultado exacto",
    "ieee.operando": "{x} = {patron} = {v}",
    "ieee.nan_canonico": "un operando es NaN: sin propagación de carga, NaN por defecto{aviso}",
    "ieee.nan_propaga": "un operando es NaN: se propaga el de {cual} (carga 0x{carga}{silenciado}){aviso}",
    "ieee.nan_aviso": "; hay un NaN señalizador: inválida",
    "ieee.nan_silenciado": ", silenciado",
    "ieee.inf_menos_inf": "∞ − ∞: operación inválida → NaN",
    "ieee.cero_por_inf": "0 × ∞: operación inválida → NaN",
    "ieee.inf_entre_inf": "∞ ÷ ∞: operación inválida → NaN",
    "ieee.cero_entre_cero": "0 ÷ 0: operación inválida → NaN",
    "ieee.entre_cero": "x ÷ 0: división entre cero → ±∞",
    "ieee.alinear": ("alinear: exponentes {ea} y {eb}; se desplaza el menor {d} posiciones "
                     "(exacto, sin perder bits)"),
    "ieee.producto": "signo = XOR de signos; exponentes se suman; significandos se multiplican (exacto)",
    "ieee.resultado_exacto": "resultado exacto = {v}",
    "ieee.valor_operacion": "{patron} = {v}",
    "ieee.valor.+0": "0",
    "ieee.valor.-0": "-0",
    "ieee.valor.+inf": "+inf",
    "ieee.valor.-inf": "-inf",
    "ieee.valor.qnan": "NaN",
    "ieee.valor.snan": "NaN (señalizador)",
    "ieee.e.formato": "formato desconocido «{nombre}» ({lista} o eXmY, 2 ≤ X ≤ 20, 1 ≤ Y ≤ 240)",
    "ieee.e.no_termina": "la expansión decimal no termina (denominador con factores ≠ 2, 5)",
    "ieee.e.patron": "escribe el patrón en hex (0x…) o en binario ({n} bits)",
    "ieee.e.patron_largo": "el patrón tiene más de {n} bits",
    "ieee.e.modo": "modo de redondeo desconocido «{modo}» ({lista})",
    "ieee.e.pequenez": "pequeñez: {lista}",
    "ieee.e.binario": "«{s}» no es un número binario (solo 0, 1 y un punto)",
    "ieee.e.punto": ("un patrón 0x/0b no lleva punto; un real en binario se escribe con el "
                     "subíndice: «-1101.1001₂» o «-1101.1001(2)»"),
    "ieee.e.nan_defecto": "NaN por defecto: «+» o «−»",
    "ieee.e.prioridad": "prioridad de NaN: {lista}",
    "ieee.e.operacion": "operación: + − × ÷",
}
registrar(TEXTOS)


@dataclass(frozen=True)
class Formato:
    nombre: str
    e: int
    m: int

    @property
    def bias(self) -> int:
        return (1 << (self.e - 1)) - 1

    @property
    def total(self) -> int:
        return 1 + self.e + self.m

    @property
    def emax(self) -> int:
        return self.bias

    @property
    def emin(self) -> int:
        return 1 - self.bias

    @property
    def minimo_normal(self) -> Fraction:
        return Fraction(2) ** self.emin

    @property
    def significando_max(self) -> Fraction:
        return 2 - Fraction(1, 1 << self.m)

    @property
    def maximo(self) -> Fraction:
        return (2 - Fraction(1, 1 << self.m)) * Fraction(2) ** self.emax


_PERSONAL = re.compile(r"e(\d+)m(\d+)")


def formato(nombre: str) -> Formato:
    """Formato con nombre (``single``…) o «tipo IEEE» ``eXmY`` con 2 ≤ X ≤ 20 y 1 ≤ Y ≤ 240."""
    if nombre in FORMATOS:
        return Formato(nombre, *FORMATOS[nombre])
    m = _PERSONAL.fullmatch(str(nombre).strip().lower())
    if m and 2 <= int(m.group(1)) <= 20 and 1 <= int(m.group(2)) <= 240:
        return Formato(m.group(0), int(m.group(1)), int(m.group(2)))
    raise error(_m("ieee.e.formato", nombre=_campo(nombre), lista=", ".join(FORMATOS)))


def _pot2(k: int) -> Fraction:
    return Fraction(1 << k) if k >= 0 else Fraction(1, 1 << -k)


def decimal_exacto(x: Fraction) -> str:
    """Expansión decimal exacta de un racional con denominador potencia de 2 (o 5)."""
    if x.denominator == 1:
        return str(x.numerator)
    signo = "-" if x < 0 else ""
    x = abs(x)
    ent, resto = divmod(x.numerator, x.denominator)
    cifras = []
    for _ in range(20000):
        if not resto:
            break
        resto *= 10
        d, resto = divmod(resto, x.denominator)
        cifras.append(str(d))
    else:
        raise error(_m("ieee.e.no_termina"))
    return f"{signo}{ent}." + "".join(cifras)


# -- decodificar --------------------------------------------------------------------------------

def _patron(texto: str, f: Formato) -> int:
    s = str(texto).strip().replace(" ", "").replace("_", "")
    if s.lower().startswith("0x"):
        v = int(s, 16)
    elif s.lower().startswith("0b") or (set(s) <= {"0", "1"} and len(s) == f.total):
        v = int(s[2:] if s.lower().startswith("0b") else s, 2)
    else:
        raise error(_m("ieee.e.patron", n=f.total))
    if v >= 1 << f.total:
        raise error(_m("ieee.e.patron_largo", n=f.total))
    return v


def campos(patron: int, f: Formato) -> tuple[int, int, int]:
    return patron >> (f.total - 1), (patron >> f.m) & ((1 << f.e) - 1), patron & ((1 << f.m) - 1)


def clase(patron: int, f: Formato) -> str:
    s, e, m = campos(patron, f)
    if e == (1 << f.e) - 1:
        if m == 0:
            return "-inf" if s else "+inf"
        return "qnan" if m >> (f.m - 1) & 1 else "snan"
    if e == 0:
        return ("-0" if s else "+0") if m == 0 else "subnormal"
    return "normal"


def valor_exacto(patron: int, f: Formato) -> Fraction | None:
    """Valor exacto de un patrón finito (None si es infinito o NaN)."""
    s, e, m = campos(patron, f)
    if e == (1 << f.e) - 1:
        return None
    if e == 0:
        v = Fraction(m, 1 << f.m) * _pot2(f.emin)
    else:
        v = (1 + Fraction(m, 1 << f.m)) * _pot2(e - f.bias)
    return -v if s else v


def decodificar(texto: str, nombre: str = "single") -> Resultado:
    f = formato(nombre)
    p = _patron(texto, f)
    s, e, m = campos(p, f)
    c = clase(p, f)
    bits = format(p, f"0{f.total}b")
    res = Resultado(_m("ieee.titulo.decodificar", texto=_campo(texto), nombre=nombre), "")
    res.pasos.append(_m("ieee.campos", s=bits[0], e=bits[1:1 + f.e], f=bits[1 + f.e:]))
    res.pasos.append(_m("ieee.exponente", e=e, sesgo=f.bias))
    v = valor_exacto(p, f)
    if c == "normal":
        res.pasos.append(_m("ieee.normal", s=s, f=bits[1 + f.e:], e=e, sesgo=f.bias,
                           sig=_campo(1 + Fraction(m, 1 << f.m)), k=e - f.bias))
    elif c == "subnormal":
        res.pasos.append(_m("ieee.subnormal", s=s, f=bits[1 + f.e:], emin=f.emin))
    else:
        res.pasos.append(_m(f"ieee.clase.{c}"))
    res.valor = _m("calc.valor", v=v) if v is not None and v != 0 else _m(f"ieee.valor.{c}")
    res.datos.update(signo=s, exponente=e, fraccion=m, clase=c, valor=v, bits=bits,
                     hex=format(p, f"0{(f.total + 3) // 4}X"))
    if v is not None:
        res.pasos.append(_m("ieee.valor_exacto", v=v))
    if "nan" in c:
        res.datos["carga"] = m & ((1 << (f.m - 1)) - 1)
        res.pasos.append(_m("ieee.carga", carga=f"{res.datos['carga']:X}"))
    if v is None:                                    # ∞ o NaN: no hay valor que recodificar
        res.pasos.append(_m("ieee.sin_segundo"))
        return res
    back = codificar(res.valor, nombre)
    ok = back.datos["patron"] == p and not back.datos["banderas"]["inexacto"]
    return verificar(res, ok, _m("ieee.metodo.decodificar"))


# -- codificar (redondeo exacto) -----------------------------------------------------------------

def _redondea(q: Fraction, modo: str, negativo: bool) -> int:
    """Entero redondeado de un racional no negativo ``q`` (magnitud) según el modo."""
    ent = q.numerator // q.denominator
    frac = q - ent
    if frac == 0:
        return ent
    if modo == "rtz":
        return ent
    if modo == "rup":
        return ent if negativo else ent + 1
    if modo == "rdn":
        return ent + 1 if negativo else ent
    mitad = Fraction(1, 2)
    if frac > mitad:
        return ent + 1
    if frac < mitad:
        return ent
    if modo == "rna":
        return ent + 1
    return ent if ent % 2 == 0 else ent + 1          # rne


def _codifica(x: Fraction, f: Formato, modo: str, signo_cero: int = 0,
              pequenez: str = "antes") -> tuple[int, dict, list[str]]:
    """Patrón y banderas del número real exacto ``x``."""
    if modo not in MODOS:
        raise error(_m("ieee.e.modo", modo=_campo(modo), lista=", ".join(MODOS)))
    if pequenez not in PEQUENEZ:
        raise error(_m("ieee.e.pequenez", lista=", ".join(PEQUENEZ)))
    ban = {"inexacto": False, "overflow": False, "underflow": False}
    pasos: list[str] = []
    neg = x < 0 or (x == 0 and signo_cero)
    s = 1 if neg else 0
    a = abs(x)
    if a == 0:
        return s << (f.total - 1), ban, [_m("ieee.cero_exacto")]
    # exponente: 2^k ≤ a < 2^(k+1)
    k = a.numerator.bit_length() - a.denominator.bit_length()
    if _pot2(k) > a:
        k -= 1
    elif _pot2(k + 1) <= a:
        k += 1
    pasos.append(_m("ieee.magnitud", a=_campo(a), k=k, k1=k + 1))
    if pequenez == "antes":
        tiny = k < f.emin
    else:                                              # redondeando con exponente sin límite
        su = _redondea(a / _pot2(k - f.m), modo, neg)
        tiny = (k + 1 if su >= 1 << (f.m + 1) else k) < f.emin
    exp = max(k, f.emin)                               # subnormal: exponente fijo emin
    escala = a / _pot2(exp - f.m)                      # significando × 2^m
    sig = _redondea(escala, modo, neg)
    if escala != sig:
        ban["inexacto"] = True
        pasos.append(_m("ieee.redondea", m=f.m, escala=_campo(escala), modo=modo, sig=sig))
    else:
        pasos.append(_m("ieee.exacto", m=f.m, sig=sig))
    if sig >= 1 << (f.m + 1):                          # el redondeo pasó a la siguiente potencia
        sig >>= 1
        exp += 1
        pasos.append(_m("ieee.desborda_sig"))
    if tiny and ban["inexacto"]:
        ban["underflow"] = True
        pasos.append(_m("ieee.underflow", emin=f.emin, pequenez=_palabra(pequenez)))
    if sig < (1 << f.m):                               # subnormal (o cero)
        e_campo = 0
        frac = sig
        if sig == 0:
            pasos.append(_m("ieee.a_cero"))
        else:
            pasos.append(_m("ieee.subnormal_cod"))
    else:
        e_campo = exp + f.bias
        frac = sig - (1 << f.m)
    if e_campo >= (1 << f.e) - 1:                      # desbordamiento
        ban["overflow"] = ban["inexacto"] = True
        hacia_inf = modo in ("rne", "rna") or (modo == "rup" and not neg) or (modo == "rdn" and neg)
        if hacia_inf:
            pasos.append(_m("ieee.overflow_inf"))
            return (s << (f.total - 1)) | (((1 << f.e) - 1) << f.m), ban, pasos
        pasos.append(_m("ieee.overflow_max"))
        return (s << (f.total - 1)) | ((((1 << f.e) - 2) << f.m) | ((1 << f.m) - 1)), ban, pasos
    return (s << (f.total - 1)) | (e_campo << f.m) | frac, ban, pasos


_SUFIJOS_BINARIO = ("₂", "(2)")


def _binario_real(s: str) -> Fraction:
    """Real escrito en binario con el subíndice de los libros: «-1101.1001₂» (o «(2)» si no
    se puede escribir el subíndice). Exacto: cada cifra tras el punto vale 2^-k."""
    for suf in _SUFIJOS_BINARIO:
        if s.endswith(suf):
            s = s[:-len(suf)]
            break
    signo = -1 if s.startswith("-") else 1
    s = s.lstrip("+-")
    ent, _, frac = s.partition(".")
    if not ent + frac or any(c not in "01" for c in ent + frac):
        raise error(_m("ieee.e.binario", s=s))
    return signo * Fraction(int(ent + frac or "0", 2), 1 << len(frac))


def _entrada(texto: str, f: Formato) -> tuple[Fraction | None, str, int | None]:
    """Valor de una entrada: decimal, real en binario con subíndice («-1101.1001₂» o
    «-1101.1001(2)»), «inf», «-inf», «nan», «-0» o patrón 0x/0b.

    Devuelve (valor exacto o None, clase, patrón si se escribió un patrón)."""
    s = str(texto).strip().lower().replace(" ", "")
    if s.endswith(_SUFIJOS_BINARIO):
        v = _binario_real(s)
        return v, ("-0" if v == 0 and s.startswith("-") else "finito"), None
    if s.startswith(("0x", "0b")) and "." in s:
        raise error(_m("ieee.e.punto"))
    if s in ("inf", "+inf", "infinito", "∞", "+∞"):
        return None, "+inf", None
    if s in ("-inf", "-infinito", "-∞"):
        return None, "-inf", None
    if s in ("nan", "+nan"):
        return None, "qnan", None
    if s == "-nan":
        return None, "-qnan", None
    if s.startswith(("0x", "0b")):
        p = _patron(s, f)
        return valor_exacto(p, f), clase(p, f), p
    if s in ("-0", "-0.0"):
        return Fraction(0), "-0", None
    return racional(texto), "finito", None


def _nan(f: Formato, signo: int = 0) -> int:
    """NaN silencioso con carga 0."""
    return (signo << (f.total - 1)) | (((1 << f.e) - 1) << f.m) | (1 << (f.m - 1))


def _silenciar(p: int, f: Formato) -> int:
    return p | (1 << (f.m - 1))


def codificar(texto: str, nombre: str = "single", modo: str = "rne",
              pequenez: str = "antes") -> Resultado:
    f = formato(nombre)
    v, c, patron = _entrada(texto, f)
    res = Resultado(_m("ieee.titulo.codificar", texto=_campo(texto), nombre=nombre, modo=modo), "")
    ban = {"inexacto": False, "overflow": False, "underflow": False}
    err = None
    if patron is not None:                           # un patrón ya es del formato: identidad
        p = patron
        res.pasos.append(_m("ieee.patron_dado", clase=clase(p, f)))
    elif v is None:
        p = {"+inf": ((1 << f.e) - 1) << f.m, "-inf": (1 << (f.total - 1)) | (((1 << f.e) - 1) << f.m),
             "qnan": _nan(f), "-qnan": _nan(f, 1)}[c]
        c = "qnan" if c == "-qnan" else c
        res.pasos.append(_m("ieee.especial", clase=c))
    else:
        p, ban, pasos = _codifica(v, f, modo, 1 if c == "-0" else 0, pequenez)
        res.pasos += pasos
        q = valor_exacto(p, f)
        err = None if q is None or v == 0 else abs(q - v) / abs(v)
    bits = format(p, f"0{f.total}b")
    res.valor = f"0x{p:0{(f.total + 3) // 4}X} ({bits[0]} {bits[1:1 + f.e]} {bits[1 + f.e:]})"
    res.datos.update(patron=p, bits=bits, banderas=ban, valor=v,
                     redondeado=valor_exacto(p, f), error_relativo=err)
    if err is not None:
        res.pasos.append(_m("ieee.guardado", v=valor_exacto(p, f)))
        res.pasos.append(_m("ieee.error_relativo", err=_campo(err)) if err == 0 else
                         _m("ieee.error_relativo_cota", err=_campo(err), k=f.m + 1))
    activas = [k for k, x in ban.items() if x]
    if activas:
        res.avisos.append(_m("ieee.banderas", lista=_Compuesto([_palabra(a) for a in activas], ", ")))
    if patron is not None:
        if v is None:                                # ∞ o NaN: no hay valor que recodificar
            res.pasos.append(_m("ieee.sin_segundo"))
            return res
        p2, _, _ = _codifica(v, f, modo, campos(p, f)[0])
        return verificar(res, p2 == p, _m("ieee.metodo.patron"))
    return verificar(res, _comprueba_redondeo(v, p, f, modo, c), _m("ieee.metodo.redondeo"))


def _vecinos(p: int, f: Formato) -> tuple[Fraction | None, Fraction | None]:
    """Valores representables inmediatamente por debajo y por encima de un patrón finito."""
    # sucesor y predecesor en el orden de los reales
    def de_orden(k: int) -> int:                     # entero ordenado → patrón
        return k if k >= 0 else (1 << (f.total - 1)) | (-k)
    s, _, _ = campos(p, f)
    mag = p & ((1 << (f.total - 1)) - 1)
    k = -mag if s else mag
    out = []
    for kk in (k - 1, k + 1):
        q = valor_exacto(de_orden(kk), f) if abs(kk) < ((1 << f.e) - 1) << f.m else None
        out.append(q)
    return out[0], out[1]


def _comprueba_redondeo(v, p, f, modo, c) -> bool:
    """Segundo camino: propiedad del redondeo mirando los vecinos representables."""
    if v is None:
        return clase(p, f) == c
    q = valor_exacto(p, f)
    if q is None:                                    # ±∞: |v| debe pasar del máximo
        return abs(v) > f.maximo
    if q == v:
        return True
    abajo, arriba = _vecinos(p, f)
    if modo == "rtz":
        if v > 0:
            return q <= v and (arriba is None or arriba > v)
        return q >= v and (abajo is None or abajo < v)
    if modo == "rup":
        return q > v and (abajo is None or abajo < v)
    if modo == "rdn":
        return q < v and (arriba is None or arriba > v)
    # al más cercano: ningún vecino está más cerca
    d = abs(q - v)
    return all(n is None or abs(n - v) >= d for n in (abajo, arriba))


# -- operaciones ---------------------------------------------------------------------------------

def operacion(a: str, b: str, op: str = "+", nombre: str = "single", modo: str = "rne",
              pequenez: str = "antes", nan_defecto: str = "+",
              nan_prioridad: str = "primero") -> Resultado:
    """``a op b`` con ``op`` en + − × ÷: valores exactos de los operandos ya redondeados al
    formato, operación exacta y un solo redondeo. NaN y pequeñez: ver la cabecera."""
    f = formato(nombre)
    if nan_defecto not in ("+", "-", "−"):
        raise error(_m("ieee.e.nan_defecto"))
    if nan_prioridad not in PRIORIDAD_NAN:
        raise error(_m("ieee.e.prioridad", lista=", ".join(PRIORIDAD_NAN)))
    if op in ("*", "x", "×"):
        op = "×"
    elif op in ("/", "÷"):
        op = "÷"
    elif op not in ("+", "-", "−"):
        raise error(_m("ieee.e.operacion"))
    op = "−" if op == "-" else op
    ca, cb = codificar(a, nombre, modo, pequenez), codificar(b, nombre, modo, pequenez)
    pa, pb = ca.datos["patron"], cb.datos["patron"]
    va, vb = valor_exacto(pa, f), valor_exacto(pb, f)
    kla, klb = clase(pa, f), clase(pb, f)
    res = Resultado(_m("ieee.titulo.operacion", a=_campo(a), op=op, b=_campo(b), nombre=nombre, modo=modo), "")
    res.pasos.append(_m("ieee.operando", x="a", patron=ca.valor, v=va if va is not None else kla))
    res.pasos.append(_m("ieee.operando", x="b", patron=cb.valor, v=vb if vb is not None else klb))
    ban = {"inexacto": False, "overflow": False, "underflow": False, "invalida": False,
           "div_cero": False}
    nan = _nan(f, 0 if nan_defecto == "+" else 1)    # NaN por defecto (operación inválida)
    sa, sb = campos(pa, f)[0], campos(pb, f)[0]
    resultado = None
    if "nan" in kla or "nan" in klb:
        ban["invalida"] = "snan" in (kla, klb)
        aviso = _m("ieee.nan_aviso") if ban["invalida"] else ""
        if nan_prioridad == "canonico":
            resultado = nan
            res.pasos.append(_m("ieee.nan_canonico", aviso=aviso))
            res.datos["nan_de"] = "defecto"
        else:
            if nan_prioridad == "senalizador" and kla != "snan" and klb == "snan":
                origen, cual = pb, "b"
            else:
                origen, cual = (pa, "a") if "nan" in kla else (pb, "b")
            resultado = _silenciar(origen, f)
            carga = origen & ((1 << (f.m - 1)) - 1)
            res.pasos.append(_m("ieee.nan_propaga", cual=cual, carga=f"{carga:X}", aviso=aviso,
                               silenciado=_m("ieee.nan_silenciado") if resultado != origen else ""))
            res.datos["nan_de"] = cual
    elif va is None or vb is None:                     # algún infinito
        ia, ib = va is None, vb is None
        if op in ("+", "−"):
            sb_eff = sb ^ (1 if op == "−" else 0)
            if ia and ib and sa != sb_eff:
                resultado, ban["invalida"] = nan, True
                res.pasos.append(_m("ieee.inf_menos_inf"))
            else:
                s = sa if ia else sb_eff
                resultado = (s << (f.total - 1)) | (((1 << f.e) - 1) << f.m)
        elif op == "×":
            if (ia and vb == 0) or (ib and va == 0):
                resultado, ban["invalida"] = nan, True
                res.pasos.append(_m("ieee.cero_por_inf"))
            else:
                resultado = ((sa ^ sb) << (f.total - 1)) | (((1 << f.e) - 1) << f.m)
        else:
            if ia and ib:
                resultado, ban["invalida"] = nan, True
                res.pasos.append(_m("ieee.inf_entre_inf"))
            elif ia:
                resultado = ((sa ^ sb) << (f.total - 1)) | (((1 << f.e) - 1) << f.m)
            else:
                resultado = (sa ^ sb) << (f.total - 1)  # finito ÷ ∞ = 0 con signo
    if resultado is None:
        if op == "+":
            exacto = va + vb
        elif op == "−":
            exacto = va - vb
        elif op == "×":
            exacto = va * vb
        else:
            if vb == 0:
                if va == 0:
                    resultado, ban["invalida"] = nan, True
                    res.pasos.append(_m("ieee.cero_entre_cero"))
                else:
                    ban["div_cero"] = True
                    resultado = ((sa ^ sb) << (f.total - 1)) | (((1 << f.e) - 1) << f.m)
                    res.pasos.append(_m("ieee.entre_cero"))
                exacto = None
            else:
                exacto = va / vb
        if resultado is None:
            if op in ("+", "−"):
                ea = campos(pa, f)[1]
                eb = campos(pb, f)[1]
                res.pasos.append(_m("ieee.alinear", ea=ea - f.bias, eb=eb - f.bias, d=abs(ea - eb)))
            elif op == "×":
                res.pasos.append(_m("ieee.producto"))
            res.pasos.append(_m("ieee.resultado_exacto", v=_campo(exacto)))
            # signo del cero exacto: + salvo en rdn (o si ambos sumandos son −0)
            signo_cero = 0
            if exacto == 0:
                if op in ("×", "÷"):
                    signo_cero = sa ^ sb
                else:
                    sb_eff = sb ^ (1 if op == "−" else 0)
                    signo_cero = 1 if (sa and sb_eff) or (sa != sb_eff and modo == "rdn") else 0
            resultado, b2, pasos = _codifica(exacto, f, modo, signo_cero, pequenez)
            ban.update(b2)
            res.pasos += pasos
            res.datos["exacto"] = exacto
    q = valor_exacto(resultado, f)
    bits = format(resultado, f"0{f.total}b")
    res.valor = _m("ieee.valor_operacion", patron=f"0x{resultado:0{(f.total + 3) // 4}X}",
                   v=q if q is not None and q != 0 else clase(resultado, f))
    res.datos.update(patron=resultado, bits=bits, banderas=ban, valor=q)
    if res.datos.get("exacto") not in (None, 0) and q is not None:
        res.datos["error_relativo"] = abs(q - res.datos["exacto"]) / abs(res.datos["exacto"])
        res.pasos.append(_m("ieee.error_relativo", err=_campo(res.datos["error_relativo"])))
    activas = [k for k, x in ban.items() if x]
    if activas:
        res.avisos.append(_m("ieee.banderas", lista=_Compuesto([_palabra(a) for a in activas], ", ")))
    ok = True
    if res.datos.get("exacto") is not None:
        ok = _comprueba_redondeo(res.datos["exacto"], resultado, f, modo, "finito")
    return verificar(res, ok, _m("ieee.metodo.operacion"))


__all__ = [
    "FORMATOS",
    "MODOS",
    "PEQUENEZ",
    "PRIORIDAD_NAN",
    "Formato",
    "campos",
    "clase",
    "codificar",
    "decimal_exacto",
    "decodificar",
    "formato",
    "operacion",
    "valor_exacto",
]
