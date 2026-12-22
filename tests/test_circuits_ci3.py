# SPDX-License-Identifier: MIT
"""CI-3 ola 1 (dibujo dinámico, dominio): el circuito se transforma según
el modo y cada sustitución explica qué cambia y por qué.

Cada transformación se comprueba REALMENTE: DC contra `dc_equivalent`,
media banda re-resuelta, pequeña señal contra las tensiones del motor y
Thévenin contra sus seis cargas de prueba. La otra mitad son casos malos
(dinámica sin condición, diodo sin estado, frecuencia distinta, sin
nada que transformar).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import dibujo as B
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity as q

VDC = D(0)


def c_(ref, tipo, valor, pines, md=None, params=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


def alto_paso():   # V → C → R → 0: en media banda ganancia 1
    c = Circuit("pa")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("C1", "C", "1 uF", {"1": "a", "2": "o"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c


def rc():
    c = Circuit("rc")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("C1", "C", "1 uF", {"1": "o", "2": "0"}))
    return c


def rl():
    c = Circuit("rl")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "100 ohm", {"1": "a", "2": "o"}))
    c.add(c_("L1", "L", "10 mH", {"1": "o", "2": "0"}))
    return c


def divisor():
    c = Circuit("div")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c


def acoplada():   # V(AC) → C → R a tierra: en media banda ganancia 1
    c = Circuit("ac")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 V"), "ac_phase": D(0)}))
    c.add(c_("C1", "C", "1 uF", {"1": "i", "2": "o"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c


def diodo_ac():
    c = Circuit("d")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 V"), "ac_phase": D(0)}))
    c.add(c_("C1", "C", "10 uF", {"1": "i", "2": "b"}))
    c.add(c_("V2", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(c_("D1", "D", None, {"A": "b", "K": "0"},
             params={"Is": q("1e-14 A"), "n": q("1"),
                     "Vt": q("25.85 mV")}))
    return c


def bjt_ac():
    c = Circuit("q")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 mV"), "ac_phase": D(0)}))
    c.add(c_("V2", "V", "12 V", {"+": "vcc", "-": "0"}))
    c.add(c_("C1", "C", "10 uF", {"1": "i", "2": "b"}))
    c.add(c_("R1", "R", "220 kohm", {"1": "vcc", "2": "b"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "vcc", "2": "c"}))
    c.add(c_("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
             params={"polarity": "NPN", "Is": q("1e-14 A"),
                     "Bf": q("100"), "Br": q("1"), "Nf": q("1"),
                     "Nr": q("1"), "Vt": q("25.85 mV")}))
    return c


# ---------------------------------------------------------------------------
# DC
# ---------------------------------------------------------------------------

def test_dc_sustituye_c_abierto_y_l_fuente_cero():
    t = B.a_continua(rc())
    assert t.aplicable
    assert any("C1" in ln and "abierto" in ln for ln in t.lineas())
    assert not any(x.type.upper() == "C" for x in t.circuito.components)
    tt = B.a_continua(rl())
    assert tt.aplicable
    assert not any(x.type.upper() == "L" for x in tt.circuito.components)
    assert any("L1" in ln and "0 V" in ln for ln in tt.lineas())


def test_dc_sin_dinamica_no_transformo_nada():
    t = B.a_continua(divisor())
    assert t.aplicable
    assert t.circuito.to_storage() == divisor().to_storage()


def test_leyenda_de_todos_los_modos():
    for modo in B.MODOS:
        assert modo in B.LEYENDAS


# ---------------------------------------------------------------------------
# Media banda
# ---------------------------------------------------------------------------

def test_media_banda_c_a_hilo_y_v_dc_a_tierra():
    t = B.a_media_banda(acoplada())
    assert t.aplicable, t.motivo_no
    assert any("C1" in ln and "cortocircuito" in ln for ln in t.lineas())
    assert not any(x.type.upper() == "C" for x in t.circuito.components)
    # la fuente AC sobrevive: la resistencia sigue entre vivos y tierra
    r1 = next(x for x in t.circuito.components if x.ref == "R1")
    assert len(set(r1.pins.values())) == 2


def test_media_banda_pasobajo_colapsa_y_lo_dice():
    t = B.a_media_banda(rc())
    assert not t.aplicable
    assert "colapsado" in t.motivo_no or "ganancia 0" in t.motivo_no


def test_media_banda_con_transistor_empieza_por_su_pequena_senal():
    """CI-18: antes se rehusaba. Emisor común sin RE: |Av| = gm·RC y el circuito queda sin C."""
    t = B.a_media_banda(bjt_ac())
    assert t.aplicable, t.motivo_no
    assert [s.ref for s in t.sustituciones][-1] == "C1"
    assert {c.type.upper() for c in t.circuito.components} == {"V", "R", "G"}
    gm = next(c.value.value for c in t.circuito.components if c.type == "G")
    assert abs(t.datos["nodos"]["c"][0] + gm) < D("1e-9") * gm        # 1 mV · gm · 1 kΩ


# ---------------------------------------------------------------------------
# Transitorio y conmutación
# ---------------------------------------------------------------------------

def test_transitorio_pide_las_condiciones_iniciales():
    t = B.a_transitorio(rc(), {})
    assert not t.aplicable
    assert "C1" in t.motivo_no


def test_transitorio_con_condicion_sustituye_y_lo_dice():
    t = B.a_transitorio(rc(), {"C1": "5 V"})
    assert t.aplicable
    assert any("fuente de 5 V" in ln for ln in t.lineas())
    assert not any(x.type.upper() == "C" for x in t.circuito.components)


def test_transitorio_de_bobina_usa_amperios():
    t = B.a_transitorio(rl(), {"L1": "0.2 A"})
    assert t.aplicable
    assert any("fuente de 0.2 A" in ln for ln in t.lineas())


def test_transitorio_con_valor_mal_escrito_se_rechaza():
    with pytest.raises(EntradaInvalida):
        B.a_transitorio(rc(), {"C1": "volts"})


def test_conmutacion_nombra_el_tramo():
    t = B.a_conmutacion(rc(), {"C1": "0 V"}, "diodo_ON")
    assert t.aplicable
    assert t.datos.get("tramo") == "diodo_ON"
    assert t.circuito.name.endswith("diodo_ON")


# ---------------------------------------------------------------------------
# Pequeña señal
# ---------------------------------------------------------------------------

def test_pequena_senal_diodo_cuadra_con_el_motor():
    t = B.a_pequena_senal(diodo_ac())
    assert t.aplicable, t.motivo_no
    assert any("rd" in ln for ln in t.lineas())
    assert any("tierra AC" in ln for ln in t.lineas())
    assert "AC coincide" in (t.datos.get("ac") or "")


def test_pequena_senal_bjt_hibrido_pi_cuadra():
    t = B.a_pequena_senal(bjt_ac())
    assert t.aplicable, t.motivo_no
    assert any("híbrido-π" in ln for ln in t.lineas())
    assert not any(x.type.upper() == "Q" for x in t.circuito.components)
    # fuentes DC quedan a tierra: la V2 sigue como hilo
    v2 = next(x for x in t.circuito.components if x.ref == "V2")
    assert v2.value.to_base() == 0


def test_pequena_senal_sin_nada_no_lineal_se_rehuse():
    t = B.a_pequena_senal(divisor())
    assert not t.aplicable
    assert "incremental" in t.motivo_no or "alterna" in t.motivo_no


def test_pequena_senal_pasa_las_dependientes_intactas():
    c = diodo_ac()
    c.add(c_("E1", "E", "2", {"+": "b", "-": "0"},
             params={"cp": "b", "cn": "0"}))
    t = B.a_pequena_senal(c)
    assert t.aplicable, t.motivo_no
    e1 = next(x for x in t.circuito.components if x.ref == "E1")
    assert e1.value.to_base() == 2
    assert e1.parameters["cp"] == "b"
    assert not any(x.type.upper() == "D" for x in t.circuito.components)


# ---------------------------------------------------------------------------
# Thévenin, fasores y dos puertos
# ---------------------------------------------------------------------------

def test_thevenin_del_divisor_verifica_las_cargas():
    t = B.a_thevenin(divisor(), "o", "0")
    assert t.aplicable, t.motivo_no
    assert t.datos.get("cargas", 0) >= 4
    assert "6 V" in t.lineas()[0]
    assert "500" in t.lineas()[0]
    assert len(t.circuito.components) == 2


def test_thevenin_con_no_lineal_se_rehuse_con_motivo():
    t = B.a_thevenin(bjt_ac(), "c", "0")
    assert not t.aplicable
    assert t.motivo_no


def test_fasores_pide_f_positiva_y_da_su_convenio():
    with pytest.raises(EntradaInvalida):
        B.a_fasores(rc(), "0 Hz")
    t = B.a_fasores(rc(), "1 kHz")
    assert t.aplicable
    assert t.datos["convenio"] == "pico, e^+jωt"


def test_fasores_detecta_frecuencia_ajena():
    c = rc()
    from academic_core.domain.circuits.units import parse_quantity
    c.components[0].parameters["frequency"] = parse_quantity("2 MHz")
    t = B.a_fasores(c, "1 kHz")
    assert not t.aplicable
    assert "otra frecuencia" in t.motivo_no


def test_dos_puertos_z_del_divisor():
    t = B.a_dos_puertos(divisor(), "a", "0", "o", "0")
    assert t.aplicable, t.motivo_no
    assert t.datos["matriz"] == "z"
    assert t.datos["valores"]["a11"] is not None


def test_dos_puertos_con_parametro_inventado_se_rechaza():
    with pytest.raises(EntradaInvalida):
        B.a_dos_puertos(divisor(), "a", "0", "o", "0", parametros="t")


def test_dos_puertos_con_nudo_inexistente_lo_dice():
    t = B.a_dos_puertos(divisor(), "z", "0", "o", "0")
    assert not t.aplicable
    assert t.motivo_no


# ---------------------------------------------------------------------------
# Diodo por tramos
# ---------------------------------------------------------------------------

def test_tramos_on_funde_off_abre_vg_bateria():
    base = diodo_ac()
    on = B.a_diodo_tramos(base, {"D1": "ON"})
    assert on.aplicable
    assert any("cortocircuito" in ln for ln in on.lineas())
    off = B.a_diodo_tramos(base, {"D1": "OFF"})
    assert off.aplicable
    assert any("abierto" in ln for ln in off.lineas())
    vg = B.a_diodo_tramos(base, {"D1": "vg"})
    assert vg.aplicable
    assert any("0.7 V" in ln for ln in vg.lineas())
    assert any(x.type == "V" and x.ref.startswith("V9")
               for x in vg.circuito.components)


def test_tramos_sin_estado_lo_pide():
    t = B.a_diodo_tramos(diodo_ac(), {})
    assert not t.aplicable
    assert "D1" in t.motivo_no


def test_tramos_con_estado_inventado_se_rechaza():
    with pytest.raises(EntradaInvalida):
        B.a_diodo_tramos(diodo_ac(), {"D1": "tal_vez"})


def test_transformacion_se_puede_enviar():
    t = B.a_continua(rc())
    txt = "\n".join(t.lineas())
    assert "C1" in txt and "abierto" in txt
