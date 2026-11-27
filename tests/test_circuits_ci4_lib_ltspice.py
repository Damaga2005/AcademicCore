# SPDX-License-Identifier: MIT
"""CI-4 §7.3: el importador de `.lib` con las bibliotecas reales de LTspice (externo).

Necesita `ACORE_LTSPICE_LIB` (la carpeta `lib/cmp` de LTspice, con
`standard.dio`, `standard.bjt`…) y, para la parte de simulación,
`ACORE_LTSPICE` (ver `test_circuits_ci4_ltspice.py`). Esas bibliotecas **no**
están en el repositorio ni se pueden redistribuir (licencia de Analog
Devices): la prueba las lee de la instalación local.

Qué comprueba:

* Inventario: cada `.model` del fichero sale **convertido o con motivo**;
  ninguno se pierde en silencio. La huella SHA-256 es la del fichero.
* Honestidad de la marca `aproximado` contra LTspice: para una muestra de
  diodos y BJT se resuelve el mismo circuito en el motor (con la pieza
  importada) y en LTspice (con la tarjeta original completa). Si difieren más
  de 1e-4 relativo, la pieza **tiene** que estar marcada como aproximada. Y
  si no está marcada, tienen que coincidir.

Qué **no** comprueba: la parte dinámica de las tarjetas (no se importa) ni
que los modelos de LTspice representen bien a los dispositivos reales.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.biblioteca_componentes import componente_de
from academic_core.domain.circuits.circuits.importa_lib import decodifica, importa_lib
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q

CARPETA = os.environ.get("ACORE_LTSPICE_LIB", "")

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(not (CARPETA and Path(CARPETA, "standard.dio").exists()),
                       reason="sin ACORE_LTSPICE_LIB (bibliotecas de LTspice, no redistribuibles)"),
]


@pytest.mark.parametrize("fichero", ["standard.dio", "standard.bjt", "standard.mos",
                                     "standard.jft"])
def test_cada_model_sale_convertido_o_con_motivo(fichero):
    datos = Path(CARPETA, fichero).read_bytes()
    lib, inf = importa_lib(datos, fichero, "LTspice (instalación local)")
    texto = decodifica(datos)
    tarjetas = {m.group(1).upper() for m in re.finditer(r"(?im)^\s*\.model\s+(\S+)", texto)}
    ignoradas = {str(n).upper() for n, _m in inf.ignoradas}
    convertidas = {i.name.upper() for i in lib.items}
    assert tarjetas == convertidas | ignoradas, tarjetas ^ (convertidas | ignoradas)
    assert not convertidas & ignoradas
    assert inf.sha256 == hashlib.sha256(datos).hexdigest()
    assert all(i.valida() == [] for i in lib.items)


def _muestra(items, n=24):
    """Todas las no aproximadas y una muestra fija de las aproximadas."""
    exactas = [i for i in items if not i.aproximado]
    aprox = [i for i in items if i.aproximado]
    paso = max(1, len(aprox) // n)
    return exactas + aprox[::paso][:n]


def _ltspice(netlist: str, fichero: Path) -> dict[str, float]:
    from circuits_ltspice import ltspice as corre
    with tempfile.TemporaryDirectory() as d:
        copia = Path(d) / fichero.name
        shutil.copy(fichero, copia)
        # bajo wine la raíz de Linux es «Z:»; en Windows la ruta ya lo es (2026-11-27: con
        # LTspice nativo el «Z:» daba «File not found»)
        ruta_win = str(copia) if os.name == "nt" else "Z:" + str(copia).replace("/", "\\")
        datos = corre(f"t\n.lib {ruta_win}\n{netlist}\n.op")
    return {k: v[0] for k, v in datos.items()}


@pytest.mark.skipif(not os.environ.get("ACORE_LTSPICE"), reason="sin ACORE_LTSPICE")
@pytest.mark.parametrize("fichero, letra", [("standard.dio", "D"), ("standard.bjt", "Q")])
def test_marca_aproximado_honesta_contra_ltspice(fichero, letra):
    ruta = Path(CARPETA, fichero)
    lib, _inf = importa_lib(ruta.read_bytes(), fichero, "LTspice (instalación local)")
    muestra = _muestra([i for i in lib.items if i.kind == letra])
    c = Circuit("m")
    c.add(Component("V1", "V", q("5 V"), {"+": "vcc", "-": "0"}))
    lineas = ["V1 vcc 0 DC 5"]
    for k, item in enumerate(muestra, start=1):
        if letra == "D":
            c.add(Component(f"R{k}", "R", q("1 kohm"), {"1": "vcc", "2": f"a{k}"}))
            c.add(componente_de(item, f"D{k}", {"A": f"a{k}", "K": "0"}))
            lineas += [f"R{k} vcc a{k} 1k", f"D{k} a{k} 0 {item.name}"]
        else:
            pnp = item.params_default.get("polarity") == "PNP"
            alim = "vneg" if pnp else "vcc"
            c.add(Component(f"R{2 * k}", "R", q("1 kohm"), {"1": alim, "2": f"c{k}"}))
            c.add(Component(f"R{2 * k + 1}", "R", q("470 kohm"), {"1": alim, "2": f"b{k}"}))
            c.add(componente_de(item, f"Q{k}", {"C": f"c{k}", "B": f"b{k}", "E": "0"}))
            lineas += [f"R{2 * k} {alim} c{k} 1k", f"R{2 * k + 1} {alim} b{k} 470k",
                       f"Q{k} c{k} b{k} 0 {item.name}"]
    if letra == "Q":
        c.add(Component("V2", "V", q("-5 V"), {"+": "vneg", "-": "0"}))
        lineas.append("V2 vneg 0 DC -5")
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED"
    motor = {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}
    lt = _ltspice("\n".join(lineas), ruta)
    nudo = "a" if letra == "D" else "c"
    malas, buenas_aprox = [], 0
    for k, item in enumerate(muestra, start=1):
        a, b = motor[f"{nudo}{k}"], lt[f"v({nudo}{k})"]
        difiere = abs(a - b) > 1e-4 * max(abs(a), abs(b), 1e-3)
        if difiere and not item.aproximado:
            malas.append((item.name, a, b))
        if not item.aproximado:
            assert a == pytest.approx(b, rel=1e-5, abs=1e-7), item.name
        buenas_aprox += item.aproximado and not difiere
    # una pieza que no coincide con LTspice y no está marcada sería una mentira
    assert not malas, malas
    print(f"\n{fichero}: {len(muestra)} piezas; {sum(not i.aproximado for i in muestra)} exactas; "
          f"{buenas_aprox} aproximadas que en este punto coinciden igualmente")


@pytest.mark.skipif(not os.environ.get("ACORE_LTSPICE"), reason="sin ACORE_LTSPICE")
@pytest.mark.parametrize("fichero, letra", [("standard.dio", "D"), ("standard.bjt", "Q"),
                                            ("standard.jft", "J")])
def test_tarjetas_reales_recortadas_coinciden_con_ltspice(fichero, letra, tmp_path):
    """El sentido contrario con valores reales: una tarjeta sin nada que cambie la
    continua y el motor no modele **no** se marca aproximada y coincide con LTspice."""
    from academic_core.domain.circuits.circuits import spice as SP
    from academic_core.domain.circuits.circuits import spice_modelos as SM
    texto = decodifica(Path(CARPETA, fichero).read_bytes())
    lector = SP.InformeSpice()
    for linea in re.findall(r"(?ims)^\s*\.model\s.*?(?=^\s*\.model\s|\Z)", texto):
        SP._lee_model(" ".join(x.strip().lstrip("+") for x in linea.splitlines()), lector)
    sirven = set(SM.DEFECTOS[letra]) - {"RS", "RB", "RC", "RE", "RD"}
    tarjetas = []
    for nombre, m in sorted(lector.modelos.items()):
        if SM.TIPOS.get(m["tipo"], ("",))[0] != letra or \
                any(k in m["params"] for k in SM.SOLO_LTSPICE.get(letra, ())):
            continue
        p = {k: v for k, v in m["params"].items() if k in sirven}
        if letra == "J" and float(re.sub(r"[^\d.eE+-]", "", p.get("VTO", "-2")) or -2) >= 0:
            continue
        tarjetas.append(f".model {nombre} {m['tipo']}(" + " ".join(f"{k}={v}" for k, v in p.items()) + ")")
    paso = max(1, len(tarjetas) // 20)
    tarjetas = tarjetas[::paso][:20]
    recortado = tmp_path / f"recortado_{fichero}"
    recortado.write_text("\n".join(tarjetas) + "\n", encoding="utf-8")
    lib, inf = importa_lib(recortado.read_bytes(), recortado.name, "recorte de LTspice local")
    assert len(lib.items) == len(tarjetas), inf.ignoradas
    assert not any(i.aproximado for i in lib.items)
    c = Circuit("m")
    c.add(Component("V1", "V", q("5 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("V2", "V", q("-5 V"), {"+": "vneg", "-": "0"}))
    lineas = ["V1 vcc 0 DC 5", "V2 vneg 0 DC -5"]
    for k, item in enumerate(lib.items, start=1):
        pol = str(item.params_default.get("polarity", ""))
        alim = "vneg" if pol in ("PNP", "PCHAN") else "vcc"
        if letra == "D":
            c.add(Component(f"R{k}", "R", q("1 kohm"), {"1": "vcc", "2": f"a{k}"}))
            c.add(componente_de(item, f"D{k}", {"A": f"a{k}", "K": "0"}))
            lineas += [f"R{k} vcc a{k} 1k", f"D{k} a{k} 0 {item.name}"]
        elif letra == "Q":
            c.add(Component(f"R{2 * k}", "R", q("1 kohm"), {"1": alim, "2": f"a{k}"}))
            c.add(Component(f"R{2 * k + 1}", "R", q("470 kohm"), {"1": alim, "2": f"b{k}"}))
            c.add(componente_de(item, f"Q{k}", {"C": f"a{k}", "B": f"b{k}", "E": "0"}))
            lineas += [f"R{2 * k} {alim} a{k} 1k", f"R{2 * k + 1} {alim} b{k} 470k",
                       f"Q{k} a{k} b{k} 0 {item.name}"]
        else:                      # JFET autopolarizado: G a tierra, Rs en la fuente
            c.add(Component(f"R{2 * k}", "R", q("1 kohm"), {"1": alim, "2": f"a{k}"}))
            c.add(Component(f"R{2 * k + 1}", "R", q("100 ohm"), {"1": f"s{k}", "2": "0"}))
            c.add(componente_de(item, f"J{k}", {"D": f"a{k}", "G": "0", "S": f"s{k}"}))
            lineas += [f"R{2 * k} {alim} a{k} 1k", f"R{2 * k + 1} s{k} 0 100",
                       f"J{k} a{k} 0 s{k} {item.name}"]
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED"
    motor = {nv.node: float(nv.voltage.to_base()) for nv in r.node_voltages}
    lt = _ltspice("\n".join(lineas), recortado)
    for k, item in enumerate(lib.items, start=1):
        # k/q de LTspice ≠ SI 2019 (~1e-7 relativo en Vt): tolerancia 1e-5
        assert motor[f"a{k}"] == pytest.approx(lt[f"v(a{k})"], rel=1e-5, abs=1e-7), item.name
    print(f"\n{fichero}: {len(lib.items)} tarjetas reales recortadas coinciden con LTspice")
