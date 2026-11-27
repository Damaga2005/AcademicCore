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

Cada proyecto se genera en cuatro modos: formato de KiCad 7 o de **KiCad 6** (``symbol_instances`` en
la raíz, ``Sheet name``/``Sheet file``) y con o sin una hoja **anidada** (``sub_c`` dentro de ``sub_b``,
con pines propios: dos niveles de pines de hoja). Más: la regla de la red global de alimentación
(24 combinaciones, contra ``kicad-cli``) y las demos jerárquicas de KiCad.

Qué **no** demuestra: etiquetas jerárquicas sin pin (KiCad avisa; aquí quedan sueltas), más de dos
niveles, ni un mismo fichero anidado en dos ramas distintas. Buses: ``test_circuits_ci15_kicad_buses.py``.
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


#: formato de KiCad 6: sin «instances» en el símbolo; las referencias van en «symbol_instances»
#: de la raíz, con rutas sin el uuid de la raíz. Lo rellena ``_simbolo``.
V6 = {"activo": False, "raiz": "", "registro": []}


def _simbolo(lib, valor, x, y, ang, esp, refs_por_ruta, uid):
    m = f" (mirror {esp})" if esp else ""
    ref0 = next(iter(refs_por_ruta.values()))
    caminos = " ".join(f'(path "{ruta}" (reference "{ref}") (unit 1))' for ruta, ref in refs_por_ruta.items())
    u = uid()
    if V6["activo"]:
        for ruta, ref in refs_por_ruta.items():
            V6["registro"].append((ruta[len(V6["raiz"]):] + f"/{u}", ref, valor))
    return (f'(symbol (lib_id "{lib}") (at {x} {y} {ang}){m} (unit 1) (in_bom yes) (on_board yes)'
            + ("" if V6["activo"] else " (dnp no)") +
            f' (uuid {u}) (property "Reference" "{ref0}" (at {x} {y} 0) {EF}) '
            f'(property "Value" "{valor}" (at {x} {y} 0) {EF}) '
            + " ".join(f'(pin "{num}" (uuid {uid()}))' for num, *_r in LIBS[lib])
            + ("" if V6["activo"] else f' (instances (project "p" {caminos}))') + ")")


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


def _fichero(uid, libs, partes, extra=""):
    version = "20211123" if V6["activo"] else "20230121"
    return (f'(kicad_sch (version {version}) (generator eeschema) (uuid {uid()}) (paper "A4")\n'
            f'(lib_symbols {" ".join(_lib(n) for n in sorted(libs))})\n' + "\n".join(partes)
            + f"\n{extra})")


def _hoja(x, y, n, f, pines, uuid_h, ruta_padre, pagina, uid):
    """El nodo «sheet» (KiCad 7: con «instances»; KiCad 6: «Sheet name»/«Sheet file»)."""
    pin_txt = " ".join(f'(pin "{p}" passive (at {x} {y + 5.08 * (j + 1)} 180) {EF} (uuid {uid()}))'
                       for j, p in enumerate(pines))
    nombre, fichero = ("Sheet name", "Sheet file") if V6["activo"] else ("Sheetname", "Sheetfile")
    inst = "" if V6["activo"] else f' (instances (project "p" (path "{ruta_padre}" (page "{pagina}"))))'
    return (f'(sheet (at {x} {y}) (size 30.48 {5.08 * (len(pines) + 1)}) (stroke (width 0.1524) (type solid)) '
            f'(fill (color 0 0 0 0.0000)) (uuid {uuid_h}) '
            f'(property "{nombre}" "{n}" (at {x} {y - 1} 0) {EF}) '
            f'(property "{fichero}" "{f}.kicad_sch" (at {x} {y + 30} 0) {EF}) {pin_txt}{inst})')


