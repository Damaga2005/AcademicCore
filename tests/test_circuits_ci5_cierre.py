# SPDX-License-Identifier: MIT
"""CI-5 cierre: el subconjunto SPICE del Anexo B.6 sin huecos silenciosos.

Cada prueba fija un defecto encontrado al auditar `spice.py` contra B.6 y
§7.6.4/§7.14 (gate `GATE-CIRCUITS-LAB-CI5-CIERRE.md`):

* `.param` y `{expr}` no se sustituían (la R quedaba fuera, «valor malo»);
* `TC=`/`IC=` se perdían **sin aviso**;
* un `X` dentro de un `.subckt` y un `.subckt` declarado después de usarse
  fallaban;
* las líneas de un bloque `.control` se leían como elementos;
* `GND` pasaba sin aviso y el netlist exportado lo escribía tal cual;
* `M` (mili) no avisaba; no había tope de tamaño ni de profundidad;
* `K` se rechazaba (B.6 lo incluye);
* la fuente `AC mag fase` se guardaba en un formato que el motor de pequeña
  señal no sabe leer.

Los valores esperados se calculan aquí con `Fraction` o a mano (fórmula
cerrada), no con el motor que se prueba. El contraste con ngspice real está
en `test_circuits_ci5_cierre_ngspice.py` (``external``).
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.ac.solver import solve_ac
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits import spice_expr as EX
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.solver import resolver_dc


def _v(res, nudo) -> Fraction:
    return Fraction(res.solucion.tensiones[nudo])


# ---------------------------------------------------------------- .param ----

def test_param_sustituye_y_resuelve_en_cualquier_orden():
    net = ("divisor\n"
           ".param RTOT={RA+RB}\n"          # usa parámetros definidos después
           ".param RA=1k RB={2*RA}\n"
           "V1 in 0 DC 9\n"
           "R1 in out {RA}\n"
           "R2 out 0 {RB}\n"
           "R3 out 0 {RTOT}\n"
           ".end\n")
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas, inf.ignoradas
    assert inf.parametros == {"ra": Decimal(1000), "rb": Decimal(2000),
                              "rtot": Decimal(3000)}
    res = resolver_dc(c)
    assert res.sello.ok
    # a mano: R2 // R3 = 2k // 3k = 6/5 k; Vout = 9 · (6/5)/(1 + 6/5)
    assert _v(res, "out") == Fraction(9) * Fraction(6, 5) / (1 + Fraction(6, 5))


def test_param_con_comillas_infijo_y_lista_blanca():
    assert EX.evalua("'2*4k7'") == Decimal(9400)
    assert EX.evalua("{sqrt(16)+log10(1000)+abs(-1)}") == Decimal(8)
    assert EX.evalua("{max(1, 2meg)/min(4, 2)}") == Decimal(1000000)
    assert EX.evalua("2**3**2") == Decimal(512)        # derecha
    assert EX.evalua("{-2^2}") == Decimal(-4)            # el signo va después


@pytest.mark.parametrize("expr, motivo", [
    ("{system(1)}", "lista blanca"),
    ("{__import__('os')}", "carácter no admitido"),
    ("{sin(1)}", "lista blanca"),                 # sin trigonométricas: se dice
    ("{1/0}", "división por cero"),
    ("{RX*2}", "no definido"),
    ("{(1}", "se esperaba"),
    ("{1 2}", "sobra"),
    ("{sqrt(-1)}", "negativo"),
    ("{exp(5000)}", "fuera de rango"),
    ("{}", "vacía"),
])
def test_expresion_fuera_de_b6_se_rechaza_con_motivo(expr, motivo):
    with pytest.raises(EntradaInvalida, match=motivo):
        EX.evalua(expr)


def test_param_prohibido_o_circular_no_entra_y_se_dice():
    net = ("t\n.param A={B+1} B={A+1} C={system(1)} D=5\n"
           "V1 1 0 DC 1\nR1 1 0 {D}\nR2 1 0 {A}\n.end\n")
    c, inf = SP.parse_spice(net)
    motivos = dict(inf.ignoradas)
    assert "circular" in motivos[".param a"] and "circular" in motivos[".param b"]
    assert "lista blanca" in motivos[".param c"]
    assert any(l.startswith("R2") and "no definido" in m for l, m in inf.ignoradas)
    assert [x.ref for x in c.components] == ["V1", "R1"]
    assert c.components[1].value.to_base() == 5


# ------------------------------------------------- tokens extra (TC=, IC=) ----

def test_tc_e_ic_se_guardan_se_avisan_y_se_exportan():
    net = "t\nV1 1 0 DC 1\nR1 1 2 1k TC=0.001,1e-6\nC1 2 0 1u IC=2\n.end\n"
    c, inf = SP.parse_spice(net)
    r1 = next(x for x in c.components if x.ref == "R1")
    c1 = next(x for x in c.components if x.ref == "C1")
    assert r1.parameters["spice_extra"] == "TC=0.001,1e-6"
    assert c1.parameters["spice_extra"] == "IC=2"
    assert sum("no simulado" in a for a in inf.avisos) == 2
    texto = SP.genera_spice(c)
    assert "R1 1 2 1000 TC=0.001,1e-6" in texto and "IC=2" in texto


# ------------------------------------------------------------ subcircuitos ----

def test_subckt_anidado_y_declarado_despues_de_usarse():
    net = ("t\nV1 1 0 DC 4\nX1 1 0 DOBLE\n"
           ".subckt DOBLE a b\nX1 a m UNA\nX2 m b UNA\n.ends\n"
           ".subckt UNA p q\nR1 p q 1k\n.ends\n.end\n")
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas, inf.ignoradas
    rs = [x for x in c.components if x.type == "R"]
    assert len(rs) == 2 and len({x.ref for x in rs}) == 2
    # el nudo interno lleva el camino completo de instancias
    assert "X1_m" in c.nets
    res = resolver_dc(c)
    assert _v(res, "X1_m") == 2       # dos 1 k en serie con 4 V


def test_subckt_recursivo_y_demasiado_profundo_se_rechazan():
    net = "t\nV1 1 0 DC 1\nX1 1 0 A\n.subckt A x y\nX1 x y A\n.ends\n.end\n"
    _c, inf = SP.parse_spice(net)
    assert any("recursivo" in m for _l, m in inf.ignoradas)
    n = SP.MAX_PROFUNDIDAD_SUBCKT + 1
    defs = "".join(f".subckt S{i} a b\nX1 a b S{i + 1}\n.ends\n" for i in range(n))
    defs += f".subckt S{n} a b\nR1 a b 1k\n.ends\n"
    _c, inf = SP.parse_spice(f"t\nV1 1 0 DC 1\nX1 1 0 S0\n{defs}.end\n")
    assert any("niveles de subcircuito" in m for _l, m in inf.ignoradas)
    # y con exactamente el tope sí se expande
    m = SP.MAX_PROFUNDIDAD_SUBCKT - 1
    defs = "".join(f".subckt S{i} a b\nX1 a b S{i + 1}\n.ends\n" for i in range(m))
    defs += f".subckt S{m} a b\nR1 a b 1k\n.ends\n"
    c, inf = SP.parse_spice(f"t\nV1 1 0 DC 1\nX1 1 0 S0\n{defs}.end\n")
    assert not inf.ignoradas and any(x.type == "R" for x in c.components)


def test_params_de_subckt_se_importan():
    # CI-4 §7.2 (antes «fuera de B.6, ignorados»): ahora la instancia usa su
    # PARAMS: y la definición su valor por defecto (tests/test_circuits_ci4_param_modelo.py)
    net = ("t\nV1 1 0 DC 1\nX1 1 0 R PARAMS: RV=2k\nX2 1 0 R\n"
           ".subckt R a b PARAMS: RV=1k\nR1 a b {RV}\n.ends\n.end\n")
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas
    assert sorted(x.value.to_base() for x in c.components if x.type == "R") == [1000, 2000]


# -------------------------------------------------- seguridad y trampas ----

def test_bloque_control_se_descarta_entero():
    net = ("t\nV1 1 0 DC 1\nR1 1 0 1k\n.control\nshell rm -rf /\n"
           "R9 1 0 1\nrun\n.endc\nR2 1 0 2k\n.end\n")
    c, inf = SP.parse_spice(net)
    assert [x.ref for x in c.components] == ["V1", "R1", "R2"]
    assert len([1 for l, _m in inf.ignoradas if l.startswith(".control")]) == 1
    assert not any("shell" in l or "S9" in l for l, _m in inf.ignoradas)


def test_include_y_lib_siguen_rechazados():
    _c, inf = SP.parse_spice("t\n.include /etc/passwd\n.lib x.lib\nV1 1 0 1\n.end\n")
    assert sum("seguridad" in m for _l, m in inf.ignoradas) == 2


def test_tamano_maximo():
    grande = "t\n" + ("* " + "x" * 1022 + "\n") * (SP.MAX_BYTES // 1024 + 2)
    with pytest.raises(EntradaInvalida, match="MB"):
        SP.parse_spice(grande)


def test_gnd_es_tierra_con_aviso_y_se_exporta_como_cero():
    c, inf = SP.parse_spice("t\nV1 1 gnd DC 2\nR1 1 2 1k\nR2 2 GND 1k\n"
                            "E1 3 Gnd 2 gnd 2\nR3 3 0 1k\n.end\n")
    assert "GND" not in {n.upper() for n in c.nets} and "0" in c.nets
    assert any("tierra" in a for a in inf.avisos)
    e1 = next(x for x in c.components if x.ref == "E1")
    assert e1.parameters["cn"] == "0" and e1.pins["-"] == "0"
    assert " gnd" not in SP.genera_spice(c).lower()
    res = resolver_dc(c)
    assert _v(res, "2") == 1 and _v(res, "3") == 2


@pytest.mark.parametrize("linea, avisa", [
    ("R1 1 0 1M", True), ("R1 1 0 1m", True), ("R1 1 0 1MEG", False),
    ("C1 1 0 1m", False), ("C1 1 0 1M", True), ("R1 1 0 4M7", True),
    ("R1 1 0 10mil", False), ("L1 1 0 2m", False),
])
def test_m_de_mili_avisa_donde_es_sospechosa(linea, avisa):
    _c, inf = SP.parse_spice(f"t\nV1 1 0 DC 1\n{linea}\n.end\n")
    assert any("MILI" in a for a in inf.avisos) is avisa


def test_comentario_en_linea_se_quita():
    c, inf = SP.parse_spice("t\nV1 1 0 DC 1 ; fuente\nR1 1 0 1k ; carga\n.end\n")
    assert not inf.ignoradas
    assert "spice_extra" not in c.components[1].parameters


# ------------------------------------------------------------- AC mag fase ----

def test_ac_mag_fase_en_las_claves_del_motor_de_pequena_senal():
    c, _inf = SP.parse_spice("t\nV1 1 0 DC 2 AC 1.5 30\nR1 1 0 1k\n.end\n")
    v1 = c.components[0]
    assert v1.parameters["ac_mag"].to_base() == Decimal("1.5")
    assert v1.parameters["ac_phase"] == "30"
    assert "ac" not in v1.parameters
    assert "DC 2 AC 1.5 30" in SP.genera_spice(c)


# ---------------------------------------------------------------------- K ----

def _k_red(k="0.9"):
    return ("t\nV1 1 0 DC 1\nRs 1 2 10\nL1 2 0 1m\nL2 3 0 4m\n"
            f"K1 L1 L2 {k}\nRL 3 0 100\n.end\n")


def _a_mano(k, f=1000.0, L1=1e-3, L2=4e-3, Rs=10.0, RL=100.0):
    """Bobinas acopladas por sus dos ecuaciones (Cramer en complejos)."""
    w = 2 * math.pi * f
    M = k * math.sqrt(L1 * L2)
    # incógnitas I1 (entra por el punto de L1) e I2 (por el de L2):
    # 1 = Rs·I1 + jωL1·I1 + jωM·I2 ;  0 = jωM·I1 + (jωL2 + RL)·I2
    a, b, cc, d = Rs + 1j * w * L1, 1j * w * M, 1j * w * M, 1j * w * L2 + RL
    det = a * d - b * cc
    i1, i2 = d / det, -cc / det
    return 1 - Rs * i1, -RL * i2          # V(2), V(3)


@pytest.mark.parametrize("k", ["0.9", "0.5", "-0.7", "1"])
def test_k_equivale_a_las_ecuaciones_de_las_bobinas_acopladas(k):
    c, inf = SP.parse_spice(_k_red(k))
    assert not inf.ignoradas, inf.ignoradas
    assert {x.type for x in c.components} >= {"T", "L"}
    sol = solve_ac(c, "1 kHz")
    v = {p.node: complex(float(p.phasor.re), float(p.phasor.im))
         for p in sol.node_voltages}
    v2, v3 = _a_mano(float(k))
    assert cmath.isclose(v["2"], v2, rel_tol=1e-12)
    assert cmath.isclose(v["3"], v3, rel_tol=1e-12)


def test_k_se_reexporta_como_l1_l2_k_y_vuelve_igual():
    c, _inf = SP.parse_spice(_k_red())
    texto = SP.genera_spice(c)
    assert "L1 2 0 0.001" in texto and "L2 3 0 0.004" in texto
    assert "K1 L1 L2 0.9" in texto and "T93" not in texto
    c2, inf2 = SP.parse_spice(texto)
    assert not inf2.ignoradas
    assert sorted((x.type, str(x.value.to_base())) for x in c2.components) == \
        sorted((x.type, str(x.value.to_base())) for x in c.components)


@pytest.mark.parametrize("linea, motivo", [
    ("K1 L1 L2 1.5", "no es físico"),
    ("K1 L1 R9 0.5", "no es una bobina"),
    ("K1 L1 L1 0.5", "consigo misma"),
    ("K1 L1 L2", "pide"),
])
def test_k_mal_formada_se_rechaza(linea, motivo):
    net = f"t\nV1 1 0 DC 1\nL1 1 0 1m\nL2 2 0 1m\nR9 2 0 1\n{linea}\n.end\n"
    _c, inf = SP.parse_spice(net)
    assert any(motivo in m for _l, m in inf.ignoradas)


def test_k_cero_deja_las_bobinas_y_lo_dice():
    c, inf = SP.parse_spice(_k_red("0"))
    assert not any(x.type == "T" for x in c.components)
    assert any("sin acoplar" in a for a in inf.avisos)


def test_k_doble_sobre_la_misma_bobina_se_acepta_por_modos():
    """Antes se rechazaba («ya está acoplada»); desde 2026-11-08 el grupo va a su
    equivalente exacto por modos (la matriz [[1, ½, ½], [½, 1, 0], [½, 0, 1]] mH tiene
    det = ½ > 0: es física). La alterna contra `acoplos` está en
    `test_circuits_mujal_marin_ca.py`."""
    net = ("t\nV1 1 0 DC 1\nL1 1 0 1m\nL2 2 0 1m\nL3 3 0 1m\nR1 2 0 1\nR2 3 0 1\n"
           "K1 L1 L2 0.5\nK2 L1 L3 0.5\n.end\n")
    _c, inf = SP.parse_spice(net)
    assert not inf.ignoradas
    assert any("equivalente exacto por modos" in a for a in inf.avisos)


# ---------------------------------------------------------- exportación ----

def test_exportar_avisa_de_lo_que_spice_no_tiene():
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("o")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "n"}))
    c.add(Component("R2", "R", q("2 kohm"), {"1": "n", "2": "out"}))
    c.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "out"}))
    texto, avisos = SP.genera_spice_informe(c)
    assert "* O1" in texto
    assert len(avisos) == 1 and "no es el mismo circuito" in avisos[0]


# ------------------------------------------------- trampas de §7.6.4 ----

@pytest.mark.parametrize("directiva, avisa", [
    (".tran 1u 1m", "TMAX"), (".tran 1u 1m 0 10u", None),
    (".tran 1u 1m 0 10u UIC", "UIC"), (".ac dec 10 1 1meg", "por década"),
    (".ac oct 5 1 1k", "por octava"), (".ac lin 100 1 1k", None),
])
def test_trampas_de_analisis_se_avisan(directiva, avisa):
    _c, inf = SP.parse_spice(f"t\nV1 1 0 DC 1\nR1 1 0 1k\n{directiva}\n.end\n")
    assert directiva in inf.analisis
    texto = " ".join(inf.avisos)
    if avisa:
        assert avisa in texto
    else:
        assert directiva not in texto


def test_ic_y_nodeset_se_explican():
    _c, inf = SP.parse_spice("t\nV1 1 0 DC 1\nR1 1 0 1k\n.ic v(1)=0\n.nodeset v(1)=1\n.end\n")
    assert sum("nodeset solo sugiere" in m for _l, m in inf.ignoradas) == 2


# ------------------------------------------------- .MODEL → motor ----

def test_diodo_importado_ya_se_puede_resolver():
    # antes: parámetros SPICE mezclados con los del motor → INVALID
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    c, inf = SP.parse_spice("t\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DM\n"
                            ".model DM D(IS=1e-14 N=1)\n.end\n")
    d1 = next(x for x in c.components if x.ref == "D1")
    # RevTail = 1: la región inversa de ngspice (cola cúbica bajo −3·N·Vt), 2026-12-11
    assert set(d1.parameters) == {"Is", "n", "Vt", "RevTail"}
    assert d1.metadata["spice_model"] == {"IS": "1e-14", "N": "1"}
    assert solve_nonlinear_dc(c).status.name == "CONVERGED"


def test_vt_es_kt_sobre_q_a_27_grados():
    from academic_core.domain.circuits.circuits.spice_modelos import VT_TNOM
    # a mano con las constantes de ngspice 42 (CODATA 2014), medidas el 2026-12-10 invirtiendo
    # I = IS·(e^{V/Vt} − 1) en su salida: 1,38064852e-23 · 300,15 / 1,6021766208e-19
    esperado = Fraction("1.38064852e-23") * Fraction("300.15") / Fraction("1.6021766208e-19")
    assert abs(Fraction(VT_TNOM) - esperado) < Fraction(1, 10**45)


@pytest.mark.parametrize("modelo, linea, motivo", [
    (".model M1M NMOS(LEVEL=2 VTO=1 KP=1m)", "M1 d g 0 0 M1M", "LEVEL"),
    (".model M1M NMOS(VTO=1 U0=600 TOX=1e-7)", "M1 d g 0 0 M1M", "U0"),
    (".model J1M NJF(VTO=1)", "J1 d g 0 J1M", "VTO"),
    (".model QX NPN", "D1 d 0 QX", "no puede usar"),
    (".model DD D", "D1 d 0 DD AREA=0", "AREA"),
])
def test_model_que_el_motor_no_admite_se_dice(modelo, linea, motivo):
    c, inf = SP.parse_spice(f"t\nV1 d 0 DC 1\nV2 g 0 DC 2\n{linea}\n{modelo}\n.end\n")
    assert any(motivo in a and "sin parámetros del motor" in a for a in inf.avisos), inf.avisos
    dispositivo = next(x for x in c.components if x.ref == linea.split()[0])
    assert not dispositivo.parameters   # entra, pero sin parámetros inventados


def test_mos_de_vaciamiento_entra_con_umbral_negativo():
    # 2026-12-08: antes se rechazaba (el motor exigía Vto > 0); ahora entra con el umbral
    # normalizado a la polaridad: Vto = VTO en el NMOS, −VTO en el PMOS
    for modelo, vto in ((".model M1M NMOS(VTO=-1 KP=1m)", "-1"), (".model M1M PMOS(VTO=1 KP=1m)", "-1"),
                        (".model M1M PMOS(VTO=-1 KP=1m)", "1"), (".model M1M NMOS(VTO=1 KP=1m)", "1")):
        c, inf = SP.parse_spice(f"t\nV1 d 0 DC 1\nV2 g 0 DC 2\nM1 d g 0 0 M1M\n{modelo}\n.end\n")
        m = next(x for x in c.components if x.ref == "M1")
        assert m.parameters["Vto"].to_base() == Decimal(vto), (modelo, inf.avisos)


def test_parametros_que_cambian_el_dc_se_avisan():
    _c, inf = SP.parse_spice("t\nV1 c 0 DC 5\nV2 b 0 DC 0.7\nQ1 c b 0 QN\n"
                             ".model QN NPN(BF=100 RBM=50 CJE=1p TF=1n)\n.end\n")
    texto = " ".join(inf.avisos)
    # 2026-12-10: VAF ya se modela (Gummel-Poon de continua). 2026-12-11: RBM también (con
    # RB > 0); aquí RB = 0 y ngspice no lo usa (medido): se dice, sin «cambia el punto de trabajo»
    assert "RBM/IRB sin RB" in texto and "RBM = 50 cambia el punto de trabajo" not in texto
    assert "CJE, TF entran en el AC de pequeña señal y en el transitorio (cargas GP)" in texto


def test_modelo_no_declarado_y_sustrato():
    c, inf = SP.parse_spice("t\nV1 c 0 DC 5\nQ1 c b 0 sub QN\nQ2 c b 0 QZ\nR1 b 0 1k\n"
                            ".model QN NPN\n.end\n")
    assert any("sustrato sub ignorado" in a for a in inf.avisos)
    assert any("QZ no declarado" in a for a in inf.avisos)
    q1 = next(x for x in c.components if x.ref == "Q1")
    assert q1.pins == {"C": "c", "B": "b", "E": "0"} and q1.parameters["polarity"] == "NPN"


def test_parasitas_en_serie_y_exportacion_sin_duplicar():
    c, inf = SP.parse_spice("t\nV1 1 0 DC 5\nR1 1 2 1k\nD1 2 0 DM\n"
                            ".model DM D(RS=10)\n.end\n")
    rs = [x for x in c.components if (x.metadata or {}).get("spice_serie_de") == "D1"]
    assert len(rs) == 1 and rs[0].value.to_base() == 10
    d1 = next(x for x in c.components if x.ref == "D1")
    assert d1.pins["A"] == "D1_Ai"
    texto = SP.genera_spice(c)
    assert "D1 2 0 DM" in texto and "R94" not in texto and "RS=10" in texto


def test_dispositivo_hecho_en_el_editor_exporta_su_model():
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.units import parse_quantity as q
    c = Circuit("d")
    c.add(Component("V1", "V", q("5 V"), {"+": "1", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "1", "2": "2"}))
    c.add(Component("D1", "D", None, {"A": "2", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    texto, avisos = SP.genera_spice_informe(c)
    assert "D1 2 0 M_D1" in texto and ".MODEL M_D1 D(IS=1E-14 N=1)" in texto.upper()
    assert any("Vt = 0.02585" in a for a in avisos)      # 25,85 mV ≠ kT/q a 27 °C
    c2, inf = SP.parse_spice(texto)
    d = next(x for x in c2.components if x.ref == "D1")
    assert d.parameters["Is"].to_base() == Decimal("1e-14")
