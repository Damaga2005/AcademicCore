# SPDX-License-Identifier: MIT
"""DL-8b: preset/clear y flanco, maestro-esclavo, registros, contadores asíncronos,
memorias, metaestabilidad, plantillas, texto de FSM, biestables en el motor ampliado y en el
lienzo, traza E0 ``digital.fsm-synthesis`` y el servicio de la pestaña «Secuencial».

Oráculos (independientes del código probado; ninguno reutiliza sus ecuaciones):

- biestables: las ecuaciones características de los libros (Q⁺ = D, T ⊕ Q, JQ' + K'Q,
  S + R'Q) escritas aquí, con PRE'/CLR' activas a 0 por delante;
- maestro-esclavo de puertas: el D de flanco del comportamiento;
- registros: una lista de Python desplazada a mano;
- contador asíncrono: k mod N en los instantes asentados, y la cuenta de los libros del
  estado transitorio N;
- memorias: ``dict`` y ``collections.deque`` con operaciones aleatorias;
- MTBF: la fórmula escrita con ``math.exp`` (comparación relativa 1e-12) y monotonía;
- detector de secuencia: búsqueda de subcadenas en la secuencia entera;
- síntesis: ``distinguir`` entre la FSM y el circuito **dibujado** simulado en el motor.
"""

from __future__ import annotations

import itertools
import math
import random
from collections import deque
from decimal import Decimal as D
from itertools import product

import pytest

from academic_core.domain.digital.seq import asincrono as A
from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import memorias as M
from academic_core.domain.digital.seq import metaestabilidad as MT
from academic_core.domain.digital.seq import plantillas as PL
from academic_core.domain.digital.seq import registros as R
from academic_core.domain.digital.seq.texto import a_texto, desde_texto
from academic_core.domain.entities import DomainError
from academic_core.domain.execution.model import EventKind
from academic_core.errors import AcademicCoreError, ValidationError

# --- referencia de biestables ---------------------------------------------------------


def _car(tipo, q, p):
    if tipo == "D":
        return p["D"]
    if tipo == "T":
        return p["T"] ^ q
    if tipo == "JK":
        return (p["J"] & (1 - q)) | ((1 - p["K"]) & q)
    if p["S"] and p["R"]:
        return None
    return p["S"] | ((1 - p["R"]) & q)


@pytest.mark.parametrize("tipo", B.TIPOS)
@pytest.mark.parametrize("flanco", B.FLANCOS)
def test_paso_asincrono_exhaustivo(tipo, flanco):
    pines = B.PINES[tipo]
    for q, ca, c, pre, clr, *vals in product((0, 1), repeat=5 + len(pines)):
        p = dict(zip(pines, vals, strict=True))
        qq, qn, mot = B.paso_asincrono(tipo, q, ca, c, p, pre, clr, flanco)
        if not pre and not clr:
            assert (qq, qn, mot) == (1, 1, "prohibida")
        elif not pre:
            assert (qq, qn, mot) == (1, 0, "preset")
        elif not clr:
            assert (qq, qn, mot) == (0, 1, "clear")
        elif (ca, c) == ((0, 1) if flanco == "asc" else (1, 0)):
            esperado = _car(tipo, q, p)
            if esperado is None:
                assert (qq, mot) == (q, "flanco prohibido")
            else:
                assert (qq, qn, mot) == (esperado, 1 - esperado, "flanco")
        else:
            assert (qq, qn, mot) == (q, 1 - q, "conserva")


def test_simular_biestable_aleatorio_contra_referencia():
    rnd = random.Random(81)
    for _ in range(300):
        tipo = rnd.choice(B.TIPOS)
        flanco = rnd.choice(B.FLANCOS)
        ms = []
        for _ in range(rnd.randint(1, 30)):
            m = {"CLK": rnd.randint(0, 1), **{p: rnd.randint(0, 1) for p in B.PINES[tipo]}}
            if tipo == "SR" and m["S"] and m["R"]:
                m["R"] = 0
            if rnd.random() < 0.15:
                m["PRE'"] = 0
            elif rnd.random() < 0.15:
                m["CLR'"] = 0
            ms.append(m)
        q0 = rnd.randint(0, 1)
        got = [q for q, _ in B.simular_biestable(tipo, ms, q0, flanco)]
        q, ant, ref = q0, ms[0]["CLK"], []
        for m in ms:
            if m.get("PRE'", 1) == 0:
                q = 1
            elif m.get("CLR'", 1) == 0:
                q = 0
            elif (ant, m["CLK"]) == ((0, 1) if flanco == "asc" else (1, 0)):
                q = _car(tipo, q, m)
            ref.append(q)
            ant = m["CLK"]
        assert got == ref


def test_simular_biestable_errores():
    with pytest.raises(ValidationError):
        B.simular_biestable("D", [{"D": 1}])
    with pytest.raises(ValidationError):
        B.simular_biestable("JK", [{"CLK": 0, "J": 1}])
    with pytest.raises(ValidationError):
        B.paso_asincrono("D", 0, 0, 1, {"D": 1}, flanco="ambos")
    with pytest.raises(ValidationError):
        B.paso_asincrono("D", 2, 0, 1, {"D": 1})


def test_maestro_esclavo_igual_al_d_de_flanco():
    rnd = random.Random(7)
    for _ in range(200):
        n = rnd.randint(1, 40)
        ms = [(rnd.randint(0, 1), rnd.randint(0, 1)) for _ in range(n)]
        q0 = rnd.randint(0, 1)
        got = B.maestro_esclavo_d(ms, q0)
        ref = B.simular_biestable("D", [{"D": d, "CLK": c} for d, c in ms], q0)
        assert [g["Q"] for g in got] == [q for q, _ in ref]
        assert all(g["Q'"] == 1 - g["Q"] and g["Qm'"] == 1 - g["Qm"] for g in got)


def test_maestro_esclavo_maestro_transparente_con_reloj_bajo():
    out = B.maestro_esclavo_d([(1, 0), (0, 0), (1, 0)])
    assert [o["Qm"] for o in out] == [1, 0, 1] and all(o["Q"] == 0 for o in out)


# --- registros contra una lista ------------------------------------------------------


def _codigo_a_bits(c, n):
    return [(c >> (n - 1 - i)) & 1 for i in range(n)]   # [Q(n-1), …, Q0]


@pytest.mark.parametrize("modo", R.MODOS)
def test_desplazamiento_contra_lista(modo):
    rnd = random.Random(hash(modo) & 0xFFFF)
    n = 4
    c = R.desplazamiento(n, modo)
    for _ in range(40):
        reg = [0] * n
        cod = 0
        for _ in range(12):
            env = {e: rnd.randint(0, 1) for e in c.entradas}
            comb = 0
            for e in c.entradas:
                comb = (comb << 1) | env[e]
            sig, sal = C.paso(c, cod, comb)
            esperado_sal = "".join(map(str, reg)) if modo in ("SIPO", "PIPO") else str(reg[-1])
            assert sal == esperado_sal
            if env.get("L"):
                reg = [env[f"I{k}"] for k in range(n - 1, -1, -1)]
            else:
                reg = [env["E"]] + reg[:-1]
            assert _codigo_a_bits(sig, n) == reg
            cod = sig


def test_universal_contra_lista():
    rnd = random.Random(3)
    n = 4
    c = R.universal(n)
    reg, cod = [0] * n, 0
    for _ in range(500):
        env = {e: rnd.randint(0, 1) for e in c.entradas}
        comb = 0
        for e in c.entradas:
            comb = (comb << 1) | env[e]
        sig, sal = C.paso(c, cod, comb)
        assert sal == "".join(map(str, reg))
        s = (env["S1"], env["S0"])
        if s == (0, 1):
            reg = [env["R"]] + reg[:-1]
        elif s == (1, 0):
            reg = reg[1:] + [env["L"]]
        elif s == (1, 1):
            reg = [env[f"I{k}"] for k in range(n - 1, -1, -1)]
        assert _codigo_a_bits(sig, n) == reg
        cod = sig


def test_paralelo_y_limites():
    c = R.paralelo(3)
    assert C.paso(c, 0b101, 0b0110)[0] == 0b101      # L = 0 conserva
    assert C.paso(c, 0b101, 0b1110)[0] == 0b110      # L = 1 carga
    assert C.paso(R.paralelo(3, carga=False), 0, 0b011)[0] == 0b011
    for f in (lambda: R.universal(5), lambda: R.desplazamiento(7, "PISO"),
              lambda: R.desplazamiento(1, "SISO"), lambda: R.desplazamiento(4, "XX"),
              lambda: R.paralelo(8)):
        with pytest.raises(ValidationError):
            f()


# --- contadores asíncronos -----------------------------------------------------------


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5])
def test_contador_asincrono_asentado(n):
    # periodo/2 > n·tpd: el rizado termina antes del instante de muestreo (si no, la muestra
    # cae en mitad de la propagación, que es justo el límite de frecuencia del contador)
    s = A.simular(A.contador(n), 2 * n + 4, 3 * (1 << n))
    vals = [int(c, 2) for c in s.asentados]
    assert vals == [k % (1 << n) for k in range(len(vals))]


@pytest.mark.parametrize("n", [2, 3, 4])
def test_contador_asincrono_descendente(n):
    s = A.simular(A.contador(n, "desc"), 2 * n + 4, 2 * (1 << n))
    vals = [int(c, 2) for c in s.asentados]
    assert vals == [(-k) % (1 << n) for k in range(len(vals))]


@pytest.mark.parametrize("n,mod", [(3, 5), (4, 10), (4, 12), (3, 2), (4, 15)])
def test_contador_modulo_y_transitorio(n, mod):
    s = A.simular(A.contador(n, modulo=mod, tpd=1, tpd_clr=2), 20, 3 * mod)
    vals = [int(c, 2) for c in s.asentados]
    assert vals == [k % mod for k in range(len(vals))]
    # el estado N aparece (transitorio) y dura tpd_clr
    trans = [(c, d) for _, c, d in s.transitorios if int(c, 2) == mod]
    assert trans and all(d == 2 for _, d in trans)


def test_contador_rizado_transitorios_de_propagacion():
    """De 0111 a 1000 pasan por 0110, 0100, 0000 (cada etapa tarda tpd): estados de 1 tpd."""
    s = A.simular(A.contador(4, tpd=1), 20, 8)
    t0 = next(t for t, c in s.estados if c == "0111")
    sig = [c for t, c in s.estados if t0 < t <= t0 + 25][:4]
    assert sig == ["0110", "0100", "0000", "1000"]


def test_asincrono_clr_y_pre_a_la_vez_es_error():
    bs = [A.biestable("Q0", "T", "CLK", clr="1", pre="1")]
    with pytest.raises(DomainError):
        A.simular(bs, 10, 2)


def test_asincrono_validacion():
    with pytest.raises(ValidationError):
        A.biestable("Q0", "JK", "CLK", {"J": "1"})
    with pytest.raises(ValidationError):
        A.simular([A.biestable("Q0", "T", "Q9")], 10, 2)
    with pytest.raises(ValidationError):
        A.contador(3, "desc", modulo=5)
    with pytest.raises(ValidationError):
        A.contador(3, modulo=8)


# --- memorias contra dict / deque ----------------------------------------------------


def test_ram_asincrona_y_sincrona_contra_dict():
    rnd = random.Random(11)
    ra = M.RAMAsincrona(4, 8)
    rl = M.RAMSincrona(4, 8, "lectura_primero")
    re_ = M.RAMSincrona(4, 8, "escritura_primero")
    ref: dict = {}
    for _ in range(2000):
        d, we, x = rnd.randrange(16), rnd.randint(0, 1), rnd.randrange(256)
        viejo = ref.get(d)
        if we:
            ref[d] = x
        assert ra.acceso(d, we, x if we else None) == ref.get(d)
        assert rl.flanco(d, we, None, x if we else None) == viejo
        assert re_.flanco(d, we, None, x if we else None) == ref.get(d)


def test_ram_sincrona_escritura_en_otra_direccion():
    r = M.RAMSincrona(2, 4)
    r.flanco(0, 1, 3, 9)
    assert r.flanco(3) == 9 and r.flanco(0) is None


def test_rom_y_limites():
    rom = M.ROM(2, 3, [1, 2, 3, 4])
    assert [rom.leer(i) for i in range(4)] == [1, 2, 3, 4]
    assert rom.tabla_verdad()[2] == ("10", "011")
    assert rom.bits_totales == 12
    for f in (lambda: M.ROM(2, 3, [1, 2, 3]), lambda: M.ROM(2, 3, [8, 0, 0, 0]),
              lambda: rom.leer(4), lambda: M.RAMAsincrona(2, 4).acceso(0, 1, None)):
        with pytest.raises(ValidationError):
            f()


