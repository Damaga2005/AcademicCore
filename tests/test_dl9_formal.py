# SPDX-License-Identifier: MIT
"""DL-9: verificación formal de **todas** las instancias que admite la biblioteca MSI.

Los parámetros de cada componente están acotados (p. ej. sumadores de 1 a 32 bits, bloques
de 1 a 7 o de 1 a 16, ALU de 2 a 32 bits). Esta prueba recorre el producto entero de esos
rangos y, para cada instancia, demuestra que la red de puertas calcula su especificación:

- **BDD** (el gestor ROBDD de DL-4, ``boolean.bdd``): se construye el BDD de cada salida a
  partir de las puertas y el de la especificación, escrita aquí a nivel de palabra con una
  pequeña biblioteca de vectores de bits sobre BDD (suma por la definición del acarreo,
  comparación de menos a más peso, producto por desplazamientos y sumas, selección por
  enumeración de valores). Dos funciones son iguales si y solo si tienen el mismo nodo. Si
  un BDD pasa del tope de nodos, la prueba **falla** (no se da por buena).
- **Relaciones** donde la especificación natural es una ecuación: el divisor cumple
  A = Q·B + R con R < B (y el convenio de B = 0); el conversor Gray → binario cumple que
  codificar su salida devuelve la entrada; el sumador/restador cumple S + B = A al restar.
- **Enumeración exhaustiva** (simulación de la red en todos los vectores) donde la entrada
  tiene ≤ 16 bits, que también es una demostración en un dominio finito.
- Los componentes con biestables (RAM, banco de registros) se demuestran por su función de
  **siguiente estado y de salida** con el estado como variables del BDD: con el mismo
  estado inicial, la misma función de siguiente estado y la misma de salida, el
  comportamiento es el mismo para cualquier secuencia de entradas (inducción sobre los
  ciclos, con la semántica de ``simular_ciclos``).

Lo que **no** cubre: los componentes cuya entrada de construcción es una función o un
contenido arbitrario (PLA, PAL, ROM, LUT, celda LUT4+FF) solo se demuestran para todas las
funciones/contenidos en los tamaños pequeños que se enumeran abajo; en los demás, muestras.
La biblioteca de vectores de bits de la prueba es a su vez código: se contrasta con enteros
de Python en todas las anchuras de 1 a 4 (``test_la_biblioteca_de_la_prueba``).
"""

from __future__ import annotations

import itertools
import random

import pytest

from academic_core.domain.digital import msi as M
from academic_core.domain.digital.boolean.bdd import BDD, CERO, UNO

TOPE = 2_000_000

# --- vectores de bits sobre BDD (especificación) ---------------------------------------------


class V:
    """Operaciones de palabra sobre listas de nodos (bit 0 = el de menos peso)."""

    def __init__(self, m: BDD):
        self.m = m

    def const(self, v, w):
        return [UNO if (v >> i) & 1 else CERO for i in range(w)]

    def no(self, x):
        return [self.m.no(b) for b in x]

    def suma(self, x, y, c=CERO):
        """Suma por la definición: s_i = x_i ⊕ y_i ⊕ c_i, c_{i+1} = mayoría."""
        m = self.m
        s = []
        for a, b in zip(x, y, strict=True):
            s.append(m.xor(m.xor(a, b), c))
            c = m.o(m.o(m.y(a, b), m.y(a, c)), m.y(b, c))
        return s, c

    def resta(self, x, y):
        """x − y módulo 2^n (y su «sin préstamo»: x ≥ y)."""
        s, c = self.suma(x, self.no(y), UNO)
        return s, c

    def igual(self, x, y):
        r = UNO
        for a, b in zip(x, y, strict=True):
            r = self.m.y(r, self.m.no(self.m.xor(a, b)))
        return r

    def menor(self, x, y):
        """x < y sin signo, de menos a más peso: decide el bit más alto en que difieren."""
        m = self.m
        lt = CERO
        for a, b in zip(x, y, strict=True):
            dif = m.xor(a, b)
            lt = m.ite(dif, b, lt)
        return lt

    def menor_con_signo(self, x, y):
        """x < y en complemento a 2: signo de x − y corregido por el desbordamiento."""
        m = self.m
        d, _ = self.resta(x, y)
        v = m.y(m.xor(x[-1], y[-1]), m.xor(d[-1], x[-1]))
        return m.xor(d[-1], v)

    def es(self, x, valor):
        return self.igual(x, self.const(valor, len(x)))

    def elige(self, sel, opciones):
        """Palabra opciones[sel] (por enumeración de los valores de sel)."""
        m = self.m
        w = len(opciones[0])
        out = [CERO] * w
        for i, op in enumerate(opciones):
            g = self.es(sel, i)
            out = [m.o(o, m.y(g, b)) for o, b in zip(out, op, strict=True)]
        return out

    def producto(self, x, y, w):
        acc = self.const(0, w)
        for j, b in enumerate(y):
            fila = ([CERO] * j + list(x) + [CERO] * w)[:w]
            fila = [self.m.y(b, f) for f in fila]
            acc, _ = self.suma(acc, fila)
        return acc

    def todos(self, bits):
        r = UNO
        for b in bits:
            r = self.m.y(r, b)
        return r


