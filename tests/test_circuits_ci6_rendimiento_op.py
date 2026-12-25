# SPDX-License-Identifier: MIT
"""CI-6 §8.15 (cuarta tanda): el OP sellado de CI-1 más rápido sin cambiar nada.

Para bajar el OP de 100 nudos por `corre` se cambió **cómo** se suma y se
elimina en fracciones, no qué se comprueba:

- `invariantes.SumaExacta`/`suma_exacta`/`producto`: sumas de productos
  agrupadas por denominador, sin reducir cada término.
- `verificacion._invariantes` (KCL, KVL por lazos y balance de potencias) y
  `metodo_reduccion._comprueba_kcl` sobre esos acumuladores.
- `canonicos.gauss`: filas dispersas de entrada y montículo perezoso para la
  columna con menos filas vivas.
- `metodo_nodal`: la matriz sale dispersa.

Oráculos: el **código anterior** de cada función, copiado aquí tal cual (de
`git show f890020`), y `sum`/`Fraction` de la biblioteca estándar. Se
compara en soluciones buenas **y estropeadas a propósito** (una corriente o una
tensión cambiadas), donde las comprobaciones deben fallar con el mismo texto.

Límites: el oráculo es el código anterior, así que esto prueba que el
comportamiento no cambió, no que el anterior fuera correcto; las muestras
aleatorias tienen semilla fija y no son una demostración.
"""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import (
    invariantes, metodo_reduccion, sim_op, solver, verificacion,
)
from academic_core.domain.circuits.circuits.canonicos import gauss
from academic_core.domain.circuits.circuits.invariantes import (
    EPS, InvarianteRota, SumaExacta, VeredictoInvariante, _exacto, _muestra,
    producto, suma_exacta,
)
from academic_core.domain.circuits.circuits.metodo_comun import SolucionDC, fmt_frac
from academic_core.domain.circuits.mna.analysis import dc_equivalent
from academic_core.domain.circuits.mna.linear import solve_exact_denso
from academic_core.domain.circuits.units import parse_quantity as q


# ------------------------------------------------- oráculos: código anterior --

def _o_kcl(corrientes_por_nodo: dict, eps: Fraction = EPS) -> VeredictoInvariante:
    """En cada nodo, lo que entra es lo que sale.

    ``corrientes_por_nodo`` va de nombre de nodo a las corrientes que salen de
    él (negativas si entran). El residuo se compara **relativo** a la suma de
    los valores absolutos: si no, un nodo con corrientes enormes daría un
    residuo grande siendo correcto.

    El umbral por defecto es 10⁻⁷, no 10⁻⁹. Con aritmética racional el
    residuo de una solución exacta es cero, así que un umbral más pequeño
    sólo serviría para que la comprobación sólo bite en un nodo con 10¹³ A de
    fondo, que no es el caso que quiere cazar esta prueba: la que se busca es
    la ley mal aplicada, que se desvía en tanto por ciento, no en la novena
    cifra.
    """
    peor_nodo, peor = None, None
    for nodo, corro in corrientes_por_nodo.items():
        que = f"la corriente de la rama del nodo {nodo}"
        vals = [_exacto(v, que) for v in corro]
        residuo = abs(sum(vals))
        if not residuo:           # 0 exacto: el relativo es 0 sin dividir (§8.15)
            if not any(vals):
                continue          # escala 0: nodo sin corriente
            relativo = Fraction(0)
        else:
            relativo = residuo / sum(abs(v) for v in vals)
        if peor is None or relativo > peor:
            peor_nodo, peor = nodo, relativo
    if peor_nodo is None:
        return VeredictoInvariante("KCL", True, "sin nodos con corriente")
    tol = max(eps, Fraction(1, 10 ** 12))
    if peor > tol:
        return VeredictoInvariante(
            "KCL", False,
            f"en el nodo {peor_nodo} el residuo es {_muestra(peor, 3)} de la suma "
            f"de corrientes, por encima de {_muestra(tol, 3)}")
    return VeredictoInvariante("KCL", True,
                               f"peor residuo relativo {_muestra(peor, 3)}")


