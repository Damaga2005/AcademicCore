# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: **alias de bus** y **jerarquías profundas** de KiCad (2026-11-27).

Lo que el informe del gate (§10) dejaba sin demostrar.

Alias (``bus_alias``), medido con ``kicad-cli`` 7.0.11 antes de implementarlo:

* dentro de un grupo, un miembro que es alias se expande (``{I2C}``, ``X{I2C}`` → ``X.SDA``…,
  ``{CLK BB}``; los miembros del alias pueden ser vectores);
* el alias vale en todo el proyecto, esté en la raíz, en la hija o en las dos;
* un alias no definido, o con otras mayúsculas, es un miembro literal; el nombre del alias a secas
  (``I2C``) no es un bus y no une nada.

Antes el importador no leía ``bus_alias``: ``{I2C}`` se quedaba en el miembro literal «I2C».

Jerarquía profunda: de 3 a 5 niveles de hojas, cada nivel un fichero, y **el mismo fichero** en dos
ramas (a la misma profundidad o a profundidades distintas). En cada instancia:

* una etiqueta jerárquica sube a la hoja madre;
* una local («LOC») no se une con ninguna otra instancia;
* un bus ``B[0..1]`` baja por todos los niveles y une B0 y B1 de todas las hojas;
* una global («G») en el último nivel.

Oráculos: la partición que se espera, **derivada a mano** de cómo se construye el esquema (no del
importador), y la de ``kicad-cli`` (se salta sin él).

