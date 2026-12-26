# SPDX-License-Identifier: MIT
"""Las operaciones de Física por bloques, con su nombre, y el buscador."""

from __future__ import annotations

from functools import lru_cache

from academic_core.application.physics_detect import fold
from academic_core.application.physics_titles import TITLES
from academic_core.domain.circuits.physics.bloques import BLOQUES_FISICA
from academic_core.domain.circuits.physics.variantes import casos

#: El nombre de cada bloque en pantalla, en el mismo orden.
BLOCKS = ("Cinemática", "Dinámica", "Trabajo y energía", "Sistemas y choques", "Rotación", "Oscilaciones y ondas", "Sonido", "Calor y termodinámica", "Gravitación y fluidos", "Electrostática", "Condensadores y dieléctricos",
          "Corriente continua", "Magnetismo", "Inducción", "Ondas electromagnéticas", "Óptica geométrica", "Óptica ondulatoria", "Física moderna", "Electromagnetismo de examen", "Guías y medios con pérdidas", "Medidas y errores", "Fórmulas por tema")
#: Otras palabras con las que se busca algo.
_ALSO = {"despeje_de_formulas": "despejar incognita formula basica ecuacion", "calculadora_cinematica_mru_mrua_parabolico": "caida libre mru mrua proyectil", "calculadora_dinamica_newton_general": "plano inclinado bloque rozamiento", "transitori_circuit_rc_carrega_descarrega": "rc condensador", "transitori_circuit_rl_i_superconductivitat": "rl bobina",
         "calculadora_snell_reflexio_total": "refraccion angulo limite", "calculadora_efecte_fotoelectric_compton": "fotoelectrico fotones", "calculadora_fisica_nuclear_i_particules": "radiactividad semivida bohr nuclear", "gas_ideal_estado": "pvnrt clapeyron", "calculadora_fisica_relativista_especial": "einstein dilatacion",
         "calculadora_hidrodinamica_bernoulli_poiseuille": "venturi tuberia caudal", "calculadora_hidrostatica_arquimedes": "empuje flotacion presion", "calculadora_lents_primes_i_dioptres": "lente imagen dioptrias", "oscilador_armonico_simple": "muelle mas"}


@lru_cache(maxsize=1)
def _index() -> tuple[tuple[int, str, str], ...]:
    return tuple((i, op, fold(f"{TITLES[op]} {BLOCKS[i]} {_ALSO.get(op, '')} " + " ".join(n for _v, n in casos(op)))) for i, (_name, ops) in enumerate(BLOQUES_FISICA) for op in ops)


def also(op: str) -> str:
    """Otras palabras con las que se busca."""
    return _ALSO.get(op, "")


def block_of(op: str) -> int:
    return next(i for i, o, _t in _index() if o == op)


def search(text: str) -> list[tuple[int, str]]:
    """(bloque, operación) con todas las palabras; primero las que las llevan en el nombre."""
    words = fold(text).split()
    found = [(i, op, t) for i, op, t in _index() if all(w in t for w in words)]
    if words:
        found.sort(key=lambda r: (not all(w in fold(TITLES[r[1]]) for w in words), r[0]))
    return [(i, op) for i, op, _t in found]


__all__ = ["BLOCKS", "BLOQUES_FISICA", "TITLES", "also", "block_of", "search"]
