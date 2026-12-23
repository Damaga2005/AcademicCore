# SPDX-License-Identifier: MIT
"""Los esquemas con datos al azar: ¿se dibujan, caben y se leen?

Uso: ``PYTHONPATH=src python tools/physics_esquemas_banco.py [vueltas] [--ejemplos]``. Cada vuelta multiplica
los datos de cada muestra por factores entre 0,3 y 3. Cuenta los dibujos con rótulos montados unos sobre
otros, midiendo la caja de cada texto con un ancho medio por letra (es una estimación, no la fuente real).
"""

import collections
import copy
import random
import sys
import xml.etree.ElementTree as ET

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.esquemas import ESQUEMAS, esquema
from academic_core.domain.circuits.physics.muestras import MUESTRAS

SVG = "{http://www.w3.org/2000/svg}"


def cajas(svg: str):
    for e in ET.fromstring(svg).iter(SVG + "text"):
        tam, x, y = float(e.get("font-size")), float(e.get("x")), float(e.get("y"))
        ancho = 0.54 * tam * len(e.text or "")
        ancla = e.get("text-anchor")
        x -= ancho if ancla == "end" else ancho / 2 if ancla == "middle" else 0
        yield x, y - 0.8 * tam, x + ancho, y + 0.15 * tam, e.text


def montados(svg: str):
    hechas = []
    for caja in cajas(svg):
        for otra in hechas:
            dx = min(caja[2], otra[2]) - max(caja[0], otra[0])
            dy = min(caja[3], otra[3]) - max(caja[1], otra[1])
            if dx > 3 and dy > 3:
                yield otra[4], caja[4]
        hechas.append(caja)


def variar(v):
    if isinstance(v, bool) or isinstance(v, str):
        return v
    if isinstance(v, float):
        return v * random.uniform(0.3, 3.0)
    if isinstance(v, list):
        return [variar(x) for x in v]
    if isinstance(v, dict):
        return {k: variar(x) for k, x in v.items()}
    return v


def main() -> None:
    vueltas = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 20
    random.seed(11)
    cuenta = collections.Counter()
    ejemplos = {}
    ops = list(ESQUEMAS) if "--todas" not in sys.argv else list(MUESTRAS)
    for op in ops:
        for i in range(vueltas):
            entrada = copy.deepcopy(MUESTRAS[op])
            if i:
                entrada = {k: variar(v) for k, v in entrada.items()}
            try:
                resultado = calcular({"operacion": op, "entrada": entrada})
            except Exception:  # datos al azar que el motor rechaza
                cuenta["datos rechazados"] += 1
                continue
            try:
                dibujo = esquema(resultado)
            except Exception as exc:
                cuenta["ROTO"] += 1
                ejemplos.setdefault(("ROTO", op), str(exc)[:120])
                continue
            if dibujo is None:
                cuenta["sin dibujo"] += 1
                ejemplos.setdefault(("sin dibujo", op), "")
                continue
            par = next(montados(dibujo.svg), None)
            cuenta["con rótulos montados" if par else "limpios"] += 1
            if par:
                ejemplos.setdefault(("montados", op), par)
    print(f"operaciones: {len(ops)}, vueltas: {vueltas}; {dict(cuenta)}")
    if "--ejemplos" in sys.argv:
        for clave, ejemplo in ejemplos.items():
            print(clave, ejemplo)


if __name__ == "__main__":
    main()