def test_fifo_contra_deque():
    rnd = random.Random(5)
    for _ in range(50):
        prof = rnd.randint(1, 6)
        f, ref = M.FIFO(prof, 4), deque()
        for _ in range(200):
            push, pop, x = rnd.randint(0, 1), rnd.randint(0, 1), rnd.randrange(16)
            if pop and not ref:
                with pytest.raises(DomainError):
                    f.flanco(push, pop, x)
                continue
            sale = ref.popleft() if pop else None
            if push and len(ref) == prof:
                with pytest.raises(DomainError):
                    f.flanco(push, pop, x)
                break
            if push:
                ref.append(x)
            assert f.flanco(push, pop, x) == sale
            assert f.contenido() == tuple(ref)
            assert (f.llena, f.vacia, f.cuenta) == (len(ref) == prof, not ref, len(ref))


def test_fifo_llena_admite_push_y_pop_a_la_vez():
    f = M.FIFO(2, 4)
    f.flanco(1, 0, 1)
    f.flanco(1, 0, 2)
    assert f.flanco(1, 1, 3) == 1 and f.contenido() == (2, 3)


# --- metaestabilidad -----------------------------------------------------------------


def test_mtbf_formula_contra_math():
    rnd = random.Random(13)
    for _ in range(200):
        tr = rnd.uniform(0, 5e-9)
        tau = rnd.uniform(5e-11, 5e-10)
        tw = rnd.uniform(1e-11, 1e-10)
        fc, fd = rnd.uniform(1e6, 1e9), rnd.uniform(1e3, 1e8)
        m = MT.mtbf(repr(tr), repr(tau), repr(tw), repr(fc), repr(fd))
        ref = math.exp(tr / tau) / (tw * fc * fd)
        assert abs(float(m.mtbf_s) - ref) <= 1e-12 * ref


def test_mtbf_monotonia_y_sincronizador():
    base = dict(f_clk="100e6", f_dato="1e6", tpd="1e-9", t_setup="1e-9", tau="2e-10",
                t_w="1e-10")
    vals = [MT.mtbf_sincronizador(n, **base).mtbf_s for n in range(1, 5)]
    assert vals == sorted(vals) and len(set(vals)) == 4
    # t_r = (N−1)(T − tpd − ts) = 8 ns por etapa añadida
    assert MT.resolucion_sincronizador(3, "100e6", "1e-9", "1e-9") == D("16e-9")
    n = MT.etapas_necesarias("3.15e7", **base)
    assert n is not None and MT.mtbf_sincronizador(n, **base).mtbf_s >= D("3.15e7")
    assert n == 2 or MT.mtbf_sincronizador(n - 1, **base).mtbf_s < D("3.15e7")
    with pytest.raises(ValidationError):
        MT.resolucion_sincronizador(2, "1e9", "1e-9", "1e-9")    # el periodo no llega
    with pytest.raises(ValidationError):
        MT.mtbf("1", "1e-6", "1", "1", "1")                       # exponente desmesurado


def test_cruces_de_dominio():
    reloj = {"A": "clk1", "S1": "clk2", "S2": "clk2", "B": "clk2"}
    cs, av = MT.cruces(reloj, [("A", "S1", True), ("S1", "S2", True)])
    assert [(c.origen, c.destino, c.sincronizado) for c in cs] == [("A", "S1", True)]
    assert len(av) == 1                                           # solo el de dos dominios
    cs, av = MT.cruces(reloj, [("A", "B", False)])
    assert not cs[0].sincronizado and any("sin sincronizador" in a for a in av)
    cs, av = MT.cruces({"A": "c", "B": "c"}, [("A", "B", False)])
    assert cs == [] and av == []
    with pytest.raises(ValidationError):
        MT.cruces({"A": "c"}, [("A", "Z", True)])


# --- plantillas y texto ----------------------------------------------------------------


def _detecciones(patron, bits, solap):
    out, ult = [], -len(patron)
    for i in range(len(bits)):
        ok = i + 1 >= len(patron) and bits[i + 1 - len(patron):i + 1] == patron
        if ok and (solap or i - ult >= len(patron)):
            out.append(1)
            ult = i
        else:
            out.append(0)
    return out


@pytest.mark.parametrize("tipo", ["moore", "mealy"])
@pytest.mark.parametrize("solap", [True, False])
def test_detector_de_secuencia_contra_subcadenas(tipo, solap):
    rnd = random.Random(17)
    for _ in range(150):
        patron = "".join(rnd.choice("01") for _ in range(rnd.randint(1, 6)))
        m = PL.detector_secuencia(patron, solap, tipo)
        bits = "".join(rnd.choice("01") for _ in range(40))
        pasos, fin = F.simular(m, [int(b) for b in bits])
        if tipo == "mealy":
            got = [int(p.salida) for p in pasos]
        else:
            estados = [p.estado for p in pasos[1:]] + [fin]
            got = [int(m.salida[e]) for e in estados]
        assert got == _detecciones(patron, bits, solap), (patron, bits)


def test_antirrebote_contra_referencia():
    rnd = random.Random(19)
    for k in (1, 2, 3, 5):
        m = PL.antirrebote(k)
        bits = [rnd.choice((0, 0, 1)) if i < 30 else rnd.choice((1, 1, 0)) for i in range(60)]
        pasos, fin = F.simular(m, bits)
        estados = [p.estado for p in pasos[1:]] + [fin]
        y, cuenta, ref = 0, 0, []
        for a in bits:
            if a == y:
                cuenta = 0
            else:
                cuenta += 1
                if cuenta >= k:
                    y, cuenta = a, 0
            ref.append(y)
        assert [int(m.salida[e]) for e in estados] == ref


