# SPDX-License-Identifier: MIT
"""CI-3 ola 3 (pulido del dibujo dinámico): los seis límites que quedaban.

1. Morphing: entre dos pasos el elemento sustituido se funde y el nuevo
   aparece con halo, unidos por un conector punteado con la regla.
2. Cada paso trae su duración y su curva (``duracion_ms``/``easing``); la
   reproducción automática usa el ritmo del propio paso, no uno fijo.
3. Reglas finas TR-xx por sustitución (no solo la familia del modo).
4. Modos de reproducción tutor (pregunta antes de revelar) y examen (solo
   el resultado, lista plegada).
5. Capas L3/L4/L7/L8/L9/L11 con datos reales cuando el modo los tiene.
6. Los fantasmas y lo nuevo se colocan en el hueco del elemento sustituido.
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import dibujo as B
from academic_core.domain.circuits.units import parse_quantity as q

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def _movimiento_sin_reducir(monkeypatch):
    """Estas pruebas miran la animación: sin movimiento reducido aunque otra prueba de la
    sesión haya dejado `ACORE_REDUCE_MOTION=1` (CI-16 A13: la página atiende a esa variable)
    o el runner de Windows Server tenga `SPI_GETCLIENTAREAANIMATION=0`."""
    from academic_core.ui import motion as _motion
    monkeypatch.delenv("ACORE_REDUCE_MOTION", raising=False)
    monkeypatch.delenv("ACORE_REDUCED_MOTION", raising=False)
    monkeypatch.setattr(_motion, "_os_reduced_motion", lambda: False)


# ---------------------------------------------------------------------------
# Circuits
# ---------------------------------------------------------------------------

def c_(ref, tipo, valor, pines, md=None, params=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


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


def diodo_ac():
    c = Circuit("d")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 V"), "ac_phase": D(0)}))
    c.add(c_("C1", "C", "10 uF", {"1": "i", "2": "b"}))
    c.add(c_("V2", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(c_("D1", "D", None, {"A": "b", "K": "0"},
             params={"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    return c


def _paso(ps, ref):
    return next(p for p in ps if p.sustitucion and p.sustitucion.ref == ref)


# ---------------------------------------------------------------------------
# 3. Reglas finas TR-xx por sustitución
# ---------------------------------------------------------------------------

def test_continua_etiqueta_cada_sustitucion_con_su_regla_fina():
    ps = B.pasos(rc(), "continua")
    assert _paso(ps, "C1").regla == "TR-DC-1"
    ps = B.pasos(rl(), "continua")
    assert _paso(ps, "L1").regla == "TR-DC-2"


def test_pequena_senal_usa_las_reglas_finas_ss():
    ps = B.pasos(diodo_ac(), "pequena_senal")
    assert _paso(ps, "V2").regla == "TR-SS-2"
    assert _paso(ps, "D1").regla == "TR-SS-5-D"


def test_diodo_tramos_usa_la_regla_pw():
    ps = B.pasos(diodo_ac(), "diodo_tramos", estados={"D1": "ON"})
    assert _paso(ps, "D1").regla == "TR-PW-2"


# ---------------------------------------------------------------------------
# 6. destinos: lo nuevo que crea cada paso, para colocarlo en el hueco
# ---------------------------------------------------------------------------

def test_cada_paso_declara_las_refs_nuevas_que_crea():
    ps = B.pasos(rl(), "continua")
    l1 = _paso(ps, "L1")
    refs = {c.ref for c in l1.circuito.components}
    assert l1.destinos and l1.destinos[0] in refs

    ps = B.pasos(diodo_ac(), "pequena_senal")
    d1 = _paso(ps, "D1")
    refs = {c.ref for c in d1.circuito.components}
    assert d1.destinos and d1.destinos[0] in refs


def test_thevenin_declara_la_fuente_y_la_resistencia_del_equivalente():
    ps = B.pasos(divisor(), "thevenin", polo_a="o", polo_b="0")
    dest = ps[-1].destinos
    assert "V1" in dest and "R1" in dest


# ---------------------------------------------------------------------------
# 2. duración y curva por paso
# ---------------------------------------------------------------------------

def test_cada_paso_trae_su_duracion_y_su_curva():
    ps = B.pasos(rc(), "continua")
    assert ps[0].duracion_ms == 700
    assert all(p.easing == "ease-in-out" for p in ps)
    assert _paso(ps, "C1").duracion_ms > ps[0].duracion_ms


# ---------------------------------------------------------------------------
# 5. capas con datos reales
# ---------------------------------------------------------------------------

def test_la_capa_l3_lleva_las_tensiones_de_nodo_del_paso_dc():
    ult = B.pasos(rc(), "continua")[-1]
    assert ult.capas.get("resultados")          # net -> "V"
    assert ult.capas.get("potencia")            # ref -> "P"


def test_la_capa_l4_y_l7_llevan_region_e_hipotesis_del_diodo():
    ps = B.pasos(diodo_ac(), "diodo_tramos", estados={"D1": "ON"})
    d1 = _paso(ps, "D1")
    assert d1.capas["region"]["D1"] == "ON"
    assert any("supuesto" in h for h in d1.capas["hipotesis"])


def test_una_hipotesis_que_falla_se_marca_en_no_aplicable():
    ps = B.pasos(rc(), "transitorio", condiciones={})
    assert ps[-1].titulo == "No aplicable"
    assert any("⚠" in h for h in ps[-1].capas["hipotesis"])


def test_la_capa_l8_marca_los_puertos_de_thevenin_y_dos_puertos():
    th = B.pasos(divisor(), "thevenin", polo_a="o", polo_b="0")
    assert th[-1].capas.get("puertos") == ["o", "0"]
    q2 = B.pasos(divisor(), "dos_puertos", a1="a", b1="0", a2="o", b2="0")
    assert q2[-1].capas.get("puertos") == ["a", "0", "o", "0"]


def test_la_capa_l11_lleva_el_convenio_fasorial():
    ult = B.pasos(rc(), "fasores", f="1 kHz")[-1]
    assert ult.capas.get("fase", {}).get("f")


# ---------------------------------------------------------------------------
# 4 (dominio). la pregunta del tutor sobre un paso
# ---------------------------------------------------------------------------

def test_la_pregunta_del_tutor_tiene_la_respuesta_entre_las_opciones():
    ps = B.pasos(rc(), "continua")
    c1 = _paso(ps, "C1")
    pr = B.pregunta(c1)
    assert pr is not None
    assert pr.opciones[pr.correcta] == "abierto"
    assert pr.opciones.count(pr.opciones[pr.correcta]) == 1
    assert B.pregunta(ps[0]) is None      # el paso original no se predice


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

@pytest.fixture()
def page(qtbot):
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    return w


def test_las_nuevas_capas_llegan_al_lienzo(page):
    page.set_pasos(B.pasos(diodo_ac(), "diodo_tramos",
                           estados={"D1": "ON"}))
    page.go(1)
    assert page.canvas.capas.get("region", {}).get("D1") == "ON"
    for key in ("resultados", "region", "hipotesis", "puertos",
                "potencia", "fase"):
        assert key in page.canvas.layers


def test_el_morph_funde_el_elemento_sustituido(page):
    page.set_pasos(B.pasos(diodo_ac(), "pequena_senal"))
    i = next(k for k, p in enumerate(page.pasos) if p.origen == "D1")
    page.go(i)
    anim = page.canvas._anim
    assert anim is not None
    assert page.pasos[i].destinos[0] in anim["fade_in"]
    assert anim["ghost"] is not None
    for _ in range(400):
        page.canvas._anim_tick()
    assert page.canvas._anim is None


def test_movimiento_reducido_hace_el_morph_instantaneo(qtbot, monkeypatch):
    monkeypatch.setenv("ACORE_REDUCED_MOTION", "1")
    from academic_core.ui.schematic import TransformPage
    w = TransformPage()
    qtbot.addWidget(w)
    w.set_pasos(B.pasos(diodo_ac(), "pequena_senal"))
    i = next(k for k, p in enumerate(w.pasos) if p.origen == "D1")
    w.go(i)
    assert w.canvas._anim is None


def test_el_ritmo_automatico_usa_la_duracion_del_paso(page):
    page.set_pasos(B.pasos(rc(), "continua"))
    page.speed.setCurrentIndex(2)              # 2×
    assert page._intervalo() == 350            # 700 ms / 2
    assert page.speed.currentData() == 2.0


def test_el_tutor_pregunta_antes_de_revelar_el_paso(page):
    page.set_pasos(B.pasos(rc(), "continua"))
    page.rep.setCurrentIndex(2)                # Tutor
    page.btn_next.click()
    assert not page.pregunta_box.isHidden()
    assert page.index == 0                     # no revela sin responder
    pr = B.pregunta(page.pasos[1])
    boton = next(b for b in page._opt_buttons
                 if b.text() == pr.opciones[pr.correcta])
    boton.click()
    assert page.index == 1
    assert page.pregunta_box.isHidden()


def test_el_examen_muestra_solo_el_resultado(page):
    page.set_pasos(B.pasos(rc(), "continua"))
    page.rep.setCurrentIndex(3)                # Examen
    assert page.steps.isHidden()
    assert page.index == len(page.pasos) - 1
    page.rep.setCurrentIndex(0)                # Manual
    assert not page.steps.isHidden()


def test_en_examen_cargar_los_pasos_va_directo_al_resultado(page):
    page.rep.setCurrentIndex(3)                # Examen primero
    page.set_pasos(B.pasos(rc(), "continua"))
    assert page.steps.isHidden()
    assert page.index == len(page.pasos) - 1


def test_el_morph_coloca_lo_nuevo_en_el_hueco_del_sustituido(page):
    from academic_core.application import schematic as S
    page.set_pasos(B.pasos(diodo_ac(), "pequena_senal"))
    i = next(k for k, p in enumerate(page.pasos) if p.origen == "D1")
    antes = S.layout(page.pasos[i - 1].circuito)["D1"]
    page.go(i)
    destino = page.pasos[i].destinos[0].upper()
    assert page.canvas.layout[destino][:2] == antes[:2]