def _o_balance_potencias(absorbidas, suministradas,
                      eps: Fraction = Fraction(1, 10 ** 6)) -> VeredictoInvariante:
    """Lo que se consume es lo que se entrega (convención pasiva, §14.2.1).

    La comparación es **relativa a lo suministrado**: si no hay nada
    suministrado la comprobación no significa nada, y se dice en vez de
    devolver «cumple» por el cero trivial.
    """
    a = [_exacto(v, "una potencia absorbida") for v in absorbidas]
    s = [_exacto(v, "una potencia suministrada") for v in suministradas]
    ta, ts = sum(a), sum(s)
    if ts == 0:
        if ta == 0:
            return VeredictoInvariante("balance de potencias", True,
                                       "red sin fuentes: potencia nula")
        return VeredictoInvariante(
            "balance de potencias", False,
            f"nada suministra energía pero se absorben {_muestra(ta, 6)} W")
    if ta < 0:
        return VeredictoInvariante(
            "balance de potencias", False,
            f"potencia absorbida negativa ({_muestra(ta, 6)} W): con la "
            f"convención pasiva eso es un generador que se ha puesto al revés")
    residuo = abs(ta - ts) / abs(ts)
    if residuo > eps:
        return VeredictoInvariante(
            "balance de potencias", False,
            f"se absorben {_muestra(ta, 6)} W y se suministran "
            f"{_muestra(ts, 6)} W; el desnivel relativo es {_muestra(residuo, 3)}")
    return VeredictoInvariante("balance de potencias", True,
                               f"desequilibrio relativo {_muestra(residuo, 3)}")


def _o_potencias(c, sol, circuito):
    """(absorbida, suministrada) en convenio pasivo, o None si incompleta."""
    from academic_core.domain.circuits.circuits.metodo_comun import (
        a_fraccion,
    )
    t = c.type.upper()
    if t == "R":
        i = sol.corrientes.get(c.ref.upper())
        if i is None:
            return None
        p = i * i * a_fraccion(c.value, c.ref)
        return (p, Fraction(0))
    if t in ("V", "E", "H", "G", "F", "I"):
        i = sol.corrientes.get(c.ref.upper())
        if i is None:
            return None
        va = sol.tensiones.get(c.pins["+"], Fraction(0))
        vb = sol.tensiones.get(c.pins["-"], Fraction(0))
        p = (va - vb) * i
        return (p, Fraction(0)) if p >= 0 else (Fraction(0), -p)
    if t == "O":
        i = sol.corrientes.get(c.ref.upper())
        if i is None:
            return None
        p = sol.tensiones.get(c.pins["o"], Fraction(0)) * i
        return (p, Fraction(0)) if p >= 0 else (Fraction(0), -p)
    if t == "T":
        tot_a, tot_s = Fraction(0), Fraction(0)
        for leg, (pa, pb) in (("1", ("1", "2")), ("2", ("3", "4"))):
            i = sol.corrientes.get(f"{c.ref.upper()}:{leg}")
            if i is None:
                return None
            va = sol.tensiones.get(c.pins[pa], Fraction(0))
            vb = sol.tensiones.get(c.pins[pb], Fraction(0))
            p = (va - vb) * i
            if p >= 0:
                tot_a += p
            else:
                tot_s += -p
        return (tot_a, tot_s)
    return None


