"""Capacidades de las uniones contra ngspice: alterna, transitorio, lectura y escritura de tarjetas.

Los valores de referencia los dio ngspice 42 (ngspice-42, Linux) con el mismo netlist y están copiados aquí: las
pruebas no necesitan ngspice. En transitorio, con ``method=gear reltol=1e-5``. No es una prueba general: valen
para estos circuitos. Aparte se compararon circuitos al azar de las mismas formas (docs/CHANGELOG, 2026-12-26).
"""
import cmath
import math
from dataclasses import replace
from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.ondas_spice import con_ondas
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre

TRANSITORIO = {
    'diodos que solo guardan difusión': (
        'V2 g 0 PULSE(-5 5 1e-08 5e-09 5e-09 3.5e-08 1e-07)\n'
        'R1 g c 1k\n'
        'D1 c b X\n'
        'R2 b 0 100\n'
        'D2 0 c Y\n'
        '.model X D(IS=1e-14 TT=5n VJ=0.7)\n'
        '.model Y D(IS=1e-13 TT=8n N=1.4)\n',
        'c', 1e-07, [
            ('5e-09', -0.885), ('1e-08', -0.885), ('1.5e-08', -0.8498), ('2e-08', 1.0643), ('2.5e-08', 1.0771),
            ('3e-08', 1.0805), ('3.5e-08', 1.0816), ('4e-08', 1.082), ('4.5e-08', 1.0821), ('5e-08', 1.0822),
            ('5.5e-08', 0.1282), ('6e-08', -0.8547), ('6.5e-08', -0.872), ('7e-08', -0.8787),
            ('7.5e-08', -0.8818), ('8e-08', -0.8833), ('8.5e-08', -0.8841), ('9e-08', -0.8845),
            ('9.5e-08', -0.8848)]),
    'diodos con las dos capacidades': (
        'V2 g 0 PULSE(-5 5 1e-08 5e-09 5e-09 3.5e-08 1e-07)\n'
        'R1 g c 1k\n'
        'D1 c b X\n'
        'R2 b 0 100\n'
        'D2 0 c Y\n'
        '.model X D(IS=1e-14 TT=20n CJO=4p M=0.4)\n'
        '.model Y D(IS=1e-13 TT=8n CJO=10p)\n',
        'c', 1e-07, [
            ('5e-09', -0.6337), ('1e-08', -0.6337), ('1.5e-08', -0.6115), ('2e-08', 0.3672), ('2.5e-08', 1.0326),
            ('3e-08', 1.0553), ('3.5e-08', 1.0645), ('4e-08', 1.0697), ('4.5e-08', 1.0731), ('5e-08', 1.0754),
            ('5.5e-08', 0.3015), ('6e-08', 0.1415), ('6.5e-08', -0.4324), ('7e-08', -0.6105),
            ('7.5e-08', -0.6237), ('8e-08', -0.6288), ('8.5e-08', -0.6312), ('9e-08', -0.6324),
            ('9.5e-08', -0.633)]),
    'dos bipolares en cascada': (
        'V1 vcc 0 5\n'
        'V2 g 0 PULSE(0 3 1e-07 5e-08 5e-08 3.5e-07 1e-06)\n'
        'R1 g a 1k\n'
        'Q1 c a 0 X\n'
        'R2 vcc c 1k\n'
        'R3 c b 2.2k\n'
        'Q2 d b 0 X\n'
        'R4 vcc d 1k\n'
        '.model X NPN(IS=1e-15 BF=100 TF=.5n TR=10n CJE=5p VJE=0.8 MJE=0.4 CJC=3p VJC=0.7 MJC=0.3 VAF=50 '
        'IKF=20m BR=3)\n',
        'd', 1e-06, [
            ('5e-08', 0.0325), ('1e-07', 0.0325), ('1.5e-07', 0.0459), ('2e-07', 3.1885), ('2.5e-07', 4.9903),
            ('3e-07', 4.9996), ('3.5e-07', 5.0), ('4e-07', 5.0), ('4.5e-07', 5.0), ('5e-07', 5.0),
            ('5.5e-07', 5.0006), ('6e-07', 0.0634), ('6.5e-07', 0.0353), ('7e-07', 0.033), ('7.5e-07', 0.0326),
            ('8e-07', 0.0325), ('8.5e-07', 0.0325), ('9e-07', 0.0325), ('9.5e-07', 0.0325)]),
    'inversores MOS nivel 1': (
        'V1 vcc 0 5\n'
        'V2 g 0 PULSE(0 5 4e-10 2e-10 2e-10 1.4e-09 4e-09)\n'
        'R1 g a 1k\n'
        'M1 c a 0 0 XN W=4u L=1u\n'
        'M2 c a vcc vcc XP W=10u L=1u\n'
        'M3 d c 0 0 XN W=4u L=1u\n'
        'M4 d c vcc vcc XP W=10u L=1u\n'
        'C1 d 0 100f\n'
        'C2 c 0 10f\n'
        '.model XN NMOS(LEVEL=1 VTO=.7 KP=1e-4 PHI=.65 TOX=20n CGSO=300p CGDO=300p CGBO=200p CBD=20f CBS=20f '
        'GAMMA=0.4 LAMBDA=0.02)\n'
        '.model XP PMOS(LEVEL=1 VTO=-.8 KP=4e-5 PHI=.65 TOX=20n CGSO=300p CGDO=300p CBD=20f CBS=20f '
        'GAMMA=0.4 LAMBDA=0.02)\n',
        'd', 4e-09, [
            ('2e-10', 0.0), ('4e-10', 0.0), ('6e-10', -0.0573), ('8e-10', 3.1211), ('1e-09', 4.7959),
            ('1.2e-09', 4.9805), ('1.4e-09', 4.9981), ('1.6e-09', 4.9998), ('1.8e-09', 5.0), ('2e-09', 5.0),
            ('2.2e-09', 5.0963), ('2.4e-09', 1.9252), ('2.6e-09', 0.1782), ('2.8e-09', 0.0143),
            ('3e-09', 0.0012), ('3.2e-09', 0.0001), ('3.4e-09', 0.0), ('3.6e-09', 0.0), ('3.8e-09', 0.0)]),
    'inversores MOS nivel 2': (
        'V1 vcc 0 5\n'
        'V2 g 0 PULSE(0 5 4e-10 2e-10 2e-10 1.4e-09 4e-09)\n'
        'R1 g a 1k\n'
        'M1 c a 0 0 XN W=4u L=1u\n'
        'M2 c a vcc vcc XP W=10u L=1u\n'
        'M3 d c 0 0 XN W=4u L=1u\n'
        'M4 d c vcc vcc XP W=10u L=1u\n'
        'C1 d 0 100f\n'
        'C2 c 0 10f\n'
        '.model XN NMOS(LEVEL=2 VTO=.7 KP=1e-4 PHI=.65 TOX=20n CGSO=300p CGDO=300p CGBO=200p CBD=20f CBS=20f '
        'GAMMA=0.4 LAMBDA=0.02)\n'
        '.model XP PMOS(LEVEL=2 VTO=-.8 KP=4e-5 PHI=.65 TOX=20n CGSO=300p CGDO=300p CBD=20f CBS=20f '
        'GAMMA=0.4 LAMBDA=0.02)\n',
        'd', 4e-09, [
            ('2e-10', 0.0), ('4e-10', 0.0), ('6e-10', -0.0484), ('8e-10', 2.6816), ('1e-09', 4.7216),
            ('1.2e-09', 4.9732), ('1.4e-09', 4.9975), ('1.6e-09', 4.9998), ('1.8e-09', 5.0), ('2e-09', 5.0),
            ('2.2e-09', 5.0834), ('2.4e-09', 2.4027), ('2.6e-09', 0.2494), ('2.8e-09', 0.0202),
            ('3e-09', 0.0016), ('3.2e-09', 0.0001), ('3.4e-09', 0.0), ('3.6e-09', 0.0), ('3.8e-09', 0.0)]),
    'dos JFET': (
        'V1 vcc 0 12\n'
        'V2 g 0 PULSE(-3 0 1e-08 5e-09 5e-09 3.5e-08 1e-07)\n'
        'R1 g a 10k\n'
        'J1 c a 0 X\n'
        'R2 vcc c 1k\n'
        'J2 vcc c d X\n'
        'R3 d 0 2.2k\n'
        '.model X NJF(VTO=-2 BETA=1e-3 LAMBDA=0.01 IS=1e-14 CGS=4p CGD=2p PB=0.9)\n',
        'c', 1e-07, [
            ('5e-09', 11.5651), ('1e-08', 11.5651), ('1.5e-08', 11.5777), ('2e-08', 11.5766),
            ('2.5e-08', 11.5707), ('3e-08', 11.5232), ('3.5e-08', 11.4396), ('4e-08', 11.3202),
            ('4.5e-08', 11.1418), ('5e-08', 10.9061), ('5.5e-08', 10.811), ('6e-08', 11.0862),
            ('6.5e-08', 11.3746), ('7e-08', 11.5213), ('7.5e-08', 11.5547), ('8e-08', 11.5605),
            ('8.5e-08', 11.5612), ('9e-08', 11.5618), ('9.5e-08', 11.5624)]),
    'elevador con bobina': (
        'V1 e 0 5\n'
        'L1 e s 47u\n'
        'V2 g 0 PULSE(0 5 0 20n 20n 2.5u 5u)\n'
        'R3 g a 100\n'
        'Q1 s a 0 Y\n'
        'D1 s c X\n'
        'C1 c 0 1u\n'
        'R1 c 0 100\n'
        '.model Y NPN(IS=1e-14 BF=200 TF=.4n TR=20n CJE=10p CJC=5p)\n'
        '.model X D(IS=1e-9 N=1.5 TT=5n CJO=40p)\n',
        'c', 2e-05, [
            ('1e-06', 4.2749), ('2e-06', 4.2324), ('3e-06', 4.3234), ('4e-06', 4.5894), ('5e-06', 4.8453),
            ('6e-06', 4.7994), ('7e-06', 4.7516), ('8e-06', 4.9428), ('9e-06', 5.4405), ('1e-05', 5.9074),
            ('1.1e-05', 5.8536), ('1.2e-05', 5.7954), ('1.3e-05', 6.0614), ('1.4e-05', 6.7323),
            ('1.5e-05', 7.3431), ('1.6e-05', 7.2774), ('1.7e-05', 7.205), ('1.8e-05', 7.5131),
            ('1.9e-05', 8.281)]),
}
ALTERNA = {
    'bipolar con Early, rodilla y XTF': (
        'V1 vcc 0 12\n'
        'V2 g 0 DC 0 AC 1\n'
        'C1 g a 1u\n'
        'R1 vcc a 47k\n'
        'R2 a 0 10k\n'
        'Q1 c a e X\n'
        'R3 vcc c 1k\n'
        'R4 e 0 300\n'
        'C2 e 0 10u\n'
        '.model X NPN(IS=1e-15 BF=150 VAF=50 IKF=10m TF=.5n XTF=4 VTF=3 ITF=20m TR=10n CJE=5p VJE=0.8 '
        'MJE=0.4 CJC=3p VJC=0.6 MJC=0.4)\n',
        'c', [
            ('10000', 105.287, -169.125), ('100000', 107.256, -178.937), ('1000000', 107.273, 179.728),
            ('10000000', 107.043, 176.197), ('100000000', 89.5164, 146.205), ('1000000000', 16.09, 95.087)]),
    'MOS nivel 1': (
        'V1 vcc 0 5\n'
        'V2 g 0 DC 1.5 AC 1\n'
        'R1 g a 10k\n'
        'M1 c a 0 0 X W=20u L=2u\n'
        'R2 vcc c 10k\n'
        '.model X NMOS(LEVEL=1 VTO=.7 KP=1e-4 PHI=.65 TOX=20n CGSO=300p CGDO=300p CGBO=200p CBD=20f CBS=20f '
        'PB=0.9 MJ=0.4 GAMMA=0.4 LAMBDA=0.02)\n',
        'c', [
            ('10000', 7.77319, 179.996), ('100000', 7.77319, 179.955), ('1000000', 7.77299, 179.554),
            ('10000000', 7.75316, 175.552), ('100000000', 6.30697, 140.894), ('1000000000', 0.938059, 66.127)]),
    'MOS nivel 2': (
        'V1 vcc 0 5\n'
        'V2 g 0 DC 1.5 AC 1\n'
        'R1 g a 10k\n'
        'M1 c a 0 0 X W=20u L=2u\n'
        'R2 vcc c 10k\n'
        '.model X NMOS(LEVEL=2 VTO=.7 KP=1e-4 PHI=.65 TOX=20n CGSO=300p CGDO=300p CGBO=200p CBD=20f CBS=20f '
        'PB=0.9 MJ=0.4 GAMMA=0.4 LAMBDA=0.02)\n',
        'c', [
            ('10000', 6.57313, 179.996), ('100000', 6.57313, 179.958), ('1000000', 6.57298, 179.583),
            ('10000000', 6.55852, 175.834), ('100000000', 5.46382, 142.77), ('1000000000', 0.848632, 65.587)]),
}


