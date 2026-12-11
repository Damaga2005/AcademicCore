# SPDX-License-Identifier: MIT
"""CI-13 cierre: pregunta ``circuito`` con dispositivos no lineales en pequeña señal alrededor
del punto de trabajo (§15.4.3). Oráculo independiente: Shockley por bisección + rd = Vt/Id y la
impedancia paralela con ``cmath``.
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.exercises import EjercicioInvalido, carga, corrige

# Vt de la importación SPICE = kT/q a 27 °C con las constantes de ngspice 42 (CODATA 2014:
# 1,38064852e-23 · 300,15 / 1,6021766208e-19), medidas el 2026-12-10; antes, SI 2019
VT, IS = 0.025864917007157467, 1e-14
CLIP = "R1 IN OUT 1k\nD1 OUT 0 DM\n.MODEL DM D"
CLIP_C = "R1 IN OUT 1k\nD1 OUT 0 DM\nC1 OUT 0 100n\n.MODEL DM D"


def _ej(**o):
    obj = {"id": "c", "tipo": "circuito", "puntos": 4, "referencia": CLIP, "tipos": ["R", "D", "C"],
           "entradas": ["1 V"], "pequena_senal": {"vin": "1 V", "frecuencias": ["1 kHz"]}}
    obj.update(o)
    return {"format": "circuits-exercise/1", "id": "SS", "datos": {}, "objetivos": [obj]}


def _paso(crudo, red):
    return corrige(carga(crudo), {"c": red}).por_paso[0]


def _q(vin, r):
    lo, hi = (0.0, vin) if vin > 0 else (vin, 0.0)
    for _ in range(300):
        m = (lo + hi) / 2
        f = (vin - m) / r - IS * (math.exp(m / VT) - 1)
        lo, hi = (m, hi) if f > 0 else (lo, m)
    return (lo + hi) / 2


def _h(vin, r, f, c=0.0):
    v = _q(vin, r)
    gd = IS * math.exp(v / VT) / VT
    y = gd + 2j * math.pi * f * c
    zp = 1 / y
    return zp / (r + zp)


@pytest.mark.parametrize("vin", [0.8, 1.0, 2.0, 5.0, 12.0])
@pytest.mark.parametrize("r", [100.0, 1000.0, 4700.0])
def test_referencia_contra_el_oraculo_de_shockley(vin, r):
    red = f"R1 IN OUT {r}\nD1 OUT 0 DM\n.MODEL DM D"
    o = carga(_ej(referencia=red, tipos=["R", "D"], pequena_senal={"vin": f"{vin} V",
              "frecuencias": ["1 kHz"]}, entradas=[f"{vin} V"])).objetivos[0]
    ref = o.pequena_senal[1][0].referencia
    assert complex(float(ref[0]), float(ref[1])) == pytest.approx(_h(vin, r, 1e3), rel=1e-6, abs=1e-12)


def test_con_condensador_depende_de_la_frecuencia_cmath():
    o = carga(_ej(referencia=CLIP_C, pequena_senal={"vin": "2 V", "frecuencias": ["100 Hz", "10 kHz", "1 MHz"]},
                  entradas=["2 V"])).objetivos[0]
    for p in o.pequena_senal[1]:
        f = float(p.frecuencia.split()[0]) * {"Hz": 1, "kHz": 1e3, "MHz": 1e6}[p.frecuencia.split()[1]]
        assert complex(float(p.referencia[0]), float(p.referencia[1])) == pytest.approx(
            _h(2.0, 1000.0, f, 100e-9), rel=1e-6, abs=1e-12), p.frecuencia


def test_veredictos():
    c = _ej(referencia=CLIP, tipos=["R", "D"])
    assert _paso(c, CLIP).estado == "correcto"
    assert _paso(c, "R1 IN OUT 1k\nD1 OUT 0 DX\n.MODEL DX D(Is=1e-12)").estado == "incorrecto"
    assert _paso(c, "R1 IN OUT 2k\nD1 OUT 0 DM\n.MODEL DM D").estado == "incorrecto"
    assert _paso(c, "R1 IN OUT 1k\nD1 0 OUT DM\n.MODEL DM D").estado == "incorrecto"   # al revés
    assert _paso(c, "R1 IN OUT 1k\nR2 OUT 0 1k").estado == "incorrecto"                # sin diodo


def test_discrimina_algo_que_la_continua_sola_no_ve():
    """Dos redes con el mismo punto de trabajo y distinta pequeña señal: un C a masa en la salida
    no cambia la continua pero sí la alterna a 10 kHz."""
    solo_dc = _ej(referencia=CLIP, tipos=["R", "D", "C"], pequena_senal=None)
    del solo_dc["objetivos"][0]["pequena_senal"]
    assert _paso(solo_dc, CLIP_C).estado == "correcto"              # la continua no lo distingue
    con_ss = _ej(referencia=CLIP, tipos=["R", "D", "C"],
                 pequena_senal={"vin": "1 V", "frecuencias": ["10 kHz"]})
    r = _paso(con_ss, CLIP_C)
    assert r.estado == "incorrecto" and any("contraejemplo en pequeña señal" in n for n in r.notas)
    assert any("10 kHz" in n and "nodo OUT" in n for n in r.notas)


def test_esperado_y_mensaje_de_exito_la_nombran():
    o = carga(_ej()).objetivos[0]
    esp = o.corrige("", {}).esperado
    assert "pequeña señal en Vin = 1 V, 1 kHz" in esp
    r = _paso(_ej(), CLIP)
    assert any("frecuencias de pequeña señal" in n for n in r.notas)


@pytest.mark.parametrize("ss,motivo", [
    ({"vin": "1 A"}, "vin en V"),
    ({"vin": "1 V", "frecuencias": []}, "de 1 a 10"),
    ({"vin": "1 V", "frecuencias": ["1 V"]}, "inválida"),
    ({"vin": "1 V", "frecuencias": ["-1 Hz"]}, "inválida"),
    ({"vin": "1 V", "frecuencias": [f"{k} kHz" for k in range(1, 12)]}, "de 1 a 10"),
    ({"vin": "1 V", "extra": 1}, "pequena_senal es"),
    ("1 kHz", "pequena_senal es"),
    ({"vin": "x"}, "pequena_senal"),
])
def test_invalidos(ss, motivo):
    with pytest.raises(EjercicioInvalido, match=motivo):
        carga(_ej(pequena_senal=ss))


def test_solo_con_no_lineales():
    crudo = _ej(referencia="R1 IN OUT 1k\nR2 OUT 0 1k", tipos=["R"], pequena_senal={"vin": "1 V"})
    del crudo["objetivos"][0]["entradas"]
    with pytest.raises(EjercicioInvalido, match="pequena_senal solo vale con dispositivos no lineales"):
        carga(crudo)


def test_ramas_de_error_del_motor_de_pequena_senal(monkeypatch):
    """Lo que el linealizador no resuelve: en la referencia se rehúsa; en la respuesta, sin solución
    es incorrecto y «no soportado» queda para revisión (nunca correcto)."""
    from academic_core.domain.circuits.exercises import circuito as CI
    real = CI._ss
    ej = carga(_ej())
    monkeypatch.setattr(CI, "_ss", lambda *a: (None, "invalid", "singular"))
    r = corrige(ej, {"c": CLIP}).por_paso[0]
    assert r.estado == "incorrecto" and any("tu circuito no tiene solución (singular)" in n for n in r.notas)
    monkeypatch.setattr(CI, "_ss", lambda *a: (None, "unsupported", "no soportado"))
    r = corrige(ej, {"c": CLIP}).por_paso[0]
    assert r.estado == "no_verificado" and any("queda para revisión" in n for n in r.notas)
    with pytest.raises(EjercicioInvalido, match="no se resuelve en pequeña señal"):
        carga(_ej())
    monkeypatch.setattr(CI, "_ss", real)
    assert carga(_ej()).objetivos[0].pequena_senal is not None


def test_el_resultado_cambia_el_digest_y_banda_por_defecto():
    a = carga(_ej()).digest
    b = carga(_ej(pequena_senal={"vin": "1 V", "frecuencias": ["2 kHz"]})).digest
    assert a != b
    o = carga(_ej(pequena_senal={"vin": "1 V"})).objetivos[0]
    assert 1 <= len(o.pequena_senal[1]) <= 3


def test_referencia_que_no_converge_se_rehusa():
    # diodo sin resistencia en serie alimentado a 5 V: sin punto de trabajo razonable o no resoluble
    red = "R1 IN OUT 0.000001\nD1 OUT 0 DM\n.MODEL DM D"
    try:
        carga(_ej(referencia=red, tipos=["R", "D"], entradas=["1 V"],
                  pequena_senal={"vin": "100 V", "frecuencias": ["1 kHz"]}))
    except EjercicioInvalido as e:
        assert "no converge" in str(e) or "no se resuelve" in str(e)


def test_continua_no_lineal_con_condensador_y_bobina_usa_el_equivalente_en_continua():
    """C = abierto y L = corto en continua (antes: «no verificado»). Oráculo: Shockley."""
    for red, tipos in ((CLIP_C, ["R", "D", "C"]),
                       ("R1 IN MID 1k\nL1 MID OUT 1m\nD1 OUT 0 DM\n.MODEL DM D", ["R", "D", "L"])):
        crudo = _ej(referencia=red, tipos=tipos, entradas=["1 V", "2 V"])
        del crudo["objetivos"][0]["pequena_senal"]
        ej = carga(crudo)
        for vin, ref in ej.objetivos[0].entradas:
            assert float(ref) == pytest.approx(_q(float(vin), 1000.0), abs=1e-9), (red, vin)
        assert corrige(ej, {"c": red}).por_paso[0].estado == "correcto"
