# SPDX-License-Identifier: MIT
"""Geometría con nombres, como en un examen: «sea t la recta paralela a s que pasa por C(1, 0, 0). Halla la distancia entre s y t»."""

from __future__ import annotations

import re
import unicodedata

from academic_core.application.math_phrases_base import Guess

_NAME = r"(?:[A-Z][0-9]?'?|[r-tlm][0-9]?'?|[αβγδσπρτΠ][0-9]?'?)"
_NUM = r"\s*[-−+]?\s*\d+(?:[./]\d+)?\s*"
_THREE = rf"\({_NUM}[,;]{_NUM}[,;]{_NUM}\)"
_DROP = r"(?:los |las |el |la |del |al |un |una )?(?:puntos? |rectas? |planos? |vertices? )?(?:de ecuacion(?:es)? )?"


def _fold(t: str) -> str:
    """Sin acentos, pero con sus mayúsculas: A es un punto y «a», una preposición."""
    out = "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", out).replace("’", "'").replace("′", "'").replace("−", "-")).strip()


def _two(t: str, joints: str = r",? (?:y|e|con)(?: por)? "):
    """Todas las maneras de partir «A y el punto medio de B y C» en dos."""
    for m in re.finditer(joints, t):
        yield t[:m.start()], t[m.end():]


def _pair(t: str, known: set[str], joints: str = r",? (?:y|e|con)(?: por)? ") -> tuple[str, str] | None:
    return next(((a, b) for x, y in _two(t, joints) if (a := _thing(x, known)) and (b := _thing(y, known))), None)


def _thing(t: str, known: set[str]) -> str | None:  # noqa: C901 - una forma de nombrarlo por rama
    """«el punto de α más cercano a C» → proyeccion(C, α). None si no se entiende entero."""
    t = t.strip(" ,.")
    if (m := re.fullmatch(rf"{_DROP}({_NAME})", t)) and m[1] in known:
        return m[1]
    if m := re.fullmatch(r"(?:el |la |del |al |una? )?(?:punto )?(?:proyeccion(?: ortogonal)?|pie de la perpendicular) (?:de |del )(.+)", t):
        two = _pair(m[1], known, r" (?:sobre|en|a) ")
        return f"proyeccion({two[0]}, {two[1]})" if two else None
    if m := re.fullmatch(r"(?:el |del |al |un )?(?:punto )?simetrico (?:de |del )(.+)", t):
        two = _pair(m[1], known, r" (?:respecto|con respecto) (?:a |de |del |al )")
        return f"simetrico({two[0]}, {two[1]})" if two else None
    if m := re.fullmatch(r"(?:el |del |al |un )?punto medio (?:de(?:l segmento(?: de extremos| que une| de)?)?|entre)\s+(.+)", t):
        two = (ends[1], ends[2]) if (ends := re.fullmatch(r"([A-Z]'?)([A-Z]'?)", m[1])) and {ends[1], ends[2]} <= known else _pair(m[1], known)
        return f"medio({two[0]}, {two[1]})" if two else None
    if m := re.fullmatch(r"(?:el |la |del |al |una? )?(?:punto (?:de corte|de interseccion|comun|interseccion)|recta (?:de )?(?:interseccion|corte)|corte|interseccion)(?: de| entre) (.+)", t):
        two = _pair(m[1], known)
        return f"corte({two[0]}, {two[1]})" if two else None
    if m := re.fullmatch(r"(?:el |del |al )?punto de(?:l)? (.+?) (?:que esta )?mas (?:cercano|proximo|cerca) (?:a |al |de |del )(.+)", t):
        where, who = _thing(m[1], known), _thing(m[2], known)
        return f"proyeccion({who}, {where})" if where and who else None
    if m := re.fullmatch(r"(?:la |una |de la |a la )?recta (?:que )?(?:pasa(?:ndo)? por|une|contiene a|determinada por) (.+)", t):
        two = _pair(m[1], known)
        if two:
            return f"recta({two[0]}, {two[1]})"
    if m := re.fullmatch(r"(?:el |un |del |al )?plano (?:que )?(?:pasa(?:ndo)? por|contiene a|contiene|determinado por|formado por) (.+)", t):
        three = [_thing(x, known) for x in re.split(r"\s*,\s*(?:y )?|\s+(?:y|e)\s+", m[1])]
        if len(three) == 3 and all(three):
            return f"plano({', '.join(three)})"
        two = _pair(m[1], known, r",? (?:y|e) (?:pasa por |contiene a |a |al )?(?=.)")
        if two:
            return f"plano({two[0]}, {two[1]})"
    for form in (r"(?:el |la |un |una |del |al )?(?P<w>recta|plano) (?:que (?:es )?)?(?P<k>paralel|perpendicular)[oa]? (?:a |al )(?P<o>.+?),? (?:que |y )?(?:pasa(?:ndo)? por|contiene a|por) (?P<p>.+)",
                 r"(?:el |la |un |una |del |al )?(?P<w>recta|plano) (?:que )?(?:pasa(?:ndo)? por|por|contiene a) (?P<p>.+?),? (?:y )?(?:(?:es|sea) )?(?P<k>paralel|perpendicular)[oa]? (?:a |al )(?P<o>.+)"):
        if m := re.fullmatch(form, t):
            p, o = _thing(m["p"], known), _thing(m["o"], known)
            return f"{m['w']}_{m['k']}{('a' if m['w'] == 'recta' else 'o') if m['k'] == 'paralel' else ''}({p}, {o})" if p and o else None
    return None


