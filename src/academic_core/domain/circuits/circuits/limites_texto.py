# SPDX-License-Identifier: MIT
"""CI-16 E11: los límites que los motores dicen como **diagnóstico** (en inglés), dichos en
español con su número y qué hacer.

Los motores certificados no lanzan al llegar a un tope de tamaño: devuelven su estado
(`TransientStatus.MAX_STEPS`, `MCStatus.INVALID`…) con un diagnóstico fijo. Quien enseña el
resultado (la simulación de la página «Circuitos», `LabService`, la cola) lo traduce aquí, en un
único sitio, para no repetir las expresiones.
"""

from __future__ import annotations

import re

_PASOS = re.compile(r"step budget exhausted \((\d+)\)")
_MEMORIA = re.compile(r"memory budget exhausted: (\d+) steps × (\d+) unknowns exceed (\d+) samples")
_ITERACIONES = re.compile(r"iterations (\d+) > MAX_MC_ITERATIONS=(\d+)")
QUE_HACER_TRANSITORIO = ("acorta t_stop, aumenta el paso máximo o simula un circuito más "
                         "pequeño y vuelve a intentarlo")


def miles(n) -> str:
    """1000000 → «1 000 000» (espacio fino de no separación)."""
    return f"{int(n):,}".replace(",", " ")


def texto_de_limite(diagnosticos) -> str | None:
    """El aviso en español del primer diagnóstico que sea un límite conocido, o ``None``."""
    for d in tuple(diagnosticos or ()):
        d = str(d)
        m = _PASOS.search(d)
        if m:
            return (f"Se alcanzó un límite: el transitorio se detuvo al llegar al tope de "
                    f"{miles(m.group(1))} pasos. Para no pasarlo, {QUE_HACER_TRANSITORIO}.")
        m = _MEMORIA.search(d)
        if m:
            return (f"Se alcanzó un límite: el transitorio se detuvo tras {miles(m.group(1))} "
                    f"pasos porque, con {miles(m.group(2))} incógnitas, superaría el tope de "
                    f"{miles(m.group(3))} muestras en memoria. Para no pasarlo, "
                    f"{QUE_HACER_TRANSITORIO}.")
        m = _ITERACIONES.search(d)
        if m:
            return (f"Se alcanzó un límite: el Monte Carlo admite hasta {miles(m.group(2))} "
                    f"iteraciones y se pidieron {miles(m.group(1))}. Pide menos iteraciones "
                    "y vuelve a intentarlo.")
    return None
