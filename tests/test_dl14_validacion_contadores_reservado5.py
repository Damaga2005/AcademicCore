# SPDX-License-Identifier: MIT
"""DL-14 corte 4: división de frecuencia, contadores de rizado y registros contra
soluciones oficiales (AGENTS.md, regla 11).

**Reservado 5**: se transcribió después de escribir ``seq.division``, ``seq.rizado`` y
``seq.registros_diseno`` y se pasó **una vez** sin tocar el motor. El resultado de esa
primera pasada es el estado de la matriz (``docs/labs/DIGITAL_DL14_MATRIX.md`` §2.5), donde
también se declara qué casos se habían visto ya como prueba de humo durante el desarrollo.

Fuentes:

- ``KUPH-*``: T. R. Kuphaldt, «Counters» (worksheet), All About Circuits, CC BY 1.0;
  extracto literal en ``docs/labs/fuentes/kuphaldt/counters.md``. Las figuras (circuitos y
  cronogramas de las respuestas) se leen de las imágenes de la página; la URL de cada una
  está en la matriz.
- ``MUD-*``: M. Mudawar, COE 202, KFUPM, «Modular Sequential Circuits» (diapositivas
  16-22).
- ``ASH-*``: A. S. Hasan Mahmoud, EE 151/200, KFUPM, «Unit 5», diapositiva 28 (dos formas
  de un contador BCD).
- ``OAK-*``: D. Llamocca, ECE 2700, Oakland Univ., Homework 3 solution, problema 4 (Fall
  2024 y Winter 2021): registro de desplazamiento con carga paralela y habilitación.

Las fuentes sin licencia abierta no se versionan (URL y SHA-256 en la matriz).

Qué transcribe el test: el circuito tal como se dibuja (tipo de biestable, flanco, de qué
salida toma el reloj cada etapa, ecuaciones de las entradas de los biestables), los datos
con sus unidades, las ondas de entrada de los cronogramas (valor en cada flanco de subida,
leído de la figura) y la respuesta impresa. El motor simula o diseña; el test solo
compara. Renombres de señales (solo nombres): en Oakland ``s_l`` → ``S`` y ``din`` → ``L``
(la entrada serie que entra por Q0); ``τ`` (retardo de un biestable) → ``tpd = 1``.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.digital.seq import division as DV
from academic_core.domain.digital.seq import registros_diseno as RD
from academic_core.domain.digital.seq import rizado as RZ

# -- Kuphaldt, «Counters» -------------------------------------------------------------------


def kuph_q3():
    """Fig. 01374x01: dos JK con J = K = VDD, reloj por flanco de subida (sin círculo); el
    reloj del MSB es la Q del LSB. Respuesta: «This counter circuit counts in the down
    direction»."""
    a = RZ.analizar_rizado(RZ.contador_rizado(2, "JK", flanco="asc", fuente="Q"))
    return a.sentido, "desc"


def kuph_q31():
    """Fig. 04050x01: JK por flanco de bajada con CLK común; J0 = K0 = VDD, J1 = K1 = Q0.
    Respuesta: «This is a synchronous up counter»."""
    r = DV.recorrido("JK", {"J1": "Q0", "K1": "Q0", "J0": "1", "K0": "1"}, ("Q1", "Q0"), "00")
    return r.sentido, "asc"


def kuph_q32():
    """Fig. 04051x01: JK con J = K = 1 por flanco de bajada; reloj del segundo = Q0.
    Respuesta: «This is an asynchronous up counter»."""
    a = RZ.analizar_rizado(RZ.contador_rizado(2, "JK", flanco="desc", fuente="Q"))
    return a.sentido, "asc"


def kuph_q33():
    """Fig. 04052x01: tres JK con J = K = VDD por flanco de subida; reloj de cada uno = Q
    del anterior. Respuesta: «This is an asynchronous down counter»."""
    a = RZ.analizar_rizado(RZ.contador_rizado(3, "JK", flanco="asc", fuente="Q"))
    return a.sentido, "desc"


Q7 = {"J1": "Q0'", "K1": "Q0'", "J0": "1", "K0": "1"}


def kuph_q7_sentido():
    """Fig. 01398x01: JK con CLK común; J0 = K0 = VDD, J1 = K1 = Q0'. Respuesta: «This
    circuit counts down»."""
    return DV.recorrido("JK", Q7, ("Q1", "Q0"), "00").sentido, "desc"


def kuph_q7_cronograma():
    """Cronograma de la respuesta (fig. 01398x03, valores rotulados entre flancos, 8
    pulsos): Q0 = 0 1 0 1 0 1 0 1 0, Q1 = 0 1 1 0 0 1 1 0 0."""
    r = DV.recorrido("JK", Q7, ("Q1", "Q0"), "00", ciclos=8)
    return dict(r.cronograma), {"Q1": (0, 1, 1, 0, 0, 1, 1, 0, 0), "Q0": (0, 1, 0, 1, 0, 1, 0, 1, 0)}


def kuph_q6():
    """Fig. 01397x02: cuatro JK con CLK común; J0 = K0 = VDD y Jk = Kk = Q(k−1). Respuesta:
    «only eight unique states: 0000, 0001, 0010, 0111, 1000, 1001, 1010, and 1111»."""
    r = DV.recorrido("JK", {"J3": "Q2", "K3": "Q2", "J2": "Q1", "K2": "Q1", "J1": "Q0", "K1": "Q0",
                            "J0": "1", "K0": "1"}, ("Q3", "Q2", "Q1", "Q0"), "0000")
    return r.ciclo, ("0000", "0001", "0010", "0111", "1000", "1001", "1010", "1111")


JOHNSON4 = {"D0": "Q3'", "D1": "Q0", "D2": "Q1", "D3": "Q2"}


def kuph_q12():
    """Fig. 01427x01: cuatro D con Clk común, D0 = Q3' y Dk = Q(k−1); «assuming that all Q
    outputs begin in the low state». Respuesta (fig. 01427x03, 8 pulsos): Q0 sube en el
    flanco 1 y baja en el 5; Q1 en el 2 y el 6; Q2 en el 3 y el 7; Q3 en el 4 y el 8."""
    r = DV.recorrido("D", JOHNSON4, ("Q0", "Q1", "Q2", "Q3"), "0000", ciclos=8)
    return dict(r.cronograma), {"Q0": (0, 1, 1, 1, 1, 0, 0, 0, 0), "Q1": (0, 0, 1, 1, 1, 1, 0, 0, 0),
                                "Q2": (0, 0, 0, 1, 1, 1, 1, 0, 0), "Q3": (0, 0, 0, 0, 1, 1, 1, 1, 0)}


def kuph_q13():
    """Fig. 01475x01: Johnson de cuatro D (D0 = Q3'), salida en la Q del último, «all
    flip-flops power up in the reset condition». Notas: «this circuit is a divide-by-2n
    counter»: con n = 4, divide por 8."""
    r = DV.recorrido("D", JOHNSON4, ("Q0", "Q1", "Q2", "Q3"), "0000")
    return DV.division_bits(r)["Q3"].periodo, 8


def kuph_q20_asincrono():
    """Dos décadas en cascada con puesta a cero asíncrona y una NAND que decodifica 60.
    Respuesta: divide por 60 («every 60 multivibrator pulses equates to 1 output pulse»)."""
    return DV.modulo_por_decodificacion(60, (10, 10), borrado="asincrono").modulo, 60


def kuph_q20_sincrono():
    """Notas de la misma pregunta: «counters with synchronous reset inputs would yield a
    divide-by-61 ratio»."""
    return DV.modulo_por_decodificacion(60, (10, 10), borrado="sincrono").modulo, 61


def kuph_q21():
    """MOD-10, MOD-6, MOD-2, MOD-5 en cadena (fig. 02956x01), f_in = 1.5 kHz. Respuesta:
    150 Hz, 25 Hz, 12.5 Hz, 2.5 Hz."""
    return DV.frecuencias("1.5 kHz", [10, 6, 2, 5]), (Decimal(150), Decimal(25), Decimal("12.5"),
                                                      Decimal("2.5"))


def kuph_q34():
    """MOD-5, MOD-8, MOD-2, MOD-10 (fig. 03073x01), f_in = 25 kHz. Respuesta: 5 kHz,
    625 Hz, 312.5 Hz, 31.25 Hz."""
    # respuesta en hercios: 5 kHz = 5000 Hz (solo el cambio de unidad)
    return DV.frecuencias("25 kHz", [5, 8, 2, 10]), (Decimal(5000), Decimal(625), Decimal("312.5"),
                                                     Decimal("31.25"))


# -- KFUPM, Mudawar, «Modular Sequential Circuits» -----------------------------------------

def _mudawar_arriba():
    """Diapositiva 17: cuatro D por flanco de subida con D = Q' (togglean); «Q1 toggles
    when Q0 goes from 1 down to 0»: el reloj de cada etapa es la Q' de la anterior."""
    return RZ.analizar_rizado(RZ.contador_rizado(4, "D", flanco="asc", fuente="Q'", tpd=1))


def mud_17():
    """«Counts Up from 0 to 15 then back to 0»."""
    a = _mudawar_arriba()
    return (a.sentido, a.ciclo), ("asc", tuple(format(v, "04b") for v in range(16)))


def mud_18():
    """«How to Count Down? Connect Q0 to Clk Q1, Q1 to Clk Q2, Q2 to Clk Q3»: la cuenta es
    hacia abajo («Q'[3:0] is the Down Count»)."""
    a = RZ.analizar_rizado(RZ.contador_rizado(4, "D", flanco="asc", fuente="Q"))
    return a.sentido, "desc"


def mud_19():
    """«Given τ = flip-flop delay → Delay of Q0, Q1, Q2, Q3 = τ, 2τ, 3τ, 4τ» (τ = 1)."""
    a = _mudawar_arriba()
    return {k: int(v) for k, v in a.retardos.items()}, {"Q0": 1, "Q1": 2, "Q2": 3, "Q3": 4}


def mud_22():
    """Diapositiva 22: «Output Q0 Frequency = F/2, Output Q1 Frequency = F/4, Output Q2
    Frequency = F/8, Output Q3 Frequency = F/16»."""
    a = _mudawar_arriba()
    return {k: d.periodo for k, d in a.divisiones.items()}, {"Q0": 2, "Q1": 4, "Q2": 8, "Q3": 16}


# -- KFUPM, EE 151/200, Unit 5, diapositiva 28 ---------------------------------------------

def ash_28_asincrono():
    """Contador binario de 4 bits con borrado directo (asíncrono) al decodificar 1010.
    Respuesta: cuenta 0 … 9 y «10 is immediately cleared to 0» («momentarily»)."""
    r = DV.modulo_por_decodificacion(10, (16,), carga=0, borrado="asincrono")
    return (r.secuencia, r.transitorios), (tuple(range(10)), (10,))


def ash_28_sincrono():
    """Carga síncrona de 0000 al decodificar 1001. Respuesta: «9 exists for a full clock
    cycle and then gets 0000 loaded at the next clock pulse»: 0 … 9 sin transitorios."""
    r = DV.modulo_por_decodificacion(9, (16,), carga=0, borrado="sincrono")
    return (r.secuencia, r.transitorios), (tuple(range(10)), ())


# -- Oakland ECE 2700 HW3 P4: registro de desplazamiento con carga paralela ----------------

def _oakland(E, S, L, D, esperado):
    """«When E = 1: If s_l = 0 (shifting operation). If s_l = 1 (parallel load)»; el
    biestable con E = 0 conserva. Q = Q3Q2Q1Q0; din entra por Q0 y cada bit pasa al de más
    peso. Flanco 1 con resetn = 0 (puesta a cero asíncrona)."""
    d = RD.disenar_registro(4, {"00": "conservar", "01": "conservar", "10": "izquierda", "11": "cargar"},
                            ("E", "S"), "D", serie_izquierda="L")
    pasos = [{"E": e, "S": s, "L": x, "I": i} for e, s, x, i in zip(E, S, L, D, strict=True)]
    pasos[0]["borrado"] = 1
    return tuple(p.codigo for p in RD.simular_registro(d, pasos, "0000")), tuple(esperado.split())


def oak_f24():
    """Fall 2024. Ondas en los flancos 1 … 17 leídas de la figura; respuesta impresa en la
    fila Q (tras el valor inicial 0000)."""
    return _oakland(
        E=[1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1],
        S=[1, 1, 0, 0, 0, 1, 0, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0],
        L=[1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 0, 1, 0, 1],
        D=["0110"] * 4 + ["1001"] * 3 + ["1011"] * 3 + ["1101"] * 4 + ["1110"] * 3,
        esperado="0000 0110 0110 1100 1001 1001 0010 1011 1011 1011 0111 1111 1110 1110 1110 1100 1001")


def oak_w21():
    """Winter 2021, mismo circuito con otras ondas."""
    return _oakland(
        E=[1, 1, 0, 1, 1, 1, 1, 1, 1, 0, 0, 1, 1, 0, 1, 1, 1],
        S=[1, 0, 0, 0, 0, 1, 0, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0],
        L=[1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 0, 1, 0, 1],
        D=["0110"] * 4 + ["1010"] * 3 + ["1101"] * 3 + ["1001"] * 4 + ["1110"] * 3,
        esperado="0000 0001 0001 0010 0101 1010 0100 1101 1101 1101 1101 1011 0110 0110 1110 1100 1001")


SET_RESERVADO5 = {
    "KUPH-CNT-Q3": kuph_q3,
    "KUPH-CNT-Q31": kuph_q31,
    "KUPH-CNT-Q32": kuph_q32,
    "KUPH-CNT-Q33": kuph_q33,
    "KUPH-CNT-Q7-sentido": kuph_q7_sentido,
    "KUPH-CNT-Q7-cronograma": kuph_q7_cronograma,
    "KUPH-CNT-Q6": kuph_q6,
    "KUPH-CNT-Q12": kuph_q12,
    "KUPH-CNT-Q13": kuph_q13,
    "KUPH-CNT-Q20-asincrono": kuph_q20_asincrono,
    "KUPH-CNT-Q20-sincrono": kuph_q20_sincrono,
    "KUPH-CNT-Q21": kuph_q21,
    "KUPH-CNT-Q34": kuph_q34,
    "MUD-17": mud_17,
    "MUD-18": mud_18,
    "MUD-19": mud_19,
    "MUD-22": mud_22,
    "ASH-28-asincrono": ash_28_asincrono,
    "ASH-28-sincrono": ash_28_sincrono,
    "OAK-F24-HW3-P4": oak_f24,
    "OAK-W21-HW3-P4": oak_w21,
}

CASOS = SET_RESERVADO5

#: excluidos (sin respuesta oficial que comparar)
EXCLUIDOS: dict[str, str] = {}

#: discrepancias con su motivo (xfail estricto)
DISCREPAN: dict[str, str] = {}


@pytest.mark.parametrize("cid", [pytest.param(c, marks=[pytest.mark.xfail(strict=True, reason=DISCREPAN[c])]
                                              if c in DISCREPAN else []) for c in CASOS])
def test_caso_oficial(cid):
    got, esperado = CASOS[cid]()
    assert got == esperado, (got, esperado)


def test_recuento():
    """En el alcance, coinciden, discrepan, sin soporte y excluidos (la matriz dice lo mismo)."""
    dis = [c for c in CASOS if c in DISCREPAN]
    assert (len(CASOS), len(CASOS) - len(dis), len(dis), 0, len(EXCLUIDOS)) == (21, 21, 0, 0, 0)


def test_catalogo_sincronizado():
    """Cada caso está en la tabla de la matriz (§2.5) con su estado."""
    doc = (Path(__file__).resolve().parents[1] / "docs" / "labs" / "DIGITAL_DL14_MATRIX.md").read_text(encoding="utf-8")
    cat = doc.split("### 2.5")[1].split("\n## 3")[0]
    for cid in [*CASOS, *EXCLUIDOS]:
        estado = "excluido" if cid in EXCLUIDOS else ("discrepa" if cid in DISCREPAN else "coincide")
        fila = next((l for l in cat.splitlines() if l.startswith(f"| `{cid}` |")), None)
        assert fila is not None, cid
        assert fila.rstrip().endswith(f"| {estado} |"), (cid, fila)
