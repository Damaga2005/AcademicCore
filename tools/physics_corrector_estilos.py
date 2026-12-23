# SPDX-License-Identifier: MIT
"""¿Entiende el corrector las formas corrientes de escribir? Mide con respuestas correctas y erróneas.

Uso: ``PYTHONPATH=src python tools/physics_corrector_estilos.py [--ejemplos]``. Cada estilo se prueba con
el valor del motor (debe salir ✓) y con ese valor por 1,37 (debe salir ✗): leer más no puede ser perdonar más.
"""

import collections
import copy
import sys

from academic_core.domain.circuits.physics import correccion_escrita as C
from academic_core.domain.circuits.physics.muestras import MUESTRAS as M

_ALTOS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _cientifica(v):
    mantisa, exp = f"{v:.9e}".split("e")
    return mantisa.replace(".", ","), str(int(exp))


def _miles(v):
    entero, decimal = f"{v:.6f}".split(".")
    signo, entero = ("-", entero[1:]) if entero.startswith("-") else ("", entero)
    grupos = []
    while entero:
        grupos.insert(0, entero[-3:])
        entero = entero[:-3]
    return signo + ".".join(grupos) + "," + decimal


ESTILOS = {
    "simple": lambda n, v: f"{n} = {v:.10g}",
    "coma decimal": lambda n, v: f"{n} = {v:.10g}".replace(".", ","),
    "con por tanto": lambda n, v: f"Por tanto, {n} = {v:.10g}",
    "con flecha": lambda n, v: f"⇒ {n} = {v:.10g}",
    "numerada": lambda n, v: f"b) {n} = {v:.10g}",
    "comentario detrás": lambda n, v: f"{n} = {v:.10g}   (por la fórmula anterior)",
    "aproximado": lambda n, v: f"{n} ≈ {v:.10g}",
    "potencia con ×10^": lambda n, v: "{} = {}×10^{}".format(n, *_cientifica(v)),
    "potencia en superíndice": lambda n, v: "{} = {}·10{}".format(n, _cientifica(v)[0], _cientifica(v)[1].translate(_ALTOS)),
    "miles con punto": lambda n, v: f"{n} = {_miles(v)}",
    "dos puntos": lambda n, v: f"{n}: {v:.10g}",
    "en dos renglones": lambda n, v: f"{n}\n= {v:.10g}",
    "latex": lambda n, v: f"$ {n} = {v:.10g} $",
    "negrita markdown": lambda n, v: f"**{n} = {v:.10g}**",
}


def main() -> None:
    bien = collections.Counter()
    mal = collections.Counter()
    total = 0
    ejemplos = {}
    for op, muestra in M.items():
        plantilla = C.plantilla_texto(op, copy.deepcopy(muestra)).splitlines()
        if not plantilla:
            continue
        nombre = plantilla[0][:-3]
        referencia = C.valor_de_plantilla(op, copy.deepcopy(muestra), nombre)
        if referencia is None or abs(referencia) < 1e-3 or abs(referencia) > 1e30:
            continue
        total += 1
        for estilo, escribe in ESTILOS.items():
            for valor, esperado, cuenta in ((referencia, C.BIEN, bien), (referencia * 1.37, C.MAL, mal)):
                lineas = C.corregir_texto(op, copy.deepcopy(muestra), escribe(nombre, valor)).lineas
                if any(li.marca == esperado for li in lineas):
                    cuenta[estilo] += 1
                else:
                    ejemplos.setdefault((estilo, esperado), (op, escribe(nombre, valor), lineas[0].marca,
                                                             lineas[0].comentario[:90]))
    print(f"operaciones probadas: {total}")
    for estilo in ESTILOS:
        print(f"{estilo:26s} correcta reconocida {bien[estilo]:4d}   errónea detectada {mal[estilo]:4d}")
    if "--ejemplos" in sys.argv:
        for clave, ejemplo in ejemplos.items():
            print(clave, ejemplo)


if __name__ == "__main__":
    main()