def test_divisor_y_flanco():
    for n in range(2, 12):
        m = PL.divisor(n)
        pasos, _ = F.simular(m, [0] * (3 * n))
        ys = [int(m.salida[p.estado]) for p in pasos]
        assert ys == [1 if (i % n) < n // 2 else 0 for i in range(3 * n)]
    m = PL.detector_flanco("mealy")
    pasos, _ = F.simular(m, [0, 1, 1, 0, 1])
    assert [p.salida for p in pasos] == ["0", "1", "0", "0", "1"]


def test_plantillas_validas_y_texto_ida_y_vuelta():
    for nombre, f in PL.PLANTILLAS.items():
        m = f()
        m2 = desde_texto(a_texto(m))
        assert a_texto(m2) == a_texto(m) and F.distinguir(m, m2) is None


def test_texto_errores():
    for t in ("", "tipo: moore\n", "tipo: moore\nentradas: X\nsalidas: Y\ninicial: A\nA | A | 0\n"
              "A | A | 0\n", "tipo: moore\nentradas: X\nsalidas: Y\ninicial: A\nA | A B | 0\n",
              "tipo: moore\nclave: 1\n", "tipo: moore\nentradas: X\nsalidas: Y\ninicial: Z\n"
              "A | A A | 0\n", "x" * 200_001):
        with pytest.raises(ValidationError):
            desde_texto(t)


def test_plantillas_parametros_invalidos():
    for f in (lambda: PL.detector_secuencia("012"), lambda: PL.detector_secuencia(""),
              lambda: PL.antirrebote(0), lambda: PL.divisor(1),
              lambda: PL.detector_flanco("otro")):
        with pytest.raises(ValidationError):
            f()


# --- biestable de cinco valores (motor ampliado) --------------------------------------

V5 = ("0", "1", "X", "U", "Z")


@pytest.mark.parametrize("tipo,pines", [("DFF", ("D",)), ("TFF", ("T",)), ("JKFF", ("J", "K")),
                                        ("SRFF", ("S", "R"))])
def test_valores_biestable_binario_y_conservador(tipo, pines):
    from academic_core.domain.digital.digital2 import valores as V
    corto = tipo[:-2]
    for q, ca, c, pre, clr, *ds in product("01", repeat=5 + len(pines)):
        got = V.biestable(tipo, q, ds, ca, c, pre, clr)
        qq, _, mot = B.paso_asincrono(corto, int(q), int(ca), int(c),
                                      dict(zip(pines, map(int, ds), strict=True)), int(pre), int(clr))
        assert got == ("X" if mot == "flanco prohibido" else str(qq))
    # conservador: si hay desconocidos, el resultado es el común o X/U
    rnd = random.Random(23)
    for _ in range(3000):
        vals = [rnd.choice(V5) for _ in range(5 + len(pines))]
        q, ca, c, pre, clr, *ds = vals
        got = V.biestable(tipo, q, ds, ca, c, pre, clr)
        comps = set()
        for comp in product(*[("0", "1") if v not in "01" else (v,) for v in vals]):
            cq, cca, cc, cpre, cclr, *cds = comp
            comps.add(V.biestable(tipo, cq, cds, cca, cc, cpre, cclr))
        if len(comps) == 1 and "X" not in comps:
            assert got == comps.pop()
        else:
            assert got in ("X", "U")


# --- biestables en el lienzo y en el motor ----------------------------------------------


def _diseno_d():
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    dd = d.add_input(0, 0)
    clk = d.add_input(0, 40)
    ff = d.add_gate("DFF", 60, 0)
    out = d.add_output(140, 0)
    d.connect(dd, ff, 0)
    d.connect(clk, ff, 1)
    d.connect(ff, out, 0)
    return d, dd, clk, ff, out


def test_lienzo_biestable_d_en_vivo():
    d, dd, clk, ff, out = _diseno_d()
    assert d.es_secuencial()
    h = [{dd: 0, clk: 0}, {dd: 1, clk: 0}]
    assert d.evaluar_secuencial(h)[ff] == "0"             # sin flanco
    h.append({dd: 1, clk: 1})
    assert d.evaluar_secuencial(h)[ff] == "1"             # flanco ascendente
    h += [{dd: 0, clk: 1}, {dd: 0, clk: 0}]
    assert d.evaluar_secuencial(h)[ff] == "1"             # D cambia sin flanco
    d.set_flipflop(ff, flanco="desc")
    assert d.evaluar_secuencial(h)[ff] == "0"             # el flanco de bajada captura D = 0


def test_lienzo_json_y_asincronas():
    from academic_core.application.digital_design import DigitalDesign
    d, dd, clk, ff, out = _diseno_d()
    d.set_flipflop(ff, inicial=1, asincronas=True)
    with pytest.raises(ValidationError):            # PRE' y CLR' al aire: no se simula
        d.evaluar_secuencial([{dd: 0, clk: 0}])
    uno = d.add_const(1, 0, 120)
    clr = d.add_input(0, 80)
    d.connect(uno, ff, 2)
    d.connect(clr, ff, 3)
    d2 = DigitalDesign.from_json(d.to_json())
    assert d2.to_json() == d.to_json()
    assert d2.evaluar_secuencial([{dd: 0, clk: 0, clr: 1}])[ff] == "1"     # inicial 1
    assert d2.evaluar_secuencial([{dd: 0, clk: 0, clr: 0}])[ff] == "0"     # CLR' activa
    # quitar las asíncronas borra sus cables
    d.set_flipflop(ff, asincronas=False)
    assert all(not (w[1] == ff and w[2] >= 2) for w in d.datos_planos()[1])


def test_lienzo_refusa_tabla_y_expresiones():
    from academic_core.domain.digital.circuit_expr import design_to_exprs
    from academic_core.domain.digital.drc import check_design
    d, *_ = _diseno_d()
    els, wires = d.datos_planos()
    with pytest.raises(AcademicCoreError):
        design_to_exprs(els, wires)
    assert any(h.regla == "DRC-14" for h in check_design(els, wires))


def test_drc_lazo_por_biestable_permitido_y_atributos():
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.digital.drc import check_design
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    ff = d.add_gate("TFF", 60, 0)
    g = d.add_gate("NOT", 120, 0)
    d.connect(ff, g, 0)
    d.connect(g, ff, 0)
    d.connect(clk, ff, 1)
    assert not any(h.regla == "DRC-04" for h in check_design(*d.datos_planos()))
    els, wires = d.datos_planos()
    malo = {**els, ff: {**els[ff], "flanco": "ambos"}}
    assert any(h.regla == "DRC-11" for h in check_design(malo, wires))


def test_motor_contador_sincrono_y_clear():
    """Contador síncrono de 2 bits con T: T0 = 1, T1 = Q0. Oráculo: k mod 4 tras k flancos.
    Después CLR' a 0 lo pone a 0 sin flanco."""
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    clk = d.add_input(0, 0)
    uno = d.add_const(1, 0, 80)
    t0 = d.add_gate("TFF", 60, 0)
    t1 = d.add_gate("TFF", 60, 80)
    d.connect(uno, t0, 0)
    d.connect(clk, t0, 1)
    d.connect(t0, t1, 0)
    d.connect(clk, t1, 1)
    h = [{clk: 0}]
    for k in range(1, 9):
        h += [{clk: 1}, {clk: 0}]
        r = d.evaluar_secuencial(h)
        assert int(r[t1] + r[t0], 2) == k % 4
    d.set_flipflop(t0, asincronas=True)
    d.set_flipflop(t1, asincronas=True)
    clr = d.add_input(0, 160)
    d.connect(uno, t0, 2)       # PRE' inactiva
    d.connect(uno, t1, 2)
    d.connect(clr, t0, 3)
    d.connect(clr, t1, 3)
    h = [{clk: 0, clr: 1}, {clk: 1, clr: 1}, {clk: 0, clr: 1}, {clk: 1, clr: 1}]
    r = d.evaluar_secuencial(h)
    assert (r[t1], r[t0]) == ("1", "0")
    h.append({clk: 1, clr: 0})
    r = d.evaluar_secuencial(h)
    assert (r[t1], r[t0]) == ("0", "0")


@pytest.mark.parametrize("dato_primero", [True, False])
@pytest.mark.parametrize("tipo, inicial, antes, ahora, esperado", [
    # T 1→0 en el flanco: con el de antes conmuta (0), con el de ahora se queda (1) → X
    ("TFF", 1, 1, 0, "X"),
    # D 1→0 con Q = 0: con el de antes 1, con el de ahora 0 → X
    ("DFF", 0, 1, 0, "X"),
    ("DFF", 1, 0, 1, "X"),
    # T 0→1 con Q = 1: se queda (1) o conmuta (0) → X
    ("TFF", 1, 0, 1, "X"),
])
def test_carrera_dato_reloj_da_x_sea_cual_sea_el_orden(dato_primero, tipo, inicial, antes,
                                                       ahora, esperado):
    """Regresión DL-10: un dato que cambia en el mismo ciclo delta que el flanco puede verse
    con su valor de antes o con el de ahora; si Q⁺ difiere, X. Antes el editor daba un valor
    seguro que dependía del orden de la cola (p. ej. T 1→0: «se queda» si el dato iba
    primero; «conmuta» si iba después). El orden se cambia creando las entradas al revés."""
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    if dato_primero:
        dd, clk = d.add_input(0, 0), d.add_input(0, 40)
    else:
        clk, dd = d.add_input(0, 40), d.add_input(0, 0)
    ff = d.add_gate(tipo, 60, 0)
    d.set_flipflop(ff, inicial=inicial)
    d.connect(dd, ff, 0)
    d.connect(clk, ff, 1)
    d.connect(ff, d.add_output(140, 0), 0)
    h = [{dd: antes, clk: 0}, {dd: ahora, clk: 1}]
    assert d.evaluar_secuencial(h)[ff] == esperado


@pytest.mark.parametrize("dato_primero", [True, False])
def test_carrera_que_no_cambia_el_resultado_y_dato_por_puerta(dato_primero):
    """Sin X cuando las dos posibilidades coinciden (D que
    llega por un NOT cambia en un ciclo delta posterior: el flanco ve el de antes)."""
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign()
    if dato_primero:
        dd, clk = d.add_input(0, 0), d.add_input(0, 40)
    else:
        clk, dd = d.add_input(0, 40), d.add_input(0, 0)
    n = d.add_gate("NOT", 30, 0)
    ff = d.add_gate("DFF", 60, 0)
    jk = d.add_gate("JKFF", 60, 80)
    d.connect(dd, n, 0)
    d.connect(n, ff, 0)
    d.connect(clk, ff, 1)
    d.connect(dd, jk, 0)                      # J = dato, K = dato: con Q = 0, J manda
    d.connect(dd, jk, 1)
    d.connect(clk, jk, 2)
    d.connect(ff, d.add_output(140, 0), 0)
    d.connect(jk, d.add_output(140, 80), 0)
    r = d.evaluar_secuencial([{dd: 0, clk: 0}, {dd: 1, clk: 1}])
    assert r[ff] == "1"                       # NOT(0) de antes: 1, seguro
    assert r[jk] == "X"                       # J=K 0→1 con Q=0: 0 (antes) o 1 (ahora)
    r = d.evaluar_secuencial([{dd: 0, clk: 0}, {dd: 0, clk: 1}])
    assert r[jk] == "0"                       # sin cambio de dato: sin X


# --- E0 ---------------------------------------------------------------------------------


def _traza_ok(m, cod="binario", bies="D"):
    from academic_core.domain.execution.digital_fsm import explicar_sintesis
    return explicar_sintesis(a_texto(m), cod, bies)


@pytest.mark.parametrize("bies", B.TIPOS)
def test_e0_sintesis_pasa_y_reproduce(bies):
    from academic_core.domain.execution import replay
    from academic_core.domain.execution.digital_fsm import reproducir
    for nombre, f in list(PL.PLANTILLAS.items())[:6]:
        tr = _traza_ok(f(), "binario", bies)
        assert tr.outcome.value == "SUCCESS", nombre
        estados = {e.check.status.value for e in tr.events if e.kind is EventKind.CHECK}
        assert estados == {"PASS"}, (nombre, estados)
        assert replay(tr, reproducir).status == "EQUIVALENT"


def test_e0_tabla_larga_en_trozos_y_error():
    from academic_core.domain.execution import replay
    from academic_core.domain.execution.digital_fsm import explicar_sintesis, reproducir
    m = PL.antirrebote(16)          # 32 estados: el texto supera 500 caracteres
    t = a_texto(m)
    assert len(t) > 500
    tr = explicar_sintesis(t, "binario", "D")
    assert any(k == "tabla_2" for k, _ in tr.inputs)
    assert replay(tr, reproducir).status == "EQUIVALENT"
    tr = explicar_sintesis("tipo: moore\n", "binario", "D")
    assert tr.outcome.value == "FAILED"
    with pytest.raises(AcademicCoreError):
        reproducir("no es una traza")


# --- servicio de la pestaña «Secuencial» -------------------------------------------------


def _fsm_aleatoria(rnd, tipo):
    n = rnd.randint(2, 5)
    ne = rnd.randint(0, 2)
    ns = rnd.randint(1, 2)
    est = [f"E{i}" for i in range(n)]
    sig = {e: [rnd.choice(est) for _ in range(1 << ne)] for e in est}
    if tipo == "moore":
        sal = {e: "".join(rnd.choice("01") for _ in range(ns)) for e in est}
    else:
        sal = {e: ["".join(rnd.choice("01") for _ in range(ns)) for _ in range(1 << ne)]
               for e in est}
    return F.desde_tabla(tipo, [f"X{i}" for i in range(ne)], [f"Y{i}" for i in range(ns)],
                         est, est[0], sig, sal)


@pytest.mark.parametrize("bies", B.TIPOS)
def test_servicio_sintesis_y_circuito_dibujado(bies):
    from academic_core.application import digital_seq as SQ
    rnd = random.Random(29 + len(bies))
    for _ in range(12):
        m = _fsm_aleatoria(rnd, rnd.choice(("moore", "mealy")))
        v = SQ.sintesis(a_texto(m), "binario", bies)
        assert v.ok, a_texto(m)
        assert v.diseno is not None
        assert SQ.distinguir_esquema(v.diseno, m) is None


def test_servicio_circuito_dibujado_mutado_se_detecta():
    from academic_core.application import digital_seq as SQ
    m = PL.detector_secuencia("101", True, "moore")
    v = SQ.sintesis(a_texto(m), "binario", "D")
    assert v.ok
    d = v.diseno
    puertas = [k for k, e in d.datos_planos()[0].items() if e["type"] in ("AND", "OR")]
    assert puertas
    detectadas = 0
    for p in puertas:
        d2 = type(d).from_json(d.to_json())
        t = d2.datos_planos()[0][p]["type"]
        d2.elements[p]["type"] = "OR" if t == "AND" else "AND"
        try:
            cx = SQ.distinguir_esquema(d2, m)
        except ValidationError:
            cx = "rechazado"
        detectadas += cx is not None
    assert detectadas == len(puertas)


def test_servicio_fsm_de_esquema_falla_cerrado():
    from academic_core.application import digital_seq as SQ
    d, dd, clk, ff, out = _diseno_d()
    with pytest.raises(ValidationError):
        SQ.fsm_de_esquema(d)            # no hay entrada llamada CLK
    m = PL.detector_flanco("moore")
    v = SQ.sintesis(a_texto(m), "binario", "D")
    d = v.diseno
    f = next(iter(k for k, e in d.datos_planos()[0].items() if e["type"] == "DFF"))
    d.set_flipflop(f, flanco="desc")
    with pytest.raises(ValidationError):
        SQ.fsm_de_esquema(d)


def test_servicio_diagrama_ida_y_vuelta():
    from academic_core.application import digital_seq as SQ
    for nombre in SQ.plantillas():
        m = SQ.plantilla(nombre)
        dg = SQ.diagrama_de_fsm(m)
        m2, diag = SQ.fsm_de_diagrama(SQ.Diagrama.desde_json(dg.a_json()))
        assert diag.bien_formada and F.distinguir(m, m2) is None, nombre


def test_servicio_diagrama_incompleto_diagnostica():
    from academic_core.application import digital_seq as SQ
    dg = SQ.diagrama_de_fsm(PL.detector_flanco("mealy"))
    dg.borrar_estado("A1")
    m2, diag = SQ.fsm_de_diagrama(dg)
    assert m2 is None and not diag.bien_formada
    assert SQ.diagnostico_texto(diag)


def test_servicio_calculadoras():
    from academic_core.application import digital_seq as SQ
    txt, señales = SQ.contador_asincrono(3, "asc", 5)
    assert "transitorio" in txt.lower() or "101" in txt
    t = SQ.fifo(2, 4, "push 1, push 2, pop push 3, push 4")
    # el cuarto push desborda: se dice y se para (sin el código FIFO_OVERFLOW desde el corte 20)
    assert "✘ push con la FIFO llena" in t and "OVERFLOW" not in t
    assert "✘ pop con la FIFO vacía" in SQ.fifo(1, 4, "pop")
    with pytest.raises(ValidationError):
        SQ.fifo(1, 4, "push")
    assert "MTBF" in SQ.metaestabilidad(2, "100e6", "1e6", "1e-9", "1e-9", "2e-10", "1e-10")
    assert SQ.tablas_biestable("JK")
    assert SQ.maestro_esclavo("0110", "0101")


# --- interfaz (offscreen) ----------------------------------------------------------------


def test_ui_pestana_secuencial_se_construye(qtbot=None):
    pytest.importorskip("PySide6")
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from academic_core.ui.digital_seq_view import DigitalSeqView
    app = QApplication.instance() or QApplication([])
    v = DigitalSeqView()
    v.show()
    app.processEvents()
    v.close()


def test_regresion_sr_codigo_no_usado_no_bloquea_el_circuito_dibujado():
    """Encontrado por estas pruebas: con SR, el código no usado 11 recibe S = R = 1 y el
    motor da X; antes ``fsm_de_esquema`` recorría todos los códigos y se rendía. Ahora solo
    los alcanzables desde el inicial; recorrerlos todos sigue fallando cerrado."""
    from academic_core.application import digital_seq as SQ
    t = ("tipo: moore\nentradas: X0\nsalidas: Y0 Y1\ninicial: E0\nE0 | E0 E1 | 11\n"
         "E1 | E2 E0 | 11\nE2 | E1 E0 | 11\n")
    v = SQ.sintesis(t, "binario", "SR")
    assert v.ok and v.diseno is not None
    with pytest.raises(ValidationError):
        SQ.fsm_de_esquema(v.diseno, solo_alcanzables=False)


# --- pruebas añadidas por mutantes que sobrevivían --------------------------------------


def test_cruces_exige_conexiones_directas_en_las_dos_etapas():
    reloj = {"A": "c1", "S1": "c2", "S2": "c2"}
    cs, _ = MT.cruces(reloj, [("A", "S1", False), ("S1", "S2", True)])   # lógica antes de S1
    assert not cs[0].sincronizado
    cs, _ = MT.cruces(reloj, [("A", "S1", True), ("S1", "S2", False)])   # lógica entre etapas
    assert not cs[0].sincronizado


def test_texto_cabecera_y_estado_repetidos():
    base = "tipo: moore\nentradas: X\nsalidas: Y\ninicial: A\n"
    with pytest.raises(ValidationError, match="«tipo» repetida"):
        desde_texto("tipo: moore\n" + base + "A | A A | 0\n")
    with pytest.raises(ValidationError, match="estado «A» repetido"):
        desde_texto(base + "A | A A | 0\nA | A A | 1\n")


def test_servicio_entradas_fuera_de_orden_alfabetico():
    """Entradas Z, A (no alfabéticas) y función asimétrica: el esquema ordena las entradas
    por nombre y ``distinguir_esquema`` tiene que permutarlas bien."""
    from academic_core.application import digital_seq as SQ
    m = F.desde_tabla("mealy", ["Z", "A"], ["Y"], ["P", "Q"], "P",
                      {"P": ["P", "Q", "P", "P"], "Q": ["Q", "P", "P", "Q"]},
                      {"P": ["0", "1", "0", "0"], "Q": ["1", "0", "0", "1"]})
    for bies in B.TIPOS:
        v = SQ.sintesis(a_texto(m), "binario", bies)
        assert v.ok and SQ.distinguir_esquema(v.diseno, m) is None, bies


# --- lo no demostrado en el segundo corte (2026-12-03) ----------------------------------


def _jk_captura_de_unos(muestras, q=0):
    """Regla de los libros para el JK maestro-esclavo disparado por pulso, escrita aparte:
    durante el nivel alto se recuerda si J (con Q = 0) o K (con Q = 1) valió 1 en algún
    momento; en el flanco de bajada se aplica."""
    prev, cj, ck, out = None, False, False, []
    for j, k, c in muestras:
        p = c if prev is None else prev
        if p == 1:
            cj, ck = cj or bool(j), ck or bool(k)
        if p == 0 and c == 1:
            cj, ck = bool(j), bool(k)
        elif c == 1:
            cj, ck = cj or bool(j), ck or bool(k)
        if p == 1 and c == 0:
            if q == 0 and cj:
                q = 1
            elif q == 1 and ck:
                q = 0
            cj = ck = False
        out.append(q)
        prev = c
    return out


def test_jk_maestro_esclavo_de_puertas_contra_captura_de_unos():
    import random as _r
    rnd = _r.Random(41)
    for _ in range(400):
        ms = [(rnd.randint(0, 1), rnd.randint(0, 1), rnd.randint(0, 1))
              for _ in range(rnd.randint(1, 40))]
        q0 = rnd.randint(0, 1)
        got = B.maestro_esclavo_jk(ms, q0)
        assert [g["Q"] for g in got] == _jk_captura_de_unos(ms, q0)
        assert all(g["Q'"] == 1 - g["Q"] for g in got)


def test_jk_maestro_esclavo_difiere_del_de_flanco_solo_por_la_captura():
    ms = [(0, 0, 0), (0, 0, 1), (1, 0, 1), (0, 0, 1), (0, 0, 0)]
    assert [g["Q"] for g in B.maestro_esclavo_jk(ms)] == [0, 0, 0, 0, 1]
    flanco = B.simular_biestable("JK", [{"J": j, "K": k, "CLK": c} for j, k, c in ms], 0, "desc")
    assert [q for q, _ in flanco] == [0, 0, 0, 0, 0]
    # con J y K estables durante el nivel alto coinciden
    import random as _r
    rnd = _r.Random(43)
    for _ in range(200):
        ms = []
        for _ in range(rnd.randint(1, 12)):
            j, k = rnd.randint(0, 1), rnd.randint(0, 1)
            ms += [(j, k, 0), (j, k, 1), (j, k, 1), (j, k, 0)]
        a = [g["Q"] for g in B.maestro_esclavo_jk(ms)]
        b = [q for q, _ in B.simular_biestable("JK", [{"J": j, "K": k, "CLK": c}
                                                      for j, k, c in ms], 0, "desc")]
        assert a == b


@pytest.mark.parametrize("n", [3, 4, 5, 6])
def test_contador_avisa_si_el_rizado_no_cabe_en_medio_periodo(n):
    # periodo/2 > n·tpd: ningún aviso; periodo/2 ≤ n·tpd: algún aviso (cuando todos los
    # bits cambian, p. ej. de 011…1 a 100…0, el rizado dura n·tpd)
    ok = A.simular(A.contador(n, tpd=1), 2 * n + 2, 2 * (1 << n))
    assert ok.sin_asentar == []
    malo = A.simular(A.contador(n, tpd=1), 2 * n, 2 * (1 << n))
    assert malo.sin_asentar


def test_contador_modulo_avisa_del_borrado_estrecho():
    s = A.simular(A.contador(3, modulo=6, tpd=1, tpd_clr=1), 20, 14, ancho_minimo=2)
    assert any(v.startswith("CLR de") and "activa solo 1" in v for v in s.violaciones)
    s = A.simular(A.contador(3, modulo=6, tpd=1, tpd_clr=1), 20, 14, ancho_minimo=1)
    assert s.violaciones == []
    s = A.simular(A.contador(3, tpd=1), 2, 4, ancho_minimo=3)
    assert s.violaciones and s.violaciones[0].startswith("semiperiodo")
    with pytest.raises(ValidationError):
        A.simular(A.contador(3), 20, 4, ancho_minimo=0)


def test_lienzo_valor_inicial_desconocido():
    from academic_core.application import digital_seq as SQ
    from academic_core.application.digital_design import DigitalDesign
    from academic_core.domain.digital.drc import check_design
    d, dd, clk, ff, out = _diseno_d()
    d.set_flipflop(ff, inicial="X")
    assert d.evaluar_secuencial([{dd: 1, clk: 0}])[ff] == "X"
    assert d.evaluar_secuencial([{dd: 1, clk: 0}, {dd: 1, clk: 1}])[ff] == "1"
    assert DigitalDesign.from_json(d.to_json()).elements[ff]["inicial"] == "X"
    assert not any(h.regla == "DRC-11" for h in check_design(*d.datos_planos()))
    with pytest.raises(ValidationError):
        d.set_flipflop(ff, inicial="U")
    t = DigitalDesign()
    c = t.add_input(0, 0)
    u = t.add_const(1, 0, 40)
    f = t.add_gate("TFF", 60, 0)
    t.connect(u, f, 0)
    t.connect(c, f, 1)
    t.set_flipflop(f, inicial="X")
    assert t.evaluar_secuencial([{c: 0}, {c: 1}, {c: 0}, {c: 1}])[f] == "X"   # sin reset, X
    m = PL.detector_flanco("moore")
    v = SQ.sintesis(a_texto(m), "binario", "D")
    g = next(k for k, e in v.diseno.datos_planos()[0].items() if e["type"] == "DFF")
    v.diseno.set_flipflop(g, inicial="X")
    with pytest.raises(ValidationError):
        SQ.fsm_de_esquema(v.diseno)


def test_fsm_de_esquema_flanco_de_bajada_y_asincronas_atadas():
    from academic_core.application import digital_seq as SQ
    m = PL.detector_secuencia("110", True, "mealy")
    v = SQ.sintesis(a_texto(m), "binario", "JK")
    d = v.diseno
    ffs = [k for k, e in d.datos_planos()[0].items() if e["type"] == "JKFF"]
    for f in ffs:
        d.set_flipflop(f, flanco="desc")
    assert SQ.distinguir_esquema(d, m) is None          # todos de bajada: la misma FSM
    uno = d.add_const(1, 0, 400)
    for f in ffs:
        d.set_flipflop(f, asincronas=True)
        d.connect(uno, f, 3)                             # PRE'
        d.connect(uno, f, 4)                             # CLR'
    assert SQ.distinguir_esquema(d, m) is None          # atadas a 1: inactivas
    x = d.add_input(0, 500)
    d.connect(x, ffs[0], 4)                              # CLR' desde una entrada: se rechaza
    with pytest.raises(ValidationError):
        SQ.fsm_de_esquema(d)


def test_servicio_jk_maestro_esclavo_y_avisos_del_contador():
    from academic_core.application import digital_seq as SQ
    t = SQ.maestro_esclavo_jk("0010000", "0000000", "0111100")
    assert "captura de unos" in t
    assert "coinciden" in SQ.maestro_esclavo_jk("1111", "0000", "0110")
    txt, _ = SQ.contador_asincrono(5, "asc", None, "1", "10", 40)
    assert "mitad del rizado" in txt
    txt, _ = SQ.contador_asincrono(3, "asc", 6, "1", "20", 14, "3")
    assert "más estrechos que el mínimo" in txt


def test_aviso_de_rizado_con_cambios_aun_por_llegar():
    """Mutante vivo: solo se probaban cambios simultáneos al muestreo. Con periodo/2 < n·tpd
    hay cambios programados para después del instante de muestreo."""
    # tpd 2 y medio periodo 5: los cambios del rizado caen en t+2, t+4, t+6… del flanco de
    # bajada y el muestreo en t+5, sin coincidir con ninguno
    s = A.simular(A.contador(5, tpd=2), 10, 64)
    assert s.sin_asentar
    marcados = {t for t, _ in s.sin_asentar}
    subidas = [e.t for e in s.eventos if e.nombre == "CLK" and e.valor == 1]
    pendientes = [t for t in subidas
                  if not any(e.t == t and e.nombre != "CLK" for e in s.eventos)
                  and any(t < e.t < t + 3 and e.nombre != "CLK" for e in s.eventos)]
    assert pendientes and set(pendientes) <= marcados


def test_aviso_de_pulso_estrecho_en_un_reloj_interno():
    """Mutante vivo: en el módulo 6, Q1 sube y el borrado lo baja 1 después; esa bajada es
    un flanco para Q2 (reloj = Q1) con un pulso de 1."""
    s = A.simular(A.contador(3, modulo=6, tpd=1, tpd_clr=1), 20, 14, ancho_minimo=2)
    assert any(v.startswith("pulso de Q1 de 1") for v in s.violaciones)


# -- tercera vuelta: dimensionado y ampliación de memorias, latch SR con habilitación -------

@pytest.mark.parametrize(("texto", "palabras", "ancho"), [
    ("4k × 8", 4096, 8), ("16M x 1", 1 << 24, 1), ("1024×4", 1024, 4), (" 2K*16 ", 2048, 16),
    ("1G x 8", 1 << 30, 8), ("7500 x 8", 7500, 8)])
def test_organizacion_lee_el_texto(texto, palabras, ancho):
    o = M.organizacion(texto)
    assert (o.palabras, o.ancho, o.bits_totales) == (palabras, ancho, palabras * ancho)
    assert 2 ** o.bits_dir >= palabras and (o.bits_dir == 1 or 2 ** (o.bits_dir - 1) < palabras)
    assert M.organizacion(o.texto()) == o


@pytest.mark.parametrize("malo", ["4k", "x 8", "4k × 0", "4q × 8", "", "4k × 8 × 2", "0 x 4"])
def test_organizacion_rechaza_texto_malo(malo):
    with pytest.raises(ValidationError):
        M.organizacion(malo)


def test_organizacion_para_es_la_minima_potencia_de_dos():
    for n in list(range(1, 300)) + [7500, 8192, 8193, (1 << 24) - 3]:
        o = M.organizacion_para(n, 8)
        p = o.palabras
        if n == 1:                    # convenio: al menos una línea de dirección
            assert p == 2
            continue
        assert p >= n and p & (p - 1) == 0 and p // 2 < n
        assert o.bits_dir == p.bit_length() - 1


@pytest.mark.parametrize(("chip", "objetivo"), [
    ("1k x 4", "1k x 8"), ("1k x 4", "2k x 4"), ("1k x 4", "4k x 4"), ("16 x 2", "64 x 8"),
    ("8 x 1", "8 x 1"), ("4 x 4", "32 x 12")])
def test_memoria_ampliada_igual_que_una_ram_del_tamano_final(chip, objetivo):
    rng = random.Random(hash((chip, objetivo)) & 0xFFFF)
    mem = M.MemoriaAmpliada(chip, objetivo)
    plan = mem.plan
    ref = M.RAMAsincrona(plan.objetivo.bits_dir, plan.objetivo.ancho)
    assert plan.chips == plan.en_paralelo * plan.bancos
    assert plan.chips * plan.chip.bits_totales == plan.objetivo.bits_totales
    for _ in range(400):
        d = rng.randrange(plan.objetivo.palabras)
        we = rng.random() < 0.5
        dato = rng.randrange(1 << plan.objetivo.ancho) if we else None
        antes = [[dict(c.mem) for c in banco] for banco in mem.chips]
        assert mem.acceso(d, int(we), dato) == ref.acceso(d, int(we), dato)
        # solo el banco de las direcciones altas tiene CS: los demás no cambian
        assert mem.ultimo_cs == d // plan.chip.palabras
        for b, banco in enumerate(mem.chips):
            if b != mem.ultimo_cs:
                assert [dict(c.mem) for c in banco] == antes[b]


def test_ampliacion_imposible_o_mal_dada():
    for chip, obj in (("1k x 4", "512 x 4"), ("1k x 4", "1k x 6"), ("1k x 8", "2k x 4"),
                      ("1000 x 4", "4000 x 4")):
        with pytest.raises(ValidationError):
            M.ampliacion(chip, obj)
    with pytest.raises(ValidationError):
        M.MemoriaAmpliada("1M x 1", "2M x 1")          # 20 bits por chip: no se simula


def test_multiplexado_de_direcciones():
    for palabras in (2, 3, 1024, 4096, 1 << 20, 1 << 24, 5000):
        for lineas in range(1, 26):
            r = M.multiplexado_direcciones(palabras, lineas)
            n = r["bits_direccion"]
            assert 2 ** n >= palabras > 2 ** (n - 1) or (palabras == 2 and n == 1)
            assert sum(r["bits_por_vez"]) == n and len(r["bits_por_vez"]) == r["veces"]
            assert all(0 < b <= lineas for b in r["bits_por_vez"])
            assert lineas * (r["veces"] - 1) < n <= lineas * r["veces"]


def _sr_habilitado_regla(e, s, r, q):
    if not e or (not s and not r):
        return q, 1 - q, False
    if s and r:
        return 1, 1, True
    return (1, 0, False) if s else (0, 1, False)


def test_latch_sr_habilitado_contra_la_tabla():
    for e, s, r, q in product((0, 1), repeat=4):
        assert B.latch_sr_habilitado(e, s, r, q) == _sr_habilitado_regla(e, s, r, q)
    with pytest.raises(ValidationError):
        B.latch_sr_habilitado(2, 0, 0, 0)


# -- lectura conservadora de los pulsos estrechos (X = no garantizado) ---------------------

def test_sin_ancho_minimo_no_hay_inciertos():
    for n, m in ((3, None), (3, 6), (4, 10)):
        s = A.simular(A.contador(n, modulo=m), 20, 12)
        assert s.inciertos == {} and s.asentados_x == s.asentados
        assert len(s.t_asentados) == len(s.asentados)


def test_modulo_con_borrado_estrecho_deja_de_estar_garantizado():
    s = A.simular(A.contador(3, modulo=6), 20, 10, ancho_minimo=2)
    t0 = min(s.inciertos.values())
    assert set(s.inciertos) == {"Q0", "Q1", "Q2"}      # Q0 depende del CLR (Q2·Q1)
    for ts, c, cx in zip(s.t_asentados, s.asentados, s.asentados_x, strict=True):
        assert cx == (c if ts <= t0 else "XXX")
    assert "X" not in "".join(s.asentados_x[:6]) and s.asentados_x[6:] == ["XXX"] * 5


def test_incierto_solo_aguas_abajo():
    # Q0 se borra a sí mismo enseguida (pulso de 1), Q1 lo usa de reloj; Q2 va aparte con CLK
    bs = [A.biestable("Q0", "T", "CLK", {"T": "1"}, clr="Q0", tpd=1, tpd_clr=1),
          A.biestable("Q1", "T", "Q0", {"T": "1"}, "desc", tpd=1),
          A.biestable("Q2", "T", "CLK", {"T": "1"}, tpd=1)]
    s = A.simular(bs, 20, 8, ancho_minimo=3)
    assert set(s.inciertos) == {"Q0", "Q1"}
    assert all(cx[2] == c[2] for c, cx in zip(s.asentados, s.asentados_x, strict=True))
    assert any(cx[:2] == "XX" for cx in s.asentados_x)
    # el mismo circuito sin mínimo: todo garantizado
    assert A.simular(bs, 20, 8).asentados_x == A.simular(bs, 20, 8).asentados


def test_inciertos_crecen_con_el_ancho_minimo():
    for n, m in ((3, 5), (3, 6), (4, 9), (4, 10), (5, 20)):
        bs = A.contador(n, modulo=m, tpd=1, tpd_clr=2)
        previo = {}
        for tw in (1, 2, 3, 5, 8, 11):
            s = A.simular(bs, 22, 3 * m, ancho_minimo=tw)
            assert set(previo) <= set(s.inciertos)
            assert all(s.inciertos[k] <= v for k, v in previo.items())
            for c, cx in zip(s.asentados, s.asentados_x, strict=True):
                assert all(x in ("X", y) for x, y in zip(cx, c, strict=True))
            previo = s.inciertos


def test_semiperiodo_estrecho_todo_incierto_tras_el_primer_flanco():
    s = A.simular(A.contador(3), 4, 6, ancho_minimo=3)
    assert set(s.inciertos) == {"Q0", "Q1", "Q2"}
    assert s.asentados_x[0] == s.asentados[0] and set("".join(s.asentados_x[1:])) == {"X"}


def test_servicio_contador_lectura_conservadora():
    from academic_core.application import digital_seq as SQ
    texto, _ = SQ.contador_asincrono(3, "asc", 6, "1", "20", 10, "2")
    assert "Lectura conservadora" in texto and "XXX" in texto
    texto, _ = SQ.contador_asincrono(3, "asc", 6, "1", "20", 10, None)
    assert "Lectura conservadora" not in texto


# -- JK maestro-esclavo con retardos de puerta (motor de DL-5): dónde vale el retardo nulo -----

def _jk_ms_con_retardos(muestras, T, retardos, q0=0):
    """Las mismas ocho NAND (y el inversor de CLK) de ``maestro_esclavo_jk`` en el motor de
    eventos, cada una con su retardo. J y K cambian al principio de cada muestra, CLK a la
    mitad; Q se lee al final."""
    from academic_core.domain.digital.digital2.motor import (
        Circuito,
        Estimulo,
        Puerta,
        Simulador,
    )
    c = Circuito()
    ini = {"j": "U", "k": "U", "clk": "U", "nclk": 1, "a": 1, "b": 1, "qm": q0, "qmn": 1 - q0,
           "c": 1 - q0, "d": q0, "q": q0, "qn": 1 - q0}
    for n, v in ini.items():
        c.red(n, str(v))
    for nm, idx in (("j", 0), ("k", 1), ("clk", 2)):
        cam = []
        for i, m in enumerate(muestras):
            if not cam or cam[-1][1] != str(m[idx]):
                cam.append((D(T * i) + (D(T) / 2 if nm == "clk" and i else 0), str(m[idx])))
        c.estimulo(Estimulo("e" + nm, nm, tuple(cam)))
    puertas = (("inv", "NOT", ("clk",), "nclk"), ("ga", "NAND", ("j", "clk", "qn"), "a"),
               ("gb", "NAND", ("k", "clk", "q"), "b"), ("gm", "NAND", ("a", "qmn"), "qm"),
               ("gmn", "NAND", ("b", "qm"), "qmn"), ("gc", "NAND", ("qm", "nclk"), "c"),
               ("gd", "NAND", ("qmn", "nclk"), "d"), ("gq", "NAND", ("c", "qn"), "q"),
               ("gqn", "NAND", ("d", "q"), "qn"))
    for pid, tipo, ent, sal in puertas:
        r = D(retardos.get(pid, 1))
        c.puerta(Puerta(pid, tipo, ent, sal, r, r))
    tr = Simulador(c).ejecutar(T * len(muestras))
    return [tr.valor_en("q", T * (i + 1) - D("0.5")) for i in range(len(muestras))]


def _d_ms_con_retardos(muestras, T, retardos, q0=0, desfase_d=0):
    """Las puertas de ``maestro_esclavo_d`` en el motor de eventos, cada una con su retardo
    (``seq.maestro_esclavo.simular``). D cambia en ``T·i + desfase_d`` y CLK a la mitad de cada
    muestra; Q se lee al final."""
    from academic_core.domain.digital.seq.maestro_esclavo import simular
    return simular(muestras, T, retardos, q0, desfase_d)


@pytest.mark.parametrize(("retardos", "carrera"), [
    ({}, False),                          # todas iguales
    ({"inv": 2}, False),                  # inversor = camino CLK→a→Qm (2 puertas): aún vale
    ({"ga": 3, "gb": 3}, False),          # maestro lento: tampoco
    ({"inv": 3}, True),                   # inversor más lento que ese camino: carrera
])
def test_jk_maestro_esclavo_con_retardos(retardos, carrera):
    rng = random.Random(len(retardos) * 7 + sum(retardos.values()))
    distintos = 0
    for _ in range(80):
        ms = [(0, 0, 0)]
        for _ in range(10):
            ms.append((rng.randint(0, 1), rng.randint(0, 1), 1 - ms[-1][2]))
        nulo = [str(r["Q"]) for r in B.maestro_esclavo_jk(ms)]
        distintos += nulo != _jk_ms_con_retardos(ms, 60, retardos)
    # con el reloj del esclavo retrasado, el maestro cambia (CLK sube) y el cambio pasa al
    # esclavo antes de que se cierre: el modelo de retardo nulo deja de valer
    assert (distintos > 0) == carrera, distintos


def test_incierto_por_reloj_interno_y_por_pines():
    # Q1 sube después que Q0 y lo borra (CLR ancho: Q1 se queda a 1): Q0 da un pulso de 2
    # que es el reloj de Q2 (incierto solo por eso); Q3 copia Q2 (incierto por sus pines).
    bs = [A.biestable("Q0", "D", "CLK", {"D": "1"}, clr="Q1", tpd=1, tpd_clr=1),
          A.biestable("Q1", "D", "CLK", {"D": "1"}, tpd=2),
          A.biestable("Q2", "T", "Q0", {"T": "1"}, "desc", tpd=1),
          A.biestable("Q3", "D", "CLK", {"D": "Q2"}, tpd=1)]
    s = A.simular(bs, 20, 6, ancho_minimo=3)
    assert any("pulso de Q0 de 2" in v for v in s.violaciones)
    assert not any(v.startswith("CLR") for v in s.violaciones)
    assert set(s.inciertos) == {"Q2", "Q3"}
    assert all(cx[:2] == c[:2] for c, cx in zip(s.asentados, s.asentados_x, strict=True))
    assert s.asentados_x[-1][2:] == "XX"
    assert A.simular(bs, 20, 6, ancho_minimo=2).inciertos == {}


def test_organizacion_cuadrada_invariantes():
    for bd in range(1, 30):
        for la in range(8):
            p, w = 1 << bd, 1 << la
            if (bd + la) % 2 or (1 << ((bd + la) // 2)) < w:
                with pytest.raises(ValidationError):
                    M.organizacion_cuadrada(M.Organizacion(p, w))
                continue
            c = M.organizacion_cuadrada(M.Organizacion(p, w))
            assert c.columnas ** 2 == p * w                       # matriz cuadrada
            assert c.palabras_por_columna * w == c.columnas          # una columna: palabras enteras
            assert c.lineas_columna + c.lineas_desplazamiento == c.bits_direccion == bd
            assert c.decodificador_columnas == (c.lineas_columna, c.columnas)
            assert c.mux == (c.palabras_por_columna, 1) and c.muxes == w
    with pytest.raises(ValidationError):
        M.organizacion_cuadrada("3k x 8")


def test_servicio_memoria():
    from academic_core.application import digital_seq as SQ
    t = SQ.memoria("4k × 8", "1k × 4", "6")
    assert "4096 palabras" in t and "12 líneas de dirección" in t
    assert "2 por banco" in t and "4 bancos" in t and "decodificador 2 a 4 con A10, A11" in t
    assert "Chip cuadrado: no" in t and "12 bits en 2 veces (6 + 6)" in t
    t = SQ.memoria("16M x 1", "", "")
    assert "4096 columnas" in t and "Con chips" not in t and "patillas" not in t
    with pytest.raises(ValidationError):
        SQ.memoria("4k × 8", "1k × 16")


# -- sincronizador: salidas posibles con metaestabilidad (modelo discreto) ------------------

def _sinc_oraculo(inicial, cambios, T, n, etapas, ts, th):
    """Formulación aparte: cada cambio dentro de la ventana del flanco k se captura en k o en
    k + 1; fuera de ventana, en el primer flanco posterior. Solo para cambios separados más
    de un periodo (si no, dos cambios podrían caer en la misma ventana)."""
    opciones = []
    for c in cambios:
        k = next((j for j in range(1, n + 2) if j * T - ts < c < j * T + th or c == j * T), None)
        opciones.append((k, k + 1) if k else (next(j for j in range(1, n + 2) if j * T > c),))
    salidas = set()
    for elec in product(*opciones):
        reg, sal = [0] * etapas, []
        for j in range(1, n + 1):
            v = inicial ^ (sum(1 for e in elec if e <= j) & 1)
            reg = [v] + reg[:-1]
            sal.append(str(reg[-1]))
        salidas.add("".join(sal))
    return salidas


def test_sincronizador_contra_oraculo():
    rng = random.Random(23)
    T, ts, th = D(10), D("0.6"), D("0.3")
    for _ in range(300):
        n, etapas = rng.randint(3, 10), rng.randint(1, 3)
        cambios, t = [], D(rng.randint(5, 25)) / 2
        while t < n * T and len(cambios) < 5:
            cambios.append(t)
            t += T + D(rng.randint(1, 40)) / 4            # separados más de un periodo
        ini = rng.randint(0, 1)
        r = MT.sincronizador_posibles(ini, cambios, T, n, etapas, ts, th)
        assert set(r.trayectorias) == _sinc_oraculo(ini, cambios, T, n, etapas, ts, th)
        # cada violación duplica las salidas, salvo si su efecto llega después del último flanco
        assert len(r.trayectorias) == 2 ** sum(1 for k in r.violaciones if k + etapas - 1 < n)
        if etapas == 1:
            assert r.metaestable == r.violaciones
        else:
            assert r.metaestable == ()


def test_sincronizador_sin_violaciones_es_el_ideal_retrasado():
    r = MT.sincronizador_posibles(1, ["12", "25", "44"], 10, 6, 2, "1", "1")
    assert r.violaciones == ()
    assert r.trayectorias == ("0" + r.ideal[:-1],)   # 2 etapas: la 2.ª ve lo capturado un flanco antes
    assert r.ideal == "".join(str(1 ^ (sum(1 for c in (12, 25, 44) if c < 10 * k) & 1))
                              for k in range(1, 7))


def test_sincronizador_errores():
    for args in ((2, [], 10, 4, 2, 1, 1), (0, [5, 5], 10, 4, 2, 1, 1), (0, [], 10, 0, 2, 1, 1),
                 (0, [], 10, 4, 9, 1, 1), (0, [], 10, 4, 2, 6, 4), (0, [], 0, 4, 2, 1, 1)):
        with pytest.raises(ValidationError):
            MT.sincronizador_posibles(*args)
    with pytest.raises(ValidationError):             # demasiadas salidas posibles
        MT.sincronizador_posibles(0, [10 * k for k in range(1, 15)], 10, 14, 2, 1, 1)


def test_condicion_c_del_maestro_esclavo_en_muestra_de_la_rejilla():
    """Versión rápida de tests/herramientas/rejilla_maestro_esclavo.py: 120 asignaciones de
    {1,2,3}^9 que cumplen la condición C no muestran carrera; las que la incumplen por el
    lado del esclavo (inv = 3, caminos y puertas del esclavo de 1) sí."""
    import itertools
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent / "herramientas"))
    from rejilla_maestro_esclavo import PUERTAS, condicion_c
    rng = random.Random(5)
    secs = []
    for _ in range(25):
        ms = [(0, 0, 0)]
        for _ in range(10):
            ms.append((rng.randint(0, 1), rng.randint(0, 1), 1 - ms[-1][2]))
        secs.append((ms, [str(x["Q"]) for x in B.maestro_esclavo_jk(ms)]))
    todas = [dict(zip(PUERTAS, k, strict=True))
             for k in itertools.product((1, 2, 3), repeat=len(PUERTAS))]
    con_c = [r for r in todas if condicion_c(r)]
    for r in rng.sample(con_c, 120):
        assert all(nulo == _jk_ms_con_retardos(ms, 60, r) for ms, nulo in secs), r
    for ga, gm in ((1, 1), (2, 1), (1, 2)):
        r = {"inv": 3, "ga": ga, "gb": 1, "gm": gm, "gmn": 1, "gc": 1, "gd": 1, "gq": 1, "gqn": 1}
        assert not condicion_c(r)
        assert any(nulo != _jk_ms_con_retardos(ms, 60, r) for ms, nulo in secs), r


def test_sincronizador_bordes_de_la_ventana():
    # ventana abierta (t − ts, t + th): un cambio justo en t − ts o en t + th no la viola
    r = MT.sincronizador_posibles(0, ["19"], 10, 4, 2, "1", "1")
    assert r.violaciones == () and r.ideal == "0111"
    r = MT.sincronizador_posibles(0, ["21"], 10, 4, 2, "1", "1")
    assert r.violaciones == () and r.ideal == "0011"
    # un cambio justo en el flanco es violación aunque la ventana sea nula; el ideal (lo que
    # vale el dato antes del flanco) es el valor viejo
    r = MT.sincronizador_posibles(0, ["20"], 10, 4, 1, 0, 0)
    assert r.violaciones == (1,) and r.ideal == "0011"
    assert set(r.trayectorias) == {"0011", "0111"} and r.metaestable == (1,)


def test_ampliacion_sin_decodificador_y_cuadrado_con_ancho_raro():
    assert M.ampliacion("1k x 8", "1k x 32").decodificador_nm is None
    assert M.ampliacion("1k x 8", "4k x 8").decodificador_nm == (2, 4)
    for org in ("8 x 3", "2 x 3", "512 x 6"):        # ancho no potencia de 2 → no
        with pytest.raises(ValidationError):
            M.organizacion_cuadrada(org)


def test_servicio_sincronizador():
    from academic_core.application import digital_seq as Q
    t = Q.sincronizador("0", "9.9, 30.5", "10", "5", "2", "0.5", "0.2")
    r = MT.sincronizador_posibles(0, ["9.9", "30.5"], 10, 5, 2, "0.5", "0.2")
    assert all(f"  {x}" in t.splitlines() for x in r.trayectorias)
    assert "flancos: 1" in t and f"({len(r.trayectorias)})" in t and "Supuesto" in t
    t1 = Q.sincronizador("0", "20", "10", "4", "1", "0", "0")
    assert "metaestable en los flancos 2" in t1
    assert "Ningún cambio" in Q.sincronizador("1", "", "10", "3", "1", "0.5", "0.2")
    for mal in (("x", "", "10", "3", "1", "0", "0"), ("0", "", "10", "3", "dos", "0", "0")):
        with pytest.raises(ValidationError):
            Q.sincronizador(*mal)


def test_d_maestro_esclavo_con_retardos():
    """Versión rápida de tests/herramientas/rejilla_maestro_esclavo_d.py: el D maestro-esclavo
    de puertas con retardos en el motor de DL-5. Con D estable lejos del flanco coincide con
    el modelo de retardo nulo; las cotas de hold (h >= inv) y de setup (s >= asentamiento del
    maestro − inv) bastan; y por debajo de ellas hay violaciones de verdad."""
    import itertools
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent / "herramientas"))
    import rejilla_maestro_esclavo_d as RD
    secs = RD.secuencias(4)
    todas = list(itertools.product((1, 2, 3), repeat=len(RD.PUERTAS)))
    for k in random.Random(8).sample(todas, 40):
        r = dict(zip(RD.PUERTAS, k, strict=True))
        for ms in secs:
            assert _d_ms_con_retardos(ms, 60, r) == [str(x["Q"]) for x in B.maestro_esclavo_d(ms)]
            assert _d_ms_con_retardos(ms, 60, r, desfase_d=30 + RD.cota_hold(r)) == \
                RD.referencia(ms, True)
            assert _d_ms_con_retardos(ms, 60, r, desfase_d=30 - RD.cota_setup(r)) == \
                RD.referencia(ms, False)
    # violación de hold: el inversor de CLK tarda 3 y D cambia 1 después del flanco
    assert any(_d_ms_con_retardos(ms, 60, {"inv": 3}, desfase_d=31) != RD.referencia(ms, True)
               for ms in secs)
    # violación de setup: maestro lento (3 por puerta) y D cambia 1 antes del flanco
    lento = {"inv": 1, "invd": 3, "g1": 3, "g2": 3, "g3": 3, "g4": 3}
    assert any(_d_ms_con_retardos(ms, 60, lento, desfase_d=29) != RD.referencia(ms, False)
               for ms in secs)


