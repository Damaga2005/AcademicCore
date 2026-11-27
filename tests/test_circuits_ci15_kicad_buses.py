# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: **buses** de KiCad a través de un pin de hoja (2026-11-27).

Hallado al sondear ``kicad-cli`` 7.0.11: un pin de hoja que es un bus (``D[0..1]``) une cada miembro
de la hoja madre (la red de etiqueta ``D0``) con el de la hija; el importador no lo hacía (R1–R3 y
R2–R4 quedaban separadas). Ahora sí, para buses vector (ascendentes y descendentes) y de grupo
(``{A B}``, ``USB{DP DM}``, con miembros vector dentro).

* Oráculo 1: la partición de ``kicad-cli`` (se salta sin él).
* Oráculo 2: los miembros de cada bus, **escritos a mano** aquí (no con ``miembros_bus``), y la
  partición que se espera de ellos: madre y hija, cada miembro con una resistencia a tierra.
* Cada caso pone etiquetas solo a algunos miembros (al azar) en cada lado, y una red ajena que no
  debe unirse.

Bus en una sola hoja: un cable que sale de un ``bus_entry`` sin etiqueta no se une a nada en KiCad;
con la etiqueta del miembro, sí (contra ``kicad-cli``). Aquí ``bus``/``bus_entry`` se ignoran y solo une
la etiqueta: lo mismo.