def _orden(c):
    """Variables del BDD: control arriba, los operandos entrelazados bit a bit."""
    arriba = ("S", "F", "M", "E", "Cin", "P", "WE", "WA", "RA1", "RA2")
    if c.tipo in ("RAM", "DEC", "ROM", "LUT"):
        arriba += ("A",)
    top = [i for p in c.entradas if p.nombre in arriba for i in c.bits(p.nombre)]
    resto = [p for p in c.entradas if p.nombre not in arriba and p.nombre != "CLK"]
    datos = []
    for k in range(max((p.anchura for p in resto), default=0)):
        for p in resto:
            if k < p.anchura:
                datos.append(c.bits(p.nombre)[k])
    ffs = [q for fila in (c.programa or {}).get("memoria", []) if fila for q in fila]
    if c.tipo in ("RAM", "REGFILE"):          # el estado junto a su dato de escritura
        w = c.parametros["w"]
        din = c.bits("DIN" if c.tipo == "RAM" else "WD")
        datos = []
        for j in range(w):
            datos.append(din[j])
            datos += [fila[j] for fila in c.programa["memoria"] if fila]
        ffs = []
    if c.tipo in ("COUNT", "COUNTLD"):         # control arriba; cada biestable junto a su D
        top += [i for n in ("UP", "CARGA", "RESET") if n in {p.nombre for p in c.entradas} for i in c.bits(n)]
        src = {(d, q): s_ for s_, d, q in c.wires}
        qs = [src[(o, 0)] for o in c.bits("Q")]
        datos = [x for k, q in enumerate(qs)
                 for x in ((c.bits("D")[k], q) if c.tipo == "COUNTLD" else (q,))]
        ffs = []
    if c.tipo == "SCAN":                       # cada biestable junto a su dato
        top += c.bits("TEST") + c.bits("SIN")
        datos = [x for k, q in enumerate(sorted(c.biestables, key=lambda i: int(i[1:])))
                 for x in (c.bits("D")[k], q)]
        ffs = []
    return top + datos + ffs


def _bdd_circuito(c, m: BDD) -> dict[str, int]:
    """BDD de cada elemento a partir de las puertas (entradas y biestables: variables)."""
    val = {}
    for eid, e in c.elements.items():
        t = e["type"]
        if t in ("INPUT", "DFF") and eid in m.nivel:
            val[eid] = m.var(eid)
        elif t == "CONST0":
            val[eid] = CERO
        elif t == "CONST1":
            val[eid] = UNO
    for eid, t, ins in M._orden(c):
        xs = [val[i] for i in ins]
        if t == "OUTPUT":
            r = xs[0]
        elif t == "NOT":
            r = m.no(xs[0])
        else:
            op = {"AND": m.y, "NAND": m.y, "OR": m.o, "NOR": m.o, "XOR": m.xor, "XNOR": m.xor}[t]
            r = xs[0]
            for x in xs[1:]:
                r = op(r, x)
            if t in ("NAND", "NOR", "XNOR"):
                r = m.no(r)
        val[eid] = r
    return val


def _pin(c, val, nombre):
    return [val[i] for i in c.bits(nombre)]


def _entrada(c, m, nombre):
    return [m.var(i) for i in c.bits(nombre)]


# --- especificaciones por tipo ---------------------------------------------------------------