def genera(semilla: int, v6: bool = False, anidada: bool = False):
    """→ (textos {fichero: texto}, resistencias planas [(ref, red p, red q, valor)], vs, refs).

    ``v6``: formato de KiCad 6. ``anidada``: «sub_b» lleva dentro una hoja «sub_c» (S4) con pines
    propios unidos a redes de «sub_b»: dos niveles de pines de hoja."""
    r = random.Random(7700 + semilla + (1000 if v6 else 0) + (2000 if anidada else 0))
    uid = _Uid(r)
    raiz_uuid = uid()
    V6.update(activo=v6, raiz=f"/{raiz_uuid}", registro=[])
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
    if anidada:                                       # sub_c dentro de sub_b: Q1..Qk ↔ redes de sub_b
        k = r.randint(1, 2)
        qs = [f"Q{i}" for i in range(1, k + 1)]
        conocidas_c = qs + ["GND"]
        ramas_c = [("m", r.choice(conocidas_c), r.choice(sorted(VALORES)))]
        conocidas_c.append("m")
        ramas_c.append((*r.sample(conocidas_c, 2), r.choice(sorted(VALORES))))
        defs["sub_c"] = (qs, ramas_c)
        sheet_uuid["S4"] = uid()
        redes_b = defs["sub_b"][0] + sorted({x for p, q, _v in defs["sub_b"][1] for x in (p, q)} - {"GND", "G"})
        conexion["S4"] = {q: r.choice(redes_b + ["GND"]) for q in qs}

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
    def pon_hoja(partes, libs, i, n, f, ruta_padre, clase):
        x, y = 190.5, 25.4 + 50.8 * i
        for j, p in enumerate(defs[f][0]):
            py = y + 5.08 * (j + 1)
            red = conexion[n][p]
            if red == "GND":
                libs.add("power:GND")
                partes.append(_simbolo("power:GND", "GND", x, py, 0, "",
                                       {ruta_padre: f"#PWR{n}{j}"}, uid))
            else:
                partes.append(f'({clase(red)} "{red}" (at {x} {py} 0) {EF} (uuid {uid()}))')
        partes.append(_hoja(x, y, n, f, defs[f][0], sheet_uuid[n], ruta_padre, i + 2, uid))

    for i, (n, f) in enumerate(instancias):          # las hojas, con sus pines y una etiqueta en cada uno
        pon_hoja(partes, libs, i, n, f, ruta0, lambda red: "label")
    raiz_partes, raiz_libs = partes, libs

    textos = {}
    # -- subhojas (un fichero por definición, con las referencias de cada instancia) --------------
    for f, (pines, ramas) in ((f, d) for f, d in defs.items() if f != "sub_c"):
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
        if f == "sub_b" and anidada:
            pon_hoja(partes, libs, 0, "S4", "sub_c", f"{ruta0}/{sheet_uuid['S3']}",
                     lambda red: "hierarchical_label" if red.startswith("P") else "label")
        textos[f"{f}.kicad_sch"] = _fichero(uid, libs, partes)
    if anidada:                                       # sub_c: piezas con ruta raíz/S3/S4
        _pines_c, ramas_c = defs["sub_c"]
        partes, libs = [], set()
        celdas = iter(r.sample([(x, y) for x in range(6) for y in range(5)], 30))
        ruta_c = f"{ruta0}/{sheet_uuid['S3']}/{sheet_uuid['S4']}"

        def plana_c(red):
            if red == "GND":
                return "GND"
            if red.startswith("Q"):                    # sube a sub_b (S3) y, si es un P, a la raíz
                rb = conexion["S4"][red]
                return rb if rb == "GND" else conexion["S3"][rb] if rb.startswith("P") else f"S3/{rb}"
            return f"S3/S4/{red}"
        for j, (p, q, val) in enumerate(ramas_c, 1):
            _coloca(r, uid, partes, libs, next(celdas), "Device:R", val, {ruta_c: f"R4{j:02d}"},
                    {"1": p, "2": q}, lambda red: "hierarchical_label" if red.startswith("Q") else "label")
            planas.append((f"R4{j:02d}", plana_c(p), plana_c(q), val))
            refs.add(f"R4{j:02d}")
        textos["sub_c.kicad_sch"] = _fichero(uid, libs, partes)
    extra = '(sheet_instances (path "/" (page "1")))'
    if v6:
        hojas_v6 = [f"/{sheet_uuid[n]}" for n, _f in instancias]
        if anidada:
            hojas_v6.append(f"/{sheet_uuid['S3']}/{sheet_uuid['S4']}")
        extra = ('(sheet_instances (path "/" (page "1")) '
                 + " ".join(f'(path "{h}" (page "{i + 2}"))' for i, h in enumerate(hojas_v6)) + ")\n"
                 + "(symbol_instances " + " ".join(
                     f'(path "{ruta}" (reference "{ref}") (unit 1) (value "{val}") (footprint ""))'
                     for ruta, ref, val in V6["registro"]) + ")")
    textos["raiz.kicad_sch"] = _fichero(lambda: raiz_uuid, raiz_libs, raiz_partes, extra)
    V6["activo"] = False
    return textos, planas, FUENTES[vtxt], refs


def _importa(textos):
    return importa_kicad(textos["raiz.kicad_sch"], "j", hojas=textos)


def _particion(imp):
    grupos = {}
    for (ref, num), red in imp.redes_por_pin.items():
        grupos.setdefault(red, set()).add((ref, num))
    return {frozenset(g) for g in grupos.values()}


MODOS = [(False, False), (True, False), (False, True), (True, True)]
IDS = ["kicad7", "kicad6", "kicad7-anidada", "kicad6-anidada"]


