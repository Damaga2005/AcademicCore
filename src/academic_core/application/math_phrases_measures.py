# SPDX-License-Identifier: MIT
"""Problemas de medidas y de dos números: «rectángulo de perímetro 20 y área máxima», «la suma es 10 y el producto 21».

Cada figura tiene sus letras y lo que valen su área, su perímetro… Con un dato y algo que tiene que ser máximo o mínimo sale un problema de
optimización; con dos datos, un sistema. Si queda un número sin usar, una medida que no es de la figura o unidades mezcladas, no se propone nada.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.application.math_catalog import plain
from academic_core.application.math_phrases_base import Guess, body, letters

_V = r"\d+(?:[.,]\d+)?(?:\s*(?:pi|π))?"
_UNIT = re.compile(r"(?<=\d|i|π)\s*(?P<u>km|hm|dm|cm|mm|m|metros|centimetros|decimetros|milimetros|kilometros|unidades)(?:\s*(?:cuadrad[oa]s|cubic[oa]s)|\^?[23²³])?(?![a-z0-9])")
_BASE = {"metros": "m", "centimetros": "cm", "decimetros": "dm", "milimetros": "mm", "kilometros": "km", "unidades": ""}
_MAX = r"(?:maxim[oa]s?|maxim(?:ice|iza|izar|icen)|mayor(?! que)|mas grande|lo mas grande|lo mayor)"
_MIN = r"(?:minim[oa]s?|minim(?:ice|iza|izar|icen)|menor(?! que)|menos|mas pequen[oa])"


@dataclass(frozen=True)
class Figure:
    names: dict[str, str]
    is_worth: dict[str, str]                                  # «area» → «x*y»
    tied: tuple[str, ...] = ()                                # lo que se cumple siempre
    symmetric: bool = False


_RECTANGLE = Figure({"x": "Base", "y": "Altura"}, {"area": "x*y", "superficie": "x*y", "perimetro": "2*x + 2*y", "diagonal": "sqrt(x^2 + y^2)"}, symmetric=True)
_NUMBERS = Figure({"x": "Un número", "y": "El otro"}, {"suma de sus cuadrados": "x^2 + y^2", "suma de los cuadrados": "x^2 + y^2", "suma de sus inversos": "1/x + 1/y", "suma": "x + y", "producto": "x*y", "diferencia": "x - y"}, symmetric=True)
_OPEN_BOX = Figure({"x": "Lado de la base", "y": "Altura"}, {"volumen": "x^2*y", "superficie": "x^2 + 4*x*y", "area": "x^2 + 4*x*y", "material": "x^2 + 4*x*y"})
_BOX = Figure({"x": "Lado de la base", "y": "Altura"}, {"volumen": "x^2*y", "superficie": "2*x^2 + 4*x*y", "area": "2*x^2 + 4*x*y", "material": "2*x^2 + 4*x*y"})
_CAN = Figure({"r": "Radio", "h": "Altura"}, {"volumen": "pi*r^2*h", "superficie": "2*pi*r^2 + 2*pi*r*h", "area": "2*pi*r^2 + 2*pi*r*h", "material": "2*pi*r^2 + 2*pi*r*h"})
_CUP = Figure({"r": "Radio", "h": "Altura"}, {"volumen": "pi*r^2*h", "superficie": "pi*r^2 + 2*pi*r*h", "area": "pi*r^2 + 2*pi*r*h", "material": "pi*r^2 + 2*pi*r*h"})
_RIGHT = Figure({"x": "Un cateto", "y": "El otro cateto"}, {"area": "x*y/2", "hipotenusa": "sqrt(x^2 + y^2)", "perimetro": "x + y + sqrt(x^2 + y^2)", "suma de sus catetos": "x + y", "suma de los catetos": "x + y"}, symmetric=True)
_WALL = Figure({"x": "Cada lado perpendicular", "y": "Lado paralelo"}, {"area": "x*y", "superficie": "x*y", "valla": "2*x + y", "alambre": "2*x + y", "alambrada": "2*x + y", "malla": "2*x + y"})
_FIELD = Figure({"x": "Un lado", "y": "El otro lado"}, {"area": "x*y", "superficie": "x*y", "valla": "2*x + 2*y", "alambre": "2*x + 2*y", "alambrada": "2*x + 2*y", "malla": "2*x + 2*y", "perimetro": "2*x + 2*y"}, symmetric=True)

_NOTHING = re.compile(
    r"\b(?:a|al|el|la|los|las|un|una|unos|unas|de|del|y|e|o|que|con|cuy[oa]s?|su|sus|es|sea|sean|son|tiene|tienen|tenga|tengan|vale|mide|miden|se|quiere|quieren|queremos|desea|dispone|disponemos|disponen|"
    r"halla\w*|calcul\w*|encuentr\w*|encontrar|determin\w*|averigu\w*|di|cual|cuales|cuanto|dimension(?:es)?|medidas?|lados?|base|altura|rectangul[oa]s?|rectangular(?:es)?|numeros?|positivos|dos|descomp\w+|sumandos|partes|en|"
    r"forma|figura|entre|todos|todas|tal|tales|para|debe|deben|tener|ser|posible|lo|mas|modo|manera|caja|cajas|deposito|cilindro|cilindric[oa]s?|lata|bote|vaso|sin|tapa|tapadera|abiert[oa]s?|por|arriba|cerrad[oa]s?|cuadrad[ao]s?|"
    r"triangulo|construir|fabricar|hacer|cercar|vallar|campo|terreno|parcela|finca|jardin|huerto|granjero|agricultor|rio|muro|pared|junto|limita|lado|necesita|necesario|gast\w+|us\w+|utili\w+|emple\w+|cuando|como|queda|total|dicho|dichos|producto|suma|"
    r"longitud|radio|numero|cantidad|si|hacen?|hagan?|cumplen?|optim\w+|mayor|menor|valores|ese|esos|esta|este|recta|recto)\b")


def _tidy(t: str) -> tuple[str, str] | None:
    """(el texto sin unidades, la unidad); None si hay más de una."""
    units = {_BASE.get(m["u"], m["u"]) for m in _UNIT.finditer(t)}
    return None if len(units) > 1 else (_UNIT.sub("", t), units.pop() if units else "")


def _figure(t: str) -> Figure | None:
    square, lidless = re.search(r"\bbase cuadrada\b", t), re.search(r"\b(?:sin tapa(?:dera)?|abiert[oa])\b", t)
    if re.search(r"\b(?:valla|vallar|cercar|alambre|alambrada|malla)\b", t):
        if re.search(r"\b(?:dividid|parcelas|separad|dos (?:zonas|partes))\w*", t):
            return None
        return _WALL if re.search(r"\b(?:rio|muro|pared|acantilado|carretera)\b", t) else _FIELD
    if re.search(r"\b(?:caja|deposito|prisma|ortoedro|envase)\b", t):
        return (_OPEN_BOX if lidless else _BOX) if square else None
    if re.search(r"\b(?:cilindr\w+|lata|bote)\b", t):
        return _CUP if lidless else _CAN
    if re.search(r"\btriangulos? rectangulos?\b", t):
        return _RIGHT
    if re.search(r"\brectangulos?\b|\brectangular\b", t):
        return _RECTANGLE
    if re.search(r"\b(?:dos|2) (?:numeros|sumandos)\b|\bdos partes\b", t):
        return _NUMBERS
    return None


def _measures(g: dict) -> list[Guess]:
    said = re.sub(r"\s+", " ", plain(g["all"]).replace("¿", " ").replace("?", " "))
    if not re.search(r"\b(?:area|superficie|volumen)\b", said):      # «un campo de 100 m²»: los m² ya dicen que es el área
        said = re.sub(r"\b(?:de |con )(\d+(?:[.,]\d+)? ?(?:m|cm|km|dm))(?:²|2| ?\^2| cuadrados)(?![\w])", r"de area \1", said)
    tidy = _tidy(said)
    if tidy is None:
        return []
    t, unit = tidy
    figure = _figure(t)
    if figure is None:
        return []
    ring = re.search(rf"\binscrit\w+ en (?:una |un )?(?:circunferencia|circulo) (?:de|con|cuyo) (?P<w>radio|diametro) (?:es |mide )?(?P<v>{_V})", t)
    tied = list(figure.tied)
    if ring:
        if figure is not _RECTANGLE:
            return []
        side = ring["v"].replace(",", ".")
        tied.append(f"x^2 + y^2 = {f'(2*({side}))^2' if ring['w'] == 'radio' else f'({side})^2'}")
        t = t[:ring.start()] + " " + t[ring.end():]
    elif "inscrit" in t:
        return []
    if figure is _NUMBERS:
        t = re.sub(rf"\b(?:numeros|sumandos)(?: positivos)? (?:que )?(?:sum(?:an|en)|de suma) (?={_V})", " su suma es ", t)
        t = re.sub(rf"\bdescomp\w+ (?:el numero |el )?({_V}) en (?:dos|2) (?:sumandos|partes)", r" dos numeros, su suma es \1 ", t)
    words = "|".join(re.escape(w) for w in sorted(figure.is_worth, key=len, reverse=True))
    t = re.sub(rf"\b({words}) (?:del|de (?:un|una|el|la|los|dos|2)) (rectangulo|numeros|caja|deposito|cilindro|bote|lata|triangulo rectangulo)\b", r"\2 \1", t)      # «la suma de dos números es 10»
    given, goal = {}, None
    for word in sorted(figure.is_worth, key=len, reverse=True):
        named = re.escape(word)
        if m := re.search(rf"(?P<v>{_V}) (?:de )?{named}\b(?! {_MAX}| {_MIN})|\b{named}\b(?: total| del? rectangulo| de la caja| de la base)? ?(?:de|es|sea|=|vale|mide|tiene que ser|debe ser|es de|sea de|igual a|,)* ?(?P<w>{_V})", t):
            given[figure.is_worth[word]] = (word, (m["v"] or m["w"]).replace(",", "."))
        elif m := re.search(rf"\b(?P<max>{_MAX})(?: (?:el|la|su))? {named}\b|\b(?P<min>{_MIN})(?: (?:el|la|su))? (?:cantidad de |de )?{named}\b|\b{named}\b(?: total| del? rectangulo)?(?: (?:sea|es|tiene que ser|debe ser|resulte|lo|la|el|posible))* (?:(?P<max2>{_MAX})|(?P<min2>{_MIN}))\b", t):
            if goal:
                return []
            goal = (word, "máximo" if m["max"] or m["max2"] else "mínimo")
        else:
            continue
        t = t[:m.start()] + " " + t[m.end():]
    data = [f"{expr} = {value}" for expr, (_w, value) in given.items()] + tied
    left = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", _NOTHING.sub(" ", t))).strip()
    if re.search(r"\d", t) or left or re.search(rf"\b(?:{_MAX}|{_MIN})\b", t):
        return []
    what = f", en {unit}" if unit else ""
    if goal and len(data) == 1:
        entry = {"calculo": "optimiza", "expr": figure.is_worth[goal[0]], "sujeto": data[0], "busca": goal[1], "nombres": figure.names, "mide": _label(*goal)}
        return [Guess("multivar", entry, f"Lo que hace {goal[1] if _the(goal[0]).startswith('el ') else goal[1][:-1] + 'a'} {_the(goal[0])}: se deja con una letra y se deriva{what}")]
    if not goal and len(data) == 2:
        a, b = figure.names
        return [Guess("resolver", {"ecuaciones": "; ".join(data)}, f"Dos datos y dos cantidades ({a}: {figure.names[a].lower()}, {b}: {figure.names[b].lower()}{what})")]
    return []


def _label(word: str, which: str) -> str:
    name = {"area": "área", "perimetro": "perímetro"}.get(word, word)
    return f"{name[0].upper()}{name[1:]} {which if word in ('perimetro', 'producto', 'volumen', 'material') else which[:-1] + 'a'}"


def _the(word: str) -> str:
    return {"area": "el área", "perimetro": "el perímetro", "producto": "el producto", "volumen": "el volumen", "material": "el material"}.get(word, f"la {word}")


def _sheet(g: dict) -> list[Guess]:
    """La caja que sale de cortar cuadrados en las esquinas de una hoja."""
    tidy = _tidy(plain(g["all"]))
    if tidy is None:
        return []
    t, unit = tidy
    n = [v.replace(",", ".") for v in re.findall(r"\d+(?:[.,]\d+)?", t)]
    square = re.search(r"\b(?:cuadrad[ao] de|lado)\b[^.]*?\d|\d+(?:[.,]\d+)? ?de lado\b", t) and len(n) == 1
    if not re.search(r"\b(?:volumen|capacidad)\b", t) or not re.search(_MAX, t) or re.search(_MIN, t) or not (square or len(n) == 2):
        return []
    a, b = (n * 2)[:2]
    if a == b:
        entry = {"calculo": "optimiza", "expr": "x*y^2", "sujeto": f"2*x + y = {a}", "nombres": {"x": "Lado que se corta", "y": "Lado de la base"}}
    else:
        entry = {"calculo": "optimiza", "expr": "x*y*z", "sujeto": f"2*x + y = {a}; 2*x + z = {b}", "nombres": {"x": "Lado que se corta", "y": "Largo de la base", "z": "Ancho de la base"}}
    return [Guess("multivar", entry | {"busca": "máximo", "mide": "Volumen máximo"}, "La caja de más volumen: se deja con una letra y se deriva" + (f", en {unit}" if unit else ""))]


def _nearest(g: dict) -> list[Guess]:
    f, a, b = body(g["f"]), body(g.get("a") or "0"), body(g.get("b") or "0")
    far = plain(g["w"]).startswith(("lej", "mas lej", "alej", "mas alej"))
    entry = {"calculo": "optimiza", "expr": f"sqrt((x - ({a}))^2 + (y - ({b}))^2)", "sujeto": f"y = {f}", "busca": "máximo" if far else "mínimo", "positivas": False, "nombres": {"x": "x", "y": "y"}, "mide": "Distancia máxima" if far else "Distancia mínima"}
    return [Guess("multivar", entry, "El punto de la curva que está más cerca: se hace mínima la distancia")]


def _inscribed(g: dict) -> list[Guess]:
    """Un rectángulo con dos lados en los ejes y un vértice en la curva, o apoyado en el eje x bajo una curva simétrica."""
    t = plain(g["all"])
    if not re.search(_MAX, t) or re.search(_MIN, t):
        return []
    f = re.sub(r"^\s*(?:y|f\(x\))\s*=", "", g["f"]).strip(" .") if "=" not in re.sub(r"^\s*(?:y|f\(x\))\s*=", "", g["f"]) else ""
    line = g["f"].strip(" .") if not f else f"y = {body(f)}"
    if line.count("=") != 1 or set(letters(re.sub(r"\bf\(x\)", "y", line))) - {"x", "y"}:
        return []
    if g.get("base"):
        from academic_core.domain.circuits.mathlab import mvexpr_parser
        from academic_core.domain.circuits.mathlab.mvexpr_evaluacion_especiales import valor_real

        try:                                                  # bajo la curva y apoyado en el eje: solo si es simétrica
            e = mvexpr_parser.parse(mvexpr_parser.normaliza_entrada(line.split("=")[1]))
            pairs = [(valor_real(e, {"x": v}), valor_real(e, {"x": -v})) for v in (0.31, 0.77, 1.13)]
        except (ValueError, ZeroDivisionError):
            return []
        if any(a is None or b is None or abs(a - b) > 1e-9 for a, b in pairs):
            return []
        entry = {"calculo": "optimiza", "expr": "2*x*y", "sujeto": line, "busca": "máximo", "nombres": {"x": "Media base", "y": "Altura"}, "mide": "Área máxima"}
        return [Guess("multivar", entry, "El mayor rectángulo que cabe bajo la curva: por simetría, la base es 2x")]
    entry = {"calculo": "optimiza", "expr": "x*y", "sujeto": line, "busca": "máximo", "nombres": {"x": "Base", "y": "Altura"}, "mide": "Área máxima"}
    return [Guess("multivar", entry, "El mayor rectángulo con un vértice en el origen y el opuesto en la curva")]


_N = r"-?\d+(?:[.,/]\d+)?"
_BIG = r"(?:(?:halla|calcula|encuentra|determina)\s+)?(?:las dimensiones del |el |un |la )?(?:area maxima (?:de |del )(?:un |el )?)?(?:mayor )?rectangulo(?: de (?:mayor |maxima )?area(?: maxima| mayor)?)?"
_ON = r"(?:la )?(?:recta |curva |parabola |grafica (?:de )?|funcion )*(?:de ecuacion )?(?P<f>[^=]*?(?:=[^=]+?)?)"
RULES = (
    (rf"(?P<all>{_BIG},?\s+(?:que tiene |que tenga |con )?(?:un )?vertice en el origen(?: de coordenadas)?,?\s*(?:(?:y )?(?:con )?dos (?:de sus )?lados (?:sobre|en|apoyados en) los (?:semi)?ejes(?: positivos| de coordenadas)?,?\s*)?(?:y |con )?(?:el (?:vertice )?opuesto|el otro)\s+(?:en|sobre)\s+{_ON})", _inscribed),
    (rf"(?P<all>{_BIG}\s+(?:inscrito |que cabe |que se puede inscribir )?(?:bajo|debajo de|entre)\s+{_ON}?,?\s+(?P<base>(?:y |con |que tiene )?(?:la |su )?(?:base |y |un lado |apoyado |sobre |en )*(?:en |sobre )?el eje (?:de )?(?:x|ox|abscisas|las x)))", _inscribed),
    (r"(?P<all>.*\b(?:cort|recort|quit)\w*\b.*\b(?:esquinas?|vertices?)\b.*)", _sheet),
    (rf"(?:halla |calcula |encuentra |determina |cual es )?(?:el |los )?puntos? (?:de|en) (?:la )?(?:curva|parabola|grafica|recta|hiperbola|funcion)(?: de)?(?: la funcion)? (?:y|f\(x\))\s*=\s*(?P<f>[^=]+?),? (?:que (?:esta|este|estan) )?(?P<w>mas (?:cercanos?|cerca|proximos?)|a (?:menor|minima) distancia) (?:al? |del? )(?:(?:punto )?(?:[a-z]\s*=?\s*)?\(\s*(?P<a>{_N})\s*[,;]\s*(?P<b>{_N})\s*\)|origen(?: de coordenadas)?)", _nearest),
    (r"(?P<all>.*\b(?:rectangul[oa]s?|rectangular|numeros|sumandos|partes|caja|deposito|cilindr\w+|lata|bote|vallar?|cercar|alambr\w+)\b.*)", _measures),
)

__all__ = ["RULES"]
