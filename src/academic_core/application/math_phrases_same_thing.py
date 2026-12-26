# SPDX-License-Identifier: MIT
"""Otra manera de decir lo mismo: se reescribe la frase en la forma que ya se entiende, sin tocar los datos."""

from __future__ import annotations

import re
from fractions import Fraction

_ASK = r"^\s*¿?\s*(?:(?:calcula|halla|determina|encuentra|di|obt[eé]n|aplica|usa|cu[aá]l es|cu[aá]nto vale)\s+)?"
_AT = r"(?P<p>(?:[a-z]\s*=\s*)?[-+\w./()√π]+)"
_VEC = r"\([^()]*\)"
_MAT = r"\[\s*\[(?:(?!\]\s*\]).)*\]\s*\]|\[[^\[\]]*;[^\[\]]*\]"      # [[1,2],[3,4]] o [1,2; 3,4]
_WORDED = {"una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6}
_NAMES = {"producto": "*", "suma": "+", "resta": "-", "diferencia": "-", "multiplica": "*"}


def _with_and(vectors: str) -> str:
    """(1, k), (k, 4) → (1, k) y (k, 4)."""
    return vectors if " y " in vectors else re.sub(r"\)\s*,\s*(?=\([^()]*\)$)", ") y ", vectors)


def _endless(m: re.Match) -> str | None:
    """1 + 1/2 + 1/4 + …: si cada término es el anterior por lo mismo, una progresión geométrica."""
    v = [Fraction(x) if not x.endswith("/0") else Fraction(0) for x in re.findall(r"\d+(?:/\d+)?", m["l"])]
    if not all(v) or len({b / a for a, b in zip(v, v[1:])}) != 1 or v[1] >= v[0]:
        return None
    return "suma de los infinitos términos de la progresión geométrica " + ", ".join(str(x) for x in v[:4])


def _two_matrices(m: re.Match) -> str:
    """Dos matrices escritas a pelo: cada una con su letra, para que no se lean como las filas de una sola."""
    how = m.groupdict().get("w")
    return f"Calcula A{_NAMES[how.lower()] if how else (m['o'].strip() or '*').replace('·', '*').replace('×', '*').replace('x', '*')}B si A={m['a']}, B={m['b']}"


def _in_the_expansion(m: re.Match) -> str:
    """El coeficiente de xʳ en (a + b·x)ⁿ es C(n, r)·aⁿ⁻ʳ·bʳ (binomio de Newton)."""
    return f"{m['n']}!/({m['r']}!*{int(m['n']) - int(m['r'])}!)*({m['a']})^({int(m['n']) - int(m['r'])})*({m['s'] if m['s'] != '+' else ''}{m['b'] or 1})^{m['r']}"


def _list_of(m: re.Match) -> str | None:
    """Una lista que sigue una regla sencilla: sumar siempre lo mismo o multiplicar siempre por lo mismo."""
    v = [Fraction(x) for x in re.findall(r"-?\d+(?:/[1-9]\d*)?", m["l"])]
    if len({b - a for a, b in zip(v, v[1:])}) == 1:
        return "aritmética"
    return "geométrica" if all(v) and len({b / a for a, b in zip(v, v[1:])}) == 1 else None


def _nth(m: re.Match) -> str | None:
    return f"progresión {kind} {m['l']} término {m['n']}" if (kind := _list_of(m)) else None


def _trip(m: re.Match) -> str | None:
    """De una hora a otra del mismo día."""
    a, b, c, d = (int(m[k]) for k in "abcd")
    return f"{c} h {d} min - {a} h {b} min" if a < 24 and c < 24 and b < 60 and d < 60 and (c, d) > (a, b) else None


def _by_a_column(m: re.Match) -> str:
    column = ",".join(f"[{x.strip()}]" for x in m["v"][1:-1].split(","))
    return f"Calcula A*B si A={m['a']}, B=[{column}]"


def _multiples(m: re.Match) -> str:
    k, top = int(m["k"]), int(m["t"]) - (1 if m["w"] and m["w"].lower().startswith("menores que") else 0)
    return f"suma de {k}*k desde k=1 hasta {top // k}" if 0 < k <= top else ""


_SIDE = r"\d+(?:[.,]\d+)?"

_SAME = (
    (rf"^(?:halla |calcula )?(?:un|el|si un) tri[aá]ngulo (?:tiene|mide|de|con) (?:(?:de |por )?lados )?(?P<a>{_SIDE})(?: ?c?m)?, (?P<b>{_SIDE})(?: ?c?m)? y (?P<c>{_SIDE})(?: ?c?m)?(?: de lado)?[.,;:]? ¿?(?:cu[aá]l es|cu[aá]nto (?:vale|mide)|halla|calcula) (?:su|el) [aá]rea$", lambda m: f"área del triángulo de lados {m['a'].replace(',', '.')}, {m['b'].replace(',', '.')} y {m['c'].replace(',', '.')}"),
    (rf"^(?:un|el|si un) tri[aá]ngulo (?:tiene|con) (?:dos )?lados (?:de )?(?P<a>{_SIDE})(?: ?c?m)? y (?P<b>{_SIDE})(?: ?c?m)? y (?:el |un )?[aá]ngulo (?:que forman |comprendido |entre ellos )?(?:es |de |mide )*(?P<w>{_SIDE}) ?(?:°|º|grados)(?: entre ellos)?[.,;:]? ¿?(?:cu[aá]l es|cu[aá]nto (?:vale|mide)|halla|calcula) (?P<q>el (?:tercer|otro) lado|(?:su|el) [aá]rea)$", lambda m: f"resuelve el triángulo a={m['a'].replace(',', '.')}, b={m['b'].replace(',', '.')}, C={m['w'].replace(',', '.')}°"),
    (r"^(?:[^¿?\d]* )?(?:sale|empieza|parte|entra) a las (?P<a>\d{1,2}):(?P<b>\d{2})(?: h)? y (?:llega|termina|acaba|sale) a las (?P<c>\d{1,2}):(?P<d>\d{2})(?: h)?[.,;:]? ¿?cu[aá]nto (?:tiempo )?(?:tarda|dura|ha tardado|est[aá])(?: el viaje| la pel[ií]cula| la clase)?$", _trip),
    (r"^¿?cu[aá]ntos (?P<w>segundos|minutos) (?:hay en|son|tienen) (?P<h>\d+|una|dos|tres|cuatro|cinco|seis) horas? y media$", lambda m: f"{_WORDED.get(m['h'].lower(), m['h'])} h 30 min en {m['w']}"),
    (r"^un n[uú]mero (?:y|m[aá]s) su inverso (?:suman|es|dan?|vale) (?P<v>\d+(?:[.,/]\d+)?)[.,;:]? ¿?(?:cu[aá]l es|qu[eé] n[uú]mero es|h[aá]llalo|halla el n[uú]mero)(?: el n[uú]mero)?$", lambda m: f"x + 1/x = {m['v'].replace(',', '.')}"),
    (r"^(?:pon|escribe|expresa|pasa) (?:en|a) notaci[oó]n cient[ií]fica (?:el n[uú]mero )?(?P<v>-?\d[\d.,]*)$", lambda m: f"{m['v']} en notación científica"),
    (rf"{_ASK}(?:es )?(?:la funci[oó]n )?(?:par o impar|impar o par) (?:la funci[oó]n )?(?:f\(x\) ?= ?)?(?P<f>.*x.*)$", lambda m: f"simetría de {m['f']}"),
    (rf"{_ASK}(?:el )?t[eé]rmino (?:n[uú]mero )?(?P<n>\d+) de (?:la )?(?:sucesi[oó]n|progresi[oó]n|serie|lista) (?P<l>-?\d+(?:/\d+)?(?:, ?-?\d+(?:/\d+)?){{2,}})[, .…]*$", _nth),
    (rf"{_ASK}(?:la )?suma (?:infinita|de los infinitos t[eé]rminos|de todos los t[eé]rminos) de (?:la sucesi[oó]n )?(?P<l>\d+(?:/[1-9]\d*)?(?:, ?\d+(?:/[1-9]\d*)?){{2,}})[, .…]*$", _endless),
    (r"^¿?(?:en )?cu[aá]nt(?:os a[nñ]os|o tiempo) (?:se |tarda en |tarda )(?P<w>duplica|triplica)(?:r|rse)? un capital (?:al|con un) (?P<r>\d+(?:[.,]\d+)?) ?%(?: de inter[eé]s)?(?: compuesto)?(?: anual)?$", lambda m: f"¿Cuánto tarda en {m['w']}rse un capital al {m['r']} % compuesto?"),
    (rf"{_ASK}(?:el |la )?(?:(?P<w>producto|suma|resta|diferencia|multiplica) (?:de |del )?)(?:las )?(?:matrices )?(?P<a>{_MAT})\s*(?:y|por|con|menos|m[aá]s|,)\s*(?P<b>{_MAT})$", _two_matrices),
    (rf"{_ASK}(?P<a>{_MAT})\s*(?P<o>[-+*·×x]?)\s*(?P<b>{_MAT})$", _two_matrices),
    (rf"{_ASK}(?:el producto (?:de )?)?(?P<a>{_MAT})\s*(?:[*·×x]|por)?\s*(?P<v>\([^()]*,[^()]*\))$", _by_a_column),
    (rf"{_ASK}(?:el )?coeficiente (?:de|del t[eé]rmino(?: en| de)?) x\^?(?P<r>\d+) (?:en|de|del) (?:(?:el )?desarrollo de )?\((?P<a>\d+)\s*(?P<s>[-+])\s*(?P<b>\d*)\*?x\)\^(?P<n>\d+)$", lambda m: _in_the_expansion(m) if int(m["r"]) <= int(m["n"]) else None),
    (rf"{_ASK}(?:la )?suma (?:de )?(?:todos )?(?:los )?(?:n[uú]meros del (?:1|uno|0) al (?P<t0>\d+) (?:que son )?)(?:m[uú]ltiplos|divisibles) (?:de|por|entre) (?P<k>\d+)$", lambda m: f"suma de {m['k']}*k desde k=1 hasta {int(m['t0']) // int(m['k'])}" if 0 < int(m["k"]) <= int(m["t0"]) else None),
    (rf"{_ASK}(?:la )?suma (?:de )?(?:todos )?(?:los )?m[uú]ltiplos de (?P<k>\d+) (?P<w>menores que|menores o iguales que|hasta(?: el)?|del 1 al|entre 1 y) (?P<t>\d+)$", _multiples),
    (r"^¿?(?:cu[aá]ntos |n[uú]mero de |los )?subconjuntos (?:distintos )?(?:tiene|hay en|de) un conjunto (?:de|con) (?P<n>\d+) elementos$", lambda m: f"2^{m['n']}"),
    (r"^(?P<l>poisson (?:de|con) (?:media|par[aá]metro) \d+(?:[.,]\d+)?),? (?:calcula |halla )?(?:la )?probabilidad de (?:que (?:haya|ocurran) )?(?:exactamente )?(?P<k>\d+)(?: sucesos| llegadas| veces)?$", lambda m: f"{m['l']}, P(X={m['k']})"),
    (rf"{_ASK}(?:la )?probabilidad de (?:tener |obtener )?(?:exactamente )?(?P<k>\d+) (?:aciertos|[eé]xitos) en (?P<n>\d+) (?:intentos|tiradas|ensayos|pruebas|lanzamientos) con (?:p ?= ?|probabilidad (?:de (?:acierto|[eé]xito) )?)(?P<p>\d+(?:[.,/]\d+)?)$", lambda m: f"binomial n={m['n']} p={m['p'].replace(',', '.')} P(X={m['k']})"),
    (rf"{_ASK}(?:la )?(?P<w>esperanza|media|varianza) de (?:una|la) variable (?:aleatoria )?con (?P<l>P\(\s*(?:X ?= ?)?-?[\d.]+\s*\) ?= ?[\d./]+(?:(?:, | y )P\(\s*(?:X ?= ?)?-?[\d.]+\s*\) ?= ?[\d./]+)+)$",
     lambda m: f"{m['w']} de X con valores {', '.join(re.findall(r'P[(] *(?:X ?= ?)?(-?[0-9.]+)', m['l'], re.I))} y probabilidades {', '.join(x.rstrip('.') for x in re.findall(r'[)] ?= ?([0-9./]+)', m['l']))}"),
    (rf"{_ASK}(?:dy/dx|y'|la derivada de y(?: respecto (?:a|de) x)?) (?:si|cuando|sabiendo que|para) (?P<f>[^¿?]*x[^¿?]*y[^¿?]*=.+)$", lambda m: f"derivada implícita de {m['f']}" if "'" not in m["f"] else None),
    (r"^¿?(?:en qu[eé] puntos? |d[oó]nde )(?:se cortan? )?(?:la |el )?(?:recta |par[aá]bola |curva )?(?P<f>y\s*=\s*[^¿?]+?) (?:corta|cortan|toca)(?: a)?(?: la| el)?(?: recta| par[aá]bola| curva)? (?P<g>y\s*=\s*[^¿?]+)$", lambda m: f"puntos de corte de {m['f']} e {m['g']}"),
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


_PART = {"mitad": "1/2", "tercera parte": "1/3", "tercio": "1/3", "cuarta parte": "1/4", "quinta parte": "1/5", "sexta parte": "1/6", "d[eé]cima parte": "1/10", "doble": "2", "triple": "3", "cu[aá]druple": "4"}
_OF = rf"(?:(?:los |las )?(?P<{{0}}>\d+/\d+)|(?:la |el |un )?(?P<{{1}}>{'|'.join(_PART)})) del? (?P<{{2}}>\d+(?:[.,]\d+)?)"


def _parts_added(t: str) -> str | None:
    """«3/4 de 60 más la mitad de 30»: cada «parte de tanto» es un producto; solo si no queda nada más."""
    m = re.fullmatch(rf"(?:(?:calcula|halla|cu[aá]nto (?:es|son|vale|suman))\s+)?{_OF.format('a', 'b', 'c')}(?:\s*(?P<s>\+|-|−|m[aá]s|menos|y)\s*{_OF.format('d', 'e', 'f')})?", t, re.IGNORECASE)
    if not m or m["a"] and not m["s"]:                       # «3/4 de 60», sola, ya se lee
        return None

    def one(share: str | None, word: str | None, n: str) -> str:
        if not share:
            share = next(v for k, v in _PART.items() if re.fullmatch(k, word or "", re.IGNORECASE))
        return f"({share})*{n.replace(',', '.')}"
    first = one(m["a"], m["b"], m["c"])
    return first if not m["s"] else f"{first} {'-' if m['s'].lower() in ('-', '−', 'menos') else '+'} {one(m['d'], m['e'], m['f'])}"


def _right_triangle(t: str) -> str | None:
    """«La hipotenusa mide 13 y un cateto 5. ¿Cuánto mide el otro?»: con hipotenusa, el triángulo es rectángulo aunque no se diga."""
    if re.search(r"tri[aá]ngulo", t, re.IGNORECASE):
        return None
    n = r"(\d+(?:[.,]\d+)?)(?: ?(cm|dm|mm|km|m)\b)?"
    if m := re.fullmatch(rf"(?:si )?la hipotenusa (?:mide|es|vale) {n},? (?:y|e) (?:un|uno de los|el) catetos? (?:mide |es |vale )?{n}[.,;]? ?¿?(?:cu[aá]nto (?:mide|vale)|halla|calcula) (?:el )?(?:otro|otro cateto|cateto que falta)", t, re.IGNORECASE):
        return f"triángulo rectángulo de hipotenusa {m[1]} {m[2] or ''} y cateto {m[3]} {m[4] or ''}, halla el otro cateto"
    if m := re.fullmatch(rf"(?:si )?los catetos (?:miden|son|valen) {n} (?:y|e) {n}[.,;]? ?¿?(?:cu[aá]nto (?:mide|vale)|halla|calcula) la hipotenusa", t, re.IGNORECASE):
        return f"triángulo rectángulo de catetos {m[1]} {m[2] or ''} y {m[3]} {m[4] or ''}, halla la hipotenusa"
    return None


def _share_of_a_class(t: str) -> str | None:
    """«En una clase de 30 alumnos, 18 son chicas. ¿Qué porcentaje son chicos?»: la parte que se pide, o lo que falta hasta el total."""
    pair = {"chicas": "chicos", "ni[nñ]as": "ni[nñ]os", "mujeres": "hombres", "alumnas": "alumnos"}
    m = re.fullmatch(r"(?:en|de) (?:una clase|un grupo|un curso|una empresa|un equipo|un total)?(?: ?(?:de|con) )?(?P<n>\d+) (?:alumnos|estudiantes|personas|empleados|trabajadores|jugadores|ni[nñ]os),? (?:hay )?(?P<k>\d+) (?:son )?(?P<w>[a-zñ]+)[.,;]? ¿?qu[eé] (?:porcentaje|tanto por ciento)(?: del total)? (?:son|hay de|representan)(?: las| los)? (?P<q>[a-zñ]+)", t, re.IGNORECASE)
    if not m or int(m["k"]) > int(m["n"]):
        return None
    if m["w"] == m["q"]:
        return f"¿Qué porcentaje son {m['k']} de {m['n']}?"
    if any({bool(re.fullmatch(a, m["w"])), bool(re.fullmatch(b, m["q"]))} == {True} or re.fullmatch(b, m["w"]) and re.fullmatch(a, m["q"]) for a, b in pair.items()):
        return f"¿Qué porcentaje son {int(m['n']) - int(m['k'])} de {m['n']}?"
    return None


def same_thing(raw: str) -> str:
    """La frase dicha de la otra manera, o «» si no es ninguna de estas."""
    t = re.sub(r"\s+", " ", raw).strip(" .?¿")
    if out := _parts_added(t) or _right_triangle(t) or _share_of_a_class(t):
        return out
    if m := re.fullmatch(r"(?:(?:comprueba|averigua|di|mira) si )?(?:el n[uú]mero )?(\d+) es (?:un n[uú]mero )?primo(?: o (?:no|compuesto))?|es primo el n[uú]mero (\d+)", t, re.IGNORECASE):
        return out if (out := f"¿es {m[1] or m[2]} primo?") != raw else ""
    for pattern, build in _SAME:
        if (m := re.match(pattern, t, re.IGNORECASE)) and (out := build(m)):
            return out if out != t else ""
    return ""


__all__ = ["same_thing"]
