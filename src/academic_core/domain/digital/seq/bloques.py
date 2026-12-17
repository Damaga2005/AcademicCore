# SPDX-License-Identifier: MIT
"""Bloques secuenciales (§8.2) como circuitos con registros (``circuito.crear``) o FSM.

- :func:`desplazamiento`: registro SISO de n bits (D en cadena); salida = último bit.
- :func:`contador_t`: contador binario síncrono ascendente con biestables T
  (T0 = 1, Tk = Q0·…·Q(k−1)); salida = bits.
- :func:`fsm_contador`: contador módulo N ascendente/descendente (con o sin entrada de
  habilitación) como FSM, para sintetizarlo con cualquier biestable (BCD = módulo 10).
- :func:`johnson` y :func:`anillo`: D en cadena con realimentación negada / directa.
- :func:`lfsr`: LFSR de Fibonacci para p(x) = x^n + c(n−1)·x^(n−1) + … + c0 (c0 = 1):
  estado s0 … s(n−1), salida s0, s_nuevo = ⊕ c_i·s_i y desplazamiento s_i ← s(i+1).
  :func:`periodo` lo mide simulando.

Bits: ``Q{n-1} … Q0`` con Q0 el de menos peso (en el LFSR, ``S0 … S{n-1}``).
"""

from __future__ import annotations

from collections.abc import Iterable

from academic_core.domain.digital.boolean.expr import And, Const, Not, Var, Xor
from academic_core.domain.digital.mensajes import con_detalle, registrar, valor
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq.fsm import FSM, desde_tabla
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "sbl.numero_bits_tiene_ser": "el número de bits tiene que ser un entero entre {minimo} y {max_bits}",
    "sbl.modulo_tiene_ser_entero": "el módulo tiene que ser un entero entre 2 y 4096",
    "sbl.sentido_asc_desc": "sentido: asc o desc",
    "sbl.coeficientes_0_1_c0": "coeficientes 0/1 con c0 = 1 (si no, p(x) es divisible por x)",
    "sbl.semilla_tiene_tener_bits": "la semilla tiene que tener {n} bits",
    "sbl.semilla_no_puede_ser": "la semilla no puede ser todo ceros (el LFSR se queda en 0)",
}
registrar(TEXTOS)

MAX_BITS = 12


def _bad(msg: str) -> ValidationError:
    return con_detalle(ValidationError(f"INVALID_SEQ_BLOCK: {msg}"), msg)


def _n(n, minimo=1) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or not minimo <= n <= MAX_BITS:
        raise _bad(_m("sbl.numero_bits_tiene_ser", minimo=valor(minimo), max_bits=valor(MAX_BITS)))
    return n


def desplazamiento(n: int, entrada: str = "I") -> C.CircuitoSecuencial:
    n = _n(n)
    regs = [(f"F{k}", "D", {"D": Var(entrada) if k == 0 else Var(f"F{k - 1}")}) for k in range(n)]
    return C.crear([entrada], regs, {"Y": Var(f"F{n - 1}")})


def contador_t(n: int) -> C.CircuitoSecuencial:
    n = _n(n)
    regs = []
    for k in range(n - 1, -1, -1):
        t = Const(1) if k == 0 else (Var("Q0") if k == 1 else And(*[Var(f"Q{j}") for j in range(k)]))
        regs.append((f"Q{k}", "T", {"T": t}))
    return C.crear([], regs, {f"Y{k}": Var(f"Q{k}") for k in range(n - 1, -1, -1)})


def fsm_contador(modulo: int, sentido: str = "asc", habilitacion: bool = False) -> FSM:
    if isinstance(modulo, bool) or not isinstance(modulo, int) or not 2 <= modulo <= 1 << MAX_BITS:
        raise _bad(_m("sbl.modulo_tiene_ser_entero"))
    if sentido not in ("asc", "desc"):
        raise _bad(_m("sbl.sentido_asc_desc"))
    w = (modulo - 1).bit_length()
    est = [f"C{i}" for i in range(modulo)]
    paso = 1 if sentido == "asc" else -1
    sig = {}
    for i, e in enumerate(est):
        nx = est[(i + paso) % modulo]
        sig[e] = [e, nx] if habilitacion else [nx]
    sal = {e: format(i, f"0{w}b") for i, e in enumerate(est)}
    return desde_tabla("moore", ["E"] if habilitacion else [], [f"Y{w - 1 - j}" for j in range(w)],
                       est, est[0], sig, sal)


def johnson(n: int) -> C.CircuitoSecuencial:
    n = _n(n, 2)
    regs = [(f"Q{k}", "D", {"D": Not(Var(f"Q{n - 1}")) if k == 0 else Var(f"Q{k - 1}")})
            for k in range(n)]
    return C.crear([], regs, {f"Y{k}": Var(f"Q{k}") for k in range(n)})


def anillo(n: int) -> C.CircuitoSecuencial:
    n = _n(n, 2)
    regs = [(f"Q{k}", "D", {"D": Var(f"Q{n - 1}") if k == 0 else Var(f"Q{k - 1}")}, int(k == 0))
            for k in range(n)]
    return C.crear([], regs, {f"Y{k}": Var(f"Q{k}") for k in range(n)})


def lfsr(coeficientes: Iterable[int], semilla: str) -> C.CircuitoSecuencial:
    """``coeficientes`` = (c0, …, c(n−1)) de p(x); ``semilla`` = s0 … s(n−1) (no nula)."""
    cs = list(coeficientes)
    n = _n(len(cs), 2)
    if any(c not in (0, 1) or isinstance(c, bool) for c in cs) or cs[0] != 1:
        raise _bad(_m("sbl.coeficientes_0_1_c0"))
    semilla = str(semilla).replace(" ", "")
    if len(semilla) != n or set(semilla) - {"0", "1"}:
        raise _bad(_m("sbl.semilla_tiene_tener_bits", n=valor(n)))
    if "1" not in semilla:
        raise _bad(_m("sbl.semilla_no_puede_ser"))
    taps = [Var(f"S{i}") for i, c in enumerate(cs) if c]
    fb = taps[0] if len(taps) == 1 else Xor(*taps)
    regs = [(f"S{i}", "D", {"D": fb if i == n - 1 else Var(f"S{i + 1}")}, int(semilla[i]))
            for i in range(n)]
    return C.crear([], regs, {"Y": Var("S0")})


def periodo(c: C.CircuitoSecuencial, maximo: int = 1 << 13) -> int | None:
    """Ciclos hasta volver al estado inicial (sin entradas, o con la combinación 0); None si
    no vuelve en ``maximo`` ciclos (p. ej. entra en un ciclo que no lo contiene)."""
    ini = 0
    for r in c.registros:
        ini = (ini << 1) | r.inicial
    x = ini
    for k in range(1, maximo + 1):
        x = C.paso(c, x, 0)[0]
        if x == ini:
            return k
    return None


def secuencia_salida(c: C.CircuitoSecuencial, ciclos: int) -> str:
    return "".join(o for _, _, o, _ in C.simular(c, [0] * ciclos))