def test_resolucion_para_mtbf_inversa_y_contra_math():
    rng = random.Random(41)
    for _ in range(200):
        tau = D(rng.randint(5, 300)) * D("1e-12")
        tw = D(rng.randint(5, 300)) * D("1e-12")
        fc, fd = D(rng.randint(1, 3000)) * D("1e6"), D(rng.randint(1, 10 ** 6))
        obj = D(rng.randint(1, 10 ** 9)) * D(10) ** rng.randint(0, 6)
        tr = MT.resolucion_para_mtbf(obj, tau, tw, fc, fd)
        esperado = max(0.0, float(tau) * math.log(float(obj * tw * fc * fd)))
        assert math.isclose(float(tr), esperado, rel_tol=1e-12, abs_tol=1e-30)
        if tr > 0:      # ida y vuelta por la fórmula directa
            assert abs(MT.mtbf(tr, tau, tw, fc, fd).mtbf_s / obj - 1) < D("1e-20")
        else:           # ya se cumple sin tiempo de resolución
            assert MT.mtbf(0, tau, tw, fc, fd).mtbf_s >= obj
    with pytest.raises(ValidationError):
        MT.resolucion_para_mtbf(0, 1, 1, 1, 1)


def test_desfase_tolerable_contra_el_desfase_del_analisis():
    """El límite se comprueba con el desfase que ya modela ``analizar`` (otro camino de
    cálculo): con el reloj del destino adelantado en el límite de setup el periodo cabe
    justo, y con un poco más no; con el destino retrasado en el límite de hold, el hold se
    cumple justo, y con un poco más no."""
    from academic_core.domain.digital.seq import temporizacion as T
    rng = random.Random(77)
    eps = D("0.001")
    for _ in range(150):
        ff = [rng.randint(0, 20), None, rng.randint(1, 30), rng.randint(0, 25)]
        ff[1] = ff[0] + rng.randint(0, 30)
        n = rng.randint(1, 5)
        combs = []
        for i in range(n):
            tcd = rng.randint(0, 40)
            combs.append(T.combinacional(f"C{i}", tcd, tcd + rng.randint(0, 60)))
        con = [("E", "R0")]
        for i in range(n):          # DAG: cada bloque toma del registro o de bloques previos
            fuentes = ["R0"] + [f"C{j}" for j in range(i)]
            for f in rng.sample(fuentes, rng.randint(1, len(fuentes))):
                con.append((f, f"C{i}"))
        con += [(f"C{i}", "R1") for i in range(n)]

        def red(reloj_destino=0, con=con, ff=ff, combs=combs):
            return T.crear_red([T.registro("R0", *ff), T.registro("R1", *ff, reloj=reloj_destino),
                                *combs], ["E"], [], con)
        base = T.analizar(red())
        periodo = max(r.valor for r in base.setup) + rng.randint(0, 50)
        d = T.desfase_tolerable(red(), periodo)
        assert d.tolerable == min(d.setup, d.hold)
        if d.setup >= 0:
            assert max(r.valor for r in T.analizar(red(-d.setup)).setup) == periodo
            assert max(r.valor for r in T.analizar(red(-d.setup - eps)).setup) > periodo
        if d.hold >= 0:
            assert T.analizar(red(d.hold)).hold_ok
            assert not T.analizar(red(d.hold + eps)).hold_ok
        else:
            assert not base.hold_ok
    with pytest.raises(ValidationError):
        T.desfase_tolerable(red(5))
    assert T.desfase_tolerable(red()).setup is None