def _lee(texto):
    return SP.parse_spice("t\n" + texto + ".end\n")[0]


def _transitorio(nombre, **mas):
    texto, nudo, t_fin, puntos = TRANSITORIO[nombre]
    circuito = con_ondas(_lee(texto), t_fin)
    r = corre(circuito, Analisis("TRAN", {"mira": nudo, "tstop": f"{t_fin:.6g}", "h": f"{t_fin / 400:.6g}",
                                          "inicio": "op", "tolerancia": "pico", **mas}))
    trazas = [(float(t), float(v)) for t, v in r.puntos]
    return r, [(min(trazas, key=lambda q: abs(q[0] - float(t))), v) for t, v in puntos]


@pytest.mark.parametrize("nombre", TRANSITORIO)
def test_transitorio_como_ngspice(nombre):
    """Sin pedir motor: con carga en las uniones se escoge el rápido.

    Tolerancia, 1 % de la excursión (los flancos duran menos que un paso de la gráfica); media, 0,2 %."""
    r, pares = _transitorio(nombre)
    assert r.medidas["motor"] == "rapido"
    excursion = max(v for _p, v in pares) - min(v for _p, v in pares)
    fallos = [abs(y - v) / excursion for (_t, y), v in pares]
    assert max(fallos) < 1e-2, fallos
    assert sum(fallos) / len(fallos) < 2e-3