def _o_kvl_lazos(circuito: Circuit, sol: SolucionDC):
    """KVL por caídas constitutivas en lazos sin fuentes de corriente.

    Solo lazos donde cada par consecutivo tiene UNA sola rama (sin
    ambigüedad de multigrafo): R aporta s·I·R, V aporta ±Vs según el
    recorrido, E/H aportan su caída por tensiones resueltas; I/G/F/O/T se
    saltan (su caída es incógnita o no son rama simple). Es la comprobación
    que caza un signo mal en una resistencia común.
    """
    from academic_core.domain.circuits.circuits.invariantes import (
        VeredictoInvariante,
    )
    from academic_core.domain.circuits.mna.solver import (
        fundamental_cycle_chords,
    )
    from academic_core.domain.circuits.circuits.metodo_comun import (
        a_fraccion,
    )
    por_par: dict[tuple, list] = {}
    for c in circuito.components:
        t = c.type.upper()
        if t == "R":
            redes = (c.pins["1"], c.pins["2"])
        elif t in ("V", "E", "H"):
            redes = (c.pins["+"], c.pins["-"])
        else:
            continue  # I/G/F/O/T esconden su caída o no son rama simple
        por_par.setdefault(tuple(sorted(redes)), []).append((c, redes))
    veredictos = []
    from academic_core.domain.circuits.circuits.metodo_comun import (
        halla_ref,
    )
    try:
        lazos = fundamental_cycle_chords(circuito, halla_ref(circuito))
    except Exception:
        return veredictos
    for _a, _b, lazo in lazos:
        pares = list(zip(lazo, lazo[1:]))
        caidas = []
        vale = True
        for x, y in pares:
            cands = por_par.get(tuple(sorted((x, y))), [])
            if len(cands) != 1:
                vale = False
                break
            c, redes = cands[0]
            s = 1 if redes == (x, y) else -1
            i = sol.corrientes.get(c.ref.upper())
            if i is None:
                vale = False
                break
            if c.type.upper() == "R":
                caidas.append(s * i * a_fraccion(c.value, c.ref))
            elif c.type.upper() == "V":
                caidas.append(s * a_fraccion(c.value, c.ref))
            else:  # E, H: caída por tensiones de nudo resueltas
                va = sol.tensiones.get(redes[0], Fraction(0))
                vb = sol.tensiones.get(redes[1], Fraction(0))
                caidas.append(s * (va - vb))
        if not vale or not caidas:
            continue
        total = sum(caidas)
        if not total:             # 0 exacto: el relativo es 0 sin dividir (§8.15)
            if not any(caidas):
                continue          # escala 0: lazo sin caídas
            rel = Fraction(0)
        else:
            rel = abs(total) / sum(abs(v) for v in caidas)
        if rel > Fraction(1, 10 ** 9):
            veredictos.append(VeredictoInvariante(
                "KVL", False,
                f"residuo relativo {rel} en el lazo {'→'.join(lazo)}"))
        else:
            veredictos.append(VeredictoInvariante(
                "KVL", True, f"lazo {'→'.join(lazo)} cierra"))
    return veredictos


def _o_comprueba_kcl(circuito: Circuit, tensiones: dict, corrientes: dict,
                   ref: str) -> None:
    """KCL exacta en cada nudo salvo la referencia.

    2026-11-12 (CI-6 §8.15): una sola pasada por los componentes (antes,
    todos los componentes por cada nudo); con fracciones exactas el orden de
    la suma no cambia el residuo."""
    total: dict[str, Fraction] = {n: Fraction(0) for n in circuito.nets}
    for c in circuito.components:
        t = c.type.upper()
        if t == "R":
            redes = [c.pins["1"], c.pins["2"]]
        elif t in ("V", "I"):
            redes = [c.pins["+"], c.pins["-"]]
        else:
            continue
        i = corrientes.get(c.ref.upper())
        if i is None:
            continue
        total[redes[0]] += i
        if redes[1] != redes[0]:      # como antes: un lazo propio solo suma
            total[redes[1]] -= i
    for nudo in circuito.nets:
        if nudo == ref:
            continue
        if total[nudo] != 0:
            raise InvarianteRota(
                f"la reducción no cuadra KCL en {nudo}: residuo {total[nudo]}")


