# SPDX-License-Identifier: MIT
"""Otra manera de decir lo mismo: se reescribe la frase en la forma que ya se entiende, sin tocar los datos."""

from __future__ import annotations

import re
from fractions import Fraction

_ASK = r"^\s*¿?\s*(?:(?:calcula|halla|determina|encuentra|di|obt[eé]n|aplica|usa|cu[aá]l es|cu[aá]nto vale)\s+)?"
_AT = r"(?P<p>(?:[a-z]\s*=\s*)?[-+\w./()√π]+)"
_VEC = r"\([^()]*\)"

def _with_and(vectors: str) -> str:
    """(1, k), (k, 4) → (1, k) y (k, 4)."""
    return vectors if " y " in vectors else re.sub(r"\)\s*,\s*(?=\([^()]*\)$)", ") y ", vectors)


def _endless(m: re.Match) -> str | None:
    """1 + 1/2 + 1/4 + …: si cada término es el anterior por lo mismo, una progresión geométrica."""
    v = [Fraction(x) if not x.endswith("/0") else Fraction(0) for x in re.findall(r"\d+(?:/\d+)?", m["l"])]
    if not all(v) or len({b / a for a, b in zip(v, v[1:])}) != 1 or v[1] >= v[0]:
        return None
    return "suma de los infinitos términos de la progresión geométrica " + ", ".join(str(x) for x in v[:4])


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
    (rf"{_ASK}(?:el )?[aá]ngulo (?:que )?(?:forman|formado por|determinad?o? por|determinan) (?P<w>las|los|la|el) (?P<r>(?:rectas?|planos?|vectores) .+)$", lambda m: f"ángulo entre {m['w']} {m['r']}"),
    (rf"{_ASK}(?:el )?punto de (?:intersecci[oó]n|corte) (?:de |entre )(?:la )?recta (?P<r>.+?) (?:con|y) (?:el )?plano (?P<p>.+)$", lambda m: f"corte de la recta {m['r']} con el plano {m['p']}"),
    (r"^(?P<a>.*\bmatriz )\((?P<m>[^()]*;[^()]*)\)(?P<b>.*)$", lambda m: f"{m['a']}[{m['m']}]{m['b']}"),
    (r"^(?:son|c[oó]mo son|comprueba si son|averigua si son) (?:paralel[oa]s|perpendiculares|secantes|coincidentes)(?: o (?:paralel[oa]s|perpendiculares|secantes|coincidentes))? (?P<w>las rectas|los planos) (?P<r>.+)$", lambda m: f"posición relativa de {m['w']} {m['r']}"),
    (rf"{_ASK}(?:la )?parte entera de (?P<f>-?\d+(?:[.,]\d+)?(?:/\d+)?|(?:sqrt|√)\S+|pi|π|e)$", lambda m: f"floor({m['f'].replace(',', '.')})"),
    (r"^(?:Σ|∑)\s*(?P<f>.+?) desde (?P<a>[a-z]\s*=\s*\d+) hasta (?:el )?(?P<b>infinito|∞|\d+)$", lambda m: f"suma de {m['f']} desde {m['a']} hasta {m['b']}"),
    (r"^(?:expresa|escribe|pasa|convierte|pon)(?: (?:el )?n[uú]mero complejo| el complejo)? (?P<z>[^=]+?) (?:en|a) (?:su )?forma (?P<w>polar|m[oó]dulo[- ]argumental)$", lambda m: f"forma polar de {m['z']}"),
    (rf"{_ASK}(?:d[oó]nde|en qu[eé] intervalos?|los intervalos? (?:en los que|donde)|para qu[eé] valores(?: de x)?) (?:es (?:estrictamente )?(?:creciente|decreciente|mon[oó]tona)|crece|decrece)(?: y (?:de)?crece| y (?:de)?creciente)? (?:la funci[oó]n )?(?P<f>.*x.*)$", lambda m: f"intervalos de crecimiento de {m['f']}"),
    (rf"{_ASK}(?:d[oó]nde|en qu[eé] intervalos?|para qu[eé] valores(?: de x)?) es (?:c[oó]ncava|convexa)(?: (?:y|o) (?:es )?(?:c[oó]ncava|convexa|concavidad|convexidad))? (?:de )?(?:la funci[oó]n )?(?P<f>.*x.*)$", lambda m: f"curvatura de {m['f']}"),
    (rf"{_ASK}(?:un )?vector (?:perpendicular|ortogonal|normal) (?:a|a la vez a|a los vectores|simult[aá]neamente a) (?P<u>{_VEC}) y (?:a )?(?P<v>{_VEC})$", lambda m: f"producto vectorial de {m['u']} y {m['v']}" if m["u"].count(",") == m["v"].count(",") == 2 else None),
    (rf"{_ASK}(?:a )?qu[eé] distancia (?:est[aá]|hay|queda) (?:de |desde |entre )?(?:el |del? )?(?:punto )?(?P<p>{_VEC}) (?:a|al|de|del|y) (?:la |el )?(?P<w>recta|plano) (?P<r>.+)$", lambda m: f"distancia del punto {m['p']} {'a la recta' if m['w'].lower() == 'recta' else 'al plano'} {m['r']}"),
    (rf"{_ASK}(?:d[oó]nde|en qu[eé] puntos|para qu[eé] valores(?: de x)?) es (?:continua|discontinua) (?:la funci[oó]n )?(?P<f>.*x.*)$", lambda m: f"continuidad de {m['f']}"),
    (rf"{_ASK}(?:la )?suma infinita (?:de )?(?P<f>(?=.*\bn\b|.*\^n).+)$", lambda m: f"suma de la serie {m['f']}"),
    (rf"{_ASK}(?:qu[eé] n[uú]meros son|cu[aá]les son(?: todos)?|escribe(?: todos)?|haz una lista de(?: todos)?) (?:los )?divisores de (?P<n>\d+)$", lambda m: f"divisores de {m['n']}"),
    (r"^(?:expresa|escribe|pon|pasa|convierte) (?P<a>\d+(?:[.,]\d+)?) ?(?:°|º|grados) (?:en|a) radianes$", lambda m: f"{m['a']} grados a radianes"),
    (rf"{_ASK}(?:para )?(?:qu[eé]|cu[aá]les?) valor(?:es)? (?:de(?:l par[aá]metro)? )?(?P<k>[a-z]) (?:tiene|hacen? que tenga|hace que tenga) (?:el sistema )(?P<s>.+=.+?),? (?P<w>infinitas soluciones|soluci[oó]n [uú]nica|una [uú]nica soluci[oó]n)$",
     lambda m: f"discute el sistema {m['s']} según {m['k']}"),
    (rf"{_ASK}(?:la )?probabilidad de (?:sacar|obtener|que salgan) (?P<n>dos|tres|cuatro) (?P<w>ases|reyes|caballos|sotas|copas|oros|espadas|bastos)(?: seguid[oa]s| al sacar (?:dos|tres|cuatro) cartas)?(?P<r>,? sin (?:reemplazamiento|devolver\w*|devoluci[oó]n|reposici[oó]n))?(?: (?:de|en|con) una baraja espa[nñ]ola(?: de 40(?: cartas)?)?)(?P<r2>,? sin (?:reemplazamiento|devolver\w*|devoluci[oó]n|reposici[oó]n))?$",
     lambda m: f"De una baraja española se sacan {m['n'].lower()} cartas. ¿Cuál es la probabilidad de que las {m['n'].lower()} sean {m['w'].lower()}?"),
    (r"^(?:un|en un) (?:mapa|plano)(?: que)? (?:est[aá] )?a escala 1 ?: ?(?P<e>\d[\d.]*)[.,;:]? ¿?(?:cu[aá]nto|qu[eé] distancia(?: real)?|a cu[aá]nto|a qu[eé] distancia(?: real)?) (?:son|equivalen|representan|corresponden)(?: en la realidad)? (?P<d>\d+(?:[.,]\d+)?) ?cm(?: en la realidad| del mapa| en el mapa)?$",
     lambda m: f"en un mapa a escala 1:{m['e']}, {m['d'].replace(',', '.')} cm en el mapa ¿cuántos {'metros' if float(m['d'].replace(',', '.')) * int(m['e'].replace('.', '')) < 1e5 else 'km'} son?"),
    (rf"{_ASK}cu[aá]ntos litros (?:caben en|le caben a|hacen falta para llenar|tiene) (?:una|un|la|el) (?:piscina|dep[oó]sito|caja|acuario|tanque|pecera)(?: rectangular)?(?: (?:de|que mide))? (?P<a>\d+(?:[.,]\d+)?) ?m?(?: de largo)? ?(?:por|x|×|,) ?(?P<b>\d+(?:[.,]\d+)?) ?m?(?: de ancho)? ?(?:por|x|×|y|,) ?(?P<c>\d+(?:[.,]\d+)?) ?m(?: de (?:alto|fondo|profundidad|profundo))?$",
     lambda m: f"¿Cuántos litros son {float(m['a'].replace(',', '.')) * float(m['b'].replace(',', '.')) * float(m['c'].replace(',', '.')):.10g} m³?"),
    (r"^(?:.*?(?:suma|vale|calcula|serie|halla)[a-záéíóú ]*:? ?)?(?P<l>\d+(?:/\d+)?(?: ?\+ ?\d+(?:/\d+)?){2,}) ?\+ ?(?:\.{2,}|…)?$", _endless),
)


def same_thing(raw: str) -> str:
    """La frase dicha de la otra manera, o «» si no es ninguna de estas."""
    t = re.sub(r"\s+", " ", raw).strip(" .?¿")
    for pattern, build in _SAME:
        if (m := re.match(pattern, t, re.IGNORECASE)) and (out := build(m)):
            return out if out != t else ""
    return ""


__all__ = ["same_thing"]