@pytest.mark.parametrize("modo", MODOS, ids=IDS)
@pytest.mark.parametrize("semilla", range(20))
def test_jerarquico_da_las_tensiones_del_nodal_exacto(semilla, modo):
    textos, planas, vs, refs = genera(semilla, *modo)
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
@pytest.mark.parametrize("modo", MODOS, ids=IDS)
@pytest.mark.parametrize("semilla", range(20))
def test_jerarquico_contra_kicad_cli(semilla, modo, tmp_path):
    textos, _planas, _vs, refs = genera(semilla, *modo)
    if modo[0]:
        assert "symbol_instances" in textos["raiz.kicad_sch"] and "(instances" not in textos["sub_a.kicad_sch"]
    if modo[1]:
        assert "sub_c.kicad_sch" in textos and any(r.startswith("R4") for r in refs)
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


# -- la regla de la red global de alimentación (2026-11-27) ------------------------------------
#: (``(power)``, tipo de pin, oculto) → ¿une por el nombre del pin?  Medido con kicad-cli 7.0.11.
REGLA = {(f, t, o): t == "power_in" and (f or o)
         for f in (True, False) for t in ("power_in", "passive", "power_out") for o in (True, False)}


def _dos_resistencias_con_alimentacion(flag, tipo, oculto, lib_id):
    """R1 y R2 sin cable entre ellas; cada pin 1 con un símbolo «lib_id» de valor «VAL» cuyo
    pin se llama «VX». Si la alimentación es red global, R1.1 y R2.1 quedan unidos en «VX»."""
    import test_circuits_ci7_ola46_kicad as M
    M.LIBS[lib_id] = [("1", "VX", 0, 0)]
    texto_lib = M._lib(lib_id).replace("(pin power_in", "(pin passive").replace("(pin passive", f"(pin {tipo}")
    texto_lib = texto_lib.replace("(length 1.27)", "(length 0)" + (" hide" if oculto else ""))
    texto_lib = texto_lib.replace(" (power)", "")
    if flag:
        texto_lib = texto_lib.replace(f'(symbol "{lib_id}"', f'(symbol "{lib_id}" (power)', 1)
    original = M._lib
    M._lib = lambda n: texto_lib if n == lib_id else original(n)
    try:
        random.seed(1)
        s = [("Device:R", "R1", "1k", 50.8, 50.8, 0, "", 1), ("Device:R", "R2", "1k", 101.6, 50.8, 0, "", 1),
             (lib_id, "#PWR01", "VAL", *_pin_xy("Device:R", "1", 50.8, 50.8, 0, ""), 0, "", 1),
             (lib_id, "#PWR02", "VAL", *_pin_xy("Device:R", "1", 101.6, 50.8, 0, ""), 0, "", 1)]
        return M._esquema(s)
    finally:
        M._lib = original
        del M.LIBS[lib_id]


CASOS_REGLA = [(f, t, o, lib) for (f, t, o) in REGLA for lib in ("power:VX", "mi:VX")]


@pytest.mark.parametrize("flag, tipo, oculto, lib_id", CASOS_REGLA)
def test_red_global_de_alimentacion_sigue_la_regla_de_kicad(flag, tipo, oculto, lib_id):
    imp = importa_kicad(_dos_resistencias_con_alimentacion(flag, tipo, oculto, lib_id), "p")
    unida = imp.redes_por_pin[("R1", "1")] == imp.redes_por_pin[("R2", "1")]
    assert unida == REGLA[(flag, tipo, oculto)]
    if unida:
        assert imp.redes_por_pin[("R1", "1")] == "VX"          # el nombre del pin, no «VAL»


@pytest.mark.skipif(KICAD is None, reason="kicad-cli no está instalado")
@pytest.mark.parametrize("flag, tipo, oculto, lib_id", CASOS_REGLA)
def test_la_regla_es_la_de_kicad_cli(flag, tipo, oculto, lib_id, tmp_path):
    (tmp_path / "p.kicad_sch").write_text(_dos_resistencias_con_alimentacion(flag, tipo, oculto, lib_id))
    pr = subprocess.run([KICAD, "sch", "export", "netlist", "-o", str(tmp_path / "p.net"),
                         str(tmp_path / "p.kicad_sch")], capture_output=True, text=True, timeout=120)
    assert pr.returncode == 0, pr.stderr
    nets = next(h for h in lee_sexpr((tmp_path / "p.net").read_text())[1:] if isinstance(h, list) and h[0] == "nets")
    for n in nets[1:]:
        pines = {(str(nd[1][1]), str(nd[2][1])) for nd in n[1:] if nd[0] == "node"}
        if ("R1", "1") in pines:
            assert (("R2", "1") in pines) == REGLA[(flag, tipo, oculto)]
            if REGLA[(flag, tipo, oculto)]:
                assert str(next(h for h in n[1:] if h[0] == "name")[1]) == "VX"