def test_el_motor_exacto_conserva_la_carga_del_jfet_en_los_quiebros():
    """Antes la olvidaba en cada esquina de la fuente y daba por bueno un drenador con más de 1 V de error."""
    _r, pares = _transitorio("dos JFET", motor="exacto", h="5e-10")
    assert max(abs(y - v) for (_t, y), v in pares) < 0.1


@pytest.mark.parametrize("motor", ["rapido", "exacto"])
@pytest.mark.parametrize("nombre", ALTERNA)
def test_alterna_como_ngspice(nombre, motor):
    texto, nudo, puntos = ALTERNA[nombre]
    r = corre(_lee(texto), Analisis("AC", {"f1": "1e4", "f2": "1e9", "n": 6, "fuente": "V2", "entrada": "g",
                                           "salida": nudo, "motor": motor}))
    fases = [float(p) for _f, p in r.medidas["fase"]]
    assert len(r.puntos) == len(puntos)
    for (_f, db), fase, (_f2, modulo, grados) in zip(r.puntos, fases, puntos):
        motor_v = cmath.rect(10 ** (float(db) / 20), math.radians(fase))
        assert abs(motor_v - cmath.rect(modulo, math.radians(grados))) < 3e-4 * modulo


def test_las_uniones_de_la_tarjeta_del_bipolar_llegan_al_motor():
    c = _lee("Q1 c b 0 X\nR1 c 0 1k\nR2 b 0 1k\n"
             ".model X NPN(IS=1e-15 BF=100 CJE=5p VJE=0.8 MJE=0.4 CJC=3p VJC=0.6 MJC=0.25)\n")
    p = next(x for x in c.components if x.type == "Q").parameters
    leidos = [p[k].value for k in ("Vje", "Mje", "Vjc", "Mjc")]
    assert leidos == [Decimal("0.8"), Decimal("0.4"), Decimal("0.6"), Decimal("0.25")]