def _spec(c, m: BDD, v: V, val):
    """Devuelve una lista de pares (obtenido, esperado) de nodos que tienen que coincidir."""
    t, p = c.tipo, c.parametros
    E = lambda nombre: _entrada(c, m, nombre)
    O = lambda nombre: _pin(c, val, nombre)
    if t == "MUX":
        return [(O("Y"), v.elige(E("S"), [[d] for d in E("D")]))]
    if t == "DEMUX":
        d = E("D")[0]
        return [(O("Y"), [m.y(d, v.es(E("S"), i)) for i in range(1 << p["k"])])]
    if t == "DEC":
        e = E("E")[0] if p["habilitacion"] else UNO
        return [(O("Y"), [m.y(e, v.es(E("A"), i)) for i in range(1 << p["k"])])]
    if t == "PRIO":
        d = E("D")
        n = len(d)
        en = [m.y(m.no(v.menor(d, v.const(1 << y, n))),
                  v.menor(d, v.const(1 << (y + 1), n)) if y + 1 < n else UNO)
              for y in range(n)]
        ys = [_o(m, [en[y] for y in range(n) if (y >> b) & 1]) for b in range(p["k"])]
        return [(O("Y"), ys), (O("V"), [m.no(v.es(d, 0))])]
    if t == "CMP":
        a, b = E("A"), E("B")
        lt = v.menor_con_signo if p["signo"] else v.menor
        return [(O("MAY"), [lt(b, a)]), (O("IG"), [v.igual(a, b)]), (O("MEN"), [lt(a, b)])]
    if t in ("PARGEN", "PARCHK"):
        bits = E("D") + (E("P") if t == "PARCHK" else [])
        x = CERO
        for b in bits:
            x = m.xor(x, b)
        if p["tipo"] == "impar":
            x = m.no(x)
        return [(O("P" if t == "PARGEN" else "ERR"), [x])]
    if t == "BIN2GRAY":
        b = E("B")
        return [(O("G"), [m.xor(b[i], b[i + 1]) if i + 1 < len(b) else b[i] for i in range(len(b))])]
    if t == "GRAY2BIN":
        b = O("B")                                    # relación: Gray(salida) = entrada
        return [([m.xor(b[i], b[i + 1]) if i + 1 < len(b) else b[i] for i in range(len(b))], E("G"))]
    if t == "SHIFT":
        d, n = E("D"), 1 << p["k"]
        ops = []
        for s in range(n):
            if p["modo"] == "rotar":
                op = [d[(i - s) % n] if p["sentido"] == "izquierda" else d[(i + s) % n] for i in range(n)]
            elif p["sentido"] == "izquierda":
                op = [d[i - s] if i >= s else CERO for i in range(n)]
            else:
                relleno = d[-1] if p["modo"] == "aritmetico" else CERO
                op = [d[i + s] if i + s < n else relleno for i in range(n)]
            ops.append(op)
        return [(O("Y"), v.elige(E("S"), ops))]
    if t in ("HA", "FA", "RCA", "CLA", "CSEL", "PREFIX"):
        cin = E("Cin")[0] if t != "HA" else CERO
        s, co = v.suma(E("A"), E("B"), cin)
        return [(O("S"), s), (O("C" if t == "HA" else "Cout"), [co])]
    if t == "ADDSUB":
        a, b, mm = E("A"), E("B"), E("M")[0]
        s, c_ = O("S"), O("C")[0]
        suma, csum = v.suma(a, b)
        vuelta, _ = v.suma(s, b)                      # restar: S + B = A
        nobor = m.no(v.menor(a, b))
        vs = m.y(m.no(m.xor(a[-1], b[-1])), m.xor(s[-1], a[-1]))
        vr = m.y(m.xor(a[-1], b[-1]), m.xor(s[-1], a[-1]))
        ok = m.ite(mm,
                   v.todos([v.igual(vuelta, a), m.no(m.xor(c_, nobor)), m.no(m.xor(O("V")[0], vr))]),
                   v.todos([v.igual(s, suma), m.no(m.xor(c_, csum)), m.no(m.xor(O("V")[0], vs))]))
        return [([ok], [UNO])]
    if t == "ALU":
        a, b, f = E("A"), E("B"), E("F")
        n = p["n"]
        bb = [m.xor(x, f[2]) for x in b]
        s, co = v.suma(a, bb, f[2])
        vv = m.y(m.no(m.xor(a[-1], bb[-1])), m.xor(s[-1], a[-1]))
        lt = m.xor(s[-1], vv) if p["slt"] == "con_signo" else s[-1]
        ops = [[m.y(x, y) for x, y in zip(a, bb, strict=True)],
               [m.o(x, y) for x, y in zip(a, bb, strict=True)], s, [lt] + [CERO] * (n - 1)]
        y = v.elige(f[:2], ops)
        return [(O("Y"), y), (O("Z"), [v.es(y, 0)]), (O("N"), [y[-1]]),
                (O("C"), [m.y(f[1], co)]), (O("V"), [m.y(f[1], vv)])]
    if t == "MUL":
        n = p["n"]
        return [(O("P"), v.producto(E("A"), E("B"), 2 * n))]
    if t == "BOOTH":
        n = p["n"]
        ext = lambda x: x + [x[-1]] * n
        return [(O("P"), v.producto(ext(E("A")), ext(E("B")), 2 * n))]
    if t == "DIV":
        n = p["n"]
        a, b, q, r = E("A"), E("B"), O("Q"), O("R")
        qb = v.producto(q + [CERO] * n, b + [CERO] * n, 2 * n)
        tot, carry = v.suma(qb, r + [CERO] * n)
        ok_div = v.todos([v.igual(tot, a + [CERO] * n), m.no(carry), v.menor(r, b)])
        ok_cero = m.y(v.es(q, (1 << n) - 1), v.igual(r, a))
        return [([m.ite(v.es(b, 0), ok_cero, ok_div)], [UNO])]
    if t == "SEXT":
        a = E("A")
        return [(O("Y"), a + [a[-1] if p["signo"] else CERO] * (p["m"] - p["n"]))]
    if t == "SCAN":
        src = {(d, q): s_ for s_, d, q in c.wires}
        qs = [src[(o, 0)] for o in c.bits("Q")]               # biestable que da cada Q_k
        test, sin, d = E("TEST")[0], E("SIN")[0], E("D")
        sig = [val[src[(q, 0)]] for q in qs]
        esp = [m.ite(test, d[k], sin if k == 0 else m.var(qs[k - 1])) for k in range(p["n"])]
        return [(sig, esp), (O("Q"), [m.var(q) for q in qs]), (O("SOUT"), [m.var(qs[-1])])]
    if t in ("COUNT", "COUNTLD"):            # siguiente estado de cada biestable y salida Q
        n = p["n"]
        src = {(d, q): s_ for s_, d, q in c.wires}
        qs = [src[(o, 0)] for o in c.bits("Q")]
        q = [m.var(x) for x in qs]
        sig = [val[src[(x, 0)]] for x in qs]
        res = E("RESET")[0]
        if t == "COUNT":
            up = E("UP")[0]
            mas, _ = v.suma(q, v.const(1, n))
            menos, _ = v.suma(q, v.const((1 << n) - 1, n))      # Q − 1 = Q + (2^n − 1)
            nuevo = [m.ite(up, a, b) for a, b in zip(mas, menos, strict=True)]
        else:
            carga = E("CARGA")[0]
            mas, _ = v.suma(q, v.const(p["paso"], n))
            nuevo = [m.ite(carga, a, b) for a, b in zip(E("D"), mas, strict=True)]
        return [(sig, [m.y(m.no(res), x) for x in nuevo]), (O("Q"), q)]
    if t == "RAM":
        return _spec_memoria(c, m, v, val, E("A"), E("DIN"), E("WE")[0], [("DOUT", E("A"))])
    if t == "REGFILE":
        return _spec_memoria(c, m, v, val, E("WA"), E("WD"), E("WE")[0],
                             [("RD1", E("RA1")), ("RD2", E("RA2"))])
    raise AssertionError(t)