def _o_gauss(A: list[list[Fraction]], b: list[Fraction]) -> list[Fraction]:
    """Eliminación de Gauss con pivoteo parcial sobre `Fraction`.

    2026-11-12 (CI-6 §8.15): disperso. Las filas se guardan como diccionarios
    de sus no nulos y en cada paso se elimina la columna con **menos filas
    vivas** (empate: la de menor índice), con el pivote de **mayor módulo**
    en ella (empate: la fila de menor índice). Antes, columnas en orden y
    O(n³) también sobre los ceros: 100 ms en una escalera de 100 nudos, cuyos
    nombres en orden lexicográfico (n0, n1, n10, n100…) además rellenaban la
    matriz. Con fracciones exactas el orden no cambia la solución. Un sistema
    sin solución única da `ZeroDivisionError`, como antes. Es una
    implementación propia, distinta de `mna.linear.solve_exact` (otro criterio
    de fila y otro código), para que siga siendo referencia.
    """
    n = len(b)
    filas = [{j: v for j, v in enumerate(fila) if v} for fila in A]
    rhs = list(b)
    con: list[set] = [set() for _ in range(n)]      # columna -> filas vivas
    for i, f in enumerate(filas):
        for j in f:
            con[j].add(i)
    libres = set(range(n))
    orden: list[tuple[int, int]] = []               # (columna, fila pivote)
    for _ in range(n):
        col = min(libres, key=lambda c: (len(con[c]), c))
        cand = con[col]
        if not cand:
            raise ZeroDivisionError(
                f"el sistema no tiene solución única: la columna {col} se anula")
        libres.discard(col)
        piv = max(sorted(cand), key=lambda r: abs(filas[r][col]))
        fp = filas[piv]
        for j in fp:
            con[j].discard(piv)
        vp = fp[col]
        for r in list(cand):
            fr = filas[r]
            factor = fr[col] / vp
            for j, v in fp.items():
                nuevo = fr.get(j, 0) - factor * v
                if nuevo:
                    if j not in fr:
                        con[j].add(r)
                    fr[j] = nuevo
                else:
                    fr.pop(j, None)
                    con[j].discard(r)
            rhs[r] -= factor * rhs[piv]
        orden.append((col, piv))
    x = [Fraction(0)] * n
    for col, piv in reversed(orden):
        f = filas[piv]
        acc = rhs[piv]
        for j, v in f.items():
            if j != col:
                acc -= v * x[j]
        x[col] = acc / f[col]
    return x


def _o_invariantes(circuito, sol, ref):
    """`verificacion._invariantes` anterior, con sus `kcl` y `balance_potencias`."""
    por_nudo: dict = {}
    for c in circuito.components:
        for nudo, i in verificacion._patas(c, sol):
            por_nudo.setdefault(nudo, []).append(i)
    out = [_o_kcl({k: v for k, v in por_nudo.items() if k != ref})]
    out += _o_kvl_lazos(circuito, sol)
    absorbidas, suministradas = [], []
    for c in circuito.components:
        pot = _o_potencias(c, sol, circuito)
        if pot is None:
            continue
        absorbidas.append(pot[0])
        suministradas.append(pot[1])
    if absorbidas or suministradas:
        out.append(_o_balance_potencias(absorbidas or [Fraction(0)],
                                        suministradas or [Fraction(0)]))
    return out


def _tuplas(veredictos):
    return [(v.nombre, v.cumple, v.detalle, v.comprobado) for v in veredictos]


# ------------------------------------------------------------- circuitos --

def _C(nombre, *piezas):
    k = Circuit(nombre)
    for p in piezas:
        k.add(Component(*p))
    return k


def _escalera(n, corriente=False):
    k = Circuit(f"escalera{n}")
    if corriente:
        k.add(Component("I1", "I", q("1 mA"), {"+": "0", "-": "n0"}))
    else:
        k.add(Component("V1", "V", q("1 V"), {"+": "n0", "-": "0"}))
    for i in range(n):
        k.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": f"n{i}", "2": f"n{i + 1}"}))
        k.add(Component(f"R{1000 + i}", "R", q("10 kohm"), {"1": f"n{i + 1}", "2": "0"}))
    return k


def _rejilla(rng, n):
    """Red aleatoria conexa con R, una V a tierra, I y a veces E o G."""
    nudos = [f"m{i}" for i in range(n)]
    piezas = [("V1", "V", q(f"{rng.randint(1, 20)} V"), {"+": nudos[0], "-": "0"})]
    k = 0
    for i in range(1, n):                       # árbol: todo conectado
        k += 1
        piezas.append((f"R{k}", "R", q(f"{rng.randint(1, 50) * 100} ohm"),
                       {"1": nudos[rng.randrange(i)], "2": nudos[i]}))
    for _ in range(n):                          # lazos y caminos a tierra
        k += 1
        a, b = rng.sample(nudos + ["0"], 2)
        piezas.append((f"R{k}", "R", q(f"{rng.randint(1, 50) * 100} ohm"), {"1": a, "2": b}))
    if rng.random() < 0.7:
        a, b = rng.sample(nudos, 2)
        piezas.append(("I1", "I", q(f"{rng.randint(1, 9)} mA"), {"+": a, "-": b}))
    extra = rng.choice(["", "", "E", "G"])
    a, b = rng.sample(nudos, 2)
    if extra == "E":
        piezas.append(("E1", "E", q("2"), {"+": a, "-": "0"}, {"cp": nudos[0], "cn": b}))
    elif extra == "G":
        piezas.append(("G1", "G", q("1 mS"), {"+": a, "-": "0"}, {"cp": b, "cn": "0"}))
    return _C(f"rejilla{n}", *piezas)


