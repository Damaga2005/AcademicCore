# SPDX-License-Identifier: MIT
"""CI-15 §18.2 fila 2.2: corrección del importador SPICE, por **prueba diferencial** contra ngspice real.

Se generan netlists lineales con una semilla fija: árbol de resistencias, más R, C, L, fuentes E/G/F/H,
`.param` global y `.subckt` con `params:`. Cada netlist se simula **dos veces**:

* ngspice (externo) lee el texto original con su propio analizador y da el OP o el `.ac`;
* el laboratorio lo importa con `parse_spice` y lo resuelve con sus motores (`resolver_dc` exacto
  para DC, `solve_ac` para AC).

Se comparan todas las tensiones de nudo del nivel superior. Tolerancia: 1e-10 relativa al mayor módulo de
nudo del circuito (peor error medido: 4,8e-13). ngspice imprime 15 cifras y resuelve en doble precisión. Un componente perdido, una
polaridad cambiada o un `.param` mal evaluado cambian las tensiones en órdenes de magnitud más; lo
comprueban las mutaciones del final.

Qué **no** demuestra: semiconductores (los cubren `test_circuits_ci5_cierre_ngspice.py` y
`test_circuits_ci4_dinamica_real.py`), transitorio, `.include`/`.lib`, ni SPICE en general. Solo estos
netlists generados, con ngspice 42.
"""

from __future__ import annotations

import cmath
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from academic_core.domain.circuits.ac.solver import solve_ac
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.solver import resolver_dc

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(shutil.which("ngspice_con") is None and shutil.which("ngspice") is None, reason="ngspice no está instalado"),
]

SEMILLAS = range(24)
FRECUENCIAS = ("100", "12000")
TOL = 1e-10   # peor error medido (2026-11-23, ngspice 42): 4,8e-13 relativo


def _ngspice(netlist: str, analisis: str, nudos: list[str]) -> dict[str, complex]:
    cuerpo = netlist.strip()
    if cuerpo.lower().endswith(".end"):
        cuerpo = cuerpo[: -len(".end")].rstrip()
    control = "\n".join([".control", "set numdgt=15", analisis]
                        + [f"print v({n})" for n in nudos] + ["quit", ".endc", ".end"])
    with tempfile.TemporaryDirectory() as d:
        ruta = Path(d) / "c.cir"
        ruta.write_text(cuerpo + "\n" + control + "\n", encoding="utf-8")
        _exe_ng = shutil.which("ngspice_con") or shutil.which("ngspice") or "ngspice"
        proc = subprocess.run([_exe_ng, "-b", str(ruta)], capture_output=True, text=True,
                              timeout=60, cwd=d, check=False)
    out = proc.stdout
    valores = {}
    for n in nudos:
        m = re.search(r"v\(" + re.escape(n) + r"\)\s*=\s*([-+0-9.eE]+)(?:\s*,\s*([-+0-9.eE]+))?",
                      out, re.IGNORECASE)
        assert m, f"ngspice no imprimió v({n}):\n{out}\n{proc.stderr}"
        valores[n] = complex(float(m.group(1)), float(m.group(2) or 0))
    return valores


def _r(rng):
    return f"{rng.choice([1, 1.5, 2.2, 3.3, 4.7, 6.8])}{rng.choice(['', 'k', 'k', '0k'])}"


def genera(semilla: int, reactivos: bool) -> tuple[str, list[str]]:
    """Netlist lineal aleatorio; devuelve el texto y los nudos del nivel superior."""
    rng = random.Random(semilla * 7919 + int(reactivos))
    k = rng.randint(3, 6)
    nudos = [f"n{i}" for i in range(1, k + 1)]
    lin = [f"diferencial {semilla}", ".param RG=2.2k GAN={0.5*3}"]
    fuente = "DC 1 AC 1" if reactivos else "DC 1"
    lin.append(f"V1 n1 0 {fuente}")
    nr = 1

    def R(a, b, v=None):
        nonlocal nr
        lin.append(f"R{nr} {a} {b} {v or _r(rng)}")
        nr += 1

    for i in range(2, k + 1):                      # árbol: todo nudo tiene camino en DC
        R(nudos[i - 1], rng.choice(["0"] + nudos[:i - 1]))
    for _ in range(rng.randint(0, 3)):
        a, b = rng.sample(["0"] + nudos, 2)
        R(a, b, rng.choice([None, "{RG}", "{RG*2}"]))
    if rng.random() < 0.7:
        i = rng.choice(['1m', '0.5m', '2m'])
        lin.append(f"I1 {rng.choice(nudos)} 0 DC {i}" + (f" AC {i}" if reactivos else ""))
    nuevos = []
    # dependientes: salida a un nudo propio unido al resto por una resistencia
    for j in range(rng.randint(1, 2)):
        a, b = rng.sample(["0"] + nudos, 2)
        g = rng.choice(["{GAN}", "2", "-0.7", "0.3"])
        lin.append(f"E{j + 1} e{j + 1} 0 {a} {b} {g}")
        R(f"e{j + 1}", rng.choice(nudos))
        nuevos.append(f"e{j + 1}")
    for j in range(rng.randint(0, 2)):
        a, b, c, d = (rng.choice(["0"] + nudos) for _ in range(4))
        if a == b or c == d:
            continue
        lin.append(f"G{j + 1} {a} {b} {c} {d} {rng.choice(['0.37m', '0.21m', '-0.53m'])}")
    # F y H: controladas por la corriente de una fuente de 0 V en serie con una resistencia
    if rng.random() < 0.8:
        a, b = rng.sample(["0"] + nudos, 2)
        lin.append(f"VS1 {a} vs1 0")
        R("vs1", b)
        nuevos.append("vs1")
        c, d = rng.sample(["0"] + nudos, 2)
        lin.append(f"F1 {c} {d} VS1 {rng.choice(['2', '-1.5', '0.4'])}")
        lin.append(f"H1 h1 0 VS1 {rng.choice(['1k', '-470', '2.2k'])}")
        R("h1", rng.choice(nudos))
        nuevos.append("h1")
    # subcircuito con `params:` y un `.param` local en su valor
    if rng.random() < 0.6:
        a, b = rng.sample(nudos, 2)
        rx = rng.choice(["1k", "3.3k", "{RG}"])
        lin.append(f"X1 {a} {b} BLK params: RX={rx}")
    if reactivos:
        for j in range(rng.randint(1, 3)):
            a, b = rng.sample(["0"] + nudos, 2)
            lin.append(f"C{j + 1} {a} {b} {rng.choice(['10n', '47n', '1u', '220n'])}")
        for j in range(rng.randint(0, 2)):
            a, b = rng.sample(["0"] + nudos, 2)
            lin.append(f"L{j + 1} {a} l{j + 1} {rng.choice(['1m', '10m', '47m'])}")
            R(f"l{j + 1}", b)                       # en serie con R: sin lazos L–V en el OP
            nuevos.append(f"l{j + 1}")
    lin += [".subckt BLK p q params: RX=1k",
            "R1 p m {RX}",
            "R2 m q {RX/2}",
            "R3 m 0 {4*RX}",
            ".ends",
            ".end"]
    return "\n".join(lin) + "\n", nudos + nuevos


