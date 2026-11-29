# SPDX-License-Identifier: MIT
"""IEEE 754 exacto (§10): half, single, double, bfloat16 y quad, sin ``float``.

Todo se calcula con enteros y ``Fraction``: la conversión decimal → binario parte del valor
**exacto** del decimal escrito («0.1» es 1/10, no el doble más cercano) y la binario →
decimal da la expansión decimal **exacta** (siempre termina: es un racional con potencia de
2 en el denominador).

Redondeo (modo): ``rne`` al más cercano con empates al par (el de por defecto), ``rna`` al más
cercano con empates lejos del cero, ``rtz`` hacia cero, ``rup`` hacia +∞, ``rdn`` hacia −∞.

Banderas: inexacto, desbordamiento (overflow), subdesbordamiento (underflow, con la
«pequeñez» detectada **antes** de redondear y solo si además es inexacto), división entre
cero y operación inválida. Las operaciones (suma, resta, producto, división) se calculan
exactas y se redondean una sola vez: eso es la semántica de IEEE 754 («correctamente
redondeado»). Los NaN resultantes son NaN silenciosos canónicos (signo 0, primer bit de la
fracción a 1); la propagación de la carga de un NaN de entrada no se modela.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.digital.calc.comun import (
    Resultado,
    error,
    racional,
    verificar,
)

#: nombre → (bits de exponente, bits de fracción)
FORMATOS = {"half": (5, 10), "bfloat16": (8, 7), "single": (8, 23), "double": (11, 52),
            "quad": (15, 112)}
MODOS = ("rne", "rna", "rtz", "rup", "rdn")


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
    def maximo(self) -> Fraction:
        return (2 - Fraction(1, 1 << self.m)) * Fraction(2) ** self.emax


def formato(nombre: str) -> Formato:
    if nombre not in FORMATOS:
        raise error(f"formato desconocido «{nombre}» ({', '.join(FORMATOS)})")
    return Formato(nombre, *FORMATOS[nombre])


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
        raise error("la expansión decimal no termina (denominador con factores ≠ 2, 5)")
    return f"{signo}{ent}." + "".join(cifras)


# -- decodificar --------------------------------------------------------------------------------

def _patron(texto: str, f: Formato) -> int:
    s = str(texto).strip().replace(" ", "").replace("_", "")
    if s.lower().startswith("0x"):
        v = int(s, 16)
    elif s.lower().startswith("0b") or (set(s) <= {"0", "1"} and len(s) == f.total):
        v = int(s[2:] if s.lower().startswith("0b") else s, 2)
    else:
        raise error(f"escribe el patrón en hex (0x…) o en binario ({f.total} bits)")
    if v >= 1 << f.total:
        raise error(f"el patrón tiene más de {f.total} bits")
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
    res = Resultado(f"{texto} como {nombre}", "")
    res.pasos.append(f"signo {bits[0]} | exponente {bits[1:1 + f.e]} | fracción {bits[1 + f.e:]}")
    res.pasos.append(f"campo de exponente = {e}, sesgo = {f.bias}")
    v = valor_exacto(p, f)
    if c == "normal":
        res.pasos.append(f"normal: (−1)^{s} × 1.{bits[1 + f.e:]}₂ × 2^({e} − {f.bias}) = "
                         f"(−1)^{s} × {1 + Fraction(m, 1 << f.m)} × 2^{e - f.bias}")
    elif c == "subnormal":
        res.pasos.append(f"subnormal (exponente 0): (−1)^{s} × 0.{bits[1 + f.e:]}₂ × 2^{f.emin}")
    else:
        res.pasos.append({"+0": "cero positivo", "-0": "cero negativo", "+inf": "+infinito",
                          "-inf": "−infinito", "qnan": "NaN silencioso (primer bit de la fracción 1)",
                          "snan": "NaN señalizador (primer bit de la fracción 0)"}[c])
    res.valor = (decimal_exacto(v) if v is not None and v != 0 else
                 {"+0": "0", "-0": "-0", "+inf": "+inf", "-inf": "-inf", "qnan": "NaN",
                  "snan": "NaN (señalizador)"}[c])
    res.datos.update(signo=s, exponente=e, fraccion=m, clase=c, valor=v, bits=bits,
                     hex=format(p, f"0{f.total // 4}X"))
    if v is not None:
        res.pasos.append(f"valor exacto = {res.valor}")
    ok = True
    if v is not None and v != 0:
        back = codificar(res.valor, nombre)
        ok = back.datos["patron"] == p and not back.datos["banderas"]["inexacto"]
    return verificar(res, ok, "volver a codificar el valor exacto da el mismo patrón sin "
                     "redondeo" if v not in (None, 0) else "clasificación por campos")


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


def _codifica(x: Fraction, f: Formato, modo: str, signo_cero: int = 0) -> tuple[int, dict, list[str]]:
    """Patrón y banderas del número real exacto ``x``."""
    if modo not in MODOS:
        raise error(f"modo de redondeo desconocido «{modo}» ({', '.join(MODOS)})")
    ban = {"inexacto": False, "overflow": False, "underflow": False}
    pasos: list[str] = []
    neg = x < 0 or (x == 0 and signo_cero)
    s = 1 if neg else 0
    a = abs(x)
    if a == 0:
        return s << (f.total - 1), ban, ["cero exacto"]
    # exponente: 2^k ≤ a < 2^(k+1)
    k = a.numerator.bit_length() - a.denominator.bit_length()
    if _pot2(k) > a:
        k -= 1
    elif _pot2(k + 1) <= a:
        k += 1
    pasos.append(f"|x| = {a} = 1.xxx × 2^{k} (2^{k} ≤ |x| < 2^{k + 1})")
    tiny = k < f.emin
    exp = max(k, f.emin)                               # subnormal: exponente fijo emin
    escala = a / _pot2(exp - f.m)                      # significando × 2^m
    sig = _redondea(escala, modo, neg)
    if escala != sig:
        ban["inexacto"] = True
        pasos.append(f"significando × 2^{f.m} = {escala} no es entero: se redondea ({modo}) a {sig}")
    else:
        pasos.append(f"significando × 2^{f.m} = {sig} (exacto)")
    if sig >= 1 << (f.m + 1):                          # el redondeo pasó a la siguiente potencia
        sig >>= 1
        exp += 1
        pasos.append("el redondeo desborda el significando: se desplaza y el exponente sube 1")
    if tiny and ban["inexacto"]:
        ban["underflow"] = True
    if sig < (1 << f.m):                               # subnormal (o cero)
        e_campo = 0
        frac = sig
        if sig == 0:
            pasos.append("demasiado pequeño: se redondea a cero")
        else:
            pasos.append("subnormal: exponente 0, sin 1 implícito")
    else:
        e_campo = exp + f.bias
        frac = sig - (1 << f.m)
    if e_campo >= (1 << f.e) - 1:                      # desbordamiento
        ban["overflow"] = ban["inexacto"] = True
        hacia_inf = modo in ("rne", "rna") or (modo == "rup" and not neg) or (modo == "rdn" and neg)
        if hacia_inf:
            pasos.append("desbordamiento: el resultado es ±∞")
            return (s << (f.total - 1)) | (((1 << f.e) - 1) << f.m), ban, pasos
        pasos.append("desbordamiento con este modo: el mayor finito")
        return (s << (f.total - 1)) | ((((1 << f.e) - 2) << f.m) | ((1 << f.m) - 1)), ban, pasos
    return (s << (f.total - 1)) | (e_campo << f.m) | frac, ban, pasos


def _entrada(texto: str, f: Formato) -> tuple[Fraction | None, str]:
    """Valor de una entrada: decimal, «inf», «-inf», «nan», «-0» o patrón 0x/0b."""
    s = str(texto).strip().lower().replace(" ", "")
    if s in ("inf", "+inf", "infinito", "∞", "+∞"):
        return None, "+inf"
    if s in ("-inf", "-infinito", "-∞"):
        return None, "-inf"
    if s in ("nan", "+nan", "-nan"):
        return None, "qnan"
    if s.startswith(("0x", "0b")):
        p = _patron(s, f)
        c = clase(p, f)
        return valor_exacto(p, f), c
    if s in ("-0", "-0.0"):
        return Fraction(0), "-0"
    return racional(texto), "finito"


def codificar(texto: str, nombre: str = "single", modo: str = "rne") -> Resultado:
    f = formato(nombre)
    v, c = _entrada(texto, f)
    res = Resultado(f"{texto} en {nombre} ({modo})", "")
    if v is None:
        p = {"+inf": ((1 << f.e) - 1) << f.m, "-inf": (1 << (f.total - 1)) | (((1 << f.e) - 1) << f.m),
             "qnan": (((1 << f.e) - 1) << f.m) | (1 << (f.m - 1))}[c]
        ban = {"inexacto": False, "overflow": False, "underflow": False}
        res.pasos.append(f"valor especial {c}")
        err = None
    else:
        p, ban, pasos = _codifica(v, f, modo, 1 if c == "-0" else 0)
        res.pasos += pasos
        q = valor_exacto(p, f)
        err = None if q is None or v == 0 else abs(q - v) / abs(v)
    bits = format(p, f"0{f.total}b")
    res.valor = f"0x{p:0{f.total // 4}X} ({bits[0]} {bits[1:1 + f.e]} {bits[1 + f.e:]})"
    res.datos.update(patron=p, bits=bits, banderas=ban, valor=v,
                     redondeado=valor_exacto(p, f), error_relativo=err)
    if err is not None:
        res.pasos.append(f"valor guardado = {decimal_exacto(valor_exacto(p, f))}")
        res.pasos.append(f"error relativo = {err}" + ("" if err == 0 else
                         f" ≤ 2^-{f.m + 1} si es normal y rne"))
    activas = [k for k, x in ban.items() if x]
    if activas:
        res.avisos.append("banderas: " + ", ".join(activas))
    return verificar(res, _comprueba_redondeo(v, p, f, modo, c),
                     "el resultado está a un lado u otro del valor exacto según el modo y no "
                     "hay ningún representable más cercano en ese sentido")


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

def operacion(a: str, b: str, op: str = "+", nombre: str = "single", modo: str = "rne") -> Resultado:
    """``a op b`` con ``op`` en + − × ÷: valores exactos de los operandos ya redondeados al
    formato, operación exacta y un solo redondeo."""
    f = formato(nombre)
    if op in ("*", "x", "×"):
        op = "×"
    elif op in ("/", "÷"):
        op = "÷"
    elif op not in ("+", "-", "−"):
        raise error("operación: + − × ÷")
    op = "−" if op == "-" else op
    ca, cb = codificar(a, nombre, modo), codificar(b, nombre, modo)
    pa, pb = ca.datos["patron"], cb.datos["patron"]
    va, vb = valor_exacto(pa, f), valor_exacto(pb, f)
    kla, klb = clase(pa, f), clase(pb, f)
    res = Resultado(f"{a} {op} {b} en {nombre} ({modo})", "")
    res.pasos.append(f"a = {ca.valor} = {decimal_exacto(va) if va is not None else kla}")
    res.pasos.append(f"b = {cb.valor} = {decimal_exacto(vb) if vb is not None else klb}")
    ban = {"inexacto": False, "overflow": False, "underflow": False, "invalida": False,
           "div_cero": False}
    nan = (((1 << f.e) - 1) << f.m) | (1 << (f.m - 1))
    sa, sb = campos(pa, f)[0], campos(pb, f)[0]
    resultado = None
    if "nan" in kla or "nan" in klb:
        resultado = nan
        ban["invalida"] = "snan" in (kla, klb)
        res.pasos.append("un operando es NaN: el resultado es NaN")
    elif va is None or vb is None:                     # algún infinito
        ia, ib = va is None, vb is None
        if op in ("+", "−"):
            sb_eff = sb ^ (1 if op == "−" else 0)
            if ia and ib and sa != sb_eff:
                resultado, ban["invalida"] = nan, True
                res.pasos.append("∞ − ∞: operación inválida → NaN")
            else:
                s = sa if ia else sb_eff
                resultado = (s << (f.total - 1)) | (((1 << f.e) - 1) << f.m)
        elif op == "×":
            if (ia and vb == 0) or (ib and va == 0):
                resultado, ban["invalida"] = nan, True
                res.pasos.append("0 × ∞: operación inválida → NaN")
            else:
                resultado = ((sa ^ sb) << (f.total - 1)) | (((1 << f.e) - 1) << f.m)
        else:
            if ia and ib:
                resultado, ban["invalida"] = nan, True
                res.pasos.append("∞ ÷ ∞: operación inválida → NaN")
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
                    res.pasos.append("0 ÷ 0: operación inválida → NaN")
                else:
                    ban["div_cero"] = True
                    resultado = ((sa ^ sb) << (f.total - 1)) | (((1 << f.e) - 1) << f.m)
                    res.pasos.append("x ÷ 0: división entre cero → ±∞")
                exacto = None
            else:
                exacto = va / vb
        if resultado is None:
            if op in ("+", "−"):
                ea = campos(pa, f)[1]
                eb = campos(pb, f)[1]
                res.pasos.append(f"alinear: exponentes {ea - f.bias} y {eb - f.bias}; se desplaza "
                                 f"el menor {abs(ea - eb)} posiciones (exacto, sin perder bits)")
            elif op == "×":
                res.pasos.append("signo = XOR de signos; exponentes se suman; significandos se "
                                 "multiplican (exacto)")
            res.pasos.append(f"resultado exacto = {exacto}")
            # signo del cero exacto: + salvo en rdn (o si ambos sumandos son −0)
            signo_cero = 0
            if exacto == 0:
                if op in ("×", "÷"):
                    signo_cero = sa ^ sb
                else:
                    sb_eff = sb ^ (1 if op == "−" else 0)
                    signo_cero = 1 if (sa and sb_eff) or (sa != sb_eff and modo == "rdn") else 0
            resultado, b2, pasos = _codifica(exacto, f, modo, signo_cero)
            ban.update(b2)
            res.pasos += pasos
            res.datos["exacto"] = exacto
    q = valor_exacto(resultado, f)
    bits = format(resultado, f"0{f.total}b")
    res.valor = (f"0x{resultado:0{f.total // 4}X} = "
                 + (decimal_exacto(q) if q is not None and q != 0 else clase(resultado, f)))
    res.datos.update(patron=resultado, bits=bits, banderas=ban, valor=q)
    if res.datos.get("exacto") not in (None, 0) and q is not None:
        res.datos["error_relativo"] = abs(q - res.datos["exacto"]) / abs(res.datos["exacto"])
        res.pasos.append(f"error relativo = {res.datos['error_relativo']}")
    activas = [k for k, x in ban.items() if x]
    if activas:
        res.avisos.append("banderas: " + ", ".join(activas))
    ok = True
    if res.datos.get("exacto") is not None:
        ok = _comprueba_redondeo(res.datos["exacto"], resultado, f, modo, "finito")
    return verificar(res, ok, "propiedad del redondeo frente al resultado exacto")


__all__ = [
    "FORMATOS",
    "MODOS",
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