def test_bordes_de_desfase_y_de_resolucion():
    from academic_core.domain.digital.seq import temporizacion as T
    # sin caminos registro → registro: no hay límite de setup aunque se dé el periodo
    red = T.crear_red([T.registro("R", 1, 2, 3, 1)], ["E"], ["S"], [("E", "R"), ("R", "S")])
    d = T.desfase_tolerable(red, 100)
    assert d.setup is None and d.hold is None and d.tolerable is None
    # un MTBF que ya se cumple sin esperar: tiempo de resolución 0, no negativo
    assert MT.resolucion_para_mtbf("1e-9", "1e-10", "1e-10", "1e6", "1") == 0


def test_servicio_metaestabilidad_da_la_resolucion_necesaria():
    from academic_core.application import digital_seq as Q
    args = (2, "100e6", "1e6", "1e-9", "1e-9", "2e-10", "1e-10")
    t = Q.metaestabilidad(*args, objetivo_anios="10")
    linea = next(x for x in t.splitlines() if x.startswith("Tiempo de resolución necesario"))
    tr = D(linea.rsplit("= ", 1)[1].split()[0])
    obj = D(10) * D(365 * 24 * 3600)
    esperado = MT.resolucion_para_mtbf(obj, "2e-10", "1e-10", "100e6", "1e6")
    assert abs(tr - esperado) <= abs(esperado) * D("1e-6")
    # con ese t_r la fórmula directa da el objetivo
    assert abs(MT.mtbf(tr, "2e-10", "1e-10", "100e6", "1e6").mtbf_s / obj - 1) < D("1e-5")
    assert "necesario" not in Q.metaestabilidad(*args)


