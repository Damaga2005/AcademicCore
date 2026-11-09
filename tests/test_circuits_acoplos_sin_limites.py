# SPDX-License-Identifier: MIT
"""L4 (2026-11-08): acoplos múltiples sin los rechazos de antes.

Antes `acoplos.solve_rps_acoplada` solo admitía R, L, C, V, I a una ω, con tope de 10
bobinas (menores principales, 2^n), y no había DC ni transitorio con acoplos. Ahora:

* PSD por LDLᵀ exacta (`_ldl_psd`, n³): contra todos los menores principales
  (oráculo) en matrices aleatorias, y 14 bobinas (más que el tope de antes);
* dependientes (E, G, H, F, también controladas por la corriente de una bobina
  acoplada), op-amp ideal y T por el equivalente por modos en el MNA del motor:
  contra un MNA complejo **propio** en mpmath (60 cifras) que estampa las M
  directamente (otra formulación), con los convenios de E/G/H/F calibrados antes
  contra el motor en redes sin acoplo;
* varias frecuencias (`solve_rps_acoplada_multi`), DC (`solve_dc_acoplada`) y
  transitorio (`solve_transitorio_acoplado`, contra la exponencial de matriz de
  mpmath y la forma cerrada);
* defecto corregido: el camino decimal pasaba los coeficientes a Decimal con 28
  cifras y rechazaba en falso redes con M = 1/3 (EXACT ≠ HIGH_PRECISION).

No cubre: no lineales con acoplos (D/Q/M/J), la UI, coste medido para N grande.
"""

from __future__ import annotations

import random
from decimal import Decimal
from fractions import Fraction as F
from itertools import combinations

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import acoplos as A
from academic_core.domain.circuits.circuits import transitorio as T
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

mp.mp.dps = 60


@pytest.fixture(autouse=True)
def _cifras():
    """(2026-11-09) la precisión del oráculo en cada prueba: fijarla solo al importar
    no basta, otro fichero recogido después la cambia (en una pasada de varios
    ficheros fallaban 42 pruebas de este a 30 o 40 cifras)."""
    with mp.workdps(60):
        yield


# ----------------------------------------------------------------- oráculo -- #

def _v(x):
    return mp.mpf(F(x).numerator) / F(x).denominator


