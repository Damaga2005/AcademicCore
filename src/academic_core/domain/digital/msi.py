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


class _Red:
    """Construye la red plana; las puertas se llaman g0, g1, …"""

    def __init__(self) -> None:
        self.el: dict[str, dict] = {}
        self.wires: list[tuple[str, str, int]] = []
        self._k = 0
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

    def componente(self, tipo, parametros, entradas, salidas, descripcion="") -> Componente:
        self._podar()
        return Componente(tipo, dict(parametros), tuple(Pin(*p) for p in entradas),
                          tuple(Pin(*p) for p in salidas), self.el, self.wires, descripcion)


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


def comparador(n: int) -> Componente:
    """Magnitud sin signo de n bits: MAY = A > B, IG = A = B, MEN = A < B."""
    n = _entero(n, "el número de bits", 1, 16)
    r = _Red()
    a = r.entrada("A", n)
    b = r.entrada("B", n)
    eq = [r.puerta("XNOR", a[i], b[i]) for i in range(n)]
    nb = [r.no(x) for x in b]
    na = [r.no(x) for x in a]
    # A > B si en el bit más alto en que difieren, A = 1: a_i·b_i'·(iguales por encima)
    may = r.o(*[r.y(a[i], nb[i], *eq[i + 1:]) for i in range(n)])
    men = r.o(*[r.y(na[i], b[i], *eq[i + 1:]) for i in range(n)])
    r.salida("MAY", [may])
    r.salida("IG", [r.y(*eq)])
    r.salida("MEN", [men])
    return r.componente("CMP", {"n": n}, [("A", n), ("B", n)],
                        [("MAY", 1), ("IG", 1), ("MEN", 1)], f"comparador de {n} bits")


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
    S posiciones. ``rotar``: lo que sale entra por el otro lado; ``logico``: entran ceros."""
    k = _entero(k, "el número de bits de desplazamiento", 1, 5)
    if modo not in ("rotar", "logico"):
        raise _bad("modo: rotar o logico")
    if sentido not in ("izquierda", "derecha"):
        raise _bad("sentido: izquierda o derecha")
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
                otro = v[j % n] if modo == "rotar" else cero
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
    r = _Red()
    a, b = r.entrada("A", 1)[0], r.entrada("B", 1)[0]
    r.salida("S", [r.ox(a, b)])
    r.salida("C", [r.y(a, b)])
    return r.componente("HA", {}, [("A", 1), ("B", 1)], [("S", 1), ("C", 1)], "semisumador")


def sumador_completo() -> Componente:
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


def sumador_cla(n: int, bloque: int = 4) -> Componente:
    """Anticipación de acarreo: g_i = a_i·b_i (generar), p_i = a_i ⊕ b_i (propagar),
    s_i = p_i ⊕ c_i. Dentro de cada bloque de ``bloque`` bits los acarreos salen de g, p y
    el acarreo de entrada del bloque (dos niveles); entre bloques, en cadena."""
    n = _entero(n, "el número de bits", 1, 32)
    bloque = _entero(bloque, "el tamaño de bloque", 1, 7)

    def f(r, a, b, cin):
        g = [r.y(a[i], b[i]) for i in range(n)]
        p = [r.ox(a[i], b[i]) for i in range(n)]
        s, c = [], cin
        for i0 in range(0, n, bloque):
            cs = _lookahead(r, g[i0:i0 + bloque], p[i0:i0 + bloque], c)
            entra = [c] + cs[:-1]
            s += [r.ox(p[i0 + j], entra[j]) for j in range(len(cs))]
            c = cs[-1]
        return s, c
    return _sumador("CLA", n, f, f"sumador con anticipación de acarreo de {n} bits "
                    f"(bloques de {bloque})", bloque=bloque)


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


def evaluar_lote(c: Componente, vectores: Sequence[Mapping[str, int]]) -> list[dict[str, int]]:
    """Valor de cada pin de salida (entero sin signo, bit k = bit k del pin) para cada
    vector de entradas (pin → entero). Simula las puertas, nada más."""
    m = len(vectores)
    full = (1 << m) - 1
    val: dict[str, int] = {}
    for pin in c.entradas:
        ids = c.bits(pin.nombre)
        for k, i in enumerate(ids):
            mask = 0
            for j, v in enumerate(vectores):
                x = v[pin.nombre]
                if isinstance(x, bool) or not isinstance(x, int) or not 0 <= x < 1 << pin.anchura:
                    raise _bad(f"{pin.nombre} tiene que ser un entero de 0 a {(1 << pin.anchura) - 1}")
                if (x >> k) & 1:
                    mask |= 1 << j
            val[i] = mask
    for eid, e in c.elements.items():
        if e["type"] in ("CONST0", "CONST1"):
            val[eid] = full if e["type"] == "CONST1" else 0
    for eid, t, ins in _orden(c):
        xs = [val[i] for i in ins]
        if t in ("OUTPUT",):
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
    out = []
    for j in range(m):
        fila = {}
        for pin in c.salidas:
            fila[pin.nombre] = sum(((val[i] >> j) & 1) << k for k, i in enumerate(c.bits(pin.nombre)))
        out.append(fila)
    return out


def evaluar(c: Componente, **entradas: int) -> dict[str, int]:
    faltan = {p.nombre for p in c.entradas} - set(entradas)
    if faltan:
        raise _bad(f"faltan entradas: {', '.join(sorted(faltan))}")
    return evaluar_lote(c, [entradas])[0]


CATALOGO = {
    "MUX": multiplexor, "DEMUX": demultiplexor, "DEC": decodificador, "ENC": codificador,
    "PRIO": prioridad, "CMP": comparador, "PARGEN": generador_paridad,
    "PARCHK": detector_paridad, "BIN2GRAY": binario_a_gray, "GRAY2BIN": gray_a_binario,
    "SHIFT": desplazador, "BCD2XS3": bcd_a_exceso3, "HA": semisumador, "FA": sumador_completo,
    "RCA": sumador_rizado, "CLA": sumador_cla, "CSEL": sumador_seleccion,
    "ADDSUB": sumador_restador, "MUL": multiplicador, "ALU": alu, "SEG7": siete_segmentos,
}