def _compara(propio: dict, real: dict, contexto) -> None:
    escala = max(abs(v) for v in real.values()) or 1.0
    for n, esperado in real.items():
        obtenido = propio[n]
        assert abs(obtenido - esperado) <= TOL * escala, (contexto, n, obtenido, esperado)


def _dc_propio(texto: str) -> dict:
    c, inf = SP.parse_spice(texto, "dif")
    assert not inf.ignoradas, inf.ignoradas
    res = resolver_dc(c)
    assert res.sello.ok
    return {n.lower(): complex(float(v)) for n, v in res.solucion.tensiones.items()}


def _ac_propio(texto: str, f: str) -> dict:
    # el AC del motor toma la amplitud del valor de la fuente (ver test_circuits_ci5_cierre_ngspice)
    # (y en ngspice una fuente sin `AC` vale 0 en el .ac: por eso V1 e I1 llevan los dos)
    c, inf = SP.parse_spice(re.sub(r"DC (\S+) AC \1\b", r"DC \1", texto), "dif")
    assert not inf.ignoradas, inf.ignoradas
    sol = solve_ac(c, f"{f} Hz")
    return {p.node.lower(): complex(float(p.phasor.re), float(p.phasor.im))
            for p in sol.node_voltages}


@pytest.mark.parametrize("semilla", SEMILLAS)
def test_dc_del_importado_coincide_con_ngspice(semilla):
    texto, nudos = genera(semilla, reactivos=False)
    _compara(_dc_propio(texto), _ngspice(texto, "op", nudos), (semilla, texto))


@pytest.mark.parametrize("semilla", SEMILLAS)
@pytest.mark.parametrize("f", FRECUENCIAS)
def test_ac_del_importado_coincide_con_ngspice(semilla, f):
    texto, nudos = genera(semilla, reactivos=True)
    real = _ngspice(texto, f"ac lin 1 {f} {f}", nudos)
    _compara(_ac_propio(texto, f), real, (semilla, f, texto))


def test_el_generador_cubre_todos_los_elementos():
    """Sin esto la prueba diferencial podría no estar ejercitando lo que dice."""
    textos = [genera(s, r)[0] for s in SEMILLAS for r in (False, True)]
    for prefijo in ("R", "C", "L", "E", "G", "F", "H", "I", "X", "VS"):
        assert any(re.search(rf"^{prefijo}\d", t, re.M) for t in textos), prefijo
    assert any("{RG" in t for t in textos) and any("params: RX={RG}" in t for t in textos)


# -- mutaciones: la comparación tiene que detectar un import equivocado -----------------------------

_MUTACIONES = {
    "polaridad de E": (r"^(E1 e1 0) (\S+) (\S+)", r"\1 \3 \2"),
    "ganancia de F": (r"^(F1 \S+ \S+ VS1) (\S+)", r"\1 3.7"),
    "parametro global": (r"^\.param RG=2\.2k", ".param RG=2.7k"),
    "params de la instancia": (r"params: RX=(\S+)$", "params: RX=5.6k"),
}


@pytest.mark.parametrize("nombre", sorted(_MUTACIONES))
def test_una_mutacion_del_texto_la_detecta_la_comparacion(nombre):
    """El motor resuelve el texto mutado; ngspice, el original: la comparación debe fallar en algún caso."""
    patron, sustituto = _MUTACIONES[nombre]
    detectada = False
    for s in SEMILLAS:
        texto, nudos = genera(s, reactivos=False)
        mutado = re.sub(patron, sustituto, texto, count=1, flags=re.M)
        if mutado == texto:
            continue
        try:
            _compara(_dc_propio(mutado), _ngspice(texto, "op", nudos), s)
        except AssertionError:
            detectada = True
            break
    assert detectada, f"la mutación «{nombre}» no cambió ninguna tensión"
