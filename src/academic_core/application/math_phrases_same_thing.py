# SPDX-License-Identifier: MIT
"""Otra manera de decir lo mismo: se reescribe la frase en la forma que ya se entiende, sin tocar los datos."""

from __future__ import annotations

import re

_ASK = r"^\s*¿?\s*(?:(?:calcula|halla|determina|encuentra|di|obt[eé]n|aplica|usa|cu[aá]l es|cu[aá]nto vale)\s+)?"
_AT = r"(?P<p>(?:[a-z]\s*=\s*)?[-+\w./()√π]+)"
_VEC = r"\([^()]*\)"

def _with_and(vectors: str) -> str:
    """(1, k), (k, 4) → (1, k) y (k, 4)."""
    return vectors if " y " in vectors else re.sub(r"\)\s*,\s*(?=\([^()]*\)$)", ") y ", vectors)


_SAME = (
    (r"^(?P<t>[A-ZÁÉÍÓÚÑ]\w+ tiene [^¿?]+ que [^¿?]+ entre (?:los|las) dos (?:suman|tienen|juntan) \d+(?:[.,]\d+)?(?: \w+)?)$", lambda m: f"{m['t']}, ¿cuánto tiene cada uno?" if m["t"][0].isupper() else None),
    (r"^(?P<f>[^¿?]*\d[^¿?]*?),? (?:(?:de forma|con valor|valor) )?exact[oa]$", lambda m: m["f"]),
    (rf"{_ASK}(?:simplifica|reduce)(?:r)? la fracci[oó]n (?P<f>\d+\s*/\s*\d+)$", lambda m: f"simplifica {m['f']}"),
    (r"^(?P<h>t[eé]rmino general de (?:la sucesi[oó]n )?)(?P<l>-?\d+(?:,\d+)?(?:\s*;\s*-?\d+(?:,\d+)?){2,})[\s;.…]*$", lambda m: m["h"] + re.sub(r"\s*;\s*", ", ", m["l"].replace(",", "."))),
    (rf"{_ASK}(?:el )?valor de la derivada (?P<k>segunda |tercera )?(?:de |del )(?P<f>.+?)\s+(?:en|para|cuando)\s+(?:el punto )?{_AT}$", lambda m: f"derivada {m['k'] or ''}de {m['f']} en {m['p'] if '=' in m['p'] else 'x=' + m['p']}"),
    (rf"{_ASK}(?:la )?pendiente de la (?:recta )?(?P<w>tangente|normal) (?:a |de )(?P<f>.+)$", lambda m: f"recta {m['w']} a {m['f']}"),
    (rf"{_ASK}(?:el )?(?:polinomio |desarrollo )?(?:de )?(?P<w>taylor|maclaurin) (?:de |del )?(?:grado|orden) (?P<n>\d+) (?:de |del |para )?(?P<f>(?!.*,).+?)(?:\s+(?:en|alrededor de|centrado en)\s+(?:el punto )?(?:[a-z]\s*=\s*)?(?P<p>[-+\w./√π]+))?$",
     lambda m: f"polinomio de Taylor de {m['f']} de grado {m['n']} en {m['p'] or '0'}" if m["p"] or m["w"].lower() == "maclaurin" else None),
    (rf"{_ASK}(?:(?:la )?regla de |por |con )?l['’]?\s?h[oô]s?pital (?:para |a |de |en )?(?:el l[ií]mite (?:de )?)?(?P<f>.+?)\s+(?P<c>(?:en|cuando|con|si)\s+.+)$", lambda m: f"límite de {m['f']} {m['c']}"),
    (rf"{_ASK}(?:para )?(?:qu[eé]|cu[aá]les) (?:valor(?:es)? de )?(?P<k>[a-z]) (?:son|hacen que sean|hace que sean) (?P<w>(?:linealmente )?(?:in)?dependientes|perpendiculares|ortogonales|paralelos) (?:los vectores )?(?P<v>{_VEC}(?:\s*(?:,|y|,\s*y)\s*{_VEC})+)$",
     lambda m: f"halla {m['k']} para que los vectores {_with_and(m['v'])} sean {m['w']}"),
)


def same_thing(raw: str) -> str:
    """La frase dicha de la otra manera, o «» si no es ninguna de estas."""
    t = re.sub(r"\s+", " ", raw).strip(" .?¿")
    for pattern, build in _SAME:
        if (m := re.match(pattern, t, re.IGNORECASE)) and (out := build(m)):
            return out if out != t else ""
    return ""


__all__ = ["same_thing"]