@pytest.mark.parametrize("nivel", [1, 2])
def test_exportar_y_volver_a_leer_un_mos_da_la_misma_alterna(nivel):
    c = _lee(ALTERNA[f"MOS nivel {nivel}"][0])
    # sin la tarjeta original guardada: la escribe el exportador a partir de los parámetros del motor
    limpio = replace(c, components=tuple(replace(x, metadata={}) for x in c.components))
    otra = SP.parse_spice(SP.genera_spice(limpio))[0]

    def curva(circuito):
        fuente = next(x.ref for x in circuito.components if x.type == "V" and "g" in x.pins.values())
        return [float(v) for _f, v in corre(circuito, Analisis("AC", {
            "f1": "1e5", "f2": "1e10", "n": 6, "fuente": fuente, "entrada": "g", "salida": "c"})).puntos]

    assert curva(otra) == pytest.approx(curva(c), abs=1e-9)


def test_alterna_y_seno_en_la_misma_fuente():
    """``AC 1 SIN(0 1 1k)`` tomaba el «SIN(0» como fase; con ``5 SIN(…)`` se conserva la continua."""
    alterna, continua = (next(x for x in _lee(f"V1 a 0 {f}\nR1 a 0 1k\n").components if x.type == "V")
                         for f in ("AC 1 SIN(0 1 1k)", "5 SIN(5 1 1k)"))
    assert (alterna.parameters["ac_mag"].value, alterna.parameters["ac_phase"]) == (1, "0")
    assert alterna.parameters["tran"] == continua.parameters["tran"].replace("(5", "(0") == "SIN(0 1 1K)"
    assert continua.value.value == 5


