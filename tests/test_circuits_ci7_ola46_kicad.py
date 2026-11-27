# SPDX-License-Identifier: MIT
"""Ola 46 (§18.2, D12): importar esquemas de KiCad (``.kicad_sch``).

Oráculo: **KiCad de verdad** (``kicad-cli sch export netlist``, KiCad 7.0.11)
sobre los mismos ficheros. Se comparan las **particiones** de los pines de los
componentes en redes (qué pines están juntos) y los nombres de las redes con
nombre. Los esquemas los escribe esta prueba (``_esquema``, otro código que el
importador), a mano y al azar: piezas giradas y reflejadas, cables en L,
etiquetas repetidas y símbolos de alimentación. Si ``kicad-cli`` no está, esas
pruebas se saltan; las demás no lo necesitan.
"""

from __future__ import annotations

import random
import re
import shutil
import subprocess
import uuid

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.importa_kicad import importa_kicad, lee_sexpr, valor_kicad

KICAD = shutil.which("kicad-cli")
necesita_kicad = pytest.mark.skipif(KICAD is None, reason="kicad-cli no está instalado")

#: biblioteca embebida: (nombre, [(número, nombre del pin, x, y)])  (Y hacia arriba)
LIBS = {
    "Device:R": [("1", "~", 0, 3.81), ("2", "~", 0, -3.81)],
    "Device:C": [("1", "~", 0, 3.81), ("2", "~", 0, -3.81)],
    "Device:L": [("1", "1", 0, 3.81), ("2", "2", 0, -3.81)],
    "Device:D": [("1", "K", -3.81, 0), ("2", "A", 3.81, 0)],
    "Device:LED": [("1", "K", -3.81, 0), ("2", "A", 3.81, 0)],
    "Device:Q_NPN_BCE": [("1", "B", -5.08, 0), ("2", "C", 2.54, 5.08), ("3", "E", 2.54, -5.08)],
    "Device:Q_PNP_BCE": [("1", "B", -5.08, 0), ("2", "C", 2.54, 5.08), ("3", "E", 2.54, -5.08)],
    "Device:Q_NMOS_GDS": [("1", "G", -5.08, 0), ("2", "D", 2.54, 5.08), ("3", "S", 2.54, -5.08)],
    "Simulation_SPICE:VDC": [("1", "~", 0, 5.08), ("2", "~", 0, -5.08)],
    "Simulation_SPICE:IDC": [("1", "~", 0, 5.08), ("2", "~", 0, -5.08)],
    "power:GND": [("1", "GND", 0, 0)],
    "power:VCC": [("1", "VCC", 0, 0)],
    "power:GNDPWR": [("1", "GNDPWR", 0, 0)],
    "Amplifier_Operational:LM358": [("1", "~", 7.62, 0), ("2", "-", -7.62, -2.54), ("3", "+", -7.62, 2.54),
                                    ("5", "+", -7.62, 2.54)],
}
MULTIUNIDAD = {"Amplifier_Operational:LM358": {"1": 1, "2": 1, "3": 1, "5": 2}}


def _u():
    return str(uuid.UUID(int=random.getrandbits(128)))


def _lib(nombre):
    corto = nombre.split(":")[1]
    unidades = {}
    # el pin de un símbolo de alimentación es «power_in», como en las bibliotecas de KiCad (con
    # «passive», kicad-cli 7.0.11 no lo hace red global: corregido el 2026-11-27)
    tipo = "power_in" if nombre.startswith("power:") else "passive"
    for num, pnom, x, y in LIBS[nombre]:
        u = MULTIUNIDAD.get(nombre, {}).get(num, 1)
        unidades.setdefault(u, []).append(
            f'(pin {tipo} line (at {x} {y} 0) (length 1.27) (name "{pnom}" (effects (font (size 1.27 1.27)))) '
            f'(number "{num}" (effects (font (size 1.27 1.27)))))')
    subs = " ".join(f'(symbol "{corto}_{u}_1" {" ".join(ps)})' for u, ps in sorted(unidades.items()))
    power = " (power)" if nombre.startswith("power:") else ""
    return (f'(symbol "{nombre}"{power} (in_bom yes) (on_board yes) '
            f'(property "Reference" "X" (at 0 0 0) (effects (font (size 1.27 1.27)))) '
            f'(property "Value" "X" (at 0 0 0) (effects (font (size 1.27 1.27)))) {subs})')