def _corpus_lineal():
    from test_circuits_ci6_corpus import CASOS
    out = []
    for nombre, fabrica in CASOS:
        k, analisis, _ = fabrica()
        if analisis.tipo == "OP" and sim_op.es_lineal(dc_equivalent(k)):
            out.append((nombre, dc_equivalent(k)))
    return out


def _circuitos():
    from test_circuits_ci6_rapido import _mixto      # R, V, I, E, G, H, F, O y T
    rng = random.Random(20261112)
    out = [("escalera 100", _escalera(100)), ("escalera I 30", _escalera(30, True)),
           ("mixto", _mixto())]
    out += [(f"rejilla {i}", _rejilla(rng, rng.randint(3, 12))) for i in range(25)]
    out += _corpus_lineal()
    return out


def _resueltos():
    out = []
    for nombre, k in _circuitos():
        try:
            inf = solver.resolver_dc(k)
        except Exception:  # noqa: BLE001 - una red aleatoria sin solución única no sirve
            continue
        out.append((nombre, k, inf.solucion))
    return out


RESUELTOS = _resueltos()


def _estropeadas(sol, rng):
    """La buena y tres estropeadas: una corriente, una tensión, las dos."""
    out = [sol]
    ci = sorted(sol.corrientes)
    tv = sorted(n for n, v in sol.tensiones.items() if v)
    if ci:
        cor = dict(sol.corrientes)
        k = rng.choice(ci)
        cor[k] = cor[k] + Fraction(1, 7)
        out.append(SolucionDC(tensiones=dict(sol.tensiones), corrientes=cor, metodo=sol.metodo))
    if tv:
        ten = dict(sol.tensiones)
        n = rng.choice(tv)
        ten[n] = ten[n] * Fraction(101, 100)
        out.append(SolucionDC(tensiones=ten, corrientes=dict(sol.corrientes), metodo=sol.metodo))
        if ci:
            out.append(SolucionDC(tensiones=ten, corrientes=out[1].corrientes, metodo=sol.metodo))
    return out


# ---------------------------------------------------------------- pruebas --

def test_hay_circuitos_variados():
    tipos = {c.type.upper() for _, k, _ in RESUELTOS for c in k.components}
    assert len(RESUELTOS) >= 40
    assert {"R", "V", "I", "E", "G", "H", "F", "O", "T"} <= tipos


@pytest.mark.parametrize("nombre,circuito,sol", RESUELTOS, ids=[r[0] for r in RESUELTOS])
def test_invariantes_igual_que_el_codigo_anterior(nombre, circuito, sol):
    rng = random.Random(nombre)
    ref = solver.clasifica(circuito, "DC_OP", None).ref
    hubo_fallo = False
    for s in _estropeadas(sol, rng):
        nuevo = _tuplas(verificacion._invariantes(circuito, s, ref).veredictos)
        viejo = _tuplas(_o_invariantes(circuito, s, ref))
        assert nuevo == viejo
        hubo_fallo = hubo_fallo or not all(v[1] for v in nuevo)
    # la buena cumple; si se estropeó algo, alguna comprobación lo ve
    assert all(v[1] for v in _tuplas(verificacion._invariantes(circuito, sol, ref).veredictos))
    if len(_estropeadas(sol, rng)) > 1:
        assert hubo_fallo


@pytest.mark.parametrize("nombre,circuito,sol", RESUELTOS, ids=[r[0] for r in RESUELTOS])
def test_kcl_de_la_reduccion_igual_que_el_codigo_anterior(nombre, circuito, sol):
    rng = random.Random(nombre + "kcl")
    ref = solver.clasifica(circuito, "DC_OP", None).ref
    for s in _estropeadas(sol, rng):
        cor = {k: v for k, v in s.corrientes.items()}
        res = []
        for f in (metodo_reduccion._comprueba_kcl, _o_comprueba_kcl):
            try:
                f(circuito, s.tensiones, cor, ref)
                res.append(None)
            except InvarianteRota as exc:
                res.append(str(exc))
        assert res[0] == res[1]