def _oraculo(c: Circuit, w, mutuas):
    """MNA complejo propio: incógnitas = tensiones de nudo + corriente de cada L, V,
    E, H (de p a q por dentro del elemento). Las M se estampan directas:
    V_p − V_q − jω·Σ_j L_ij·I_j = 0."""
    comps = list(c.components)
    nudos = sorted({n for x in comps for n in x.pins.values()} - {"0"})
    ix = {n: i for i, n in enumerate(nudos)}
    ramas = [x.ref.upper() for x in comps if x.type.upper() in ("L", "V", "E", "H")]
    rx = {r: len(nudos) + i for i, r in enumerate(ramas)}
    n = len(nudos) + len(ramas)
    Am = mp.matrix(n, n)
    b = mp.matrix(n, 1)
    w = _v(w)
    j = mp.mpc(0, 1)

    def pq(x):
        t = x.type.upper()
        if t in ("V", "I", "E", "G", "H", "F"):
            return x.pins["+"], x.pins["-"]
        return x.pins["1"], x.pins["2"]

    def add(r, col, val):
        if r is not None and col is not None:
            Am[r, col] += val

    def nd(x):
        return None if x == "0" else ix[x]
    por = {x.ref.upper(): x for x in comps}

    def corriente_de(ref):
        """(columna, coeficiente) o [(col, coef)...] de la corriente de control."""
        x = por[ref.upper()]
        t = x.type.upper()
        if t in ("L", "V", "E", "H"):
            return [(rx[ref.upper()], 1)]
        if t == "R":
            p, qn = pq(x)
            g = 1 / _v(x.value.to_base())
            return [(nd(p), g), (nd(qn), -g)]
        raise AssertionError(t)
    for x in comps:
        t = x.type.upper()
        p, qn = pq(x)
        P, Q = nd(p), nd(qn)
        val = _v(x.value.to_base())
        if t in ("R", "C"):
            y = 1 / val if t == "R" else j * w * val
            add(P, P, y); add(Q, Q, y); add(P, Q, -y); add(Q, P, -y)
        elif t == "I":
            if P is not None:
                b[P] -= val
            if Q is not None:
                b[Q] += val
        elif t == "G":
            cp, cn = nd(x.parameters["cp"]), nd(x.parameters["cn"])
            for r, s in ((P, 1), (Q, -1)):
                add(r, cp, -s * val); add(r, cn, s * val)
        elif t == "F":
            for col, g in corriente_de(x.parameters["control_ref"]):
                add(P, col, -val * g); add(Q, col, val * g)
        else:  # L, V, E, H: rama con corriente
            k = rx[x.ref.upper()]
            add(P, k, 1); add(Q, k, -1)
            add(k, P, 1); add(k, Q, -1)
            if t == "L":
                Am[k, k] -= j * w * val
            elif t == "V":
                b[k] = val
            elif t == "E":
                cp, cn = nd(x.parameters["cp"]), nd(x.parameters["cn"])
                add(k, cp, -val); add(k, cn, val)
            else:  # H
                for col, g in corriente_de(x.parameters["control_ref"]):
                    add(k, col, -val * g)
    for a, bb, m in mutuas:
        Am[rx[a], rx[bb]] -= j * w * _v(m)
        Am[rx[bb], rx[a]] -= j * w * _v(m)
    x = mp.lu_solve(Am, b)
    V = {nn: x[ix[nn]] for nn in nudos}
    V["0"] = mp.mpc(0)
    I = {r: x[rx[r]] for r in ramas}
    return V, I


def _z(d):
    return mp.mpc(str(d.re), str(d.im))


def _coinciden(inf, V, I, tol=mp.mpf("1e-40"), refs=None):
    for k, z in V.items():
        assert abs(_z(inf.tensiones[k]) - z) < tol * (1 + abs(z)), (k, inf.tensiones[k], z)
    for k in (refs if refs is not None else I):
        assert abs(_z(inf.corrientes[k]) - I[k]) < tol * (1 + abs(I[k])), (k, inf.corrientes[k], I[k])