def _esquema(simbolos, cables=(), etiquetas=(), uniones=()):
    """``simbolos``: [(lib, ref, valor, x, y, ángulo, espejo, unidad)]."""
    raiz = _u()
    libs = sorted({s[0] for s in simbolos})
    partes = [f'(kicad_sch (version 20230121) (generator eeschema) (uuid {raiz}) (paper "A4")',
              f'(lib_symbols {" ".join(_lib(n) for n in libs)})']
    for (a, b) in cables:
        partes.append(f'(wire (pts (xy {a[0]} {a[1]}) (xy {b[0]} {b[1]})) (stroke (width 0) (type default)) (uuid {_u()}))')
    for (clase, texto, x, y) in etiquetas:
        extra = " (shape input)" if clase == "global_label" else ""
        partes.append(f'({clase} "{texto}"{extra} (at {x} {y} 0) (effects (font (size 1.27 1.27))) (uuid {_u()}))')
    for (x, y) in uniones:
        partes.append(f'(junction (at {x} {y}) (diameter 0) (color 0 0 0 0) (uuid {_u()}))')
    for lib, ref, valor, x, y, ang, esp, unidad in simbolos:
        m = f" (mirror {esp})" if esp else ""
        pines = " ".join(f'(pin "{num}" (uuid {_u()}))' for num, *_r in LIBS[lib])
        partes.append(
            f'(symbol (lib_id "{lib}") (at {x} {y} {ang}){m} (unit {unidad}) (in_bom yes) (on_board yes) (dnp no) '
            f'(uuid {_u()}) (property "Reference" "{ref}" (at {x} {y} 0) (effects (font (size 1.27 1.27)))) '
            f'(property "Value" "{valor}" (at {x} {y} 0) (effects (font (size 1.27 1.27)))) {pines} '
            f'(instances (project "p" (path "/{raiz}" (reference "{ref}") (unit {unidad})))))')
    partes.append('(sheet_instances (path "/" (page "1"))))')
    return "\n".join(partes)


def _pin_xy(lib, num, x, y, ang, esp):
    """Posición del pin escrita aquí (Y invertida, giro antihorario, espejo)."""
    import math
    _n, _nom, px, py = next(p for p in LIBS[lib] if p[0] == num)
    u, v = px, -py
    c, s = round(math.cos(math.radians(ang))), round(math.sin(math.radians(ang)))
    u, v = u * c + v * s, -u * s + v * c
    if esp == "x":
        v = -v
    elif esp == "y":
        u = -u
    return (round(x + u, 4), round(y + v, 4))