@pytest.mark.parametrize("nombre,circuito,sol", RESUELTOS[:12], ids=[r[0] for r in RESUELTOS[:12]])
def test_verifica_rechaza_una_solucion_estropeada(nombre, circuito, sol):
    """Fallo cerrado de punta a punta: con una corriente o una tensión
    cambiadas, el sello no sale."""
    from academic_core.domain.circuits.circuits.pasos import Traza
    perfil = solver.clasifica(circuito, "DC_OP", None)
    rng = random.Random(nombre + "sello")
    for s in _estropeadas(sol, rng)[1:]:
        with pytest.raises(InvarianteRota):
            verificacion.verifica(circuito, perfil, s, sol.metodo, Traza())


def test_transformador_estropeado_igual_que_el_codigo_anterior():
    """Las corrientes de los devanados de T entran en el balance con su signo:
    si una cambia, el desequilibrio sale igual que con el código anterior (en
    la solución buena las dos potencias se anulan y no lo distinguirían)."""
    nombre, k, sol = next(r for r in RESUELTOS if r[0] == "mixto")
    ref = solver.clasifica(k, "DC_OP", None).ref
    for leg, delta in (("T1:1", Fraction(1, 3)), ("T1:2", Fraction(-2, 5))):
        cor = dict(sol.corrientes)
        cor[leg] += delta
        s = SolucionDC(tensiones=dict(sol.tensiones), corrientes=cor, metodo=sol.metodo)
        nuevo = _tuplas(verificacion._invariantes(k, s, ref).veredictos)
        assert nuevo == _tuplas(_o_invariantes(k, s, ref))
        assert not all(v[1] for v in nuevo if v[0] == "balance de potencias")


def test_balance_de_potencias_lineales_igual_que_sum():
    for _, k, sol in RESUELTOS:
        pot, bal = sim_op.potencias_lineales(k, sol)
        assert bal == sum(pot.values(), Fraction(0)) == 0


def test_escala_igual_que_max():
    for _, _, sol in RESUELTOS:
        for dicts in ((sol.tensiones,), (sol.corrientes,), (sol.tensiones, sol.corrientes)):
            viejo = max((abs(Fraction(v)) for d in dicts for v in d.values()
                         if v is not None), default=Fraction(0))
            assert verificacion._escala(*dicts) == viejo
    assert verificacion._escala({}) == 0
    assert verificacion._escala({"a": None, "b": Fraction(-3, 2)}) == Fraction(3, 2)


# ------------------------------------------------------- sumas exactas --

def _fracciones(rng, n, denominadores):
    return [Fraction(rng.randint(-10 ** 30, 10 ** 30), rng.choice(denominadores))
            for _ in range(n)]


@pytest.mark.parametrize("semilla", range(40))
def test_suma_exacta_igual_que_sum(semilla):
    rng = random.Random(semilla)
    dens = [rng.randint(1, 10 ** rng.randint(1, 40)) for _ in range(rng.randint(1, 6))]
    vals = _fracciones(rng, rng.randint(0, 30), dens) + [rng.randint(-5, 5), 0, Fraction(0)]
    rng.shuffle(vals)
    assert suma_exacta(vals) == sum(vals, Fraction(0))
    assert suma_exacta(vals, absoluta=True) == sum((abs(v) for v in vals), Fraction(0))


def test_suma_exacta_cancelaciones_y_bordes():
    a = Fraction(10 ** 50 + 1, 3 * 10 ** 49 + 7)
    assert suma_exacta([a, -a]) == 0
    assert suma_exacta([a, -a], absoluta=True) == 2 * a
    assert suma_exacta([]) == 0
    assert suma_exacta([Fraction(1, 2), Fraction(1, 3), Fraction(-5, 6)]) == 0
    assert suma_exacta([Fraction(1, 2), Fraction(1, 3)]) == Fraction(5, 6)
    assert isinstance(suma_exacta([1, 2]), Fraction)
    from decimal import Decimal
    assert suma_exacta([Decimal("0.1"), Fraction(1, 10)]) == Fraction(1, 5)


