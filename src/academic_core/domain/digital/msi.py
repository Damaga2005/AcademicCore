# SPDX-License-Identifier: MIT
"""Biblioteca MSI y aritmética (DL-9, §9.2, §9.3 y el decodificador de §9.5).

Cada componente es **declarativo** (§9.6): un tipo, sus parámetros, sus pines con anchura y
su **interior hecho de puertas** en el formato plano de ``digital-design/1`` (``INPUT``,
``CONST0``/``CONST1``, puertas de 1 a 8 entradas, ``OUTPUT``; cables ``(origen, destino,
pin)``). Así lo entienden sin cambios el DRC, la traducción a expresiones
(``circuit_expr``), la comprobación de DL-4 y el motor; y se puede «abrir» para verlo.

Convenios:

- Un pin ``A`` de ``n`` bits son las entradas ``A0 … A{n-1}``; ``A0`` es el bit de menos
  peso. Un pin de un bit se llama como el pin (``Cin``). Igual en las salidas.
- Los números sin signo salvo que se diga; en el sumador/restador y la ALU, las banderas
  N y V leen los operandos en complemento a 2.
- Ninguna puerta tiene más de 8 entradas (el tope del editor): las más anchas se hacen en
  árbol.

:func:`evaluar` y :func:`evaluar_lote` simulan la red de puertas en orden topológico (bit a
bit, en paralelo sobre muchos vectores con enteros de Python como vectores de bits). No usan
ninguna fórmula del componente: lo que calculan es lo que hacen las puertas.

Alcance de esta primera parte: multiplexor, demultiplexor, decodificador con habilitación,
codificador, codificador de prioridad, comparador de magnitud, generador y detector de
paridad, binario ↔ Gray, BCD → exceso 3, desplazador de barril (rotación y desplazamiento
lógico), semisumador, sumador completo, sumadores de rizado, de anticipación de acarreo
(con generar/propagar) y de selección de acarreo, sumador/restador con desbordamiento,
multiplicador en matriz, ALU con banderas y decodificador a 7 segmentos (BCD y hexadecimal,
activo a nivel alto o bajo). Fuera, de momento: multiplicador de Booth y divisor como
circuito (existen como calculadoras en DL-6), conversores BCD ↔ binario de varias cifras,
PLA/PAL/ROM (§9.4) y la integración en el lienzo.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from academic_core.errors import ValidationError

MAX_ARIDAD = 8
GATES = ("AND", "OR", "XOR", "NAND", "NOR", "XNOR", "NOT")


def _bad(msg: str) -> ValidationError:
    return ValidationError(f"INVALID_MSI: {msg}")


def _entero(v, nombre: str, lo: int, hi: int) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise _bad(f"{nombre} tiene que ser un entero entre {lo} y {hi}")
    return v


@dataclass(frozen=True)
class Pin:
    nombre: str
    anchura: int


@dataclass
class Componente:
    tipo: str
    parametros: dict
    entradas: tuple[Pin, ...]
    salidas: tuple[Pin, ...]
    elements: dict[str, dict]
    wires: list[tuple[str, str, int]]
    descripcion: str = ""
    #: Programación de los componentes programables (PLA, PAL, ROM): planos y contenido.
    programa: dict | None = None
    _orden: list = field(default_factory=list, repr=False)

    def bits(self, pin: str) -> list[str]:
        """Ids de los bits del pin, del de menos peso al de más."""
        for p in (*self.entradas, *self.salidas):
            if p.nombre == pin:
                return [p.nombre] if p.anchura == 1 else [f"{p.nombre}{k}" for k in range(p.anchura)]
        raise _bad(f"el componente no tiene el pin {pin!r}")

    @property
    def num_puertas(self) -> int:
        return sum(1 for e in self.elements.values() if e["type"] in GATES)

    @property
    def biestables(self) -> list[str]:
        return [i for i, e in self.elements.items() if e["type"] == "DFF"]


class _Red:
    """Construye la red plana; las puertas se llaman g0, g1, …"""

    def __init__(self) -> None:
        self.el: dict[str, dict] = {}
        self.wires: list[tuple[str, str, int]] = []
        self._k = 0
        self._q = 0
        self._consts: dict[int, str] = {}

    def entrada(self, nombre: str, anchura: int) -> list[str]:
        ids = [nombre] if anchura == 1 else [f"{nombre}{k}" for k in range(anchura)]
        for i in ids:
            self.el[i] = {"type": "INPUT", "mode": "const", "value": 0}
        return ids

    def const(self, v: int) -> str:
        if v not in self._consts:
            cid = f"K{v}"
            self.el[cid] = {"type": f"CONST{v}"}
            self._consts[v] = cid
        return self._consts[v]

    def _nueva(self, tipo: str, ins: Sequence[str]) -> str:
        gid = f"g{self._k}"
        self._k += 1
        self.el[gid] = {"type": tipo, "n": len(ins)}
        self.wires.extend((s, gid, p) for p, s in enumerate(ins))
        return gid

    def biestable(self, clk: str) -> str:
        """Biestable D por flanco de subida (inicial 0); el pin D se conecta con :meth:`d`."""
        fid = f"q{self._q}"
        self._q += 1
        self.el[fid] = {"type": "DFF", "flanco": "asc", "inicial": 0}
        self.wires.append((clk, fid, 1))
        return fid

    def d(self, fid: str, x: str) -> None:
        self.wires.append((x, fid, 0))

    def _valor(self, x: str) -> int | None:
        t = self.el[x]["type"]
        return 1 if t == "CONST1" else 0 if t == "CONST0" else None

    def no(self, a: str) -> str:
        v = self._valor(a)
        return self.const(1 - v) if v is not None else self._nueva("NOT", [a])

    def puerta(self, tipo: str, *ins: str) -> str:
        """Puerta de cualquier número de entradas, con las constantes ya propagadas
        (X·1 = X, X·0 = 0, X+0 = X, X+1 = 1, X⊕1 = X'), y en árbol si pasa de 8."""
        if not ins:
            raise _bad("puerta sin entradas")
        base = {"NAND": "AND", "NOR": "OR", "XNOR": "XOR"}.get(tipo, tipo)
        inv = tipo != base
        resto = [x for x in ins if self._valor(x) is None]
        cts = [self._valor(x) for x in ins if self._valor(x) is not None]
        if base == "AND" and 0 in cts or base == "OR" and 1 in cts:
            return self.const(int(base == "OR") ^ inv)
        if base == "XOR":
            inv ^= bool(sum(cts) & 1)
        if not resto:
            return self.const(int(base == "AND") ^ inv)
        if len(resto) == 1:
            return self.no(resto[0]) if inv else resto[0]
        while len(resto) > MAX_ARIDAD:                     # árbol de puertas de 8
            resto = [self.puerta(base, *resto[i:i + MAX_ARIDAD])
                     for i in range(0, len(resto), MAX_ARIDAD)]
        return self._nueva({"AND": "NAND", "OR": "NOR", "XOR": "XNOR"}[base] if inv else base,
                           resto)

    def y(self, *a: str) -> str:
        return self.puerta("AND", *a)

    def o(self, *a: str) -> str:
        return self.puerta("OR", *a)

    def ox(self, *a: str) -> str:
        return self.puerta("XOR", *a)

    def salida(self, nombre: str, bits: Sequence[str]) -> None:
        ids = [nombre] if len(bits) == 1 else [f"{nombre}{k}" for k in range(len(bits))]
        for i, s in zip(ids, bits, strict=True):
            self.el[i] = {"type": "OUTPUT"}
            self.wires.append((s, i, 0))

    def _podar(self) -> None:
        """Quita las puertas y constantes que no llegan a ninguna salida (lógica muerta)."""
        src: dict[str, list[str]] = {}
        for s, d, _p in self.wires:
            src.setdefault(d, []).append(s)
        vivos = set()
        pila = [i for i, e in self.el.items() if e["type"] == "OUTPUT"]
        while pila:
            x = pila.pop()
            if x not in vivos:
                vivos.add(x)
                pila.extend(src.get(x, []))
        muertos = {i for i, e in self.el.items() if e["type"] != "INPUT" and i not in vivos}
        for i in muertos:
            del self.el[i]
        self.wires = [w for w in self.wires if w[1] not in muertos]

    def componente(self, tipo, parametros, entradas, salidas, descripcion="",
                   programa=None) -> Componente:
        self._podar()
        return Componente(tipo, dict(parametros), tuple(Pin(*p) for p in entradas),
                          tuple(Pin(*p) for p in salidas), self.el, self.wires, descripcion,
                          programa)


def _minterm(red: _Red, sel: Sequence[str], negs: Sequence[str], i: int) -> list[str]:
    """Literales del mintérmino i de las líneas ``sel`` (sel[0] = bit de menos peso)."""
    return [sel[b] if (i >> b) & 1 else negs[b] for b in range(len(sel))]


# --- combinacionales (§9.2) ---------------------------------------------------------------

def multiplexor(k: int) -> Componente:
    """2^k : 1. Entradas D (2^k bits; D_i es la entrada i), S (k bits); salida Y = D_S."""
    k = _entero(k, "el número de bits de selección", 1, 5)
    r = _Red()
    d = r.entrada("D", 1 << k)
    s = r.entrada("S", k)
    ns = [r.no(x) for x in s]
    r.salida("Y", [r.o(*[r.y(d[i], *_minterm(r, s, ns, i)) for i in range(1 << k)])])
    return r.componente("MUX", {"k": k}, [("D", 1 << k), ("S", k)], [("Y", 1)],
                        f"multiplexor {1 << k}:1")


def demultiplexor(k: int) -> Componente:
    """1 : 2^k. Entradas D, S (k bits); Y_i = D si S = i, si no 0."""
    k = _entero(k, "el número de bits de selección", 1, 5)
    r = _Red()
    d = r.entrada("D", 1)[0]
    s = r.entrada("S", k)
    ns = [r.no(x) for x in s]
    r.salida("Y", [r.y(d, *_minterm(r, s, ns, i)) for i in range(1 << k)])
    return r.componente("DEMUX", {"k": k}, [("D", 1), ("S", k)], [("Y", 1 << k)],
                        f"demultiplexor 1:{1 << k}")


def decodificador(k: int, habilitacion: bool = True) -> Componente:
    """k → 2^k, salidas activas a 1: Y_i = E·(A = i) (sin habilitación, E = 1)."""
    k = _entero(k, "el número de bits", 1, 5)
    if not isinstance(habilitacion, bool):
        raise _bad("habilitación: sí o no")
    r = _Red()
    a = r.entrada("A", k)
    e = r.entrada("E", 1)[0] if habilitacion else None
    na = [r.no(x) for x in a]
    r.salida("Y", [r.y(*([e] if e else []), *_minterm(r, a, na, i)) for i in range(1 << k)])
    ent = [("A", k)] + ([("E", 1)] if habilitacion else [])
    return r.componente("DEC", {"k": k, "habilitacion": habilitacion}, ent, [("Y", 1 << k)],
                        f"decodificador {k}→{1 << k}")


def codificador(k: int) -> Componente:
    """2^k → k para entradas con **un solo** 1 (one-hot): Y = índice de ese 1. Fuera de ese
    dominio (varios 1) la salida es el O de los índices: úsese el de prioridad."""
    k = _entero(k, "el número de bits de salida", 1, 5)
    r = _Red()
    d = r.entrada("D", 1 << k)
    outs = []
    for b in range(k):
        unos = [d[i] for i in range(1 << k) if (i >> b) & 1]
        outs.append(r.o(*unos))
    r.salida("Y", outs)
    return r.componente("ENC", {"k": k}, [("D", 1 << k)], [("Y", k)],
                        f"codificador {1 << k}→{k} (entrada one-hot)")


def prioridad(k: int) -> Componente:
    """2^k → k: Y = índice del 1 de **mayor** índice; V = 1 si hay algún 1 (si no, Y = 0)."""
    k = _entero(k, "el número de bits de salida", 1, 5)
    r = _Red()
    d = r.entrada("D", 1 << k)
    n = 1 << k
    nd = [r.no(x) for x in d]
    # gana_i = D_i · no(D_{i+1}) · … · no(D_{n-1})
    gana = [r.y(d[i], *nd[i + 1:]) for i in range(n)]
    outs = [r.o(*[gana[i] for i in range(n) if (i >> b) & 1]) if n > 1 else r.const(0)
            for b in range(k)]
    r.salida("Y", outs)
    r.salida("V", [r.o(*d)])
    return r.componente("PRIO", {"k": k}, [("D", n)], [("Y", k), ("V", 1)],
                        f"codificador de prioridad {n}→{k}")


def comparador(n: int, signo: bool = False) -> Componente:
    """Magnitud de n bits: MAY = A > B, IG = A = B, MEN = A < B. Sin signo, o con signo en
    complemento a 2 (``signo``): basta invertir el bit de signo de los dos operandos."""
    n = _entero(n, "el número de bits", 1, 16)
    if not isinstance(signo, bool):
        raise _bad("signo: sí o no")
    if signo and n < 2:
        raise _bad("con signo hacen falta al menos 2 bits")
    r = _Red()
    a = r.entrada("A", n)
    b = r.entrada("B", n)
    if signo:
        a = a[:-1] + [r.no(a[-1])]
        b = b[:-1] + [r.no(b[-1])]
    eq = [r.puerta("XNOR", a[i], b[i]) for i in range(n)]
    nb = [r.no(x) for x in b]
    na = [r.no(x) for x in a]
    # A > B si en el bit más alto en que difieren, A = 1: a_i·b_i'·(iguales por encima)
    may = r.o(*[r.y(a[i], nb[i], *eq[i + 1:]) for i in range(n)])
    men = r.o(*[r.y(na[i], b[i], *eq[i + 1:]) for i in range(n)])
    r.salida("MAY", [may])
    r.salida("IG", [r.y(*eq)])
    r.salida("MEN", [men])
    return r.componente("CMP", {"n": n, "signo": signo}, [("A", n), ("B", n)],
                        [("MAY", 1), ("IG", 1), ("MEN", 1)],
                        f"comparador de {n} bits {'con' if signo else 'sin'} signo")


def generador_paridad(n: int, tipo: str = "par") -> Componente:
    """P tal que D con P tiene un número par (``par``) o impar (``impar``) de unos."""
    n = _entero(n, "el número de bits", 2, 32)
    if tipo not in ("par", "impar"):
        raise _bad("tipo de paridad: par o impar")
    r = _Red()
    d = r.entrada("D", n)
    r.salida("P", [r.ox(*d) if tipo == "par" else r.puerta("XNOR", *d)])
    return r.componente("PARGEN", {"n": n, "tipo": tipo}, [("D", n)], [("P", 1)],
                        f"generador de paridad {tipo} de {n} bits")


def detector_paridad(n: int, tipo: str = "par") -> Componente:
    """ERR = 1 si D con P **no** tiene la paridad ``tipo``."""
    n = _entero(n, "el número de bits", 2, 32)
    if tipo not in ("par", "impar"):
        raise _bad("tipo de paridad: par o impar")
    r = _Red()
    d = r.entrada("D", n)
    p = r.entrada("P", 1)[0]
    r.salida("ERR", [r.ox(*d, p) if tipo == "par" else r.puerta("XNOR", *d, p)])
    return r.componente("PARCHK", {"n": n, "tipo": tipo}, [("D", n), ("P", 1)], [("ERR", 1)],
                        f"detector de paridad {tipo} de {n} bits")


def binario_a_gray(n: int) -> Componente:
    """G_{n-1} = B_{n-1}; G_i = B_{i+1} ⊕ B_i."""
    n = _entero(n, "el número de bits", 2, 32)
    r = _Red()
    b = r.entrada("B", n)
    r.salida("G", [r.ox(b[i + 1], b[i]) for i in range(n - 1)] + [r.y(b[n - 1])])
    return r.componente("BIN2GRAY", {"n": n}, [("B", n)], [("G", n)], f"binario → Gray, {n} bits")


def gray_a_binario(n: int) -> Componente:
    """B_{n-1} = G_{n-1}; B_i = G_i ⊕ B_{i+1} (cadena de XOR)."""
    n = _entero(n, "el número de bits", 2, 32)
    r = _Red()
    g = r.entrada("G", n)
    out = [None] * n
    out[n - 1] = g[n - 1]
    for i in range(n - 2, -1, -1):
        out[i] = r.ox(g[i], out[i + 1])
    r.salida("B", out)
    return r.componente("GRAY2BIN", {"n": n}, [("G", n)], [("B", n)], f"Gray → binario, {n} bits")


def desplazador(k: int, modo: str = "rotar", sentido: str = "izquierda") -> Componente:
    """Desplazador de barril de 2^k bits en k etapas de multiplexores 2:1: Y = D desplazado
    S posiciones. ``rotar``: lo que sale entra por el otro lado; ``logico``: entran ceros;
    ``aritmetico`` (solo a la derecha): entra copia del bit de signo."""
    k = _entero(k, "el número de bits de desplazamiento", 1, 5)
    if modo not in ("rotar", "logico", "aritmetico"):
        raise _bad("modo: rotar, logico o aritmetico")
    if sentido not in ("izquierda", "derecha"):
        raise _bad("sentido: izquierda o derecha")
    if modo == "aritmetico" and sentido != "derecha":
        raise _bad("el desplazamiento aritmético es a la derecha (a la izquierda es el lógico)")
    n = 1 << k
    r = _Red()
    v = r.entrada("D", n)
    s = r.entrada("S", k)
    cero = r.const(0)
    for e in range(k):
        dist = 1 << e
        ns = r.no(s[e])
        nuevo = []
        for i in range(n):
            j = i - dist if sentido == "izquierda" else i + dist
            if 0 <= j < n:
                otro = v[j]
            else:
                otro = (v[j % n] if modo == "rotar" else v[n - 1] if modo == "aritmetico"
                        else cero)
            nuevo.append(r.o(r.y(ns, v[i]), r.y(s[e], otro)))
        v = nuevo
    r.salida("Y", v)
    return r.componente("SHIFT", {"k": k, "modo": modo, "sentido": sentido},
                        [("D", n), ("S", k)], [("Y", n)],
                        f"desplazador de barril de {n} bits ({modo}, {sentido})")


def bcd_a_exceso3(cifras: int = 1) -> Componente:
    """Cada cifra BCD (4 bits) más 3, con un sumador de 4 bits por cifra (constante 0011).
    Fuera de 0–9 por cifra el código BCD no está definido; la salida es la suma módulo 16."""
    cifras = _entero(cifras, "el número de cifras", 1, 4)
    r = _Red()
    d = r.entrada("D", 4 * cifras)
    tres = [r.const(1), r.const(1), r.const(0), r.const(0)]
    out = []
    for c in range(cifras):
        s, _ = _ripple(r, d[4 * c:4 * c + 4], tres, r.const(0))
        out += s
    r.salida("X", out)
    return r.componente("BCD2XS3", {"cifras": cifras}, [("D", 4 * cifras)], [("X", 4 * cifras)],
                        f"BCD → exceso 3, {cifras} cifra(s)")


# --- aritméticos (§9.3) -------------------------------------------------------------------

def _completo(r: _Red, a: str, b: str, c: str) -> tuple[str, str]:
    if r._valor(c) == 1:              # acarreo de entrada fijo a 1: S = (A⊕B)', C = A+B
        return r.puerta("XNOR", a, b), r.o(a, b)
    p = r.ox(a, b)
    return r.ox(p, c), r.o(r.y(a, b), r.y(p, c))


def _ripple(r: _Red, a, b, cin) -> tuple[list[str], list[str]]:
    """Suma y acarreos c1 … cn (c[i] es el que sale de la etapa i)."""
    s, cs, c = [], [], cin
    for i in range(len(a)):
        si, c = _completo(r, a[i], b[i], c)
        s.append(si)
        cs.append(c)
    return s, cs


def semisumador() -> Componente:
    """Semisumador: S = A ⊕ B, C = A·B (A + B en dos bits)."""
    r = _Red()
    a, b = r.entrada("A", 1)[0], r.entrada("B", 1)[0]
    r.salida("S", [r.ox(a, b)])
    r.salida("C", [r.y(a, b)])
    return r.componente("HA", {}, [("A", 1), ("B", 1)], [("S", 1), ("C", 1)], "semisumador")


def sumador_completo() -> Componente:
    """Sumador completo: S = A ⊕ B ⊕ Cin y Cout = mayoría de A, B y Cin."""
    r = _Red()
    a, b, c = r.entrada("A", 1)[0], r.entrada("B", 1)[0], r.entrada("Cin", 1)[0]
    s, co = _completo(r, a, b, c)
    r.salida("S", [s])
    r.salida("Cout", [co])
    return r.componente("FA", {}, [("A", 1), ("B", 1), ("Cin", 1)], [("S", 1), ("Cout", 1)],
                        "sumador completo")


def _sumador(tipo: str, n: int, construir, desc: str, **par) -> Componente:
    r = _Red()
    a = r.entrada("A", n)
    b = r.entrada("B", n)
    cin = r.entrada("Cin", 1)[0]
    s, cout = construir(r, a, b, cin)
    r.salida("S", s)
    r.salida("Cout", [cout])
    return r.componente(tipo, {"n": n, **par}, [("A", n), ("B", n), ("Cin", 1)],
                        [("S", n), ("Cout", 1)], desc)


def sumador_rizado(n: int) -> Componente:
    """n sumadores completos en cadena (ripple-carry)."""
    n = _entero(n, "el número de bits", 1, 32)

    def f(r, a, b, cin):
        s, cs = _ripple(r, a, b, cin)
        return s, cs[-1]
    return _sumador("RCA", n, f, f"sumador de rizado de {n} bits")


def _lookahead(r: _Red, g, p, cin) -> list[str]:
    """Acarreos c1 … cn de un bloque: c_{i+1} = g_i + p_i·g_{i-1} + … + p_i…p_0·cin."""
    cs = []
    for i in range(len(g)):
        terminos = [g[i]]
        for j in range(i - 1, -1, -1):
            terminos.append(r.y(*p[j + 1:i + 1], g[j]))
        terminos.append(r.y(*p[0:i + 1], cin))
        cs.append(r.o(*terminos))
    return cs


def sumador_cla(n: int, bloque: int = 4, niveles: int = 1) -> Componente:
    """Anticipación de acarreo: g_i = a_i·b_i (generar), p_i = a_i ⊕ b_i (propagar),
    s_i = p_i ⊕ c_i. Dentro de cada bloque de ``bloque`` bits los acarreos salen de g, p y
    el acarreo de entrada del bloque (dos niveles de puertas). Entre bloques: con
    ``niveles`` = 1, en cadena; con ``niveles`` = 2, cada bloque da G y P de bloque y los
    acarreos de los bloques salen de otra anticipación (CLA jerárquico)."""
    n = _entero(n, "el número de bits", 1, 32)
    bloque = _entero(bloque, "el tamaño de bloque", 1, 7)
    niveles = _entero(niveles, "el número de niveles", 1, 2)

    def f(r, a, b, cin):
        g = [r.y(a[i], b[i]) for i in range(n)]
        p = [r.ox(a[i], b[i]) for i in range(n)]
        trozos = [(i0, min(i0 + bloque, n)) for i0 in range(0, n, bloque)]
        if niveles == 2:
            gb = [_lookahead(r, g[i:j], p[i:j], r.const(0))[-1] for i, j in trozos]
            pb = [r.y(*p[i:j]) for i, j in trozos]
            cb = [cin] + _lookahead(r, gb, pb, cin)
        s, c = [], cin
        for t, (i, j) in enumerate(trozos):
            c = cb[t] if niveles == 2 else c
            cs = _lookahead(r, g[i:j], p[i:j], c)
            entra = [c] + cs[:-1]
            s += [r.ox(p[i + q], entra[q]) for q in range(j - i)]
            c = cs[-1]
        return s, (cb[-1] if niveles == 2 else c)
    return _sumador("CLA", n, f, f"sumador con anticipación de acarreo de {n} bits "
                    f"(bloques de {bloque}, {niveles} nivel(es))", bloque=bloque,
                    niveles=niveles)


def sumador_seleccion(n: int, bloque: int = 4) -> Componente:
    """Selección de acarreo: el primer bloque es de rizado; cada uno de los demás calcula la
    suma con acarreo 0 y con acarreo 1 y un multiplexor elige con el acarreo que llega."""
    n = _entero(n, "el número de bits", 1, 32)
    bloque = _entero(bloque, "el tamaño de bloque", 1, 16)

    def f(r, a, b, cin):
        s, c = [], cin
        for i0 in range(0, n, bloque):
            aa, bb = a[i0:i0 + bloque], b[i0:i0 + bloque]
            if i0 == 0:
                sb, cs = _ripple(r, aa, bb, c)
                s += sb
                c = cs[-1]
                continue
            s0, c0 = _ripple(r, aa, bb, r.const(0))
            s1, c1 = _ripple(r, aa, bb, r.const(1))
            nc = r.no(c)
            s += [r.o(r.y(nc, x0), r.y(c, x1)) for x0, x1 in zip(s0, s1, strict=True)]
            c = r.o(r.y(nc, c0[-1]), r.y(c, c1[-1]))
        return s, c
    return _sumador("CSEL", n, f, f"sumador de selección de acarreo de {n} bits "
                    f"(bloques de {bloque})", bloque=bloque)


def sumador_restador(n: int) -> Componente:
    """M = 0: S = A + B; M = 1: S = A − B = A + B' + 1 (complemento a 2). C es el acarreo de
    salida (en la resta, C = 1 si A ≥ B sin signo); V = c_n ⊕ c_{n-1} (desbordamiento con
    signo)."""
    n = _entero(n, "el número de bits", 2, 32)
    r = _Red()
    a = r.entrada("A", n)
    b = r.entrada("B", n)
    m = r.entrada("M", 1)[0]
    bx = [r.ox(x, m) for x in b]
    s, cs = _ripple(r, a, bx, m)
    r.salida("S", s)
    r.salida("C", [cs[-1]])
    r.salida("V", [r.ox(cs[-1], cs[-2])])
    return r.componente("ADDSUB", {"n": n}, [("A", n), ("B", n), ("M", 1)],
                        [("S", n), ("C", 1), ("V", 1)], f"sumador/restador de {n} bits")


def multiplicador(n: int) -> Componente:
    """Matriz sin signo n × n: productos parciales a_i·b_j sumados fila a fila con sumadores
    de rizado; P tiene 2n bits."""
    n = _entero(n, "el número de bits", 1, 8)
    r = _Red()
    a = r.entrada("A", n)
    b = r.entrada("B", n)
    cero = r.const(0)
    acc = [r.y(a[i], b[0]) for i in range(n)] + [cero]     # n+1 bits (el último, acarreo)
    p = [acc[0]]
    for j in range(1, n):
        fila = [r.y(a[i], b[j]) for i in range(n)]
        s, cs = _ripple(r, acc[1:n + 1], fila, cero)
        acc = s + [cs[-1]]
        p.append(acc[0])
    p += acc[1:n + 1] if n > 1 else [cero]
    r.salida("P", p[:2 * n])
    return r.componente("MUL", {"n": n}, [("A", n), ("B", n)], [("P", 2 * n)],
                        f"multiplicador en matriz de {n}×{n} bits")


ALU_OPERACIONES = {0: "A·B", 1: "A+B (O)", 2: "A + B", 3: "SLT de A + B (sin uso)",
                   4: "A·B'", 5: "A+B' (O)", 6: "A − B", 7: "SLT (A < B con signo)"}
ALU_SLT = ("con_signo", "bit_signo")


def alu(n: int, slt: str = "con_signo") -> Componente:
    """ALU de n bits con la tabla de F de Harris & Harris (DDCA 2.ª ed., fig. 5.15): F2
    invierte B (y entra como acarreo), F1:0 elige AND, OR, suma/resta o SLT.

    SLT (F1:0 = 11): ``con_signo`` da el signo verdadero de A − B, S_{n-1} ⊕ V (correcto
    también cuando la resta desborda); ``bit_signo`` da S_{n-1} sin corregir, como la figura
    5.15 de la 2.ª ed. (falla si la resta desborda). Con F = 011 (sin uso en el libro) sale
    lo mismo aplicado a A + B.

    Banderas: Z = resultado 0; N = bit de más peso del resultado; C = acarreo del sumador y
    V = desbordamiento con signo del sumador (c_n ⊕ c_{n-1}) cuando F1 = 1 (suma, resta y
    SLT, que resta), si no 0."""
    n = _entero(n, "el número de bits", 2, 32)
    if slt not in ALU_SLT:
        raise _bad("slt: con_signo o bit_signo")
    r = _Red()
    a = r.entrada("A", n)
    b = r.entrada("B", n)
    f = r.entrada("F", 3)
    bb = [r.ox(x, f[2]) for x in b]                       # B o B'
    suma, cs = _ripple(r, a, bb, f[2])
    v_suma = r.ox(cs[-1], cs[-2])
    bit_slt = r.ox(suma[n - 1], v_suma) if slt == "con_signo" else suma[n - 1]
    cero = r.const(0)
    nf0, nf1 = r.no(f[0]), r.no(f[1])
    sel = [r.y(nf1, nf0), r.y(nf1, f[0]), r.y(f[1], nf0), r.y(f[1], f[0])]
    y = []
    for i in range(n):
        opciones = [r.y(a[i], bb[i]), r.o(a[i], bb[i]), suma[i], bit_slt if i == 0 else cero]
        y.append(r.o(*[r.y(sel[k], opciones[k]) for k in range(4)]))
    r.salida("Y", y)
    r.salida("Z", [r.puerta("NOR", *y)])
    r.salida("N", [r.y(y[n - 1])])
    r.salida("C", [r.y(f[1], cs[-1])])
    r.salida("V", [r.y(f[1], v_suma)])
    return r.componente("ALU", {"n": n, "slt": slt}, [("A", n), ("B", n), ("F", 3)],
                        [("Y", n), ("Z", 1), ("N", 1), ("C", 1), ("V", 1)], f"ALU de {n} bits")


def sumador_prefijo(n: int, estilo: str = "sklansky") -> Componente:
    """Sumador de prefijos: G_{i:-1} (el acarreo que llega al bit i+1) con celdas
    (G, P)∘(G', P') = (G + P·G', P·P') en log2(n+1) niveles; G_{-1} = Cin. ``sklansky``
    (el de Harris & Harris, fig. 5.7) o ``kogge-stone``."""
    n = _entero(n, "el número de bits", 1, 32)
    if estilo not in ("sklansky", "kogge-stone"):
        raise _bad("estilo: sklansky o kogge-stone")

    def f(r, a, b, cin):
        g = [cin] + [r.y(a[i], b[i]) for i in range(n)]      # índice 0 = posición −1
        p = [r.const(0)] + [r.ox(a[i], b[i]) for i in range(n)]
        G, P = list(g), list(p)
        nivel = 0
        while (1 << nivel) < n + 1:
            d = 1 << nivel
            NG, NP = list(G), list(P)
            for i in range(n + 1):
                if estilo == "kogge-stone":
                    j = i - d if i >= d else None
                else:
                    j = ((i >> (nivel + 1)) << (nivel + 1)) + d - 1 if (i >> nivel) & 1 else None
                if j is not None:
                    NG[i] = r.o(G[i], r.y(P[i], G[j]))
                    NP[i] = r.y(P[i], P[j])
            G, P = NG, NP
            nivel += 1
        return [r.ox(p[i + 1], G[i]) for i in range(n)], G[n]
    return _sumador("PREFIX", n, f, f"sumador de prefijos ({estilo}) de {n} bits",
                    estilo=estilo)


def _suma(r: _Red, x: list[str], y: list[str], cin: str | None = None) -> list[str]:
    """x + y (+ cin) sin perder el acarreo: max(len) + 1 bits."""
    w = max(len(x), len(y))
    cero = r.const(0)
    x = x + [cero] * (w - len(x))
    y = y + [cero] * (w - len(y))
    s, cs = _ripple(r, x, y, cin if cin is not None else cero)
    return s + [cs[-1]]


def multiplicador_booth(n: int) -> Componente:
    """Producto con signo (complemento a 2) n × n → 2n bits por el algoritmo de Booth de
    base 2, en matriz: la fila j mira (b_j, b_{j-1}) con b_{-1} = 0; 01 suma A·2^j, 10 la
    resta (A negado con extensión de signo y +1 como acarreo de entrada), 00 y 11 nada."""
    n = _entero(n, "el número de bits", 2, 8)
    r = _Red()
    a = r.entrada("A", n)
    b = r.entrada("B", n)
    w = 2 * n
    cero = r.const(0)
    acc = [cero] * w
    for j in range(n):
        bj, bp = b[j], (b[j - 1] if j else cero)
        mas = r.y(r.no(bj), bp)
        menos = r.y(bj, r.no(bp))
        fila = []
        for k in range(w):
            x = cero if k < j else a[min(k - j, n - 1)]       # A·2^j con extensión de signo
            fila.append(r.o(r.y(mas, x), r.y(menos, r.no(x))))
        acc = _suma(r, acc, fila, menos)[:w]
    r.salida("P", acc)
    return r.componente("BOOTH", {"n": n}, [("A", n), ("B", n)], [("P", w)],
                        f"multiplicador de Booth (base 2, con signo) de {n}×{n} bits")


def divisor(n: int) -> Componente:
    """División entera sin signo n / n bits por restauración, en matriz: en cada fila
    R ← 2R + a_i, se resta B (n+1 bits); si no hay préstamo, q_i = 1 y R toma la resta, si
    no se restaura. Con B = 0 da Q = 2^n − 1 y R = A (convenio declarado; el hardware no
    lo detecta)."""
    n = _entero(n, "el número de bits", 1, 9)
    r = _Red()
    a = r.entrada("A", n)
    b = r.entrada("B", n)
    cero = r.const(0)
    nb = [r.no(x) for x in b] + [r.const(1)]                # B negado en n+1 bits
    rr = [cero] * n
    q = [None] * n
    for i in range(n - 1, -1, -1):
        rs = [a[i]] + rr                                    # 2R + a_i, n+1 bits
        t, cs = _ripple(r, rs, nb, r.const(1))
        c = cs[-1]                                          # 1: sin préstamo (rs ≥ B)
        q[i] = c
        nc = r.no(c)
        # tras la fila i el resto es ≤ A >> i < 2^(n-i): los bits de arriba son 0
        rr = [r.o(r.y(c, t[k]), r.y(nc, rs[k])) if k < n - i else cero for k in range(n)]
    r.salida("Q", q)
    r.salida("R", rr)
    return r.componente("DIV", {"n": n}, [("A", n), ("B", n)], [("Q", n), ("R", n)],
                        f"divisor restaurador de {n} bits")


def binario_a_bcd(n: int) -> Componente:
    """Binario de n bits → BCD (una cifra de 4 bits por potencia de 10) por «doble
    rizo» (double dabble): antes de cada desplazamiento, cada cifra ≥ 5 suma 3."""
    n = _entero(n, "el número de bits", 1, 16)
    cifras = len(str((1 << n) - 1))
    r = _Red()
    x = r.entrada("B", n)
    cero = r.const(0)
    bcd = [cero] * (4 * cifras)
    for i in range(n - 1, -1, -1):
        nuevo = []
        for c in range(cifras):
            d = bcd[4 * c:4 * c + 4]
            ge5 = r.o(d[3], r.y(d[2], r.o(d[1], d[0])))
            s, _ = _ripple(r, d, [ge5, ge5, cero, cero], cero)
            nuevo += s
        bcd = [x[i]] + nuevo[:-1]
    r.salida("D", bcd)
    return r.componente("BIN2BCD", {"n": n}, [("B", n)], [("D", 4 * cifras)],
                        f"binario de {n} bits → BCD ({cifras} cifras)")


def bcd_a_binario(cifras: int) -> Componente:
    """BCD (cifras de 4 bits, la de menos peso abajo) → binario por Horner:
    acc ← 10·acc + d = 8·acc + 2·acc + d. Para cifras de 0 a 9; con otras, la salida es
    Σ d_i·10^i truncada a la anchura de salida."""
    cifras = _entero(cifras, "el número de cifras", 1, 4)
    w = (10 ** cifras - 1).bit_length()
    r = _Red()
    d = r.entrada("D", 4 * cifras)
    cero = r.const(0)
    acc = d[4 * (cifras - 1):]
    for c in range(cifras - 2, -1, -1):
        ocho = [cero] * 3 + acc
        dos = [cero] + acc
        acc = _suma(r, _suma(r, ocho, dos)[:w], d[4 * c:4 * c + 4])[:w]
    acc = (acc + [cero] * w)[:w]
    r.salida("B", acc)
    return r.componente("BCD2BIN", {"cifras": cifras}, [("D", 4 * cifras)], [("B", w)],
                        f"BCD de {cifras} cifra(s) → binario de {w} bits")


# --- programables (§9.4) ------------------------------------------------------------------

def _funciones(n: int, funciones) -> list[tuple[str, list[int], list[int]]]:
    out = []
    if not funciones:
        raise _bad("hace falta al menos una función")
    for f in funciones:
        if len(f) == 2:
            nombre, unos = f
            indif = []
        else:
            nombre, unos, indif = f
        if not isinstance(nombre, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,15}", nombre):
            raise _bad(f"nombre de salida no válido {nombre!r}")
        unos, indif = list(unos), list(indif)
        for m in (*unos, *indif):
            if isinstance(m, bool) or not isinstance(m, int) or not 0 <= m < 1 << n:
                raise _bad(f"mintérmino fuera de rango en {nombre}: {m!r}")
        if set(unos) & set(indif):
            raise _bad(f"{nombre}: un mintérmino no puede ser 1 e indiferente a la vez")
        out.append((nombre, sorted(set(unos)), sorted(set(indif))))
    if len({f[0] for f in out}) != len(out) or "X" in {f[0] for f in out}:
        raise _bad("nombres de salida repetidos o iguales a la entrada X")
    return out


def _producto(r: _Red, x: list[str], nx: list[str], imp, n: int) -> str:
    """Puerta AND de un implicante (índices de QM: el bit de más peso es X_{n-1})."""
    lits = []
    for pos in range(n):
        bitv = 1 << (n - 1 - pos)
        if imp.guiones & bitv:
            continue
        k = n - 1 - pos
        lits.append(x[k] if imp.valor & bitv else nx[k])
    return r.y(*lits) if lits else r.const(1)


def _validar_tabla(c: Componente, pin: str, esperado: dict[str, list[int | None]]) -> Componente:
    """Validación en la construcción (falla cerrado): simula la red en **todas** las
    entradas de ``pin`` (2^n, n ≤ 8) y la compara con la tabla pedida (``None`` =
    indiferente). Si algo no cuadra, la construcción falla en vez de devolver un circuito
    que no hace lo programado. No usa el algoritmo que construyó la red (QM o el
    decodificador): solo el simulador puerta a puerta y la tabla de los parámetros."""
    n = c.bits(pin).__len__()
    obt = evaluar_lote(c, [{pin: i} for i in range(1 << n)])
    for nombre, tabla in esperado.items():
        for i, (o, e) in enumerate(zip(obt, tabla, strict=True)):
            if e is not None and o[nombre] != e:
                raise _bad(f"autocomprobación: {c.tipo} da {o[nombre]} en {nombre} con "
                           f"{pin} = {i} y debería dar {e}; no se construye")
    return c


def _tabla_funcion(n: int, unos, indif) -> list[int | None]:
    u, x = set(unos), set(indif)
    return [1 if i in u else None if i in x else 0 for i in range(1 << n)]


def pla(n: int, funciones) -> Componente:
    """PLA de n entradas X (X0 el bit de menos peso): plano AND con los productos y plano
    OR programable. Se programa desde la función: ``funciones`` = [(nombre, unos[,
    indiferentes]), …] con los mintérminos de X; los productos salen de Quine-McCluskey
    multisalida (términos compartidos). ``programa`` guarda los dos planos."""
    from academic_core.domain.digital.boolean.qm import qm_multisalida

    n = _entero(n, "el número de entradas", 1, 6)
    fs = _funciones(n, funciones)
    nombres = tuple(f"X{k}" for k in range(n - 1, -1, -1))
    res = qm_multisalida(n, fs, nombres=nombres)
    productos = []
    plano_or = {}
    for nombre, terms in res.usados:
        idx = []
        for t in terms:
            if t not in productos:
                productos.append(t)
            idx.append(productos.index(t))
        plano_or[nombre] = sorted(idx)
    r = _Red()
    x = r.entrada("X", n)
    nx = [r.no(v) for v in x]
    filas = [_producto(r, x, nx, t, n) for t in productos]
    for nombre, *_ in fs:
        idx = plano_or.get(nombre, [])
        r.salida(nombre, [r.o(*[filas[i] for i in idx]) if idx else r.const(0)])
    programa = {"entradas": list(nombres), "productos": [t.patron for t in productos],
                "or": plano_or}
    c = r.componente("PLA", {"n": n, "funciones": [list(map(_lista, f)) for f in fs]},
                     [("X", n)], [(f[0], 1) for f in fs],
                     f"PLA de {n} entradas, {len(productos)} productos, {len(fs)} salidas",
                     programa)
    return _validar_tabla(c, "X", {f[0]: _tabla_funcion(n, f[1], f[2]) for f in fs})


def _lista(v):
    return v if isinstance(v, str) else list(v)


def pal(n: int, funciones, terminos: int = 4) -> Componente:
    """PAL: plano AND programable y plano OR **fijo**, ``terminos`` productos por salida
    sin compartir. Cada salida es su SOP mínima (Quine-McCluskey); si necesita más
    productos de los que tiene, no cabe (error)."""
    from academic_core.domain.digital.boolean.qm import quine_mccluskey

    n = _entero(n, "el número de entradas", 1, 8)
    terminos = _entero(terminos, "los productos por salida", 1, 16)
    fs = _funciones(n, funciones)
    nombres = tuple(f"X{k}" for k in range(n - 1, -1, -1))
    r = _Red()
    x = r.entrada("X", n)
    nx = [r.no(v) for v in x]
    plano = {}
    for nombre, unos, indif in fs:
        imps = list(quine_mccluskey(n, unos, indif, nombres=nombres).minima.implicantes) if unos else []
        if len(imps) > terminos:
            raise _bad(f"{nombre} necesita {len(imps)} productos y la PAL solo tiene {terminos} "
                       "por salida")
        plano[nombre] = [t.patron for t in imps]
        prods = [_producto(r, x, nx, t, n) for t in imps]
        r.salida(nombre, [r.o(*prods) if prods else r.const(0)])
    c = r.componente("PAL", {"n": n, "terminos": terminos,
                             "funciones": [list(map(_lista, f)) for f in fs]},
                     [("X", n)], [(f[0], 1) for f in fs],
                     f"PAL de {n} entradas, {terminos} productos por salida",
                     {"entradas": list(nombres), "productos": plano})
    return _validar_tabla(c, "X", {f[0]: _tabla_funcion(n, f[1], f[2]) for f in fs})


def rom(a: int, w: int, contenido) -> Componente:
    """ROM (o LUT) de 2^a palabras de w bits, combinacional: decodificador de la dirección
    A y, por cada bit de salida, una O de las líneas de las palabras que lo tienen a 1."""
    a = _entero(a, "los bits de dirección", 1, 8)
    w = _entero(w, "la anchura de palabra", 1, 16)
    contenido = list(contenido)
    if len(contenido) != 1 << a:
        raise _bad(f"el contenido tiene que tener {1 << a} palabras")
    for v in contenido:
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < 1 << w:
            raise _bad(f"palabra fuera de rango: {v!r} (de 0 a {(1 << w) - 1})")
    r = _Red()
    ad = r.entrada("A", a)
    na = [r.no(x) for x in ad]
    lineas = {}
    outs = []
    for j in range(w):
        unos = [i for i in range(1 << a) if (contenido[i] >> j) & 1]
        if not unos:
            outs.append(r.const(0))
            continue
        for i in unos:
            if i not in lineas:
                lineas[i] = r.y(*_minterm(r, ad, na, i))
        outs.append(r.o(*[lineas[i] for i in unos]))
    r.salida("D", outs)
    c = r.componente("ROM", {"a": a, "w": w, "contenido": contenido}, [("A", a)],
                     [("D", w)], f"ROM de {1 << a}×{w}", {"contenido": contenido})
    obt = evaluar_lote(c, [{"A": i} for i in range(1 << a)])
    malos = [i for i in range(1 << a) if obt[i]["D"] != contenido[i]]
    if malos:
        raise _bad(f"autocomprobación: la ROM da {obt[malos[0]]['D']} en la dirección "
                   f"{malos[0]} y debería dar {contenido[malos[0]]}; no se construye")
    return c


def rom_de_funciones(funciones: Mapping[str, str], entradas: Sequence[str]) -> Componente:
    """ROM que implementa varias funciones booleanas de las mismas entradas (H&H 5.51): las
    expresiones se leen con el analizador del laboratorio (``AB + BC̄D``, ``A'B'``…); la
    dirección es ``entradas`` leída como binario con la **primera de más peso** (0000 = todas
    a 0, como el decodificador de las figuras) y el bit j de cada palabra es la función j en
    el orden dado. Se construye con :func:`rom` (y su autocomprobación)."""
    from academic_core.domain.digital.boolean.expr import Var, evaluate, walk
    from academic_core.domain.digital.boolean.parse import parse_expr
    entradas = list(entradas)
    if not entradas or len(set(entradas)) != len(entradas):
        raise _bad("entradas: una lista de nombres distintos")
    if not funciones:
        raise _bad("hace falta al menos una función")
    exprs = []
    for nombre, texto in funciones.items():
        try:
            e = parse_expr(texto)
        except Exception as err:                 # el analizador da su propio mensaje
            raise _bad(f"{nombre}: {err}") from err
        sobran = sorted({v.name for v in walk(e) if isinstance(v, Var)} - set(entradas))
        if sobran:
            raise _bad(f"{nombre}: variables que no son entradas: {', '.join(sobran)}")
        exprs.append(e)
    a = len(entradas)
    contenido = []
    for i in range(1 << a):
        env = {x: (i >> (a - 1 - k)) & 1 for k, x in enumerate(entradas)}
        try:
            contenido.append(sum(evaluate(e, env) << j for j, e in enumerate(exprs)))
        except Exception as err:
            raise _bad(f"no se puede evaluar: {err}") from err
    return rom(a, len(exprs), contenido)


def tamano_rom(c: Componente) -> tuple[int, int]:
    """Tamaño de la ROM que implementaría el componente combinacional ``c`` guardando su tabla
    de verdad entera (H&H 5.53): (2^bits de entrada palabras, bits de salida)."""
    if c.biestables:
        raise _bad("un componente con biestables no es una tabla de verdad")
    return 1 << sum(p.anchura for p in c.entradas), sum(p.anchura for p in c.salidas)


def lut(k: int, tabla) -> Componente:
    """LUT de k entradas: una ROM de 2^k × 1 (``tabla[i]`` = salida con la entrada i)."""
    c = rom(k, 1, tabla)
    c.tipo = "LUT"
    c.parametros = {"k": k, "tabla": list(tabla)}
    c.descripcion = f"LUT de {k} entradas"
    return c


# --- con biestables (§9.4) ----------------------------------------------------------------

def celda_logica(tabla, registrada: bool = True) -> Componente:
    """Celda «FPGA-lite»: LUT de 4 entradas I y, si ``registrada``, un biestable D a la
    salida (Y es la salida del biestable; si no, la de la LUT)."""
    tabla = list(tabla)
    if len(tabla) != 16 or any(v not in (0, 1) or isinstance(v, bool) for v in tabla):
        raise _bad("la tabla de la LUT4 son 16 bits (0 o 1)")
    if not isinstance(registrada, bool):
        raise _bad("registrada: sí o no")
    r = _Red()
    i = r.entrada("I", 4)
    ni = [r.no(x) for x in i]
    unos = [m for m in range(16) if tabla[m]]
    f = r.o(*[r.y(*_minterm(r, i, ni, m)) for m in unos]) if unos else r.const(0)
    ent = [("I", 4)]
    if registrada:
        clk = r.entrada("CLK", 1)[0]
        q = r.biestable(clk)
        r.d(q, f)
        f = q
        ent.append(("CLK", 1))
    r.salida("Y", [f])
    c = r.componente("CELL", {"tabla": tabla, "registrada": registrada}, ent, [("Y", 1)],
                     "celda lógica LUT4" + (" + biestable" if registrada else ""),
                     {"contenido": tabla})
    # autocomprobación (falla cerrado): con biestable, la salida tras el flanco del paso k
    # es tabla[I del paso k]; sin él, tabla[I] al momento
    pasos = [{"I": i} for i in range(16)]
    if registrada:
        obt = [o["Y"] for o in simular_ciclos(c, [*pasos, {"I": 0}])[0][1:]]
    else:
        obt = [o["Y"] for o in evaluar_lote(c, pasos)]
    if obt != tabla:
        raise _bad("autocomprobación: la celda no da su tabla; no se construye")
    return c


def _palabras(r: _Red, nw: int, w: int, clk: str, escribe: list[str], din: list[str]):
    """nw palabras de w biestables; la palabra i carga DIN cuando escribe[i] = 1."""
    mem = []
    for i in range(nw):
        fila = [r.biestable(clk) for _ in range(w)]
        ne = r.no(escribe[i])
        for j, q in enumerate(fila):
            r.d(q, r.o(r.y(escribe[i], din[j]), r.y(ne, q)))
        mem.append(fila)
    return mem


def _lee(r: _Red, mem, sel: list[str], nsel: list[str], w: int) -> list[str]:
    lineas = [r.y(*_minterm(r, sel, nsel, i)) for i in range(len(mem))]
    return [r.o(*[r.y(lineas[i], mem[i][j]) for i in range(len(mem))]) for j in range(w)]


def ram(a: int, w: int) -> Componente:
    """RAM síncrona de 2^a × w: en el flanco de subida de CLK, si WE = 1, la palabra A toma
    DIN. Lectura asíncrona: DOUT = palabra A. Todas empiezan a 0."""
    a = _entero(a, "los bits de dirección", 1, 4)
    w = _entero(w, "la anchura de palabra", 1, 8)
    r = _Red()
    ad = r.entrada("A", a)
    din = r.entrada("DIN", w)
    we = r.entrada("WE", 1)[0]
    clk = r.entrada("CLK", 1)[0]
    na = [r.no(x) for x in ad]
    escribe = [r.y(we, *_minterm(r, ad, na, i)) for i in range(1 << a)]
    mem = _palabras(r, 1 << a, w, clk, escribe, din)
    r.salida("DOUT", _lee(r, mem, ad, na, w))
    return r.componente("RAM", {"a": a, "w": w}, [("A", a), ("DIN", w), ("WE", 1), ("CLK", 1)],
                        [("DOUT", w)], f"RAM de {1 << a}×{w}", {"memoria": mem})


def banco_registros(a: int, w: int, cero: bool = False) -> Componente:
    """Banco de 2^a registros de w bits con dos puertos de lectura (RA1 → RD1, RA2 → RD2,
    asíncronos) y uno de escritura (WA, WD, WE, en el flanco de subida de CLK). Con
    ``cero``, el registro 0 vale siempre 0 (como en MIPS y RISC-V)."""
    a = _entero(a, "los bits de dirección", 1, 4)
    w = _entero(w, "la anchura", 1, 8)
    if not isinstance(cero, bool):
        raise _bad("cero: sí o no")
    r = _Red()
    ra1, ra2, wa = r.entrada("RA1", a), r.entrada("RA2", a), r.entrada("WA", a)
    wd = r.entrada("WD", w)
    we = r.entrada("WE", 1)[0]
    clk = r.entrada("CLK", 1)[0]
    nwa = [r.no(x) for x in wa]
    escribe = [r.y(we, *_minterm(r, wa, nwa, i)) for i in range(1 << a)]
    mem = _palabras(r, 1 << a, w, clk, escribe, wd)
    if cero:
        mem[0] = [r.const(0)] * w
    for nombre, ra in (("RD1", ra1), ("RD2", ra2)):
        r.salida(nombre, _lee(r, mem, ra, [r.no(x) for x in ra], w))
    return r.componente("REGFILE", {"a": a, "w": w, "cero": cero},
                        [("RA1", a), ("RA2", a), ("WA", a), ("WD", w), ("WE", 1), ("CLK", 1)],
                        [("RD1", w), ("RD2", w)],
                        f"banco de {1 << a} registros de {w} bits",
                        {"memoria": [None if cero and i == 0 else fila for i, fila in enumerate(mem)]})


# --- 7 segmentos (§9.5) --------------------------------------------------------------------

#: Segmentos encendidos por cifra (a arriba, b arriba derecha, c abajo derecha, d abajo,
#: e abajo izquierda, f arriba izquierda, g centro). Convenio: el 6 lleva a, el 7 no lleva f,
#: el 9 lleva d; b y d en minúscula para no confundirlas con 8 y 0.
SEGMENTOS = {0: "abcdef", 1: "bc", 2: "abdeg", 3: "abcdg", 4: "bcfg", 5: "acdfg", 6: "acdefg",
             7: "abc", 8: "abcdefg", 9: "abcdfg", 10: "abcefg", 11: "cdefg", 12: "adef",
             13: "bcdeg", 14: "adefg", 15: "aefg"}


def siete_segmentos(modo: str = "bcd", activo: str = "alto") -> Componente:
    """Decodificador de 4 bits (D3 el de más peso) a los segmentos a … g. ``bcd``: 10–15
    apagado; ``hex``: A, b, C, d, E, F. ``activo`` = ``bajo`` invierte (0 enciende, como la
    placa DE2). Cada segmento es su SOP mínima (Quine-McCluskey del laboratorio)."""
    from academic_core.domain.digital.boolean.qm import quine_mccluskey

    if modo not in ("bcd", "hex"):
        raise _bad("modo: bcd o hex")
    if activo not in ("alto", "bajo"):
        raise _bad("activo: alto o bajo")
    r = _Red()
    d = r.entrada("D", 4)
    nd = [r.no(x) for x in d]
    cifras = range(16) if modo == "hex" else range(10)
    outs = []
    for seg in "abcdefg":
        on = [v for v in cifras if seg in SEGMENTOS[v]]
        if activo == "bajo":
            on = [v for v in range(16) if v not in on]
        if not on:
            outs.append(r.const(0))
            continue
        if len(on) == 16:
            outs.append(r.const(1))
            continue
        sol = quine_mccluskey(4, on).minima                 # índices: D3 el de más peso
        prods = []
        for imp in sol.implicantes:
            lits = []
            for pos in range(4):                            # pos 0 = D3
                bitv = 1 << (3 - pos)
                if imp.guiones & bitv:
                    continue
                k = 3 - pos
                lits.append(d[k] if imp.valor & bitv else nd[k])
            prods.append(r.y(*lits) if lits else r.const(1))
        outs.append(r.o(*prods))
    for seg, o in zip("abcdefg", outs, strict=True):
        r.salida(seg, [o])
    return r.componente("SEG7", {"modo": modo, "activo": activo}, [("D", 4)],
                        [(s, 1) for s in "abcdefg"],
                        f"decodificador a 7 segmentos ({modo}, activo a nivel {activo})")


# --- simulación ------------------------------------------------------------------------------

def _orden(c: Componente) -> list[tuple[str, str, list[str]]]:
    if c._orden:
        return c._orden
    src: dict[tuple[str, int], str] = {(d, p): s for s, d, p in c.wires}
    pendientes = {eid: e for eid, e in c.elements.items() if e["type"] in (*GATES, "OUTPUT")}
    hecho = {eid for eid, e in c.elements.items() if e["type"] not in (*GATES, "OUTPUT")}
    orden = []
    while pendientes:
        avance = False
        for eid in list(pendientes):
            e = pendientes[eid]
            n = 1 if e["type"] in ("NOT", "OUTPUT") else e["n"]
            ins = [src[(eid, p)] for p in range(n)]
            if all(i in hecho for i in ins):
                orden.append((eid, e["type"], ins))
                hecho.add(eid)
                del pendientes[eid]
                avance = True
        if not avance:
            raise _bad("la red tiene un bucle")
    c._orden = orden
    return orden


def _cargar(c: Componente, vectores: Sequence[Mapping[str, int]], omitir=()) -> dict[str, int]:
    val: dict[str, int] = {}
    for pin in c.entradas:
        if pin.nombre in omitir:
            continue
        ids = c.bits(pin.nombre)
        masks = [0] * len(ids)
        for j, v in enumerate(vectores):
            if pin.nombre not in v:
                raise _bad(f"falta la entrada {pin.nombre}")
            x = v[pin.nombre]
            if isinstance(x, bool) or not isinstance(x, int) or not 0 <= x < 1 << pin.anchura:
                raise _bad(f"{pin.nombre} tiene que ser un entero de 0 a {(1 << pin.anchura) - 1}")
            for k in range(len(ids)):
                if (x >> k) & 1:
                    masks[k] |= 1 << j
        val.update(zip(ids, masks, strict=True))
    return val


def _propagar(c: Componente, val: dict[str, int], full: int) -> None:
    for eid, e in c.elements.items():
        if e["type"] in ("CONST0", "CONST1"):
            val[eid] = full if e["type"] == "CONST1" else 0
    for eid, t, ins in _orden(c):
        xs = [val[i] for i in ins]
        if t == "OUTPUT":
            r = xs[0]
        elif t == "NOT":
            r = full ^ xs[0]
        elif t in ("AND", "NAND"):
            r = full
            for x in xs:
                r &= x
        elif t in ("OR", "NOR"):
            r = 0
            for x in xs:
                r |= x
        else:
            r = 0
            for x in xs:
                r ^= x
        if t in ("NAND", "NOR", "XNOR"):
            r ^= full
        val[eid] = r


def _salidas(c: Componente, val: dict[str, int], m: int) -> list[dict[str, int]]:
    out = []
    for j in range(m):
        fila = {}
        for pin in c.salidas:
            fila[pin.nombre] = sum(((val[i] >> j) & 1) << k for k, i in enumerate(c.bits(pin.nombre)))
        out.append(fila)
    return out


def evaluar_lote(c: Componente, vectores: Sequence[Mapping[str, int]]) -> list[dict[str, int]]:
    """Valor de cada pin de salida (entero sin signo, bit k = bit k del pin) para cada
    vector de entradas (pin → entero). Simula las puertas, nada más. Solo combinacionales
    (con biestables, :func:`simular_ciclos`)."""
    if c.biestables:
        raise _bad("el componente tiene biestables: simúlalo por ciclos (simular_ciclos)")
    m = len(vectores)
    val = _cargar(c, vectores)
    _propagar(c, val, (1 << m) - 1)
    return _salidas(c, val, m)


def simular_ciclos(c: Componente, pasos: Sequence[Mapping[str, int]],
                   estado: Mapping[str, int] | None = None) -> tuple[list[dict[str, int]], dict[str, int]]:
    """Simulación síncrona ciclo a ciclo de un componente con biestables D (todos con el
    mismo reloj CLK, flanco de subida). En cada paso: con las entradas del paso (sin CLK) y
    el estado actual se calculan las salidas (lo que se ve **antes** del flanco); después,
    en el flanco, cada biestable toma su D. Devuelve las salidas de cada paso y el estado
    final (biestable → 0/1). El estado inicial es el ``inicial`` de cada biestable (0)."""
    ffs = c.biestables
    est = {q: int(c.elements[q].get("inicial", 0)) for q in ffs}
    if estado is not None:
        for q, v in estado.items():
            if q not in est or v not in (0, 1):
                raise _bad(f"estado no válido para {q!r}")
            est[q] = v
    src = {(d, p): s for s, d, p in c.wires}
    out = []
    for paso in pasos:
        val = _cargar(c, [paso], omitir=("CLK",))
        if "CLK" in {p.nombre for p in c.entradas}:
            val["CLK"] = 0
        val.update(est)
        _propagar(c, val, 1)
        out += _salidas(c, val, 1)
        est = {q: val[src[(q, 0)]] for q in ffs}
    return out, est


def evaluar(c: Componente, **entradas: int) -> dict[str, int]:
    faltan = {p.nombre for p in c.entradas} - set(entradas)
    if faltan:
        raise _bad(f"faltan entradas: {', '.join(sorted(faltan))}")
    return evaluar_lote(c, [entradas])[0]


def extension(n: int, m: int, signo: bool = True) -> Componente:
    """Extensión de n a m bits (m > n): ``signo`` copia el bit de más peso de A en los bits
    altos (C2); si no, ceros. Solo cables y, sin signo, la constante 0."""
    n = _entero(n, "los bits de entrada", 1, 31)
    m = _entero(m, "los bits de salida", 2, 32)
    if m <= n:
        raise _bad("la salida tiene que ser más ancha que la entrada")
    if not isinstance(signo, bool):
        raise _bad("signo: sí o no")
    r = _Red()
    a = r.entrada("A", n)
    alto = a[-1] if signo else r.const(0)
    r.salida("Y", a + [alto] * (m - n))
    return r.componente("SEXT", {"n": n, "m": m, "signo": signo}, [("A", n)], [("Y", m)],
                        f"extensión {'con signo' if signo else 'con ceros'} de {n} a {m} bits")


def registro_scan(n: int) -> Componente:
    """Registro de exploración (scan) de n bits: en el flanco de subida de CLK, con TEST = 1
    carga D; con TEST = 0 desplaza hacia arriba (Q0 ← SIN, Qk ← Qk−1). SOUT = Q_{n−1}."""
    n = _entero(n, "el número de bits", 1, 16)
    r = _Red()
    d = r.entrada("D", n)
    test = r.entrada("TEST", 1)[0]
    sin = r.entrada("SIN", 1)[0]
    clk = r.entrada("CLK", 1)[0]
    nt = r.no(test)
    q = [r.biestable(clk) for _ in range(n)]
    for k in range(n):
        serie = sin if k == 0 else q[k - 1]
        r.d(q[k], r.o(r.y(test, d[k]), r.y(nt, serie)))
    r.salida("Q", q)
    r.salida("SOUT", [q[-1]])
    return r.componente("SCAN", {"n": n}, [("D", n), ("TEST", 1), ("SIN", 1), ("CLK", 1)],
                        [("Q", n), ("SOUT", 1)], f"registro de exploración de {n} bits")


def contador(n: int) -> Componente:
    """Contador ascendente/descendente de n bits: en el flanco de subida de CLK, con
    RESET = 1 pasa a 0 (síncrono); si no, Q ← Q + 1 con UP = 1 y Q ← Q − 1 con UP = 0
    (módulo 2^n). Hecho con un sumador de rizado que suma 0…01 o 1…11."""
    n = _entero(n, "el número de bits", 1, 32)
    r = _Red()
    up = r.entrada("UP", 1)[0]
    reset = r.entrada("RESET", 1)[0]
    clk = r.entrada("CLK", 1)[0]
    q = [r.biestable(clk) for _ in range(n)]
    nup = r.no(up)
    sumando = [r.const(1)] + [nup] * (n - 1)
    s, _c = _ripple(r, q, sumando, r.const(0))
    nres = r.no(reset)
    for k in range(n):
        r.d(q[k], r.y(nres, s[k]))
    r.salida("Q", q)
    return r.componente("COUNT", {"n": n}, [("UP", 1), ("RESET", 1), ("CLK", 1)], [("Q", n)],
                        f"contador ascendente/descendente de {n} bits")


def contador_carga(n: int, paso: int = 1) -> Componente:
    """Contador de n bits con paso y carga (como un contador de programa): en el flanco de
    subida de CLK, RESET = 1 lo pone a 0 (síncrono); si no, con CARGA = 1 toma D y con
    CARGA = 0 suma ``paso`` (módulo 2^n; 1 ≤ paso ≤ min(15, 2^n − 1))."""
    n = _entero(n, "el número de bits", 1, 32)
    paso = _entero(paso, "el paso", 1, min(15, (1 << n) - 1))
    r = _Red()
    d = r.entrada("D", n)
    carga = r.entrada("CARGA", 1)[0]
    reset = r.entrada("RESET", 1)[0]
    clk = r.entrada("CLK", 1)[0]
    q = [r.biestable(clk) for _ in range(n)]
    s, _c = _ripple(r, q, [r.const(paso >> k & 1) for k in range(n)], r.const(0))
    ncarga, nres = r.no(carga), r.no(reset)
    for k in range(n):
        r.d(q[k], r.y(nres, r.o(r.y(carga, d[k]), r.y(ncarga, s[k]))))
    r.salida("Q", q)
    return r.componente("COUNTLD", {"n": n, "paso": paso},
                        [("D", n), ("CARGA", 1), ("RESET", 1), ("CLK", 1)], [("Q", n)],
                        f"contador de {n} bits con paso {paso} y carga")


CATALOGO = {
    "MUX": multiplexor, "DEMUX": demultiplexor, "DEC": decodificador, "ENC": codificador,
    "PRIO": prioridad, "CMP": comparador, "PARGEN": generador_paridad,
    "PARCHK": detector_paridad, "BIN2GRAY": binario_a_gray, "GRAY2BIN": gray_a_binario,
    "SHIFT": desplazador, "BCD2XS3": bcd_a_exceso3, "HA": semisumador, "FA": sumador_completo,
    "RCA": sumador_rizado, "CLA": sumador_cla, "CSEL": sumador_seleccion,
    "ADDSUB": sumador_restador, "MUL": multiplicador, "ALU": alu, "SEG7": siete_segmentos,
    "PREFIX": sumador_prefijo, "BOOTH": multiplicador_booth, "DIV": divisor,
    "BIN2BCD": binario_a_bcd, "BCD2BIN": bcd_a_binario, "PLA": pla, "PAL": pal, "ROM": rom,
    "LUT": lut, "CELL": celda_logica, "RAM": ram, "REGFILE": banco_registros,
    "SEXT": extension, "SCAN": registro_scan, "COUNT": contador, "COUNTLD": contador_carga,
}

#: Parámetros de ejemplo de cada tipo (JSON): el editor los propone al colocar un componente.
PLANTILLAS: dict[str, dict] = {
    "MUX": {"k": 2}, "DEMUX": {"k": 2}, "DEC": {"k": 2, "habilitacion": True},
    "ENC": {"k": 2}, "PRIO": {"k": 2}, "CMP": {"n": 4, "signo": False},
    "PARGEN": {"n": 4, "tipo": "par"}, "PARCHK": {"n": 4, "tipo": "par"},
    "BIN2GRAY": {"n": 4}, "GRAY2BIN": {"n": 4},
    "SHIFT": {"k": 3, "modo": "rotar", "sentido": "izquierda"}, "BCD2XS3": {"cifras": 1},
    "HA": {}, "FA": {}, "RCA": {"n": 4}, "CLA": {"n": 8, "bloque": 4, "niveles": 1},
    "CSEL": {"n": 8, "bloque": 4}, "ADDSUB": {"n": 4}, "MUL": {"n": 4},
    "ALU": {"n": 4, "slt": "con_signo"}, "SEG7": {"modo": "bcd", "activo": "alto"},
    "PREFIX": {"n": 8, "estilo": "sklansky"}, "BOOTH": {"n": 4}, "DIV": {"n": 4},
    "BIN2BCD": {"n": 8}, "BCD2BIN": {"cifras": 2},
    "PLA": {"n": 3, "funciones": [["F", [1, 2, 4, 7]], ["G", [3, 5, 6, 7]]]},
    "PAL": {"n": 3, "funciones": [["F", [1, 2, 4, 7]]], "terminos": 4},
    "ROM": {"a": 2, "w": 4, "contenido": [1, 2, 4, 8]}, "LUT": {"k": 2, "tabla": [0, 1, 1, 0]},
    "CELL": {"tabla": [0] * 15 + [1], "registrada": True}, "RAM": {"a": 2, "w": 4},
    "REGFILE": {"a": 2, "w": 4, "cero": False}, "SEXT": {"n": 4, "m": 8, "signo": True},
    "SCAN": {"n": 4}, "COUNT": {"n": 4}, "COUNTLD": {"n": 8, "paso": 4},
}


def dividir_fijo(dividendo: str, divisor_: str) -> tuple[str, str]:
    """División sin signo en **coma fija** con el divisor de puertas (:func:`divisor`), como
    se hace a mano: los operandos en binario con punto (``"111001.000"``, ``"1100"``). Si el
    divisor tiene f_v cifras fraccionarias y el dividendo f_d ≥ f_v, el cociente entero de
    las dos ristras sin punto lleva f_d − f_v cifras fraccionarias (si f_d < f_v, se añaden
    ceros al dividendo). Devuelve (cociente, resto) en binario con punto; el resto lleva las
    cifras fraccionarias del dividendo. Hasta 9 bits por operando."""
    def leer(x: str, que: str) -> tuple[int, int, int]:
        if not isinstance(x, str) or not re.fullmatch(r"[01]+(\.[01]*)?", x.strip()):
            raise _bad(f"{que}: binario con punto opcional, p. ej. 101.01")
        ent, _, fr = x.strip().partition(".")
        cifras = ent + fr
        return int(cifras, 2), len(cifras), len(fr)
    d, nd, fd = leer(dividendo, "el dividendo")
    v, nv, fv = leer(divisor_, "el divisor")
    if fd < fv:
        d, nd, fd = d << (fv - fd), nd + fv - fd, fv
    if v == 0:
        raise _bad("división por cero")
    n = max(nd, nv)
    if n > 9:
        raise _bad("hasta 9 bits por operando")
    o = evaluar(divisor(n), A=d, B=v)
    fq = fd - fv

    def texto(x: int, frac: int) -> str:
        b = format(x, f"0{frac + 1}b")
        return b[:len(b) - frac] + ("." + b[len(b) - frac:] if frac else "")
    return texto(o["Q"], fq), texto(o["R"], fd)


def ayuda(tipo: str) -> str:
    """Ayuda de un tipo del catálogo para el editor: qué hace (la documentación del
    constructor), sus parámetros con los de ejemplo y los pines del ejemplo."""
    if tipo not in CATALOGO:
        raise _bad(f"componente desconocido {tipo!r}")
    import inspect
    f = CATALOGO[tipo]
    doc = " ".join((f.__doc__ or "").split())
    c = f(**PLANTILLAS[tipo])
    pines = lambda ps: ", ".join(f"{p.nombre}[{p.anchura}]" for p in ps)
    return (f"{tipo} — {doc}\nParámetros: {inspect.signature(f)}\n"
            f"Ejemplo {PLANTILLAS[tipo]}: entradas {pines(c.entradas)}; "
            f"salidas {pines(c.salidas)}; {c.num_puertas} puertas, "
            f"{len(c.biestables)} biestables.")