def _o(m, xs):
    r = CERO
    for x in xs:
        r = m.o(r, x)
    return r


def _spec_memoria(c, m, v, val, dir_esc, din, we, lecturas):
    """Siguiente estado: la palabra i carga DIN si WE y la dirección de escritura es i; si
    no, se conserva. Salidas: la palabra que señala cada dirección de lectura (el registro
    0 del banco con ``cero`` lee 0)."""
    mem = c.programa["memoria"]
    w = len(din)
    src = {(d, q): s for s, d, q in c.wires}
    pares = []
    palabras = []
    for i, fila in enumerate(mem):
        if fila is None:
            palabras.append([CERO] * w)
            continue
        qs = [m.var(q) for q in fila]
        palabras.append(qs)
        carga = m.y(we, v.es(dir_esc, i))
        sig = [val[src[(q, 0)]] for q in fila]
        pares.append((sig, [m.ite(carga, din[j], qs[j]) for j in range(w)]))
    for nombre, ra in lecturas:
        pares.append((_pin(c, val, nombre), v.elige(ra, palabras)))
    return pares


# --- instancias: todo el dominio de parámetros -------------------------------------------------

def _dominio():
    yield from (("MUX", k) for k in range(1, 6))
    yield from (("DEMUX", k) for k in range(1, 6))
    yield from (("DEC", k, h) for k in range(1, 6) for h in (True, False))
    yield from (("PRIO", k) for k in range(1, 6))
    yield from (("CMP", n, s) for n in range(1, 17) for s in (False, True) if not (s and n < 2))
    yield from (("PARGEN", n, t) for n in range(2, 33) for t in ("par", "impar"))
    yield from (("PARCHK", n, t) for n in range(2, 33) for t in ("par", "impar"))
    yield from (("BIN2GRAY", n) for n in range(2, 33))
    yield from (("GRAY2BIN", n) for n in range(2, 33))
    yield from (("SHIFT", k, mo, se) for k in range(1, 6) for mo in ("rotar", "logico", "aritmetico")
                for se in ("izquierda", "derecha") if not (mo == "aritmetico" and se == "izquierda"))
    yield ("HA",)
    yield ("FA",)
    yield from (("RCA", n) for n in range(1, 33))
    yield from (("CLA", n, b, lv) for n in range(1, 33) for b in range(1, 8) for lv in (1, 2))
    yield from (("CSEL", n, b) for n in range(1, 33) for b in range(1, 17))
    yield from (("PREFIX", n, e) for n in range(1, 33) for e in ("sklansky", "kogge-stone"))
    yield from (("ADDSUB", n) for n in range(2, 33))
    yield from (("ALU", n, s) for n in range(2, 33) for s in M.ALU_SLT)
    yield from (("SEXT", n, mm, sg) for n in range(1, 32) for mm in range(n + 1, 33)
                for sg in (True, False))
    yield from (("SCAN", n) for n in range(1, 17))
    yield from (("COUNT", n) for n in range(1, 33))
    yield from (("COUNTLD", n, k) for n in range(1, 33) for k in range(1, min(15, (1 << n) - 1) + 1))
    yield from (("RAM", a, w) for a in range(1, 5) for w in range(1, 9))
    yield from (("REGFILE", a, w, z) for a in range(1, 5) for w in range(1, 9) for z in (False, True))