@pytest.mark.parametrize("fuente,continua", [
    ("AC 1", 0), ("SIN(2 1 1k)", 2), ("AC 1 SIN(2 1 1k)", 2), ("0 SIN(2 1 1k)", 0), ("SIN(2 1 1k 0 0 90)", 3),
    ("PULSE(3 5 1u)", 3), ("PWL(0 1.5 1m 3)", 1.5), ("EXP(1 2)", 1), ("DC 4 AC 1", 4)])
def test_la_continua_de_una_fuente_como_ngspice(fuente, continua):
    """Los valores son los de ``op`` en ngspice 42. Antes «AC 1» metía 1 V en el punto de trabajo y la onda, 0."""
    from academic_core.domain.circuits.circuits.ondas_spice import sin_ondas
    r = corre(sin_ondas(_lee(f"V1 a 0 {fuente}\nR1 a 0 1k\n")), Analisis("OP", {}))
    assert float(dict(r.puntos)["a"]) == pytest.approx(continua, abs=1e-12)


def test_una_fuente_solo_de_alterna_no_polariza():
    """Sin continua en la base el transistor está cortado y no hay ganancia: antes salían −46 dB."""
    c = _lee("V2 a 0 AC 1\nR1 a b 1k\nR2 b 0 1k\nV1 d 0 5\nR3 d c 1k\nQ1 c b 0 X\n.model X NPN(IS=1e-15 BF=100)\n")
    r = corre(c, Analisis("AC", {"f1": "10", "f2": "100", "n": 2, "fuente": "V2", "entrada": "a", "salida": "c"}))
    assert all(float(db) < -150 for _f, db in r.puntos)


ASTABLE = ("V1 vcc 0 5\nR1 vcc c1 1k\nR2 vcc c2 1k\nR3 vcc b1 47k\nR4 vcc b2 47k\nC1 c1 b2 10n\nC2 c2 b1 11n\n"
           "Q1 c1 b1 0 X\nQ2 c2 b2 0 X\n.model X NPN(IS=1e-14 BF=100{cargas})\n")