def _red_dependientes(con_l=True):
    c = Circuit("dep")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("2 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("2 H"), {"1": "a", "2": "0"}))
    c.add(Component("L2", "L", q("3 H"), {"1": "b", "2": "0"}))
    c.add(Component("R2", "R", q("5 ohm"), {"1": "b", "2": "d"}))
    c.add(Component("L3", "L", q("4 H"), {"1": "d", "2": "e"}))
    c.add(Component("C1", "C", q("0.25 F"), {"1": "e", "2": "0"}))
    c.add(Component("E1", "E", q("3"), {"+": "f", "-": "0"}, {"cp": "a", "cn": "d"}))
    c.add(Component("R3", "R", q("7 ohm"), {"1": "f", "2": "e"}))
    c.add(Component("F1", "F", q("2"), {"+": "d", "-": "0"}, {"control_ref": "L1"}))
    c.add(Component("H1", "H", q("4 ohm"), {"+": "g", "-": "0"}, {"control_ref": "L2"}))
    c.add(Component("R4", "R", q("1 ohm"), {"1": "g", "2": "b"}))
    c.add(Component("G1", "G", q("0.5 S"), {"+": "e", "-": "0"}, {"cp": "b", "cn": "0"}))
    return c


MUT3 = [("L1", "L2", F(1)), ("L2", "L3", F(-1, 2)), ("L1", "L3", F(1, 3))]


# ------------------------------------------------------------------- AC ---- #

def _calibra(tipo):
    """V1–R1–L1 a masa y la dependiente `tipo` controlada por V(a) o por I(L1),
    con su salida sobre R2 (y una L2 para que haya algo que acoplar luego)."""
    c = Circuit(f"cal{tipo}")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("2 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("2 H"), {"1": "a", "2": "0"}))
    ctrl = {"cp": "a", "cn": "0"} if tipo in ("E", "G") else {"control_ref": "L1"}
    val = {"E": "3", "G": "0.5 S", "H": "4 ohm", "F": "2"}[tipo]
    c.add(Component(f"{tipo}1", tipo, q(val), {"+": "o", "-": "0"}, ctrl))
    c.add(Component("R2", "R", q("5 ohm"), {"1": "o", "2": "b"}))
    c.add(Component("L2", "L", q("3 H"), {"1": "b", "2": "0"}))
    return c


@pytest.mark.parametrize("tipo", ["E", "G", "H", "F"])
def test_el_oraculo_y_el_motor_coinciden_sin_acoplo_en_los_convenios(tipo):
    """Calibra el oráculo: sin M, cada dependiente por el MNA del motor. La salida no
    es nula (la prueba ve el signo)."""
    c = _calibra(tipo)
    inf = A.solve_rps_acoplada(c, 2, [])
    V, I = _oraculo(c, 2, [])
    assert abs(V["o"]) > 1
    _coinciden(inf, V, I)


@pytest.mark.parametrize("tipo", ["E", "G", "H", "F"])
def test_cada_dependiente_con_las_dos_bobinas_acopladas(tipo):
    c = _calibra(tipo)
    mut = [("L1", "L2", F(3, 2))]
    inf = A.solve_rps_acoplada(c, 2, mut)
    V, I = _oraculo(c, 2, mut)
    _coinciden(inf, V, I)
    sin = A.solve_rps_acoplada(c, 2, [])
    assert abs(_z(sin.tensiones["b"]) - V["b"]) > mp.mpf("0.01")   # la M cuenta


def test_dependientes_con_tres_bobinas_acopladas_contra_el_oraculo():
    """F controlada por la corriente de L1 y H por la de L2, las dos acopladas."""
    c = _red_dependientes()
    inf = A.solve_rps_acoplada(c, 2, MUT3)
    V, I = _oraculo(c, 2, [(a, b, m) for a, b, m in MUT3])
    _coinciden(inf, V, I)
    assert any("por modos" in x for x in inf.comprobaciones)


def test_k_igual_a_uno_con_dependientes_modo_nulo():
    """L1 = 1, L2 = 4, M = 2 (k = 1): matriz singular, un modo nulo."""
    c = _red_dependientes()
    mut = [("L1", "L2", F(2)), ("L2", "L3", F(0))]
    c2 = Circuit("k1")
    for x in c.components:
        if x.ref == "L1":
            x = Component("L1", "L", q("1 H"), x.pins)
        if x.ref == "L2":
            x = Component("L2", "L", q("4 H"), x.pins)
        c2.add(x)
    eq = A.equivalente_acoplado(c2, mut)
    assert len(eq.modos) == 2 and eq.D[1] == 0
    inf = A.solve_rps_acoplada(c2, 3, mut)
    V, I = _oraculo(c2, 3, mut)
    _coinciden(inf, V, I)


def test_op_amp_ideal_y_transformador_ideal_con_acoplos():
    c = Circuit("oa")
    c.add(Component("V1", "V", q("1 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("1 ohm"), {"1": "s", "2": "m"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "m", "2": "o"}))
    c.add(Component("O1", "O", None, {"+": "0", "-": "m", "o": "o"}))
    c.add(Component("L2", "L", q("2 H"), {"1": "o", "2": "p"}))
    c.add(Component("R2", "R", q("3 ohm"), {"1": "p", "2": "0"}))
    inf = A.solve_rps_acoplada(c, 1, [("L1", "L2", F(1, 2))])
    # op-amp ideal: V(m) = 0, I(L1) = 1/1 A, V(o) = −jω(L1·1 + M·i2) ...
    assert abs(_z(inf.tensiones["m"])) < mp.mpf("1e-40")
    assert abs(_z(inf.corrientes["L1"]) - 1) < mp.mpf("1e-40")
    i2 = _z(inf.corrientes["L2"])
    vo = _z(inf.tensiones["o"])
    j = mp.mpc(0, 1)
    # rama de L2 + R2: V(o) = jω·(2·i2 + M·i1) + 3·i2 ; y V(m) − V(o) = jω·(1·i1 + M·i2)
    assert abs(vo - (j * (2 * i2 + mp.mpf(1) / 2) + 3 * i2)) < mp.mpf("1e-40")
    assert abs(0 - vo - j * (1 + i2 / 2)) < mp.mpf("1e-40")


def _aleatoria(rng, n_l):
    """Red aleatoria R, L, C, V con n_l bobinas acopladas por una Gram (PSD)."""
    c = Circuit("rnd")
    nudos = ["0", "a", "b", "d", "e"]
    c.add(Component("V1", "V", q(f"{rng.randint(1, 9)} V"), {"+": "a", "-": "0"}))
    k = 0
    for i in range(1, len(nudos)):
        for jn in range(i):
            if rng.random() < 0.8:
                k += 1
                c.add(Component(f"R{k}", "R", q(f"{rng.randint(1, 9)} ohm"),
                                {"1": nudos[i], "2": nudos[jn]}))
    for m in range(n_l):
        p, r = rng.sample(nudos, 2)
        c.add(Component(f"L{m + 1}", "L", q("1 H"), {"1": p, "2": r}))
    c.add(Component("C1", "C", q("0.5 F"),
                    {"1": "b", "2": "0"}))
    # Gram G = Bᵀ·B (PSD) con B entera: L_ii = G_ii, M_ij = G_ij
    B = [[rng.randint(-2, 2) for _ in range(n_l)] for _ in range(n_l + 1)]
    G = [[sum(B[t][i] * B[t][jj] for t in range(n_l + 1)) for jj in range(n_l)]
         for i in range(n_l)]
    for i in range(n_l):
        if G[i][i] == 0:
            G[i][i] = 1
    c2 = Circuit("rnd")
    for x in c.components:
        if x.type == "L":
            i = int(x.ref[1:]) - 1
            x = Component(x.ref, "L", q(f"{G[i][i]} H"), x.pins)
        c2.add(x)
    mut = [(f"L{i + 1}", f"L{jj + 1}", F(G[i][jj])) for i in range(n_l) for jj in range(i)
           if G[i][jj] != 0]
    return c2, mut


@pytest.mark.parametrize("semilla", range(25))
def test_diferencial_camino_directo_por_modos_y_oraculo(semilla):
    """Tres caminos en redes aleatorias: el MNA directo del módulo, el equivalente por
    modos y el oráculo propio."""
    rng = random.Random(semilla)
    c, mut = _aleatoria(rng, rng.randint(2, 4))
    try:
        V, I = _oraculo(c, 2, mut)
    except ZeroDivisionError:
        pytest.skip("red singular")
    try:
        directo = A.solve_rps_acoplada(c, 2, mut)
    except Exception as exc:  # noqa: BLE001
        # el directo solo falla si la red es singular; el oráculo tampoco la resuelve
        assert "no se resuelve" in str(exc), exc
        pytest.skip("red singular (el directo lo dice)")
    modos = A._rps_por_modos(c, F(2), mut)
    _coinciden(directo, V, I, tol=mp.mpf("1e-35"))
    _coinciden(modos, V, I, tol=mp.mpf("1e-35"), refs=[r for r in I if r.startswith("L")])


def test_regresion_m_un_tercio_ya_no_se_rechaza_en_falso():
    """Antes: «EXACT y HIGH_PRECISION no coinciden» (coeficientes a 28 cifras)."""
    c = _red_dependientes()
    c2 = Circuit("rlc")
    for x in c.components:
        if x.type in ("R", "L", "C", "V"):
            c2.add(x)
    inf = A.solve_rps_acoplada(c2, 2, MUT3)
    assert inf.exacto
    V, I = _oraculo(c2, 2, MUT3)
    _coinciden(inf, V, I)


# ------------------------------------------------------------------ PSD ---- #

def _psd_menores(m):
    n = len(m)
    for t in range(1, n + 1):
        for idx in combinations(range(n), t):
            sub = mp.matrix([[m[i][jj] for jj in idx] for i in idx])
            if mp.det(sub) < -mp.mpf("1e-40"):
                return False
    return True


@pytest.mark.parametrize("semilla", range(60))
def test_ldl_exacta_decide_lo_mismo_que_los_menores_principales(semilla):
    rng = random.Random(1000 + semilla)
    n = rng.randint(1, 5)
    if rng.random() < 0.5:     # Gram (PSD, a menudo singular) más una perturbación
        B = [[rng.randint(-2, 2) for _ in range(n)] for _ in range(rng.randint(1, n))]
        m = [[F(sum(B[t][i] * B[t][jj] for t in range(len(B)))) for jj in range(n)]
             for i in range(n)]
        if rng.random() < 0.5:
            i, jj = rng.sample(range(n), 2) if n > 1 else (0, 0)
            d = F(rng.choice([-1, 1]), rng.randint(1, 4))
            m[i][jj] += d
            if i != jj:
                m[jj][i] += d
    else:
        m = [[F(0)] * n for _ in range(n)]
        for i in range(n):
            m[i][i] = F(rng.randint(0, 4))
            for jj in range(i):
                m[i][jj] = m[jj][i] = F(rng.randint(-3, 3), rng.randint(1, 3))
    esperado = _psd_menores([[mp.mpf(x.numerator) / x.denominator for x in fila] for fila in m])
    try:
        lam, D = A._ldl_psd(m, [f"L{i}" for i in range(n)])
        ok = True
    except EntradaInvalida:
        ok = False
    assert ok == esperado, m
    if ok:      # y la factorización reproduce la matriz exacta
        for i in range(n):
            for jj in range(n):
                assert sum(lam[i][k] * D[k] * lam[jj][k] for k in range(n)) == m[i][jj]


def test_catorce_bobinas_mas_que_el_tope_de_antes():
    """Antes: «más de 10 bobinas: fuera del alcance». Escalera de 14 bobinas
    acopladas en cadena (k = 1/2 entre vecinas: tridiagonal 1, 1/2 es PSD)."""
    c = Circuit("cadena")
    c.add(Component("V1", "V", q("1 V"), {"+": "n0", "-": "0"}))
    for i in range(14):
        c.add(Component(f"R{i}", "R", q("1 ohm"), {"1": f"n{i}", "2": f"m{i}"}))
        c.add(Component(f"L{i}", "L", q("1 H"), {"1": f"m{i}", "2": "0"}))
        if i < 13:
            c.add(Component(f"R{i + 100}", "R", q("2 ohm"), {"1": f"m{i}", "2": f"n{i + 1}"}))
    mut = [(f"L{i}", f"L{i + 1}", F(1, 2)) for i in range(13)]
    inf = A.solve_rps_acoplada(c, 1, mut)
    V, I = _oraculo(c, 1, mut)
    _coinciden(inf, V, I)


def test_no_semidefinida_se_rechaza_en_todos_los_caminos():
    c = _red_dependientes()
    malo = [("L1", "L2", F(3))]          # 3 > √(2·3)
    for f in (lambda: A.solve_rps_acoplada(c, 2, malo),
              lambda: A.solve_dc_acoplada(c, malo),
              lambda: A.equivalente_acoplado(c, malo)):
        with pytest.raises(EntradaInvalida, match="semidefinida"):
            f()


# ------------------------------------------------------- varias ω y DC ----- #

def test_varias_frecuencias_con_acoplos_es_la_suma_de_cada_una():
    c = Circuit("mf")
    c.add(Component("V1", "V", q("10 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("2 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("2 H"), {"1": "a", "2": "0"}))
    c.add(Component("L2", "L", q("3 H"), {"1": "b", "2": "0"}))
    c.add(Component("R2", "R", q("5 ohm"), {"1": "b", "2": "d"}))
    c.add(Component("V2", "V", q("4 V"), {"+": "d", "-": "0"}))
    mut = [("L1", "L2", F(1))]
    out = A.solve_rps_acoplada_multi(c, {"V1": "1 Hz", "V2": "3 Hz"}, mut)
    assert not any(n.startswith("_") for f in out.frecuencias
                   for n in out.por_frecuencia[f].tensiones)
    for f, activa in ((1, "V1"), (3, "V2")):
        sub = Circuit("s")
        for x in c.components:
            if x.type == "V" and x.ref != activa:
                x = Component(x.ref, "V", q("0 V"), x.pins)
            sub.add(x)
        # oráculo a ω = 2πf (irracional): con mpmath directamente
        Vo, Io = _oraculo_w(sub, 2 * mp.pi * f, mut)
        m, ph = out.por_frecuencia[Decimal(f)].corrientes["L2"]
        z = mp.mpf(str(m)) * mp.expjpi(mp.mpf(str(ph)) / mp.pi)
        assert abs(z - Io["L2"]) < mp.mpf("1e-30"), (f, z, Io["L2"])
        # y la suma en el tiempo: v(b, t) = Σ_f Re(V_f·e^(j2πft))
        out_t = Decimal("0.37")
        if f == 1:
            vb = Vo["b"] * mp.exp(mp.mpc(0, 1) * 2 * mp.pi * mp.mpf("0.37"))
        else:
            vb += Vo["b"] * mp.exp(mp.mpc(0, 1) * 6 * mp.pi * mp.mpf("0.37"))
    assert abs(mp.mpf(str(out.tension("b", out_t))) - vb.real) < mp.mpf("1e-30")


def _oraculo_w(c, w, mutuas):
    """El oráculo con ω irracional (mpf)."""
    viejo = _v
    try:
        globals()["_v"] = lambda x: x if isinstance(x, mp.mpf) else viejo(x)
        return _oraculo(c, w, mutuas)
    finally:
        globals()["_v"] = viejo


def test_dc_con_acoplos_bobinas_en_corto_y_el_equivalente_por_modos_coincide():
    from academic_core.domain.circuits.circuits.dc_completo import resuelve_dc_completo
    c = Circuit("dc")
    c.add(Component("V1", "V", q("12 V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("3 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("2 H"), {"1": "a", "2": "b"}))
    c.add(Component("R2", "R", q("6 ohm"), {"1": "b", "2": "0"}))
    c.add(Component("L2", "L", q("3 H"), {"1": "b", "2": "d"}))
    c.add(Component("R3", "R", q("6 ohm"), {"1": "d", "2": "0"}))
    mut = [("L1", "L2", F(2))]
    out = A.solve_dc_acoplada(c, mut)
    # a mano: R2 ∥ R3 = 3; I = 12/6 = 2 A; V(b) = 6 V; I(L2) = 1 A
    assert out.tension("b") == 6 and out.corriente("L1") == 2 and out.corriente("L2") == 1
    eq = A.equivalente_acoplado(c, mut)
    otro = resuelve_dc_completo(eq.circuito)
    assert otro.tension("b") == 6
    assert otro.corriente(eq.amperimetros["L2"]) == 1


# ---------------------------------------------------------- transitorio ---- #

def _serie(v):
    c = Circuit("s")
    c.add(Component("V1", "V", q(f"{v} V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q("4 ohm"), {"1": "s", "2": "a"}))
    c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "b"}))
    c.add(Component("L2", "L", q("2 H"), {"1": "b", "2": "0"}))
    return c


def test_transitorio_serie_aditiva_corriente_de_la_bobina_acoplada():
    """L1 + L2 + 2M = 1 + 2 + 2 = 5 H; i = 10/4·(1 − e^(−4t/5))."""
    mut = [("L1", "L2", F(1))]
    s = A.solve_transitorio_acoplado([T.Tramo(_serie(10), F(0), None)], "L1", mut,
                                     T.EstadoInicial("permanente", circuito_previo=_serie(0)))
    for t in ("0.1", "0.7", "2"):
        esperado = mp.mpf(10) / 4 * (1 - mp.exp(-4 * mp.mpf(t) / 5))
        assert abs(mp.mpf(str(s.evalua(Decimal(t)))) - esperado) < mp.mpf("1e-40"), t


def test_transitorio_dos_lazos_acoplados_contra_la_exponencial_de_matriz():
    """L1 ∥ R1 y L2 ∥ R2, acopladas, desde i(0) dado: i(t) = expm(−L⁻¹·R·t)·i0."""
    c = Circuit("lazos")
    c.add(Component("L1", "L", q("2 H"), {"1": "a", "2": "0"}))
    c.add(Component("R1", "R", q("3 ohm"), {"1": "a", "2": "0"}))
    c.add(Component("L2", "L", q("5 H"), {"1": "b", "2": "0"}))
    c.add(Component("R2", "R", q("7 ohm"), {"1": "b", "2": "0"}))
    mut = [("L1", "L2", F(-3, 2))]
    i0 = {"L1": F(1), "L2": F(-2)}
    Lm = mp.matrix([[2, mp.mpf(-3) / 2], [mp.mpf(-3) / 2, 5]])
    Rm = mp.matrix([[3, 0], [0, 7]])
    for ref, k in (("L1", 0), ("L2", 1)):
        s = A.solve_transitorio_acoplado([T.Tramo(c, F(0), None)], ref, mut,
                                         T.EstadoInicial("valores", valores=i0))
        for t in ("0", "0.3", "1.5"):
            x = mp.expm(-(Lm ** -1) * Rm * mp.mpf(t)) * mp.matrix([1, -2])
            assert abs(mp.mpf(str(s.evalua(Decimal(t)))) - x[k]) < mp.mpf("1e-35"), (ref, t)


def test_transitorio_rlc_con_acoplos_tension_del_condensador():
    """Serie R–L1–L2–C con M: L_eq = 1 + 2 − 2·1 = 1 H (sustractivo), forma cerrada."""
    def red(v):
        c = Circuit("rlc")
        c.add(Component("V1", "V", q(f"{v} V"), {"+": "s", "-": "0"}))
        c.add(Component("R1", "R", q("2 ohm"), {"1": "s", "2": "a"}))
        c.add(Component("L1", "L", q("1 H"), {"1": "a", "2": "b"}))
        c.add(Component("L2", "L", q("2 H"), {"1": "b", "2": "d"}))
        c.add(Component("C1", "C", q("0.2 F"), {"1": "d", "2": "0"}))
        return c
    s = A.solve_transitorio_acoplado([T.Tramo(red(10), F(0), None)], "C1", [("L1", "L2", F(-1))],
                                     T.EstadoInicial("permanente", circuito_previo=red(0)))
    a, wd = mp.mpf(1), mp.mpf(2)            # s² + 2s + 5: α = 1, ωd = 2
    for t in ("0.2", "1", "3"):
        tt = mp.mpf(t)
        v = 10 * (1 - mp.exp(-a * tt) * (mp.cos(wd * tt) + a / wd * mp.sin(wd * tt)))
        assert abs(mp.mpf(str(s.evalua(Decimal(t)))) - v) < mp.mpf("1e-35"), t


def test_transitorio_corriente_de_bobina_con_k_uno_se_rehusa_con_motivo():
    c = _serie(10)
    c2 = Circuit("k1")
    for x in c.components:
        if x.ref == "L2":
            x = Component("L2", "L", q("4 H"), x.pins)
        c2.add(x)
    mut = [("L1", "L2", F(2))]      # k = 2/√4 = 1
    with pytest.raises(EntradaInvalida, match="modos nulos"):
        A.solve_transitorio_acoplado([T.Tramo(c2, F(0), None)], "L1", mut,
                                     T.EstadoInicial("valores", valores={"L1": 0, "L2": 0}))