def _kicad(texto, tmp_path):
    ruta = tmp_path / "e.kicad_sch"
    ruta.write_text(texto)
    salida = tmp_path / "e.net"
    r = subprocess.run([KICAD, "sch", "export", "netlist", "-o", str(salida), str(ruta)],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    red = lee_sexpr(salida.read_text())
    nets = next(h for h in red[1:] if isinstance(h, list) and h[0] == "nets")
    out = {}
    for n in nets[1:]:
        nombre = str(next(h for h in n[1:] if h[0] == "name")[1])
        nodos = frozenset((str(next(x for x in nd[1:] if x[0] == "ref")[1]),
                           str(next(x for x in nd[1:] if x[0] == "pin")[1]))
                          for nd in n[1:] if nd[0] == "node")
        out[nodos] = nombre
    return out


def _particion(imp):
    grupos = {}
    for (ref, num), red in imp.redes_por_pin.items():
        grupos.setdefault(red, set()).add((ref, num))
    return {frozenset(g): red for red, g in grupos.items()}


def _compara(texto, tmp_path, refs):
    imp = importa_kicad(texto, "e")
    k = _kicad(texto, tmp_path)
    # KiCad no lista los pines de los símbolos de alimentación: solo los de las piezas
    k = {frozenset(p for p in g if p[0] in refs): n for g, n in k.items()}
    k = {g: n for g, n in k.items() if g}
    nuestro = _particion(imp)
    assert set(nuestro) == set(k), (sorted(map(sorted, nuestro)), sorted(map(sorted, k)))
    for g, n in k.items():
        propio = nuestro[g]
        if n == "GND":
            assert propio == "0"
        elif not n.startswith(("Net-", "unconnected-")):
            assert propio == n.lstrip("/"), (n, propio)
    return imp


# ── a mano ──────────────────────────────────────────────────────────────────


def _divisor():
    s = [("Simulation_SPICE:VDC", "V1", "dc 5", 50.8, 76.2, 0, "", 1),
         ("Device:R", "R1", "10k", 76.2, 63.5, 0, "", 1),
         ("Device:R", "R2", "4k7", 76.2, 88.9, 0, "", 1),
         ("power:GND", "#PWR01", "GND", 63.5, 101.6, 0, "", 1)]
    v1p, v1n = _pin_xy(*s[0][:1], "1", *s[0][3:7]), _pin_xy(s[0][0], "2", *s[0][3:7])
    r1a, r1b = _pin_xy(s[1][0], "1", *s[1][3:7]), _pin_xy(s[1][0], "2", *s[1][3:7])
    r2a, r2b = _pin_xy(s[2][0], "1", *s[2][3:7]), _pin_xy(s[2][0], "2", *s[2][3:7])
    g = (63.5, 101.6)
    cables = [(v1p, (v1p[0], r1a[1])), ((v1p[0], r1a[1]), r1a),
              (r1b, r2a), (r2b, (r2b[0], g[1])), ((r2b[0], g[1]), g), (v1n, (v1n[0], g[1])),
              ((v1n[0], g[1]), g)]
    etiquetas = [("label", "out", r2a[0], r2a[1])]
    return _esquema(s, cables, etiquetas)


def test_divisor_a_mano():
    imp = importa_kicad(_divisor(), "div")
    c = imp.circuito
    comp = {x.ref: x for x in c.components}
    assert comp["V1"].pins == {"+": "N1", "-": "0"} or comp["V1"].pins["-"] == "0"
    assert comp["R1"].pins["2"] == "out" == comp["R2"].pins["1"] and comp["R2"].pins["2"] == "0"
    assert comp["R1"].value.to_base() == 10000 and comp["R2"].value.to_base() == 4700
    assert comp["V1"].value.to_base() == 5
    assert comp["V1"].pins["+"] == comp["R1"].pins["1"]
    # y se resuelve: V(out) = 5·4,7/14,7
    from decimal import Decimal as D
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    r = solve_nonlinear_dc(c)
    v = {nv.node: nv.voltage.value for nv in r.node_voltages}
    from fractions import Fraction as F
    esperado = F(5) * F(47, 10) / F(147, 10)            # exacto (no a 28 cifras)
    assert abs(F(v["out"]) - esperado) < F(1, 10**40)


@necesita_kicad
def test_divisor_contra_kicad(tmp_path):
    _compara(_divisor(), tmp_path, {"V1", "R1", "R2"})


@necesita_kicad
def test_transistores_diodos_y_orientaciones_contra_kicad(tmp_path):
    simbolos = [("Device:Q_NPN_BCE", "Q1", "BC547", 100, 100, 90, "x", 1),
                ("Device:Q_PNP_BCE", "Q2", "BC557", 140, 100, 270, "y", 1),
                ("Device:Q_NMOS_GDS", "M1", "2N7000", 100, 140, 180, "", 1),
                ("Device:D", "D1", "1N4148", 140, 140, 90, "", 1),
                ("Device:LED", "D2", "LED", 160, 120, 0, "y", 1),
                ("Device:C", "C1", "100n", 180, 100, 270, "x", 1),
                ("Device:L", "L1", "1m", 180, 140, 180, "y", 1),
                ("Simulation_SPICE:IDC", "I1", "1m", 200, 120, 90, "", 1)]
    pts = {(r, n): _pin_xy(lib, n, x, y, a, e) for lib, r, _v, x, y, a, e, _u in simbolos
           for n, *_x in LIBS[lib]}
    cables = [(pts[("Q1", "2")], pts[("Q2", "2")]), (pts[("M1", "2")], pts[("D1", "2")]),
              (pts[("Q1", "3")], pts[("M1", "3")])]
    etiquetas = [("global_label", "bus", *pts[("C1", "1")]), ("global_label", "bus", *pts[("L1", "2")]),
                 ("label", "k", *pts[("D1", "1")]), ("label", "k", *pts[("I1", "1")]),
                 ("label", "b", *pts[("D2", "1")]), ("label", "b", *pts[("Q2", "1")])]
    imp = _compara(_esquema(simbolos, cables, etiquetas), tmp_path, {s[1] for s in simbolos})
    comp = {x.ref: x for x in imp.circuito.components}
    assert comp["Q1"].type == "Q" and comp["Q1"].parameters["polarity"] == "NPN"
    assert comp["Q2"].parameters["polarity"] == "PNP"
    assert comp["M1"].type == "M" and comp["M1"].pins["B"] == comp["M1"].pins["S"]
    assert comp["M1"].parameters["polarity"] == "NMOS"
    # cada pin propio es el pin de KiCad que tiene ese nombre, y está en su red
    libs = {s[1]: s[0] for s in simbolos}
    for c in imp.circuito.components:
        kref = c.metadata["kicad_ref"]
        for propio, red in c.pins.items():
            num = imp.pines_kicad.get((kref, propio))
            if num is None:                       # el sustrato del MOSFET de 3 patillas
                continue
            nombre_pin = next(p[1] for p in LIBS[libs[kref]] if p[0] == num)
            if c.type in ("D", "Q", "M"):
                assert nombre_pin == propio, (kref, propio, nombre_pin)
            assert imp.redes_por_pin[(kref, num)] == red
    assert comp["D1"].pins["K"] == "k" and comp["C1"].pins["1"] == "bus" == comp["L1"].pins["2"]
    assert any("sustrato" in a for a in imp.avisos) and any("por defecto" in a for a in imp.avisos)


@necesita_kicad
def test_cables_en_t_cruce_sin_union_y_alimentacion(tmp_path):
    s = [("Device:R", "R1", "1k", 100, 100, 90, "", 1), ("Device:R", "R2", "1k", 100, 120, 90, "", 1),
         ("Device:R", "R3", "1k", 130, 110, 0, "", 1), ("Device:R", "R4", "1k", 150, 110, 0, "", 1),
         ("power:VCC", "#PWR1", "VCC", 0, 0, 0, "", 1), ("power:GND", "#PWR2", "GND", 0, 0, 0, "", 1)]
    p = {(r, n): _pin_xy(lib, n, x, y, a, e) for lib, r, _v, x, y, a, e, _u in s if not lib.startswith("power")
         for n, *_x in LIBS[lib]}
    # un cable horizontal largo del pin 2 de R1 hasta x = 160; R3.1 cae en su interior por
    # un cable vertical (T); un cable vertical cruza sin unión
    a = p[("R1", "2")]
    cables = [(a, (160, a[1])), (p[("R3", "1")], (p[("R3", "1")][0], a[1])),
              ((145, 80), (145, 140)),                                  # cruza sin unión
              (p[("R2", "2")], (p[("R2", "2")][0], 140))]
    s[4] = ("power:VCC", "#PWR1", "VCC", 145, 80, 0, "", 1)
    s[5] = ("power:GND", "#PWR2", "GND", p[("R2", "2")][0], 140, 0, "", 1)
    _compara(_esquema(s, cables), tmp_path, {"R1", "R2", "R3", "R4"})


# ── regresiones halladas con los esquemas reales de KiCad 10.0.8 (demos) ─────


def _kicad_opcional(texto, tmp_path, refs):
    return _compara(texto, tmp_path, refs) if KICAD else importa_kicad(texto, "e")


def test_referencia_de_la_instancia_de_la_hoja_raiz(tmp_path):
    """demos/.../boost/smps-com: un fichero de dos proyectos; la «property
    Reference» es la del otro proyecto (siete «R2») y la buena está en ``instances``."""
    texto = _divisor()
    # la propiedad dice R1 en las dos resistencias; la instancia de otro proyecto
    # (otra ruta) dice R9: solo vale la de la ruta de la hoja raíz
    texto = texto.replace('(property "Reference" "R2"', '(property "Reference" "R1"')
    texto = texto.replace('(instances (project "p"',
                          '(instances (project "otro" (path "/00000000-0000-0000-0000-000000000000" '
                          '(reference "R9") (unit 1))) (project "p"')
    imp = _kicad_opcional(texto, tmp_path, {"V1", "R1", "R2"})
    comp = {x.ref: x for x in imp.circuito.components}
    assert set(comp) == {"V1", "R1", "R2"}
    assert comp["R2"].pins["2"] == "0" and comp["R1"].pins["2"] == "out" == comp["R2"].pins["1"]


def test_alimentacion_marcada_power_de_otra_biblioteca(tmp_path):
    """demos/interf_u: «interf_u:GND» (con «(power)») y referencia «#019»."""
    texto = _divisor().replace("power:GND", "interf_u:GND").replace('"#PWR01"', '"#019"')
    assert "(power)" in texto
    imp = _kicad_opcional(texto, tmp_path, {"V1", "R1", "R2"})
    comp = {x.ref: x for x in imp.circuito.components}
    assert comp["R2"].pins["2"] == "0" == comp["V1"].pins["-"]
    assert not any("tierra" in a for a in imp.avisos)


def test_tierras_de_nombre_distinto_no_se_unen(tmp_path):
    """demos/simulation/q17: R32 entre GND y GNDPWR; unirlas la cortocircuitaba."""
    a, b = _pin_xy("Device:R", "1", 76.2, 63.5, 0, ""), _pin_xy("Device:R", "2", 76.2, 63.5, 0, "")
    s = [("Device:R", "R1", "1k", 76.2, 63.5, 0, "", 1),
         ("power:GND", "#PWR1", "GND", *a, 0, "", 1), ("power:GNDPWR", "#PWR2", "GNDPWR", *b, 0, "", 1)]
    imp = _kicad_opcional(_esquema(s), tmp_path, {"R1"})
    r1 = imp.circuito.components[0]
    assert r1.pins == {"1": "0", "2": "GNDPWR"}
    assert any("GNDPWR" in a and "no las une" in a for a in imp.avisos)
    # sin GND, la única tierra es el 0 (como antes)
    s[1] = ("power:GNDPWR", "#PWR1", "GNDPWR", *a, 0, "", 1)
    imp = importa_kicad(_esquema(s), "e")
    assert imp.circuito.components[0].pins == {"1": "0", "2": "0"}


@necesita_kicad
@pytest.mark.parametrize("semilla", range(40))
def test_esquemas_aleatorios_contra_kicad(tmp_path, semilla):
    r = random.Random(4600 + semilla)
    random.seed(4600 + semilla)
    libs = ["Device:R", "Device:C", "Device:L", "Device:D", "Device:Q_NPN_BCE", "Device:Q_NMOS_GDS",
            "Simulation_SPICE:VDC"]
    letras = {"Device:R": "R", "Device:C": "C", "Device:L": "L", "Device:D": "D",
              "Device:Q_NPN_BCE": "Q", "Device:Q_NMOS_GDS": "Q", "Simulation_SPICE:VDC": "V"}
    valores = {"R": "1k", "C": "1u", "L": "1m", "D": "D", "Q": "Q", "V": "5"}
    simbolos, ocupados, cuenta = [], set(), {}
    for _ in range(r.randint(2, 7)):
        lib = r.choice(libs)
        while True:
            x, y = 25.4 + 12.7 * r.randint(0, 12), 25.4 + 12.7 * r.randint(0, 9)
            if (x, y) not in ocupados:
                ocupados.add((x, y))
                break
        le = letras[lib]
        cuenta[le] = cuenta.get(le, 0) + 1
        simbolos.append((lib, f"{le}{cuenta[le]}", valores[le], x, y, r.choice([0, 90, 180, 270]),
                         r.choice(["", "", "x", "y"]), 1))
    pines = [(s[1], n, _pin_xy(s[0], n, *s[3:7])) for s in simbolos for n, *_x in LIBS[s[0]]]
    cables, etiquetas = [], []
    for _ in range(r.randint(0, len(pines))):
        (_r1, _n1, a), (_r2, _n2, b) = r.sample(pines, 2)
        esquina = (a[0], b[1]) if r.random() < 0.5 else (b[0], a[1])
        for u, v in ((a, esquina), (esquina, b)):
            if u != v:
                cables.append((u, v))
    for _ in range(r.randint(0, 4)):
        _rr, _nn, p = r.choice(pines)
        etiquetas.append((r.choice(["label", "global_label"]), r.choice(["a", "b", "c"]), *p))
    texto = _esquema(simbolos, cables, etiquetas)
    _compara(texto, tmp_path, {s[1] for s in simbolos})


# ── falla cerrado ───────────────────────────────────────────────────────────


def test_falla_cerrado():
    opamp = [("Amplifier_Operational:LM358", "U1", "LM358", 100, 100, 0, "", 1),
             ("Device:R", "R1", "1k", 50, 50, 0, "", 1)]
    with pytest.raises(EntradaInvalida, match="varias unidades"):
        importa_kicad(_esquema(opamp))
    imp = importa_kicad(_esquema(opamp), parcial=True)
    assert [c.ref for c in imp.circuito.components] == ["R1"]
    assert any("fuera" in a and "U1" in a for a in imp.avisos)
    raro = [("Device:R", "X1", "1k", 0, 0, 0, "", 1)]
    with pytest.raises(EntradaInvalida, match="no se traduce"):
        importa_kicad(_esquema(raro))
    malo = [("Device:R", "R1", "diez", 0, 0, 0, "", 1)]
    with pytest.raises(EntradaInvalida, match="R1"):
        importa_kicad(_esquema(malo))
    jer = _esquema([("Device:R", "R1", "1k", 0, 0, 0, "", 1)]).replace(
        '(sheet_instances', '(sheet (at 0 0) (size 10 10)) (sheet_instances')
    with pytest.raises(EntradaInvalida, match="jerárquicas"):
        importa_kicad(jer)
    for texto in ("", "(kicad_sch", "(kicad_pcb (version 20230121))", "(a) (b)", '(kicad_sch "x)'):
        with pytest.raises(EntradaInvalida):
            importa_kicad(texto)
    viejo = _esquema([("Device:R", "R1", "1k", 0, 0, 0, "", 1)]).replace("20230121", "20200101")
    with pytest.raises(EntradaInvalida, match="KiCad 6"):
        importa_kicad(viejo)
    sin_tierra = importa_kicad(_esquema([("Device:R", "R1", "1k", 0, 0, 0, "", 1)]))
    assert any("tierra" in a for a in sin_tierra.avisos)


def test_valores():
    casos = {("10k", "R"): 10000, ("4k7", "R"): 4700, ("1R5", "R"): 1.5, ("2M2", "R"): 2200000,
             ("1meg", "R"): 1000000, ("100n", "C"): 1e-7, ("2.2uF", "C"): 2.2e-6, ("4µ7", "C"): 4.7e-6,
             ("1m", "L"): 1e-3, ("dc 5", "V"): 5, ("3.3V", "V"): 3.3, ("10mA", "I"): 0.01, ("47", "R"): 47}
    from academic_core.domain.circuits.units import parse_quantity
    for (t, tipo), esperado in casos.items():
        assert float(parse_quantity(valor_kicad(t, tipo)).to_base()) == pytest.approx(esperado, rel=1e-12), t
    for t, tipo in (("diez", "R"), ("1R5", "C"), ("1.5k3", "R"), ("", "R")):
        with pytest.raises(EntradaInvalida):
            valor_kicad(t, tipo)


def test_cadenas_con_escapes():
    arbol = lee_sexpr(r'(a "x \"y\" \\ z" (b 1))')
    assert arbol[1] == 'x "y" \\ z' and arbol[2] == ["b", "1"]


def test_editor_importa_y_resuelve(qtbot, tmp_path, monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "db")
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    import academic_core.ui.circuits as ui
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    core.engineering.create_project("P")
    panel = ui.EngineeringPanel(core)
    qtbot.addWidget(panel)
    panel.refresh_projects()
    panel.projects.setCurrentRow(0)
    assert panel.btn_import_kicad.isEnabled()
    mensajes = []
    monkeypatch.setattr(ui, "information", lambda _p, titulo, texto: mensajes.append((titulo, texto)))
    ruta = tmp_path / "divisor.kicad_sch"
    ruta.write_text(_divisor())
    panel._importar_kicad(str(ruta))
    panel._importar_kicad(str(ruta))                      # el segundo no pisa al primero
    assert set(core.engineering.repo.circuits_of("P")) >= {"divisor", "divisor (2)"}
    assert mensajes[-1][0] == "KiCad importado"
    c = core.engineering.repo.load_circuit("P", "divisor")
    assert {x.ref for x in c.components} == {"V1", "R1", "R2"}
    # un fichero que no se puede importar no deja nada a medias
    malo = tmp_path / "malo.kicad_sch"
    malo.write_text(_esquema([("Device:R", "X1", "1k", 0, 0, 0, "", 1)]))
    errores = []
    monkeypatch.setattr(ui, "show_ui_error", lambda _p, e, t: errores.append(str(e)))
    panel._importar_kicad(str(malo))
    assert errores and "no se traduce" in errores[-1]
    assert "malo" not in core.engineering.repo.circuits_of("P")