@pytest.mark.parametrize("cargas", [" TF=.4n CJE=10p CJC=4p", ""])
def test_el_astable_conmuta_cuando_dice_ngspice(cargas):
    """Subidas de v(c1) por 2,5 V: 52,94 µs y 760,99 µs en ngspice 42 (``uic``, pasos de 100 ns y de 10 ns, Gear y
    trapecio). Con pasos largos el integrador apagaba el salto o elegía el otro transistor. Sin capacidades ngspice no
    llega al final («timestep too small»); se pide lo mismo con 1 % de margen."""
    r = corre(_lee(ASTABLE.format(cargas=cargas)), Analisis("TRAN", {
        "mira": "c1", "tstop": "9e-4", "h": "1e-6", "tolerancia": "pico"}))
    trazas = [(float(t), float(v)) for t, v in r.puntos]
    subidas = [t1 for (t1, a), (_t2, b) in zip(trazas, trazas[1:]) if a < 2.5 <= b]
    assert subidas == pytest.approx([52.94e-6, 760.99e-6], rel=1e-2, abs=1.5e-6)


def test_oscilador_en_anillo_de_tres_inversores():
    """Cruces por 2,5 V subiendo, el segundo y el octavo: 0,5828 ns y 2,6849 ns en ngspice 42 (``uic``)."""
    red = "V1 vcc 0 5\n" + "".join(
        f"M{2 * k + 1} n{(k + 1) % 3} n{k} 0 0 N W=4u L=1u\nM{2 * k + 2} n{(k + 1) % 3} n{k} vcc vcc P W=10u L=1u\n"
        f"C{k + 1} n{k} 0 20f\n" for k in range(3)) + (
        ".model N NMOS(VTO=.7 KP=1e-4 TOX=20n)\n.model P PMOS(VTO=-.8 KP=4e-5 TOX=20n)\n")
    r = corre(_lee(red), Analisis("TRAN", {"mira": "n0", "tstop": "3e-9", "h": "5e-12", "tolerancia": "pico",
                                           "ic": {"C1": "5"}}))
    trazas = [(float(t), float(v)) for t, v in r.puntos]
    subidas = [t1 + (2.5 - a) / (b - a) * (t2 - t1) for (t1, a), (t2, b) in zip(trazas, trazas[1:]) if a < 2.5 <= b]
    assert subidas[1] == pytest.approx(0.5828e-9, rel=3e-3)
    assert subidas[7] == pytest.approx(2.6849e-9, rel=3e-3)


def test_el_salto_puede_caer_medio_paso_antes_pero_no_otro_valor():
    """La comparación entre las dos corridas: un salto movido una muestra vale; una meseta distinta o un salto movido
    más, no; y sin el integrador de paso propio, tampoco."""
    from academic_core.domain.circuits.circuits.sim_transitorio import compara
    D = Decimal
    r2 = {"tiempos": [D(k) for k in range(13)], "nudos": {"a": [D(0)] * 6 + [D(5)] * 7}, "uniones": True}

    def r1(ys, uniones=True):
        return {"tiempos": [D(2 * k) for k in range(7)], "nudos": {"a": [D(y) for y in ys]}, "uniones": uniones}
    assert compara(r1([0, 0, 0, 5, 5, 5, 5]), r2, "a", True) == 0
    assert compara(r1([0, 0, 0, 0, 5, 5, 5]), r2, "a", True) == 0          # el salto, entre 6 y 8 en vez de entre 5 y 6
    assert compara(r1([0, 0, 0, 0, 0, 5, 5]), r2, "a", True) > 100
    assert compara(r1([0, 0, 0, 5, 5, "4.9", 5]), r2, "a", True) > 1
    assert compara(r1([0, 0, 0, "5.1", 5, 5, 5]), r2, "a", True) > 1
    assert compara(r1([0, 0, 0, 0, 5, 5, 5], False), r2, "a", True) > 100