def _exhaustivos():
    """Instancias con ≤ 16 bits de entrada: se demuestran simulando todos los vectores."""
    yield from (("ENC", k) for k in range(1, 6))
    yield from (("BCD2XS3", c) for c in range(1, 5))
    yield from (("MUL", n) for n in range(1, 9))
    yield from (("BOOTH", n) for n in range(2, 9))
    yield from (("DIV", n) for n in range(1, 10))
    yield from (("BIN2BCD", n) for n in range(1, 17))
    yield from (("BCD2BIN", c) for c in range(1, 5))
    yield from (("SEG7", mo, ac) for mo in ("bcd", "hex") for ac in ("alto", "bajo"))


def _crea(t, *args):
    return M.CATALOGO[t](*args)


_LOTES = list(_dominio())
#: Agrupadas para repartir el trabajo entre procesos sin crear miles de pruebas.
GRUPOS = {}
for _inst in _LOTES:
    GRUPOS.setdefault(_inst[0] + ("" if _inst[0] not in ("CLA", "CSEL", "ALU", "REGFILE", "PREFIX")
                                  else f"-{(_inst[1] - 1) // 8}"), []).append(_inst)


@pytest.mark.parametrize("grupo", sorted(GRUPOS))
def test_bdd_todas_las_instancias(grupo):
    malos = []
    for inst in GRUPOS[grupo]:
        c = _crea(*inst)
        m = BDD(_orden(c), max_nodos=TOPE)
        val = _bdd_circuito(c, m)
        for obt, esp in _spec(c, m, V(m), val):
            if list(obt) != list(esp):
                malos.append(inst)
                break
    assert malos == [], f"no coinciden: {malos[:5]}"


def _todos_los_vectores(c):
    pines = [p for p in c.entradas]
    return [dict(zip([p.nombre for p in pines], xs, strict=True))
            for xs in itertools.product(*[range(1 << p.anchura) for p in pines])]