def _question(t: str, known: set[str]) -> str | None:
    t = re.sub(r"^[¿\s]*(?:se pide:?|(?:hall|calcul|determin|encuentr|obten|obteng|escrib)\w*|cual es|cuanto (?:vale|mide)|di)\s+", "", t.strip(" .?¿"))
    if m := re.fullmatch(r"(?:la )?distancia (?:entre|de|del|desde) (.+)", t):
        two = _pair(m[1], known, r",? (?:y|e|a|al|hasta) ")
        return f"distancia({two[0]}, {two[1]})" if two else None
    if m := re.fullmatch(r"(?:el )?(?:coseno del )?angulo (?:que forman?|entre|formado por|de) (.+)", t):
        two = _pair(m[1], known)
        return f"angulo({two[0]}, {two[1]})" if two else None
    if m := re.fullmatch(r"(?:la )?posicion relativa (?:de|entre) (.+)", t):
        two = _pair(m[1], known)
        return f"posicion({two[0]}, {two[1]})" if two else None
    if m := re.fullmatch(r"(?:el )?(area|volumen) del (?:triangulo|tetraedro)(?: de vertices| que forman| formado por)?\s+(.+)", t):
        names = re.findall(r"[A-Z][0-9]?'?", m[2])
        return f"{m[1]}({', '.join(names)})" if set(names) <= known and len(names) == (3 if m[1] == "area" else 4) and not re.sub(r"[A-Z][0-9]?'?|[,\s]|\by\b", "", m[2]) else None
    return _thing(re.sub(r"^(?:(?:la|las|una) )?ecuacion(?:es)?(?: general| parametricas| continua)? de(?= )\s*|^(?:la )?ecuacion del\s+", "", t), known)


def _cube(t: str) -> list[Guess]:
    """«Un cubo con una cara en el plano x + y = 1 y un vértice en P(1, 2, 1). Halla su volumen»."""
    point = re.search(_THREE, t)
    plane = re.search(r"\bplano (?:\w+\s*[:≡]\s*|de ecuacion )?([^.,;=]*[xyz][^.,;=]*=\s*[-\d][\d./]*?)(?=[.,;]?(?:\s|$))", t)
    if not point or not plane or len(re.findall(_THREE, t)) != 1:
        return []
    rest = (t[:plane.start(1)] + " " + t[plane.end(1):]).replace(point[0], " ").lower()
    left = re.sub(r"\b(?:se|consideran?|el|la|los|las|un|una|y|de|del|en|con|su|dicho|punto|plano|ecuacion|traza|tiene|dibuja|cubo|cara|vertice|determin\w+|hall\w+|calcul\w+|longitud|lado|arista|volumen|otro|p|que|es|cuyo|cuya|sea|esta|apoyada)\b|[.,;¿?:]", "", rest)
    if left.strip() or not re.search(r"\bcara\b.*\bplano\b|\bplano\b.*\bcara\b", rest) or not re.search(r"\b(?:lado|arista|volumen|otro vertice)\b", rest):
        return []
    return [Guess("geometria", {"calculo": "cubo", "P": [c.strip() for c in re.split(r"[,;]", point[0][1:-1])], "plano": plane[1].strip()}, "Un cubo apoyado en un plano, con un vértice conocido")]


