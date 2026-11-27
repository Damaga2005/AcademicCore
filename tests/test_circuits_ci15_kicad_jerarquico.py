# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.10: KiCad **jerárquico** (2026-11-27).

Hasta hoy ``importa_kicad`` leía una sola hoja y rehusaba un esquema con hojas. Ahora, con
``hojas=`` (el texto de cada subhoja por su ``Sheetfile``), une las hojas: pin de hoja ↔ etiqueta
jerárquica de la misma instancia, etiquetas locales dentro de su instancia, globales y alimentación
en todo el esquema, y la referencia de cada símbolo por la ruta de su instancia.

Se generan 20 proyectos con semilla: una raíz (fuente, resistencias, etiquetas) y dos ficheros de
subhoja, uno de ellos **instanciado dos veces** (las mismas piezas con dos referencias y las mismas
etiquetas locales, que no deben unirse entre instancias). Dos oráculos que no comparten código con el
importador:

* **``kicad-cli`` 7.0.11** (``sch export netlist`` del proyecto en disco): la partición de pines en
  redes debe ser la misma. Se salta sin ``kicad-cli``.
* **Nodal exacto** (``Fraction``) sobre la red que el generador *quiso* dibujar, ya aplanada a mano:
  las tensiones del circuito importado, a 1e-25.