Alias de bus (``bus_alias``) y buses por pines de hoja en varios niveles: ``test_circuits_ci15_kicad_profundo``.
"""

from __future__ import annotations

import random
import shutil
import subprocess

import pytest

from academic_core.domain.circuits.circuits.importa_kicad import importa_kicad, lee_sexpr, miembros_bus
from test_circuits_ci7_ola46_kicad import LIBS, _lib, _pin_xy

KICAD = shutil.which("kicad-cli")
EF = "(effects (font (size 1.27 1.27)))"
#: bus → miembros, escritos a mano
BUSES = {
    "D[0..1]": ["D0", "D1"],
    "D[3..1]": ["D3", "D2", "D1"],
    "ADDR[10..12]": ["ADDR10", "ADDR11", "ADDR12"],
    "{SDA SCL}": ["SDA", "SCL"],
    "USB{DP DM}": ["USB.DP", "USB.DM"],
    "{CLK B[0..1]}": ["CLK", "B0", "B1"],
}


def genera(bus: str, semilla: int):
    r = random.Random(f"{bus}-{semilla}")

    def u():
        return "%08x-%04x-%04x-%04x-%012x" % tuple(r.getrandbits(b) for b in (32, 16, 16, 16, 48))
    raiz, hoja = u(), u()
    r0, rh = f"/{raiz}", f"/{raiz}/{hoja}"

    def sim(lib, ref, val, x, y, ruta):
        pines = " ".join(f'(pin "{n}" (uuid {u()}))' for n, *_ in LIBS[lib])
        return (f'(symbol (lib_id "{lib}") (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {u()}) '
                f'(property "Reference" "{ref}" (at {x} {y} 0) {EF}) (property "Value" "{val}" (at {x} {y} 0) {EF}) '
                f'{pines} (instances (project "p" (path "{ruta}" (reference "{ref}") (unit 1)))))')

    def res(ref, i, red, ruta, partes):
        x, y = 25.4 + 25.4 * (i % 6), 25.4 + 25.4 * (i // 6)
        partes.append(sim("Device:R", ref, "1k", x, y, ruta))
        a, b = _pin_xy("Device:R", "1", x, y, 0, ""), _pin_xy("Device:R", "2", x, y, 0, "")
        partes.append(f'(label "{red}" (at {a[0]} {a[1]} 0) {EF} (uuid {u()}))')
        partes.append(sim("power:GND", f"#P{ref}", "GND", b[0], b[1], ruta))

    def fichero(uid, partes, extra=""):
        return (f'(kicad_sch (version 20230121) (generator eeschema) (uuid {uid}) (paper "A4")\n'
                f'(lib_symbols {_lib("Device:R")} {_lib("power:GND")})\n' + "\n".join(partes) + f"\n{extra})")

    miembros = BUSES[bus]
    en_madre = [m for m in miembros if r.random() < 0.8] or miembros[:1]
    en_hija = [m for m in miembros if r.random() < 0.8] or miembros[-1:]
    p, q, esperado = [], [], {}
    for i, m in enumerate(en_madre):
        res(f"R{i + 1}", i, m, r0, p)
        esperado.setdefault(m, []).append(f"R{i + 1}")
    res("R90", 10, "AJENA", r0, p)                       # no es del bus: sola
    for i, m in enumerate(en_hija):
        res(f"R{i + 51}", i, m, rh, q)
        esperado.setdefault(m, []).append(f"R{i + 51}")
    sx, sy = 190.5, 25.4
    p.append(f'(label "{bus}" (at {sx} {sy + 5.08} 0) {EF} (uuid {u()}))')
    p.append(f'(sheet (at {sx} {sy}) (size 30.48 10.16) (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) '
             f'(uuid {hoja}) (property "Sheetname" "S" (at {sx} {sy - 1} 0) {EF}) '
             f'(property "Sheetfile" "s.kicad_sch" (at {sx} {sy + 12} 0) {EF}) '
             f'(pin "{bus}" passive (at {sx} {sy + 5.08} 180) {EF} (uuid {u()})) '
             f'(instances (project "p" (path "{r0}" (page "2")))))')
    q.append(f'(hierarchical_label "{bus}" (shape input) (at 177.8 25.4 0) {EF} (uuid {u()}))')
    textos = {"raiz.kicad_sch": fichero(raiz, p, '(sheet_instances (path "/" (page "1")))'),
              "s.kicad_sch": fichero(u(), q)}
    particion = {frozenset((ref, "1") for ref in refs) for refs in esperado.values()} | {frozenset({("R90", "1")})}
    return textos, particion


def _nuestra(textos):
    imp = importa_kicad(textos["raiz.kicad_sch"], "b", hojas=textos)
    g = {}
    for (ref, num), red in imp.redes_por_pin.items():
        if num == "1":
            g.setdefault(red, set()).add((ref, num))
    return {frozenset(v) for v in g.values()}


CASOS = [(b, s) for b in BUSES for s in range(4)]


def test_miembros_escritos_a_mano():
    for bus, miembros in BUSES.items():
        assert miembros_bus(bus) == miembros, bus
    assert miembros_bus("D0") == [] and miembros_bus("[1..2]") == ["1", "2"]


@pytest.mark.parametrize("bus, semilla", CASOS)
def test_bus_por_pin_de_hoja_une_miembro_a_miembro(bus, semilla):
    textos, esperado = genera(bus, semilla)
    assert _nuestra(textos) == esperado


@pytest.mark.skipif(KICAD is None, reason="kicad-cli no está instalado")
@pytest.mark.parametrize("bus, semilla", CASOS)
def test_bus_por_pin_de_hoja_como_kicad_cli(bus, semilla, tmp_path):
    textos, _esperado = genera(bus, semilla)
    for f, t in textos.items():
        (tmp_path / f).write_text(t, encoding="utf-8")
    pr = subprocess.run([KICAD, "sch", "export", "netlist", "-o", str(tmp_path / "r.net"),
                         str(tmp_path / "raiz.kicad_sch")], capture_output=True, text=True, timeout=120)
    assert pr.returncode == 0, pr.stderr
    nets = next(h for h in lee_sexpr((tmp_path / "r.net").read_text(encoding="utf-8"))[1:]
                if isinstance(h, list) and h[0] == "nets")
    kicad = set()
    for n in nets[1:]:
        g = frozenset((str(nd[1][1]), str(nd[2][1])) for nd in n[1:] if nd[0] == "node" and str(nd[2][1]) == "1"
                      and not str(nd[1][1]).startswith("#"))
        if g:
            kicad.add(g)
    assert _nuestra(textos) == kicad


def _plano_con_entrada(etiqueta_en_r1: bool):
    """Una hoja: bus «D[0..1]» con su etiqueta; R1 llega al bus por un cable y un «bus_entry»
    (con o sin etiqueta «D0» en ese cable); R2 lleva la etiqueta «D0»."""
    r = random.Random(f"plano-{etiqueta_en_r1}")

    def u():
        return "%08x-%04x-%04x-%04x-%012x" % tuple(r.getrandbits(b) for b in (32, 16, 16, 16, 48))
    raiz = u()
    partes = []
    for ref, x in (("R1", 50.8), ("R2", 101.6)):
        partes.append(f'(symbol (lib_id "Device:R") (at {x} 50.8 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) '
                      f'(uuid {u()}) (property "Reference" "{ref}" (at {x} 50.8 0) {EF}) '
                      f'(property "Value" "1k" (at {x} 50.8 0) {EF}) (pin "1" (uuid {u()})) (pin "2" (uuid {u()})) '
                      f'(instances (project "p" (path "/{raiz}" (reference "{ref}") (unit 1)))))')
    a1 = _pin_xy("Device:R", "1", 50.8, 50.8, 0, "")          # (50.8, 46.99)
    a2 = _pin_xy("Device:R", "1", 101.6, 50.8, 0, "")
    partes += [
        f'(wire (pts (xy {a1[0]} {a1[1]}) (xy {a1[0]} 30.48)) (stroke (width 0) (type default)) (uuid {u()}))',
        f'(bus_entry (at {a1[0]} 30.48) (size 2.54 -2.54) (stroke (width 0) (type default)) (uuid {u()}))',
        f'(bus (pts (xy 40.64 27.94) (xy 81.28 27.94)) (stroke (width 0) (type default)) (uuid {u()}))',
        f'(label "D[0..1]" (at 60.96 27.94 0) {EF} (uuid {u()}))',
        f'(label "D0" (at {a2[0]} {a2[1]} 0) {EF} (uuid {u()}))',
    ]
    if etiqueta_en_r1:
        partes.append(f'(label "D0" (at {a1[0]} 38.1 0) {EF} (uuid {u()}))')
    texto = (f'(kicad_sch (version 20230121) (generator eeschema) (uuid {raiz}) (paper "A4")\n'
             f'(lib_symbols {_lib("Device:R")})\n' + "\n".join(partes) + '\n(sheet_instances (path "/" (page "1"))))')
    return texto


@pytest.mark.parametrize("etiqueta", [False, True], ids=["entrada-sin-etiqueta", "entrada-con-etiqueta"])
def test_bus_en_una_hoja_solo_une_por_etiqueta(etiqueta):
    imp = importa_kicad(_plano_con_entrada(etiqueta), "p")
    assert (imp.redes_por_pin[("R1", "1")] == imp.redes_por_pin[("R2", "1")]) == etiqueta


@pytest.mark.skipif(KICAD is None, reason="kicad-cli no está instalado")
@pytest.mark.parametrize("etiqueta", [False, True], ids=["entrada-sin-etiqueta", "entrada-con-etiqueta"])
def test_bus_en_una_hoja_como_kicad_cli(etiqueta, tmp_path):
    (tmp_path / "p.kicad_sch").write_text(_plano_con_entrada(etiqueta), encoding="utf-8")
    pr = subprocess.run([KICAD, "sch", "export", "netlist", "-o", str(tmp_path / "p.net"),
                         str(tmp_path / "p.kicad_sch")], capture_output=True, text=True, timeout=120)
    assert pr.returncode == 0, pr.stderr
    nets = next(h for h in lee_sexpr((tmp_path / "p.net").read_text(encoding="utf-8"))[1:]
                if isinstance(h, list) and h[0] == "nets")
    juntos = any({("R1", "1"), ("R2", "1")} <= {(str(nd[1][1]), str(nd[2][1])) for nd in n[1:] if nd[0] == "node"}
                 for n in nets[1:])
    assert juntos == etiqueta