# -- lectura enumerada de los pulsos estrechos -------------------------------------------------

def _circuito_asincrono(rng):
    n = rng.randint(2, 4)
    bs = []
    for k in range(n):
        reloj = "CLK" if k == 0 or rng.random() < 0.3 else f"Q{rng.randrange(k)}" + rng.choice(["", "'"])
        clr = None
        if rng.random() < 0.6:
            otros = rng.sample([f"Q{j}" for j in range(n)], rng.randint(1, min(3, n)))
            clr = " ".join(otros)
        tipo, pines = rng.choice([("T", {"T": "1"}), ("D", {"D": f"Q{rng.randrange(n)}'"})])
        bs.append(A.biestable(f"Q{k}", tipo, reloj, pines, rng.choice(["asc", "desc"]), clr=clr,
                              tpd=rng.randint(1, 2), tpd_clr=rng.randint(1, 2)))
    return bs


def _lecturas_por_subconjuntos(bs, periodo, pulsos, tw):
    """Otra forma de enumerar: el universo de pulsos estrechos se cierra probando todos los
    subconjuntos; luego se simulan todos los subconjuntos y se quedan los coherentes."""
    universo, visto = set(), None
    while universo != visto:
        visto = set(universo)
        for r in range(len(visto) + 1):
            for sub in itertools.combinations(sorted(visto), r):
                sim = A.simular(bs, periodo, pulsos, tw, _suprimir=frozenset(sub))
                universo |= {c for _, c in sim.estrechos}
        if len(universo) > 7:
            return None
    salidas = set()
    for r in range(len(universo) + 1):
        for sub in itertools.combinations(sorted(universo), r):
            sim = A.simular(bs, periodo, pulsos, tw, _suprimir=frozenset(sub))
            if sim.coherente:
                salidas.add(tuple(sim.asentados))
    return salidas