Qué **no** demuestra: hojas de más de 5 niveles (el importador falla cerrado a partir de
``MAX_PROFUNDIDAD`` = 8), alias anidados en alias, ni buses de alias por etiquetas globales.
"""

from __future__ import annotations

import random
import shutil
import subprocess

import pytest
from test_circuits_ci7_ola46_kicad import LIBS, _lib, _pin_xy
from test_circuits_ci15_kicad_buses import genera as genera_bus

from academic_core.domain.circuits.circuits.importa_kicad import (
    EntradaInvalida,
    importa_kicad,
    lee_sexpr,
    miembros_bus,
)

KICAD = shutil.which("kicad-cli")
EF = "(effects (font (size 1.27 1.27)))"


def _particion(imp):
    g = {}
    for (ref, num), red in imp.redes_por_pin.items():
        if num == "1":
            g.setdefault(red, set()).add((ref, num))
    return {frozenset(v) for v in g.values()}


def _kicad(textos, tmp_path, raiz="raiz.kicad_sch"):
    for f, t in textos.items():
        (tmp_path / f).write_text(t, encoding="utf-8")
    pr = subprocess.run([KICAD, "sch", "export", "netlist", "-o", str(tmp_path / "r.net"), str(tmp_path / raiz)],
                        capture_output=True, text=True, timeout=120, check=False)
    assert pr.returncode == 0, pr.stderr
    nets = next(h for h in lee_sexpr((tmp_path / "r.net").read_text(encoding="utf-8"))[1:]
                if isinstance(h, list) and h[0] == "nets")
    out = set()
    for n in nets[1:]:
        g = frozenset((str(nd[1][1]), str(nd[2][1])) for nd in n[1:] if nd[0] == "node" and str(nd[2][1]) == "1"
                      and not str(nd[1][1]).startswith("#"))
        if g:
            out.add(g)
    return out


# -- alias de bus --------------------------------------------------------------------------------
I2C = '(bus_alias "I2C" (members "SDA" "SCL"))'
#: (nombre del pin y la etiqueta, bus base de genera_bus, alias, dónde se define, ¿une como el base?)
ALIAS = [
    ("{I2C}", "{SDA SCL}", I2C, "raiz", True),
    ("{I2C}", "{SDA SCL}", I2C, "hija", True),
    ("{I2C}", "{SDA SCL}", I2C, "ambas", True),
    ("X{I2C}", "{SDA SCL}", I2C, "raiz", True),          # miembros X.SDA, X.SCL
    ("I2C", "{SDA SCL}", I2C, "raiz", False),            # el alias a secas no es un bus
    ("{i2c}", "{SDA SCL}", I2C, "raiz", False),          # otras mayúsculas: literal
    ("{I2C}", "{SDA SCL}", "", "raiz", False),           # sin definir: literal
    ("{BB}", "{CLK B[0..1]}", '(bus_alias "BB" (members "CLK" "B[0..1]"))', "hija", True),
    ("{BB}", "{CLK B[0..1]}", '(bus_alias "BB" (members "CLK" "B0" "B1"))', "raiz", True),
    ("{CLK BB}", "{CLK B[0..1]}", '(bus_alias "BB" (members "B0" "B1"))', "raiz", True),
]


def genera_alias(caso, semilla):
    uso, base, alias, donde, une = caso
    textos, part_base = genera_bus(base, semilla)
    t = {k: v.replace(f'"{base}"', f'"{uso}"') for k, v in textos.items()}
    if uso.startswith("X{"):
        t = {k: v.replace('(label "SDA"', '(label "X.SDA"').replace('(label "SCL"', '(label "X.SCL"')
             for k, v in t.items()}
    for f in t:
        if alias and (donde == "ambas" or (donde == "raiz") == (f == "raiz.kicad_sch")):
            t[f] = t[f].replace('(paper "A4")', f'(paper "A4") {alias}', 1)
    solas = {frozenset({p}) for g in part_base for p in g}
    if isinstance(une, str):              # solo une ese miembro: la red del base que lo contiene
        miembro = {g for g in part_base if any(r.startswith("R") for r, _n in g) and len(g) > 1}
        clk = _refs_de(textos, une)
        return t, {g for g in miembro if {r for r, _n in g} == clk} | {frozenset({p}) for g in part_base
                                                                         for p in g if p[0] not in clk}
    return t, (part_base if une else solas)


def _refs_de(textos, etiqueta):
    """Las R cuya etiqueta (local) es ``etiqueta`` en el esquema de genera_bus."""
    import re
    refs = set()
    for t in textos.values():
        for m in re.finditer(r'property "Reference" "(R\d+)" \(at ([\d.]+) ([\d.]+)', t):
            x, y = float(m.group(2)), float(m.group(3))
            if f'(label "{etiqueta}" (at {x} {round(y - 3.81, 2)} 0)' in t:
                refs.add(m.group(1))
    return refs


def test_miembros_con_alias_escritos_a_mano():
    a = {"I2C": ["SDA", "SCL"], "BB": ["CLK", "B[0..1]"]}
    assert miembros_bus("{I2C}", a) == ["SDA", "SCL"]
    assert miembros_bus("X{I2C}", a) == ["X.SDA", "X.SCL"]
    assert miembros_bus("{BB CS}", a) == ["CLK", "B0", "B1", "CS"]
    assert miembros_bus("I2C", a) == [] and miembros_bus("{i2c}", a) == ["i2c"]
    assert miembros_bus("D[0..1]", a) == ["D0", "D1"]


ALIAS += [   # alias dentro de alias: kicad-cli 7.0.11 **no** lo expande (con y sin llaves); solo CLK une
    ("{BB}", "{CLK B[0..1]}", '(bus_alias "BB" (members "CLK" "CC")) (bus_alias "CC" (members "B0" "B1"))',
     "raiz", "CLK"),
    ("{BB}", "{CLK B[0..1]}", '(bus_alias "BB" (members "CLK" "{CC}")) (bus_alias "CC" (members "B0" "B1"))',
     "raiz", "CLK"),
]
CASOS_ALIAS = [(i, s) for i in range(len(ALIAS)) for s in range(2)]
_ID = [f"{ALIAS[i][0]}-{ALIAS[i][3]}-{'def' if ALIAS[i][2] else 'nodef'}-{s}" for i, s in CASOS_ALIAS]


@pytest.mark.parametrize("i, semilla", CASOS_ALIAS, ids=_ID)
def test_alias_de_bus(i, semilla):
    textos, esperado = genera_alias(ALIAS[i], semilla)
    assert _particion(importa_kicad(textos["raiz.kicad_sch"], "a", hojas=textos)) == esperado


@pytest.mark.skipif(KICAD is None, reason="kicad-cli no está instalado")
@pytest.mark.parametrize("i, semilla", CASOS_ALIAS, ids=_ID)
def test_alias_de_bus_como_kicad_cli(i, semilla, tmp_path):
    textos, esperado = genera_alias(ALIAS[i], semilla)
    assert _kicad(textos, tmp_path) == esperado


# -- jerarquía profunda --------------------------------------------------------------------------
def genera_profundo(profundidad: int, inicios: tuple, semilla: int = 0):
    """Ficheros n1…nD (nk tiene una hoja a n(k+1)); la raíz, una hoja por rama a ``n{inicio}``.
    Devuelve ``(textos, partición esperada)``."""
    r = random.Random(f"prof-{profundidad}-{inicios}-{semilla}")

    def u():
        return "%08x-%04x-%04x-%04x-%012x" % tuple(r.getrandbits(b) for b in (32, 16, 16, 16, 48))
    raiz, tops = u(), [u() for _ in inicios]
    sub = {k: u() for k in range(1, profundidad)}           # la hoja de nk a n(k+1)
    rutas = {k: [] for k in range(1, profundidad + 1)}      # k → [(rama, ruta completa)]
    for b, ini in enumerate(inicios):
        ruta = f"/{raiz}/{tops[b]}"
        for k in range(ini, profundidad + 1):
            rutas[k].append((b, ruta))
            ruta += f"/{sub[k]}" if k < profundidad else ""

    def ref(b, k, t):
        return f"R{b}{k}{t}"

    def sim(lib, refs, x, y):          # refs: [(ruta, referencia)]
        pines = " ".join(f'(pin "{n}" (uuid {u()}))' for n, *_ in LIBS[lib])
        caminos = " ".join(f'(path "{ru}" (reference "{rf}") (unit 1))' for ru, rf in refs)
        return (f'(symbol (lib_id "{lib}") (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {u()}) '
                f'(property "Reference" "{refs[0][1]}" (at {x} {y} 0) {EF}) (property "Value" "1k" (at {x} {y} 0) {EF}) '
                f'{pines} (instances (project "p" {caminos})))')

    def res(refs, i, fila, etiqueta, clase, partes):
        x, y = 25.4 + 25.4 * i, 25.4 + 50.8 * fila
        partes.append(sim("Device:R", refs, x, y))
        a, b = _pin_xy("Device:R", "1", x, y, 0, ""), _pin_xy("Device:R", "2", x, y, 0, "")
        forma = " (shape input)" if clase != "label" else ""
        partes.append(f'({clase} "{etiqueta}"{forma} (at {a[0]} {a[1]} 0) {EF} (uuid {u()}))')
        partes.append(sim("power:GND", [(ru, f"#P{rf}") for ru, rf in refs], b[0], b[1]))

    def hoja(uid, fichero, x, y, etiqueta_arr, partes, ruta_madre):
        partes.append(f'(label "{etiqueta_arr}" (at {x} {y + 5.08} 0) {EF} (uuid {u()}))')
        partes.append(f'(label "B[0..1]" (at {x} {y + 10.16} 0) {EF} (uuid {u()}))')
        insts = " ".join(f'(path "{ru}" (page "{2 + i}"))' for i, ru in enumerate(ruta_madre))
        partes.append(
            f'(sheet (at {x} {y}) (size 30.48 15.24) (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) '
            f'(uuid {uid}) (property "Sheetname" "S{uid[:4]}" (at {x} {y - 1} 0) {EF}) '
            f'(property "Sheetfile" "{fichero}" (at {x} {y + 17} 0) {EF}) '
            f'(pin "ARR" passive (at {x} {y + 5.08} 180) {EF} (uuid {u()})) '
            f'(pin "B[0..1]" passive (at {x} {y + 10.16} 180) {EF} (uuid {u()})) '
            f'(instances (project "p" {insts})))')

    def fichero(uid, partes, extra=""):
        return (f'(kicad_sch (version 20230121) (generator eeschema) (uuid {uid}) (paper "A3")\n'
                f'(lib_symbols {_lib("Device:R")} {_lib("power:GND")})\n' + "\n".join(partes) + f"\n{extra})")

    textos, grupos = {}, {}

    def une(clave, r_):
        grupos.setdefault(clave, set()).add(r_)
    # raíz
    p = []
    for b, ini in enumerate(inicios):
        res([(f"/{raiz}", f"R9{b}1")], b, 0, f"TOP{b}", "label", p)
        une(("arr", b, ini), f"R9{b}1")
        hoja(tops[b], f"n{ini}.kicad_sch", 254, 25.4 + 30.48 * b, f"TOP{b}", p, [f"/{raiz}"])
    res([(f"/{raiz}", "R991")], 0, 1, "B0", "label", p)
    res([(f"/{raiz}", "R992")], 1, 1, "B1", "label", p)
    res([(f"/{raiz}", "R993")], 2, 1, "G", "global_label", p)
    une("B0", "R991"), une("B1", "R992"), une("G", "R993")
    textos["raiz.kicad_sch"] = fichero(raiz, p, '(sheet_instances (path "/" (page "1")))')
    # niveles
    for k in range(1, profundidad + 1):
        if not rutas[k]:
            continue
        q, rs = [], rutas[k]
        res([(ru, ref(b, k, 1)) for b, ru in rs], 0, 0, "ARR", "hierarchical_label", q)
        res([(ru, ref(b, k, 2)) for b, ru in rs], 1, 0, "LOC", "label", q)
        res([(ru, ref(b, k, 4)) for b, ru in rs], 2, 0, "B0", "label", q)
        res([(ru, ref(b, k, 5)) for b, ru in rs], 3, 0, "B1", "label", q)
        q.append(f'(hierarchical_label "B[0..1]" (shape input) (at 177.8 101.6 0) {EF} (uuid {u()}))')
        for b, _ru in rs:
            une(("arr", b, k), ref(b, k, 1))
            une(("loc", b, k), ref(b, k, 2))
            une("B0", ref(b, k, 4)), une("B1", ref(b, k, 5))
        if k < profundidad:
            res([(ru, ref(b, k, 3)) for b, ru in rs], 4, 0, "ABJ", "label", q)
            hoja(sub[k], f"n{k + 1}.kicad_sch", 254, 25.4, "ABJ", q, [ru for _b, ru in rs])
            for b, _ru in rs:
                une(("arr", b, k + 1), ref(b, k, 3))
        else:
            res([(ru, ref(b, k, 6)) for b, ru in rs], 4, 0, "G", "global_label", q)
            for b, _ru in rs:
                une("G", ref(b, k, 6))
        textos[f"n{k}.kicad_sch"] = fichero(u(), q)
    return textos, {frozenset((x, "1") for x in g) for g in grupos.values()}


PROFUNDOS = [(3, (1,)), (3, (1, 1)), (4, (1, 1)), (4, (1, 2)), (5, (1, 3)), (5, (1, 1, 4)),
             (6, (1, 2)), (7, (1, 5)), (8, (1,)), (8, (1, 1, 8))]   # 8 = MAX_PROFUNDIDAD
_IDP = [f"D{d}-ramas{'_'.join(map(str, i))}" for d, i in PROFUNDOS]


@pytest.mark.parametrize("prof, inicios", PROFUNDOS, ids=_IDP)
def test_jerarquia_profunda(prof, inicios):
    textos, esperado = genera_profundo(prof, inicios)
    imp = importa_kicad(textos["raiz.kicad_sch"], "p", hojas=textos)
    assert not imp.avisos, imp.avisos
    assert _particion(imp) == esperado
    # cada instancia del mismo fichero es una pieza propia
    assert len({ref for ref, _n in imp.redes_por_pin}) == sum(len(g) for g in esperado)


@pytest.mark.skipif(KICAD is None, reason="kicad-cli no está instalado")
@pytest.mark.parametrize("prof, inicios", PROFUNDOS, ids=_IDP)
def test_jerarquia_profunda_como_kicad_cli(prof, inicios, tmp_path):
    textos, esperado = genera_profundo(prof, inicios)
    assert _kicad(textos, tmp_path) == esperado


def test_mas_de_max_profundidad_falla_cerrado():
    from academic_core.domain.circuits.circuits.importa_kicad import MAX_PROFUNDIDAD
    textos, _ = genera_profundo(MAX_PROFUNDIDAD + 1, (1,))
    with pytest.raises(EntradaInvalida, match="niveles"):
        importa_kicad(textos["raiz.kicad_sch"], "p", hojas=textos)
    imp = importa_kicad(textos["raiz.kicad_sch"], "p", hojas=textos, parcial=True)
    assert any("niveles" in x for x in imp.avisos)


# -- bus por etiqueta global -----------------------------------------------------------------
GLOBALES = [(bus, donde, s) for bus in ("D[0..1]", "{SDA SCL}", "USB{DP DM}") for donde in ("ambas", "raiz")
            for s in range(2)]


def genera_bus_global(bus, donde, semilla):
    """genera_bus sin el pin de hoja: la etiqueta del bus es **global** en la raíz y, con «ambas»,
    también en la hija. Medido con kicad-cli 7.0.11: con la global en las dos hojas, cada miembro
    se une entre ellas; en una sola, nada."""
    import re
    textos, part_base = genera_bus(bus, semilla)
    t = dict(textos)
    t["raiz.kicad_sch"] = re.sub(r'\(pin "[^"]*" passive \(at [^)]*\) \(effects \(font \(size 1.27 1.27\)\)\) '
                                 r'\(uuid [^)]*\)\) ', "", t["raiz.kicad_sch"])
    t["raiz.kicad_sch"] = t["raiz.kicad_sch"].replace(f'(label "{bus}"', f'(global_label "{bus}" (shape input)')
    if donde == "ambas":
        t["s.kicad_sch"] = t["s.kicad_sch"].replace(f'(hierarchical_label "{bus}"', f'(global_label "{bus}"')
        return t, part_base
    t["s.kicad_sch"] = t["s.kicad_sch"].replace(f'(hierarchical_label "{bus}" (shape input)', f'(label "{bus}"')
    return t, {frozenset({p}) for g in part_base for p in g}


@pytest.mark.parametrize("bus, donde, semilla", GLOBALES)
def test_bus_por_etiqueta_global(bus, donde, semilla):
    textos, esperado = genera_bus_global(bus, donde, semilla)
    assert _particion(importa_kicad(textos["raiz.kicad_sch"], "g", hojas=textos)) == esperado


@pytest.mark.skipif(KICAD is None, reason="kicad-cli no está instalado")
@pytest.mark.parametrize("bus, donde, semilla", GLOBALES)
def test_bus_por_etiqueta_global_como_kicad_cli(bus, donde, semilla, tmp_path):
    textos, esperado = genera_bus_global(bus, donde, semilla)
    assert _kicad(textos, tmp_path) == esperado