def _spec_entera(c, x):
    """Especificación entera (independiente de la de test_dl9_msi)."""
    t, p = c.tipo, c.parametros
    if t == "ENC":
        return {"Y": x["D"].bit_length() - 1}
    if t == "BCD2XS3":
        return {"X": sum(((((x["D"] >> 4 * i) & 15) + 3) & 15) << 4 * i for i in range(p["cifras"]))}
    if t == "MUL":
        return {"P": x["A"] * x["B"]}
    if t == "BOOTH":
        n = p["n"]
        sa = x["A"] - (1 << n) * (x["A"] >> (n - 1))
        sb = x["B"] - (1 << n) * (x["B"] >> (n - 1))
        return {"P": (sa * sb) % (1 << 2 * n)}
    if t == "DIV":
        if x["B"] == 0:
            return {"Q": (1 << p["n"]) - 1, "R": x["A"]}
        return {"Q": x["A"] // x["B"], "R": x["A"] % x["B"]}
    if t == "BIN2BCD":
        return {"D": sum(int(ch) << 4 * i for i, ch in enumerate(reversed(str(x["B"]))))}
    if t == "BCD2BIN":
        w = (10 ** p["cifras"] - 1).bit_length()
        return {"B": sum(((x["D"] >> 4 * i) & 15) * 10 ** i for i in range(p["cifras"])) % (1 << w)}
    if t == "SEG7":
        tabla = [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F,
                 0x77, 0x7C, 0x39, 0x5E, 0x79, 0x71]
        on = tabla[x["D"]] if p["modo"] == "hex" or x["D"] < 10 else 0
        on ^= 0x7F if p["activo"] == "bajo" else 0
        return {s: (on >> i) & 1 for i, s in enumerate("abcdefg")}
    raise AssertionError(t)


@pytest.mark.parametrize("inst", list(_exhaustivos()), ids=lambda i: "-".join(map(str, i)))
def test_exhaustivo_todas_las_instancias_pequenas(inst):
    c = _crea(*inst)
    vs = [{"D": 1 << i} for i in range(1 << inst[1])] if inst[0] == "ENC" else _todos_los_vectores(c)
    assert inst[0] == "ENC" or sum(p.anchura for p in c.entradas) <= 18
    obt = M.evaluar_lote(c, vs)
    malos = [(x, o) for x, o in zip(vs, obt, strict=True) if o != _spec_entera(c, x)]
    assert malos == [], malos[:3]


# --- programables: todas las funciones en tamaños pequeños -----------------------------------

def _funciones_con_indiferentes(n):
    """Todas las asignaciones 0/1/indiferente de las 2^n filas."""
    for asig in itertools.product((0, 1, 2), repeat=1 << n):
        yield ([i for i, a in enumerate(asig) if a == 1], [i for i, a in enumerate(asig) if a == 2])


@pytest.mark.parametrize("n", [1, 2, 3])
def test_pla_y_pal_todas_las_funciones_de_una_salida(n):
    vs = [{"X": x} for x in range(1 << n)]
    for unos, indif in _funciones_con_indiferentes(n):
        for c in (M.pla(n, [("F", unos, indif)]), M.pal(n, [("F", unos, indif)], 1 << (n - 1) or 1)):
            o = M.evaluar_lote(c, vs)
            assert all(o[x]["F"] == int(x in unos) for x in range(1 << n) if x not in indif), (n, unos, indif)


def test_pla_todos_los_pares_de_funciones_de_dos_entradas():
    vs = [{"X": x} for x in range(4)]
    funcs = [[i for i in range(4) if (f >> i) & 1] for f in range(16)]
    for f, g in itertools.product(funcs, repeat=2):
        o = M.evaluar_lote(M.pla(2, [("F", f), ("G", g)]), vs)
        assert all(o[x] == {"F": int(x in f), "G": int(x in g)} for x in range(4))


@pytest.mark.parametrize("a, w", [(1, 1), (1, 2), (2, 1), (2, 2), (1, 4), (4, 1), (3, 1), (2, 3)])
def test_rom_todos_los_contenidos(a, w):
    vs = [{"A": i} for i in range(1 << a)]
    for cont in itertools.product(range(1 << w), repeat=1 << a):
        o = M.evaluar_lote(M.rom(a, w, cont), vs)
        assert [x["D"] for x in o] == list(cont)


def test_celda_logica_todas_las_tablas():
    vs = [{"I": i} for i in range(16)]
    for t in range(1 << 16):
        tabla = [(t >> i) & 1 for i in range(16)]
        o = M.evaluar_lote(M.celda_logica(tabla, False), vs)
        assert [x["Y"] for x in o] == tabla


def test_celda_registrada_es_la_lut_mas_un_biestable():
    """Para la celda registrada basta su estructura: un solo biestable cuya D es la celda
    combinacional y la salida es Q (con eso, la equivalencia por ciclos es la de la LUT)."""
    rng = random.Random(1)
    for _ in range(200):
        tabla = [rng.randrange(2) for _ in range(16)]
        c = M.celda_logica(tabla, True)
        assert len(c.biestables) == 1
        q = c.biestables[0]
        src = {(d, p): s for s, d, p in c.wires}
        assert src[("Y", 0)] == q and src[(q, 1)] == "CLK"
        sin = M.celda_logica(tabla, False)
        estado_d = {}
        for i in range(16):
            _out, est = M.simular_ciclos(c, [{"I": i}], {q: 0})
            estado_d[i] = est[q]
        assert [estado_d[i] for i in range(16)] == [x["Y"] for x in M.evaluar_lote(sin, [{"I": i} for i in range(16)])]


# --- la biblioteca de la prueba contra enteros --------------------------------------------------

@pytest.mark.parametrize("w", [1, 2, 3, 4])
def test_la_biblioteca_de_la_prueba(w):
    nombres = [f"x{i}" for i in range(w)] + [f"y{i}" for i in range(w)]
    m = BDD(nombres)
    v = V(m)
    x = [m.var(f"x{i}") for i in range(w)]
    y = [m.var(f"y{i}") for i in range(w)]

    def ev(f, a, b):
        asg = {**{f"x{i}": (a >> i) & 1 for i in range(w)}, **{f"y{i}": (b >> i) & 1 for i in range(w)}}
        nodo = f
        while nodo not in (CERO, UNO):
            nivel, bajo, alto = m.nodos[nodo]
            nodo = alto if asg[m.orden[nivel]] else bajo
        return nodo

    def val(bits, a, b):
        return sum(ev(f, a, b) << i for i, f in enumerate(bits))
    s, co = v.suma(x, y)
    d, nb = v.resta(x, y)
    pr = v.producto(x, y, 2 * w)
    sg = lambda z: z - (1 << w) * (z >> (w - 1))
    for a, b in itertools.product(range(1 << w), repeat=2):
        assert val(s, a, b) + (ev(co, a, b) << w) == a + b
        assert val(d, a, b) == (a - b) % (1 << w) and ev(nb, a, b) == int(a >= b)
        assert ev(v.menor(x, y), a, b) == int(a < b)
        assert ev(v.igual(x, y), a, b) == int(a == b)
        if w >= 2:
            assert ev(v.menor_con_signo(x, y), a, b) == int(sg(a) < sg(b))
        assert val(pr, a, b) == a * b
        assert val(v.elige(y, [v.const(k, w) for k in range(1 << w)]), a, b) == b


def test_el_bdd_detecta_un_error():
    """La prueba no es un eco: un sumador con una puerta cambiada no pasa."""
    c = M.sumador_rizado(8)
    g = next(i for i, e in c.elements.items() if e["type"] == "XOR")
    malo = M.Componente(c.tipo, c.parametros, c.entradas, c.salidas,
                        {**c.elements, g: {**c.elements[g], "type": "XNOR"}}, c.wires)
    m = BDD(_orden(malo), max_nodos=TOPE)
    val = _bdd_circuito(malo, m)
    assert any(list(o) != list(e) for o, e in _spec(malo, m, V(m), val))


def test_pla_todos_los_pares_de_funciones_de_tres_entradas():
    """65 536 PLA de dos salidas (todas las parejas de funciones de 3 entradas)."""
    vs = [{"X": x} for x in range(8)]
    funcs = [[i for i in range(8) if (f >> i) & 1] for f in range(256)]
    for f, g in itertools.product(funcs, repeat=2):
        o = M.evaluar_lote(M.pla(3, [("F", f), ("G", g)]), vs)
        assert all(o[x] == {"F": int(x in f), "G": int(x in g)} for x in range(8)), (f, g)