def test_lecturas_enumeradas_contra_subconjuntos_y_conservadora():
    rng = random.Random(29)
    hechos = con_estrechos = mas_ajustada = 0
    while hechos < 120:
        bs = _circuito_asincrono(rng)
        periodo, pulsos, tw = 20, rng.randint(3, 6), rng.randint(2, 3)
        try:
            sim = A.simular(bs, periodo, pulsos, tw)
            lec = A.lecturas_posibles(bs, periodo, pulsos, tw)
        except (AcademicCoreError, DomainError):
            continue
        oraculo = _lecturas_por_subconjuntos(bs, periodo, pulsos, tw)
        if oraculo is None:
            continue
        hechos += 1
        assert set(lec.caminos) == oraculo
        assert tuple(sim.asentados) in lec.caminos          # sin suprimir nada es un camino
        con_estrechos += bool(sim.estrechos)
        for cons, enum in zip(sim.asentados_x, lec.asentados_x, strict=True):
            for c, e in zip(cons, enum, strict=True):
                assert c == "X" or e == c                   # lo garantizado sigue garantizado
        mas_ajustada += sum(c == "X" and e != "X" for cs, es in zip(sim.asentados_x, lec.asentados_x)
                            for c, e in zip(cs, es))
    assert con_estrechos >= 30 and mas_ajustada > 0


def test_lectura_enumerada_del_modulo_10():
    bs = A.contador(4, modulo=10, tpd=1, tpd_clr=1)
    sim = A.simular(bs, 20, 12, 3)
    lec = A.lecturas_posibles(bs, 20, 12, 3)
    assert sim.asentados_x[10:] == ["XXXX"] * 3
    # Q0 lo mueve CLK y ningún pulso estrecho lo toca: su valor está garantizado
    assert [x[-1] for x in lec.asentados_x[10:]] == ["0", "1", "0"]
    assert lec.asentados_x[:10] == tuple(sim.asentados[:10])
    assert ("1001", "0000", "0001", "0010") in {c[9:] for c in lec.caminos}   # el ideal


def test_lectura_enumerada_sin_estrechos_y_errores():
    bs = A.contador(3, tpd=1)
    lec = A.lecturas_posibles(bs, 20, 9, 2)
    assert lec.caminos == (tuple(A.simular(bs, 20, 9, 2).asentados),) and lec.simulaciones == 1
    with pytest.raises(ValidationError):              # semiperiodo menor que el ancho mínimo
        A.lecturas_posibles(bs, 4, 3, 3)
    with pytest.raises(ValidationError):              # demasiadas simulaciones
        A.lecturas_posibles(A.contador(4, modulo=10, tpd=1, tpd_clr=1), 20, 30, 3, max_caminos=50)


def test_servicio_contador_lectura_enumerada():
    from academic_core.application import digital_seq as SQ
    texto, _ = SQ.contador_asincrono(4, "asc", 10, "1", "20", 12, "3")
    linea = next(x for x in texto.splitlines() if x.startswith("Lectura enumerada"))
    lec = A.lecturas_posibles(A.contador(4, "asc", 10, "1"), "20", 12, "3")
    assert f"{len(lec.caminos)} secuencias posibles" in linea and "XXX0" in linea
    texto, _ = SQ.contador_asincrono(4, "asc", 10, "1", "20", 40, "3")     # demasiados caminos
    assert "Lectura enumerada: no (" in texto
    texto, _ = SQ.contador_asincrono(3, "asc", 6, "1", "4", 6, "3")       # semiperiodo estrecho
    assert "Lectura enumerada: no (" in texto and "Lectura conservadora" in texto


def test_lectura_enumerada_flanco_estrecho_y_asincrona_suprimida():
    # Q0 se borra a sí mismo: un pulso de 2 (< 3) que es reloj de Q1
    q0 = A.biestable("Q0", "T", "CLK", {"T": "1"}, "desc", clr="Q0", tpd=1, tpd_clr=2)
    # Q1 cuenta los pulsos de Q0 por su flanco de subida: si el flanco estrecho no actúa,
    # Q1 no cambia (camino que solo sale suprimiendo el flanco «C»)
    q1 = A.biestable("Q1", "T", "Q0", {"T": "1"}, "asc", tpd=1)
    lec = A.lecturas_posibles([q0, q1], 20, 3, 3)
    assert ("00", "01", "00", "01") in lec.caminos and ("00", "00", "00", "00") in lec.caminos
    assert lec.asentados_x == ("00", "0X", "0X", "0X")
    # Q1 con CLR = Q0 (pulso estrecho): mientras la asíncrona actúa, el flanco de Q0' se
    # ignora; si no actúa, el flanco sí cuenta y Q1 llega a 1
    q1b = A.biestable("Q1", "T", "Q0'", {"T": "1"}, "asc", clr="Q0", tpd=1, tpd_clr=1)
    base = A.simular([q0, q1b], 20, 3, 3)
    lec = A.lecturas_posibles([q0, q1b], 20, 3, 3)
    assert set(base.asentados) == {"00"}
    assert any(c[-1] == "1" for cam in lec.caminos for c in cam)


# -- servicio de temporización síncrona (octava vuelta) -------------------------------------

def _texto_hh_xor(mejorado: bool) -> str:
    # Harris & Harris 2.ª ed., ej. 3.33 (el mismo circuito que el caso oficial HH2E-3-33)
    lin = ["entradas: E"] + [f"reg R{i} tcd=50 tpd=70 ts=60 th=20" for i in range(1, 6)]
    lin += [f"comb X{i} tcd=55 tpd=100" for i in range(1, 4)]
    lin += ["E -> R1, R2, R3, R4"]
    if mejorado:
        lin += ["R1 -> X1", "R2 -> X1", "R3 -> X2", "R4 -> X2", "X1 -> X3", "X2 -> X3"]
    else:
        lin += ["R1 -> X1", "R2 -> X1", "X1 -> X2", "R3 -> X2", "X2 -> X3", "R4 -> X3"]
    return "\n".join([*lin, "X3 -> R5  # comentario"])


def test_servicio_temporizacion_con_los_valores_oficiales_de_harris():
    from academic_core.application import digital_seq as Q
    # valores de la solución oficial (430 ps; 70 ps a 2 GHz; 85 ps; mejorado 330 ps y 140 ps)
    t = Q.temporizacion(_texto_hh_xor(False), "500")
    assert "Periodo mínimo: 430 " in t
    assert "tolerable (peor caso, cualquier registro antes o después que otro): 70 (hold 85, setup 70)" in t
    t = Q.temporizacion(_texto_hh_xor(False))
    assert "): 85 (hold 85; sin periodo solo cuenta el hold)" in t
    t = Q.temporizacion(_texto_hh_xor(True))
    assert "Periodo mínimo: 330 " in t and "): 140 (hold 140;" in t


def _red_aleatoria_texto(rng):
    from academic_core.domain.digital.seq import temporizacion as T
    nr, nc = rng.randint(1, 4), rng.randint(0, 4)
    comps, lin = [], ["entradas: E", "salidas: Y"]
    for i in range(nr):
        tcd = rng.randint(0, 5)
        v = (tcd, tcd + rng.randint(0, 5), rng.randint(0, 5), rng.randint(0, 5))
        comps.append(T.registro(f"R{i}", *v))
        lin.append(f"reg R{i} tcd={v[0]} tpd={v[1]} ts={v[2]} th={v[3]}")
    for i in range(nc):
        tcd = rng.randint(0, 5)
        comps.append(T.combinacional(f"C{i}", tcd, tcd + rng.randint(0, 6)))
        lin.append(f"comb C{i} tcd={tcd} tpd={comps[-1].tpd}")
    fuentes = ["E"] + [f"R{i}" for i in range(nr)]
    cons = []
    for i in range(nc):                       # cada combinacional, de fuentes o de C anteriores
        for o in rng.sample(fuentes + [f"C{j}" for j in range(i)], rng.randint(1, 2)):
            cons.append((o, f"C{i}"))
    todos = fuentes + [f"C{i}" for i in range(nc)]
    for i in range(nr):
        cons.append((rng.choice(todos), f"R{i}"))
    cons.append((rng.choice(todos[1:] or ["E"]), "Y"))
    lin += [f"{o} -> {d}" for o, d in cons]
    return T.crear_red(comps, ["E"], ["Y"], cons), "\n".join(lin)


def test_red_de_texto_equivale_a_construirla_en_el_dominio():
    from academic_core.application import digital_seq as Q
    from academic_core.domain.digital.seq import temporizacion as T
    rng = random.Random(8)
    for _ in range(300):
        red, texto = _red_aleatoria_texto(rng)
        a, b = T.analizar(red), T.analizar(Q.red_de_texto(texto))
        assert (a.periodo_minimo, a.motivo, a.setup_entrada, a.hold_entrada, a.tpd_salida,
                a.tcd_salida, a.combinacional) == (b.periodo_minimo, b.motivo, b.setup_entrada,
                                                   b.hold_entrada, b.tpd_salida, b.tcd_salida,
                                                   b.combinacional)
        assert [(r.origen, r.destino, r.valor) for r in a.hold] == \
               [(r.origen, r.destino, r.valor) for r in b.hold]
        d = T.desfase_tolerable(red, 40)
        t = Q.temporizacion(texto, "40")
        if d.tolerable is not None:
            assert f"que otro): {d.tolerable} (" in t
            assert ("Negativo" in t) == (d.tolerable < 0)


@pytest.mark.parametrize(("texto", "periodo", "trozo"), [
    ("", "", "no tiene componentes"),
    ("reg R tcd=1 tpd=2 ts=1", "", "necesita tcd, tpd, ts, th"),
    ("comb C tcd=1 tpd=2 ts=1", "", "necesita tcd, tpd"),
    ("reg R tcd=1 tpd=2 ts=1 th", "", "clave=valor"),
    ("hola R", "", "no se entiende"),
    ("reg", "", "no se entiende"),
    ("entradas: E\nreg R tcd=1 tpd=2 ts=1 th=1\n -> R", "", "ORIGEN -> DESTINO"),
    ("entradas: E\nreg R tcd=3 tpd=2 ts=1 th=1\nE -> R", "", "línea 2: R: tcd > tpd"),
    ("entradas: E\nreg R tcd=1 tpd=2 ts=1 th=1\nE -> R", "x", "periodo: un número"),
    ("entradas: E\nreg R tcd=1 tpd=2 ts=1 th=1\nE -> R", "-3", "positivo"),
    ("entradas: E\nreg R tcd=1 tpd=2 ts=1 th=1\nE -> R", "0", "positivo"),
    ("entradas: E\nreg R tcd=1 tpd=2 ts=1 th=1\nE -> Q", "", "destino desconocido"),
])
def test_servicio_temporizacion_errores(texto, periodo, trozo):
    from academic_core.application import digital_seq as Q
    with pytest.raises(ValidationError, match=trozo):
        Q.temporizacion(texto, periodo)