def _right_triangle(t: str) -> list[Guess]:
    """«Halla una recta r3 tal que las intersecciones de r1, r2 y r3 formen un triángulo rectángulo, cuya hipotenusa esté en r2 y mida √2»."""
    line = rf"({_NAME})\s*[≡:]\s*(?:\(\s*x\s*,\s*y\s*,\s*z\s*\)\s*=\s*)?(\([^()]*(?:\([^()]*\)[^()]*)*\))"
    lines = re.findall(line, t)
    if len(lines) != 2:
        return []
    head, *rest = re.split(r"(?<=[.,)R])\s*(?:se pide:?\s*)?(?=(?:hall|calcul|determin|encuentr)\w+ una recta)", t, maxsplit=1, flags=re.IGNORECASE)
    if not rest:
        return []
    head = re.sub(r"\b(?:[Ss]ean?|las|los|rectas?|y|t|s|R|R\.)\b|[∈ℝ.,\s]", "", re.sub(line, "", head))
    m = re.fullmatch(rf"\w+ una recta ({_NAME}) (?:tal|de forma|de modo|de manera) que las intersecciones de ({_NAME}) ?, ({_NAME}) y ({_NAME}) formen un triangulo rectangulo ?,? cuya hipotenusa (?:este contenida|este) en ({_NAME}) y (?:tenga longitud|mida) (.+?)\.?", rest[0])
    if head or not m:
        return []
    third, *three, hyp, long = m.groups()
    named = dict(lines)
    if set(three) != {third, *named} or hyp not in named or len(named) != 2:
        return []
    leg = next(n for n in named if n != hyp)
    return [Guess("geometria", {"calculo": "triangulo_rectangulo", "cateto": named[leg], "hipotenusa": named[hyp], "longitud_hipotenusa": re.sub(r"√\s*\(?(\d+)\)?", r"sqrt(\1)", long)}, "La recta que cierra el triángulo")]


def named_objects(text: str) -> list[Guess]:
    t = _fold(text)
    if "triangulo rectangulo" in t and "hipotenusa" in t:
        return _right_triangle(t)
    if re.search(r"\bcubo\b", t):
        return _cube(t)
    if not re.search(rf"\b(?:[Ss]ean?|[Dd]ad[oa]s?) |(?<![\w']){_NAME}\s*(?:≡|:)|[αβπσ]", t) or "[" in t:
        return []
    objects: list[str] = []
    known: set[str] = set()

    def keep(name: str, what: str) -> bool:
        if name in known:
            return False
        objects.append(f"{name} = {what}")
        known.add(name)
        return True

    for m in list(re.finditer(rf"\b([A-Z][0-9]?'?)\s*=?\s*({_THREE})", t)):
        if not keep(m[1], re.sub(r"\s+", "", m[2]).replace(";", ",").replace(",", ", ")):
            return []
    t = re.sub(rf"\b([A-Z][0-9]?'?)\s*=?\s*{_THREE}", r"\1", t)
    pieces = [p for p in re.split(r"(?<!\d)[.;?]\s*|(?<=\d)[.;?]\s+(?=\D)|,?\s+(?:y )?(?=[Ss]ean? )|,\s+(?=(?:hall|calcul|determin)\w+ )|\n", t) if p and p.strip(" ,.¿?")]
    asked = []
    for piece in pieces:
        p = re.sub(r"^(?:[Ss]ean?|[Dd]ad[oa]s?|[Cc]onsider\w+|[Ss]e consideran?|y|,)\s+", "", piece.strip(" ,"))
        began = p != piece.strip(" ,")
        if m := re.fullmatch(rf"({_NAME}) (?:es )?((?:el|la) .+)", p):
            what = _thing(m[2], known)
            planes = re.fullmatch(r"la recta (?:dada por la |de |que es la )?interseccion de (?:los planos )?([^=]+=[^=]+?)\s*(?:,|y)\s*([^=]+=[^=]+)", m[2])
            if not keep(m[1], what or f"{planes[1]}, {planes[2]}") if what or planes else True:
                return []
            continue
        marks = list(re.finditer(rf"(?:^|[\s,])({_NAME})\s*(?:≡|:|=(?=[^=]*=))\s*", p))
        if marks:
            head = p[:marks[0].start()]
            if re.sub(rf"{_DROP}|(?<![\w'])(?:{'|'.join(known) or '-'})(?![\w'])" + r"|\b(?:y|e|de|ecuacion(?:es)?|los|las)\b|[,\s]", "", head + " "):
                return []
            for i, m in enumerate(marks):
                what = p[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(p)]
                what = re.sub(rf"(?:\s*(?:,|\by\b)\s*(?:(?:el |los )?puntos? )?(?:{'|'.join(known) or '-'})(?![\w'(]))+\s*$", "", what)
                what = re.sub(r"[\s,]*(?:\by\b)?[\s,]*(?:\b(?:el plano|la recta|el punto)\b)?[\s,]*$", "", what)
                if not keep(m[1], what):
                    return []
            continue
        if not re.sub(_DROP + rf"|(?<![\w']){_NAME}(?![\w'])|\by\b|[,\s]", "", p + " "):
            continue                                        # «los puntos A, B y C», ya leídos
        if began and not re.match(r"[¿\s]*(?:hall|calcul|determin)", p):
            return []
        asked.append(p)
    if not objects or len(asked) != 1:
        return []
    q = re.sub(r"^[HCDEO](?=\w+[ea] )", lambda m: m[0].lower(), asked[0])
    wanted = _question(q[:1].lower() + q[1:], known)
    if wanted is None or wanted in known:
        return []
    return [Guess("geometria", {"calculo": "cadena", "objetos": objects, "pide": wanted}, "Se construye cada cosa con las que ya tienen nombre")]


__all__ = ["named_objects"]