Qué **no** demuestra: buses, etiquetas jerárquicas sin pin (KiCad avisa; aquí quedan sueltas), hojas
de más de un nivel con pines, ni el formato de KiCad 6 (``symbol_instances``) en jerarquías.
"""

from __future__ import annotations

import random
import shutil
import subprocess
from decimal import Decimal
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.importa_kicad import importa_kicad, lee_sexpr
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from test_circuits_ci15_asc_falstad_nodal import mna_exacto
from test_circuits_ci7_ola46_kicad import LIBS, _lib, _pin_xy

KICAD = shutil.which("kicad-cli")
VALORES = {"10k": F(10000), "4k7": F(4700), "1R5": F(3, 2), "470": F(470), "2.2k": F(2200),
           "1M": F(10**6), "330R": F(330), "68k": F(68000), "1k2": F(1200)}
FUENTES = {"dc 5": F(5), "12": F(12), "3.3": F(33, 10), "dc 9V": F(9)}
EF = "(effects (font (size 1.27 1.27)))"


class _Uid:
    def __init__(self, r):
        self.r = r

    def __call__(self):
        return "%08x-%04x-%04x-%04x-%012x" % tuple(self.r.getrandbits(b) for b in (32, 16, 16, 16, 48))


def _simbolo(lib, valor, x, y, ang, esp, refs_por_ruta, uid):
    m = f" (mirror {esp})" if esp else ""
    ref0 = next(iter(refs_por_ruta.values()))
    caminos = " ".join(f'(path "{ruta}" (reference "{ref}") (unit 1))' for ruta, ref in refs_por_ruta.items())
    return (f'(symbol (lib_id "{lib}") (at {x} {y} {ang}){m} (unit 1) (in_bom yes) (on_board yes) (dnp no) '
            f'(uuid {uid()}) (property "Reference" "{ref0}" (at {x} {y} 0) {EF}) '
            f'(property "Value" "{valor}" (at {x} {y} 0) {EF}) '
            + " ".join(f'(pin "{num}" (uuid {uid()}))' for num, *_r in LIBS[lib]) + " "
            f'(instances (project "p" {caminos})))')


def _coloca(r, uid, partes, libs, celda, lib, valor, refs, redes_pin, clase_de):
    """Pone la pieza y, en cada pin, la etiqueta (o el GND) de su red."""
    x, y = 25.4 + 25.4 * celda[0], 25.4 + 25.4 * celda[1]
    ang, esp = r.choice([0, 90, 180, 270]), r.choice(["", "", "x", "y"])
    libs.add(lib)
    partes.append(_simbolo(lib, valor, x, y, ang, esp, refs, uid))
    for num, red in redes_pin.items():
        px, py = _pin_xy(lib, num, x, y, ang, esp)
        if red == "GND":
            libs.add("power:GND")
            partes.append(_simbolo("power:GND", "GND", px, py, 0, "",
                                   {k: f"#PWR{len(partes):03d}" for k in refs}, uid))
        else:
            clase = clase_de(red)
            extra = " (shape input)" if clase in ("global_label", "hierarchical_label") else ""
            partes.append(f'({clase} "{red}"{extra} (at {px} {py} 0) {EF} (uuid {uid()}))')


def _lib_real(nombre):
    """Como en las bibliotecas de KiCad, el pin de un símbolo de alimentación es ``power_in``
    (con ``passive``, kicad-cli 7.0.11 no lo hace red global; comprobado el 2026-11-27)."""
    texto = _lib(nombre)
    return texto.replace("(pin passive", "(pin power_in") if nombre.startswith("power:") else texto


def _fichero(uid, libs, partes, extra=""):
    return (f'(kicad_sch (version 20230121) (generator eeschema) (uuid {uid()}) (paper "A4")\n'
            f'(lib_symbols {" ".join(_lib_real(n) for n in sorted(libs))})\n' + "\n".join(partes)
            + f"\n{extra})")


def genera(semilla: int):
    """→ (textos {fichero: texto}, resistencias planas [(ref, red p, red q, valor)], vs, refs)."""
    r = random.Random(7700 + semilla)
    uid = _Uid(r)
    raiz_uuid = uid()
    redes_raiz = ["a"] + r.sample(["b", "c", "d"], r.randint(1, 3))
    # subhojas: «sub_a» dos veces, «sub_b» una; cada fichero: pines P1..Pk, locales m/n, global G
    defs = {}
    for f in ("sub_a", "sub_b"):
        k = r.randint(1, 3)
        pines = [f"P{i}" for i in range(1, k + 1)]
        locales = r.sample(["m", "n"], r.randint(1, 2))
        conocidas = pines + ["GND"]
        ramas = []
        for red in locales + (["G"] if r.random() < 0.5 else []):
            ramas.append((red, r.choice(conocidas), r.choice(sorted(VALORES))))
            conocidas.append(red)
        for _ in range(r.randint(0, 2)):
            p, q = r.sample(conocidas, 2)
            ramas.append((p, q, r.choice(sorted(VALORES))))
        defs[f] = (pines, ramas)
    instancias = [("S1", "sub_a"), ("S2", "sub_a"), ("S3", "sub_b")]
    sheet_uuid = {n: uid() for n, _ in instancias}
    conexion = {n: {p: r.choice(redes_raiz + ["GND"]) for p in defs[f][0]} for n, f in instancias}

    # -- raíz -------------------------------------------------------------------------------------
    partes, libs = [], set()
    celdas = iter(r.sample([(x, y) for x in range(6) for y in range(5)], 30))
    vtxt = r.choice(sorted(FUENTES))
    ruta0 = f"/{raiz_uuid}"
    _coloca(r, uid, partes, libs, next(celdas), "Simulation_SPICE:VDC", vtxt, {ruta0: "V1"},
            {"1": "a", "2": "GND"}, lambda red: "label")
    planas, refs = [], {"V1"}
    conocidas = ["a", "GND"]
    nr = 0
    for red in redes_raiz[1:] + [None] * r.randint(1, 2):
        nr += 1
        p, q = (red, r.choice(conocidas)) if red else r.sample(redes_raiz + ["GND"], 2)
        if red:
            conocidas.append(red)
        val = r.choice(sorted(VALORES))
        _coloca(r, uid, partes, libs, next(celdas), "Device:R", val, {ruta0: f"R{nr}"},
                {"1": p, "2": q}, lambda red: r.choice(["label", "global_label"]))
        planas.append((f"R{nr}", p, q, val))
        refs.add(f"R{nr}")
    for i, (n, f) in enumerate(instancias):          # las hojas, con sus pines y una etiqueta en cada uno
        x, y = 190.5, 25.4 + 50.8 * i
        pines = defs[f][0]
        pin_txt = []
        for j, p in enumerate(pines):
            py = y + 5.08 * (j + 1)
            pin_txt.append(f'(pin "{p}" passive (at {x} {py} 180) {EF} (uuid {uid()}))')
            red = conexion[n][p]
            if red == "GND":
                libs.add("power:GND")
                partes.append(_simbolo("power:GND", "GND", x, py, 0, "", {ruta0: f"#PWR{len(partes):03d}"}, uid))
            else:
                partes.append(f'(label "{red}" (at {x} {py} 0) {EF} (uuid {uid()}))')
        partes.append(
            f'(sheet (at {x} {y}) (size 30.48 {5.08 * (len(pines) + 1)}) (stroke (width 0.1524) (type solid)) '
            f'(fill (color 0 0 0 0.0000)) (uuid {sheet_uuid[n]}) '
            f'(property "Sheetname" "{n}" (at {x} {y - 1} 0) {EF}) '
            f'(property "Sheetfile" "{f}.kicad_sch" (at {x} {y + 30} 0) {EF}) '
            + " ".join(pin_txt) + f' (instances (project "p" (path "{ruta0}" (page "{i + 2}")))))')
    textos = {"raiz.kicad_sch": _fichero(lambda: raiz_uuid, libs, partes,
                                         '(sheet_instances (path "/" (page "1")))')}

    # -- subhojas (un fichero por definición, con las referencias de cada instancia) --------------
    for f, (pines, ramas) in defs.items():
        insts = [n for n, ff in instancias if ff == f]
        partes, libs = [], set()
        celdas = iter(r.sample([(x, y) for x in range(6) for y in range(5)], 30))
        for j, (p, q, val) in enumerate(ramas, 1):
            rr = {f"{ruta0}/{sheet_uuid[n]}": f"R{n[1]}{j:02d}" for n in insts}
            _coloca(r, uid, partes, libs, next(celdas), "Device:R", val, rr, {"1": p, "2": q},
                    lambda red: ("hierarchical_label" if red.startswith("P")
                                 else "global_label" if red == "G" else "label"))
            for n in insts:                                # aplanado a mano
                def plana(red, n=n):
                    if red.startswith("P"):
                        return conexion[n][red]
                    if red in ("G", "GND"):
                        return red
                    return f"{n}/{red}"
                planas.append((f"R{n[1]}{j:02d}", plana(p), plana(q), val))
                refs.add(f"R{n[1]}{j:02d}")
        textos[f"{f}.kicad_sch"] = _fichero(uid, libs, partes)
    return textos, planas, FUENTES[vtxt], refs


def _importa(textos):
    return importa_kicad(textos["raiz.kicad_sch"], "j", hojas=textos)


def _particion(imp):
    grupos = {}
    for (ref, num), red in imp.redes_por_pin.items():
        grupos.setdefault(red, set()).add((ref, num))
    return {frozenset(g) for g in grupos.values()}


@pytest.mark.parametrize("semilla", range(20))
def test_jerarquico_da_las_tensiones_del_nodal_exacto(semilla):
    textos, planas, vs, refs = genera(semilla)
    imp = _importa(textos)
    assert {c.ref for c in imp.circuito.components} == refs
    redes = sorted({n for _r, p, q, _v in planas for n in (p, q) if n != "GND"} | {"a"})
    cero = {"GND": "0"}
    plan = [("R", cero.get(p, p), cero.get(q, q), v) for _r, p, q, v in planas] + [("V", "a", "0", "vs")]
    exacto = mna_exacto(redes, plan, {"R": VALORES, "V": {"vs": vs}})
    v = {nv.node: nv.voltage.value for nv in solve_nonlinear_dc(imp.circuito).node_voltages}
    v["0"] = Decimal(0)
    for ref, p, q, _val in planas:
        for num, red in (("1", p), ("2", q)):
            if red == "GND":
                assert imp.redes_por_pin[(ref, num)] == "0", (semilla, ref, num)
                continue
            motor, e = v[imp.redes_por_pin[(ref, num)]], exacto[red]
            ed = Decimal(e.numerator) / Decimal(e.denominator)
            assert abs(motor - ed) <= Decimal("1e-25") * max(1, abs(ed)), (semilla, ref, num, red, motor, e)


@pytest.mark.skipif(KICAD is None, reason="kicad-cli no está instalado")
@pytest.mark.parametrize("semilla", range(20))
def test_jerarquico_contra_kicad_cli(semilla, tmp_path):
    textos, _planas, _vs, refs = genera(semilla)
    for f, t in textos.items():
        (tmp_path / f).write_text(t, encoding="utf-8")
    salida = tmp_path / "raiz.net"
    pr = subprocess.run([KICAD, "sch", "export", "netlist", "-o", str(salida), str(tmp_path / "raiz.kicad_sch")],
                        capture_output=True, text=True, timeout=120)
    assert pr.returncode == 0, pr.stderr
    red = lee_sexpr(salida.read_text(encoding="utf-8"))
    nets = next(h for h in red[1:] if isinstance(h, list) and h[0] == "nets")
    kicad = set()
    for n in nets[1:]:
        g = frozenset((str(next(x for x in nd[1:] if x[0] == "ref")[1]), str(next(x for x in nd[1:] if x[0] == "pin")[1]))
                      for nd in n[1:] if nd[0] == "node")
        g = frozenset(p for p in g if p[0] in refs)
        if g:
            kicad.add(g)
    nuestro = _particion(_importa(textos))
    assert nuestro == kicad, (sorted(map(sorted, nuestro ^ kicad)))


def test_sin_hojas_falla_cerrado_y_parcial_importa_la_raiz():
    textos, *_ = genera(0)
    with pytest.raises(EntradaInvalida, match="hojas jerárquicas"):
        importa_kicad(textos["raiz.kicad_sch"], "j")
    imp = importa_kicad(textos["raiz.kicad_sch"], "j", parcial=True)
    assert all(not c.ref.startswith(("R1", "R2", "R3")) or len(c.ref) < 4 for c in imp.circuito.components)
    with pytest.raises(EntradaInvalida, match="no está el fichero"):
        importa_kicad(textos["raiz.kicad_sch"], "j", hojas={})


def test_hoja_recursiva_falla_cerrado():
    textos, *_ = genera(1)
    raiz = textos["raiz.kicad_sch"]
    with pytest.raises(EntradaInvalida, match="recursiva"):
        importa_kicad(raiz, "j", hojas={"sub_a.kicad_sch": raiz, "sub_b.kicad_sch": raiz})


def test_las_locales_de_dos_instancias_no_se_unen():
    """El mismo fichero dos veces: su red local «m»/«n» es distinta en S1 y en S2."""
    vistos = 0
    for s in range(20):
        textos, planas, _vs, _refs = genera(s)
        imp = _importa(textos)
        for ref1, p, q, _v in planas:
            if ref1.startswith("R1") and len(ref1) == 4 and ("S1/" in p or "S1/" in q):
                num = "1" if "S1/" in p else "2"
                ref2 = "R2" + ref1[2:]
                assert imp.redes_por_pin[(ref1, num)] != imp.redes_por_pin[(ref2, num)]
                assert imp.redes_por_pin[(ref1, num)].startswith("/S1/")
                vistos += 1
    assert vistos >= 10


def _demos():
    if KICAD is None:
        return None
    import pathlib
    d = pathlib.Path(KICAD).resolve().parent.parent / "share" / "kicad" / "demos"
    return d if (d / "complex_hierarchy").is_dir() else None


@pytest.mark.skipif(_demos() is None, reason="sin kicad-cli o sin sus demos")
@pytest.mark.parametrize("proy, piezas", [("flat_hierarchy", 41), ("complex_hierarchy", 46)])
def test_demos_jerarquicas_de_kicad_contra_kicad_cli(proy, piezas, tmp_path):
    """Las demos jerárquicas que instala KiCad 7.0.11 (``complex_hierarchy`` usa el mismo fichero
    en dos hojas). Con ``parcial`` (traen piezas que el motor no tiene: se dicen «fuera»), la
    partición de los pines importados debe ser la de ``kicad-cli``. Medido el 2026-11-27: 41 y 46
    piezas, 32 y 48 redes, iguales."""
    d = _demos() / proy
    net = tmp_path / "p.net"
    pr = subprocess.run([KICAD, "sch", "export", "netlist", "-o", str(net), str(d / f"{proy}.kicad_sch")],
                        capture_output=True, text=True, timeout=120)
    assert pr.returncode == 0, pr.stderr
    imp = importa_kicad((d / f"{proy}.kicad_sch").read_text(encoding="utf-8"), proy, parcial=True,
                        hojas=lambda f: (d / f).read_text(encoding="utf-8"))
    refs = {r for r, _ in imp.redes_por_pin}
    assert len(refs) == piezas
    nets = next(h for h in lee_sexpr(net.read_text(encoding="utf-8"))[1:] if isinstance(h, list) and h[0] == "nets")
    kicad = set()
    for n in nets[1:]:
        g = frozenset((str(next(x for x in nd[1:] if x[0] == "ref")[1]), str(next(x for x in nd[1:] if x[0] == "pin")[1]))
                      for nd in n[1:] if nd[0] == "node")
        g = frozenset(p for p in g if p[0] in refs)
        if g:
            kicad.add(g)
    assert _particion(imp) == kicad