def test_suma_exacta_rechaza_float():
    with pytest.raises(InvarianteRota):
        suma_exacta([Fraction(1, 2), 0.5])
    with pytest.raises(InvarianteRota):
        producto(Fraction(1, 2), 0.5)
    with pytest.raises(InvarianteRota):
        SumaExacta().anade(2, 0.25)


@pytest.mark.parametrize("semilla", range(30))
def test_suma_de_productos_igual_que_fraction(semilla):
    rng = random.Random(1000 + semilla)
    dens = [rng.randint(1, 10 ** 20) for _ in range(3)]
    acc, esperado = SumaExacta(), Fraction(0)
    for _ in range(rng.randint(0, 25)):
        fac = _fracciones(rng, rng.randint(1, 3), dens)
        p = Fraction(1)
        for f in fac:
            p *= f
        signo = acc.anade(*fac)
        assert signo == (p > 0) - (p < 0)
        esperado += p
    assert acc.valor() == esperado
    n, d = producto(Fraction(-2, 3), Fraction(9, 4), -1)
    assert d > 0 and Fraction(n, d) == Fraction(3, 2)


# ---------------------------------------------------------------- Gauss --

def _sistema(rng, n, densidad):
    a = [[Fraction(rng.randint(-9, 9), rng.randint(1, 5)) if rng.random() < densidad
          else Fraction(0) for _ in range(n)] for _ in range(n)]
    b = [Fraction(rng.randint(-9, 9), rng.randint(1, 3)) for _ in range(n)]
    return a, b


def _resuelve(f, a, b):
    try:
        return f(a, b)
    except ZeroDivisionError:
        return "singular"


@pytest.mark.parametrize("semilla", range(60))
def test_gauss_igual_que_el_anterior_denso_y_disperso(semilla):
    rng = random.Random(7000 + semilla)
    n = rng.randint(1, 25)
    a, b = _sistema(rng, n, rng.choice([0.1, 0.25, 0.5, 0.9]))
    if semilla % 5 == 0 and n > 1:              # rango deficiente
        a[-1] = [x + y for x, y in zip(a[0], a[1 % n])]
    esperado = _resuelve(_o_gauss, a, b)
    dispersa = [{j: v for j, v in enumerate(f) if v} for f in a]
    assert _resuelve(gauss, a, b) == esperado
    assert _resuelve(gauss, dispersa, b) == esperado
    d = solve_exact_denso(a, b)
    if esperado != "singular":
        assert list(d.solution) == esperado


def test_gauss_disperso_no_toca_la_entrada():
    a = [{0: Fraction(2), 1: Fraction(1)}, {0: Fraction(1), 1: Fraction(3)}]
    copia = [dict(f) for f in a]
    b = [Fraction(1), Fraction(2)]
    assert gauss(a, b) == [Fraction(1, 5), Fraction(3, 5)]
    assert a == copia and b == [Fraction(1), Fraction(2)]


def test_gauss_columna_vacia_es_singular():
    with pytest.raises(ZeroDivisionError):
        gauss([{0: Fraction(1)}, {0: Fraction(2)}], [Fraction(1), Fraction(2)])


def test_fmt_frac_igual_que_antes():
    """La misma escritura que antes de acelerarla, salvo (desde 2026-12-25) que una fracción de más de seis cifras se da solo en decimal."""
    from decimal import Decimal
    rng = random.Random(3)
    for _ in range(200):
        x = Fraction(rng.randint(-10 ** 40, 10 ** 40), rng.randint(1, 10 ** 40))
        cerca = f"{Decimal(x.numerator) / Decimal(x.denominator):.6g}"
        assert fmt_frac(x, "V") == f"{x.numerator if x.denominator == 1 else cerca} V"
        y = Fraction(rng.randint(-999999, 999999), rng.randint(2, 999999))
        cerca = f"{Decimal(y.numerator) / Decimal(y.denominator):.6g}"
        assert fmt_frac(y, "V") == (f"{y} V" if y.denominator == 1 else f"{y}≈{cerca} V")