def test_servicio_temporizacion_casos_de_borde():
    from academic_core.application import digital_seq as Q
    # hold que falla: no hay periodo y el desfase tolerable sale negativo
    t = Q.temporizacion("entradas: E\nreg A tcd=0 tpd=1 ts=1 th=3\nreg B tcd=0 tpd=1 ts=1 th=3\n"
                        "E -> A\nA -> B")
    assert "Periodo mínimo: no hay (ningún periodo vale" in t and "holgura -3 ✘" in t
    assert "Negativo: ni sin desfase se cumple." in t
    # registro con desfase dado: no se calcula el tolerable
    t = Q.temporizacion("entradas: E\nreg A tcd=1 tpd=1 ts=1 th=0 reloj=2\nE -> A\nA -> A", "10")
    assert "reloj ≠ 0" in t and "Con T = 10: setup se cumple (holgura 8)" in t
    # setup que falla con el periodo dado; solo caminos combinacionales
    t = Q.temporizacion("entradas: E\nreg A tcd=1 tpd=5 ts=2 th=0\nE -> A\nA -> A", "4")
    assert "setup falla (holgura -3)" in t
    t = Q.temporizacion("entradas: E\nsalidas: Y\ncomb C tcd=1 tpd=2\nE -> C\nC -> Y")
    assert "no hay caminos entre registros" in t and "Camino combinacional E→Y: tcd 1, tpd 2" in t


def test_servicio_temporizacion_bordes_exactos():
    from academic_core.application import digital_seq as Q
    # T igual al periodo mínimo: se cumple con holgura 0; hold con holgura 0 también vale
    t = Q.temporizacion("entradas: E\nreg A tcd=2 tpd=5 ts=2 th=2\nE -> A\nA -> A", "7")
    assert "Periodo mínimo: 7 " in t and "Con T = 7: setup se cumple (holgura 0)" in t
    assert "A→A: holgura 0 ✔" in t and "que otro): 0 (hold 0, setup 0)" in t
    assert "Negativo" not in t


def test_servicio_temporizacion_con_fases_y_tcd_minimo():
    from academic_core.application import digital_seq as Q
    t = Q.temporizacion(Q._EJEMPLO_DOS_FASES, "40")
    assert "Periodo T = 40 (fases escaladas" in t and "P1: sube en 0, baja en 18" in t
    assert "(captura 1 periodo(s) después)" in t and "(captura en el mismo periodo)" in t
    t = Q.temporizacion(Q._EJEMPLO_DOS_FASES, "17")
    assert "✘ no hay solución" in t
    # biestable de bajada y captura «antes»: latch que cierra pasado T
    t = Q.temporizacion("reloj P periodo=10 subida=6 bajada=2\nentradas: E\n"
                        "ff A tcd=0 tpd=1 ts=0 th=0 reloj=P flanco=desc\n"
                        "latch L tcd=0 tpd=1 tcdq=0 tpdq=1 ts=0 th=0 reloj=P nivel=alto\n"
                        "E -> A\nA -> L")
    assert "A→L: holgura" in t and "(captura en el mismo periodo)" in t
    t = Q.temporizacion("reloj P periodo=10 subida=0 bajada=5\nentradas: E\n"
                        "ff A tcd=0 tpd=1 ts=1 th=9 reloj=P\nff B tcd=0 tpd=1 ts=1 th=9 reloj=P\n"
                        "E -> A\nA -> B")
    assert "No cumple: fallan: A→B" in t and "Periodo mínimo: no hay" in t
    t = Q.temporizacion(Q._EJEMPLO_TEMPORIZACION, "", "R1")
    assert "tcd mínimo de R1 para cumplir todos los hold: 0" in t
    t = Q.temporizacion("entradas: E\nreg A tcd=0 tpd=1 ts=1 th=3\nreg B tcd=0 tpd=1 ts=1 th=3\n"
                        "comb X tcd=1 tpd=1\nE -> A\nA -> X\nX -> B", "", "X")
    assert "tcd mínimo de X para cumplir todos los hold: 3" in t
    t = Q.temporizacion("entradas: E\nreg A tcd=0 tpd=1 ts=1 th=3\nreg B tcd=0 tpd=1 ts=1 th=3\n"
                        "comb X tcd=1 tpd=1\nE -> A, X\nA -> B\nX -> B", "", "X")
    assert "ninguno basta" in t


@pytest.mark.parametrize(("texto", "periodo", "tcd", "trozo"), [
    ("reloj P periodo=10 subida=0 bajada=5\nreg R tcd=1 tpd=1 ts=1 th=1", "", "", "usa «ff»"),
    ("reloj P periodo=10 subida=0", "", "", "necesita periodo, subida, bajada"),
    ("ff F tcd=1 tpd=1 ts=1 th=1 reloj=P color=rojo", "", "", "opcionalmente flanco"),
    ("latch L tcd=1", "", "", "opcionalmente nivel"),
    ("reloj P periodo=10 subida=0 bajada=5\nhola", "", "", "no se entiende"),
    ("reloj P periodo=10 subida=0 bajada=5\nff F tcd", "", "", "clave=valor"),
    ("reloj P periodo=10 subida=0 bajada=5\n -> F", "", "", "ORIGEN -> DESTINO"),
    ("reloj P periodo=10 subida=0 bajada=10", "", "", "línea 1: P: subida y bajada"),
    (_EJEMPLO := "reloj P periodo=10 subida=0 bajada=5\nentradas: E\nsalidas: Y\n"
     "ff F tcd=0 tpd=1 ts=1 th=0 reloj=P\nE -> F", "x", "", "periodo: un número"),
    (_EJEMPLO, "-1", "", "positivo"),
    (_EJEMPLO, "", "F", "solo está para la red de un reloj"),
    ("entradas: E\nreg R tcd=1 tpd=2 ts=1 th=1\nE -> R", "", "Z", "componente desconocido"),
])
def test_servicio_temporizacion_con_fases_errores(texto, periodo, tcd, trozo):
    from academic_core.application import digital_seq as Q
    with pytest.raises(ValidationError, match=trozo):
        Q.temporizacion(texto, periodo, tcd)


# -- ventana exacta del D maestro-esclavo de puertas (novena vuelta) ----------------------------

def _captura_en(r, x, despues, semi=None):
    from fractions import Fraction as Fr

    from academic_core.domain.digital.seq import maestro_esclavo as ME
    semi = Fr(200) if semi is None else semi        # 200: otro semiperiodo que el de la función
    return all(ME._captura(ME._retardos(r), q0, d0, Fr(x), despues, semi)
               for q0 in (0, 1) for d0 in (0, 1))


def test_ventana_exacta_fuera_de_la_rejilla_y_por_debajo():
    """Puntos que no son de la rejilla (comprueban la constancia por tramos) y el tramo
    inmediatamente por debajo del mínimo cuando este es incluido."""
    from fractions import Fraction as Fr

    from academic_core.domain.digital.seq import maestro_esclavo as ME
    rng = random.Random(15)
    for _ in range(25):
        r = {p: rng.randint(1, 3) for p in ME.PUERTAS}
        v = ME.ventana_d_maestro_esclavo(r)
        assert v.paso == 1 and v.setup <= v.cota_setup and v.hold <= v.cota_hold
        for nombre, despues in (("setup", False), ("hold", True)):
            m, incl = getattr(v, nombre), getattr(v, nombre + "_incluido")
            for _ in range(4):                   # por encima: siempre bien
                x = m + Fr(rng.randint(1, 997), 1000) * (v.maximo - m)
                assert _captura_en(r, x, despues), (r, nombre, x)
            if incl and m > 0:                   # (m − G, m): todo mal
                assert not _captura_en(r, m - Fr(rng.randint(1, 999), 1000), despues)
            if not incl and (m > 0 or despues):  # en m exacto, mal con el semiperiodo de la función
                assert not _captura_en(r, m, despues, ME.semiperiodo(r))


def test_ventana_exacta_escala_con_los_retardos_y_contra_cotas():
    from fractions import Fraction as Fr

    from academic_core.domain.digital.seq import maestro_esclavo as ME
    rng = random.Random(16)
    for _ in range(15):
        r = {p: rng.randint(1, 3) for p in ME.PUERTAS}
        v = ME.ventana_d_maestro_esclavo(r)
        for c in (2, Fr(1, 2)):
            w = ME.ventana_d_maestro_esclavo({p: x * c for p, x in r.items()})
            assert (w.setup, w.setup_incluido, w.hold, w.hold_incluido) == \
                   (v.setup * c, v.setup_incluido, v.hold * c, v.hold_incluido)
            assert w.paso == v.paso * c


def test_ventana_exacta_casos_y_errores():
    from fractions import Fraction as Fr

    from academic_core.domain.digital.seq import maestro_esclavo as ME
    v = ME.ventana_d_maestro_esclavo()
    assert (v.setup, v.setup_incluido, v.hold, v.hold_incluido) == (1, False, 0, False)
    assert (v.cota_setup, v.cota_hold, v.maximo) == (3, 1, 10)
    v = ME.ventana_d_maestro_esclavo({"inv": "0.5", "g3": "1.5"})
    assert v.paso == Fr(1, 2) and (v.setup, v.setup_incluido) == (2, True)
    for mal, trozo in (({"g9": 1}, "puerta desconocida"), ({"inv": 0}, "positivo"),
                       ({"inv": 1.5}, "número exacto"), ({"inv": "x"}, "no es un número")):
        with pytest.raises(ValidationError, match=trozo):
            ME.ventana_d_maestro_esclavo(mal)
    with pytest.raises(ValidationError, match="máximo"):
        ME.ventana_d_maestro_esclavo({}, 0)
    with pytest.raises(ValidationError, match="sube el máximo"):
        ME.ventana_d_maestro_esclavo({"invd": 3, "g1": 3, "g2": 3, "g3": 3, "g4": 3}, 2)


def test_ventana_exacta_el_empate_depende_del_orden_de_sucesos():
    """En el punto exacto de la rejilla (sucesos simultáneos) el resultado puede cambiar con el
    semiperiodo: por eso la función lo declara «> kG» y no lo cuenta como garantizado."""
    from fractions import Fraction as Fr

    from academic_core.domain.digital.seq import maestro_esclavo as ME
    r = {"inv": 3, "invd": 2, "g1": 2, "g2": 2, "g3": 2, "g4": 2, "g5": 1, "g6": 2, "g7": 2,
         "g8": 1}
    v = ME.ventana_d_maestro_esclavo(r)
    assert (v.setup, v.setup_incluido) == (1, False)
    assert not _captura_en(r, 1, False, ME.semiperiodo(r)) and _captura_en(r, 1, False, Fr(200))
    assert _captura_en(r, Fr(3, 2), False, ME.semiperiodo(r)) and _captura_en(r, Fr(3, 2), False)


def test_servicio_ventana_maestro_esclavo():
    from academic_core.application import digital_seq as Q
    t = Q.ventana_maestro_esclavo("inv=3 g1=2")
    assert "Setup necesario: s > 0 (cota suficiente: 1)" in t
    assert "Hold necesario: h > 1 (cota suficiente: 3)" in t
    t = Q.ventana_maestro_esclavo("inv=0.5, g3=1.5")
    assert "s ≥ 2" in t and "paso 0.25" in t
    for mal, trozo in (("inv", "PUERTA=retardo"), ("g9=1", "puerta desconocida"),
                       ("inv=0", "positivo")):
        with pytest.raises(ValidationError, match=trozo):
            Q.ventana_maestro_esclavo(mal)


def test_ventana_exacta_necesita_los_contextos_con_q_anterior_a_1():
    # Con estos retardos solo los contextos con Q anterior = 1 fallan en s = 3: el mínimo
    # exacto es «> 3» (con solo Q = 0 saldría «≥ 3»)
    from academic_core.domain.digital.seq import maestro_esclavo as ME
    r = {"inv": 1, "invd": 2, "g1": 1, "g2": 1, "g3": 2, "g4": 2, "g5": 2, "g6": 1, "g7": 1,
         "g8": 3}
    v = ME.ventana_d_maestro_esclavo(r)
    assert (v.setup, v.setup_incluido) == (3, False)
    R, semi = ME._retardos(r), ME.semiperiodo(r)
    assert all(ME._captura(R, 0, d0, 3, False, semi) for d0 in (0, 1))
    assert not all(ME._captura(R, 1, d0, 3, False, semi) for d0 in (0, 1))
