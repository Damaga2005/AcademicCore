# SPDX-License-Identifier: MIT
"""Con qué palabras se cuentan en los exámenes las situaciones de ``formulas_de_problemas_de_examen``, y el salto entre dos niveles de energía.

Mismas reglas que ``physics_phrases_topics``: «#» es la cantidad que se está colocando y «@» cualquier otra.
"""

from __future__ import annotations

import re

from academic_core.application import physics_detect as D
from academic_core.domain.circuits.physics.formulas_por_tema import temas

_NUMBERS = (("un", 1), ("dos", 2), ("tres", 3), ("cuatro", 4), ("cinco", 5), ("seis", 6), ("siete", 7), ("ocho", 8), ("nueve", 9), ("diez", 10))
_YEARS = tuple((rf"\b{w} anos?\b", "t", 31557600.0 * n, f"{w} años") for w, n in _NUMBERS)
_HERE = r"(?:sobre su vertical|en la vertical|justo encima|encima de)"

EXAM: tuple[tuple[str, str, dict], ...] = (
    ("campo_que_crece", r"\bexponente\b.*\bcoeficiente\b|\bcoeficiente\b.*\bexponente\b", {
        "cues": {"k": r"coeficiente #", "n": r"exponente #", "t": r"#", "N": r"#", "r": r"radio[^@#]{0,10}#|#[^@#]{0,4}de radio", "l": r"(?:lado|cuadrad\w)[^@#]{0,14}#|#[^@#]{0,10}de lado", "S": r"#", "R": r"#", "B": r"$^", "F": r"$^", "e": r"$^", "I": r"$^"},
        "asks": {"F": r"\bflujo", "e": r"\bfem\b|electromotriz", "I": r"(?:corriente|intensidad)(?: electrica)?(?: de corriente)? inducida|(?:que|la) (?:corriente|intensidad)", "B": r"que campo|valor del campo"},
        "given": ((r"^(?!.*\d+ (?:espiras|vueltas)).*\bespira\b", "N", 1.0, "una sola espira"),), "never": r"\bgira|\brota|°|solenoide|varilla|\brail|constante e igual"}),
    ("luz_que_no_sale", r"(?=.*(?:piscina|estanque|agua|liquido|lago|fondo))(?=.*(?:opac|disco|circul|flotador|corcho))(?=.*(?:\bluz\b|foco|fuente|bombilla|vea|lampara))", {
        "cues": {"h": r"profund[^@#]{0,20}#|#[^@#]{0,14}(?:de profundidad|bajo|por debajo)|a # de la superficie", "lam1": r"# en el (?:agua|liquido)|(?:agua|liquido)[^@#]{0,40}longitud de onda[^@#]{0,10}#", "lam2": r"# en el (?:exterior|aire|vacio)", "n1": r"(?:agua|liquido|indice)[^@#]{0,30}#", "n2": r"(?:n_?aire|del aire|\baire)[^@#]{0,14}#", "R": r"radio[^@#]{0,20}#", "L": r"$^"},
        "asks": {"R": r"radio|que tamano|(?:que|el) diametro", "L": r"angulo limite", "n1": r"indice de refraccion del? (?:agua|liquido)(?! ?(?:es|=|,)? ?\d)", "h": r"a que profundidad"}, "told": ("lam1", "lam2", "n1"),
        "given": ((r"^(?!.*n_?aire)", "n2", 1.0, "fuera está el aire (índice 1)"), (r"^(?!.*longitud de onda)(?=.*\bagua\b|.*piscina|.*estanque|.*lago)(?!.*indice)", "n1", 1.33, "el índice del agua (1,33)")), "never": r"presion|espira|lente|espejo|profundidad aparente|diametro (?:de|es)"}),
    ("energia_de_una_muestra", r"(?=.*(?:desintegra|radiactiv|semidesintegracion))(?=.*(?:particula|desintegracion)\b.{0,60}energia)(?=.*(?:muestra|cantidad))", {
        "cues": {"m": r"(?:muestra|cantidad)[^@#]{0,40}#|#[^@#]{0,6}de (?:muestra|\w+)|\bde # durante", "Mm": r"(?:masa (?:atomica|molar)|\bm_?\w{0,2} ?=)[^@#]{0,30}#", "T": r"(?:semidesintegracion|semivida)[^#]{0,90}#", "t": r"(?:durante|en|al cabo de) #", "E1": r"(?:cada|una) (?:particula|desintegracion)[^@#]{0,60}#", "E": r"$^", "N0": r"$^", "Nd": r"$^", "k": r"$^"},
        "asks": {"E": r"(?:que|la|cuanta) energia(?! (?:de|cinetica de) (?:la|cada|una) particula)", "Nd": r"cuantas (?:desintegraciones|particulas)|numero de (?:desintegraciones|particulas)"}, "given": _YEARS, "never": r"dosis|gray|sievert|potencia|calor|fision|\bsol\b"}),
    ("impurezas_radiactivas", r"(?=.*(?:relacion|proporcion|fraccion|por cada atomo|respecto a))(?=.*%)(?=.*(?:semidesintegracion|semivida))(?=.*atomos)", {
        "cues": {"Ns": r"contiene[^@#]{0,10}#|# (?:atomos|nucleos) de", "x0": r"(?:cantidad|contiene|inicial\w*|origen)[^@#]{0,60}#[^@#]{0,8}(?:de atomos|de)", "x": r"(?:relacion|queda|ahora|obten\w+|mide\w*)[^@#]{0,24}#", "T": r"#", "N": r"$^", "k": r"$^", "A": r"$^", "t": r"$^"},
        "asks": {"A": r"\bactividad", "t": r"\bedad|(?:que|cuanto) tiempo|antiguedad", "N": r"cuantos (?:nucleos|atomos)"}, "never": r"carbono|\bgramos\b|\bmg\b"}),
    ("sonido_en_vertical_y_oblicuo", rf"(?=.*{_HERE})(?=.*(?:sonido|sonora|\bdb\b|decibel))", {
        "cues": {"f": r"#", "lam": r"#", "v": r"#", "t": r"#", "h": r"(?:profundidad|altura)[^@#]{0,14}#|#[^@#]{0,8}de (?:profundidad|altura)", "D": r"(?:situad[oa]|separad[oa]|distancia|esta)[^@#]{0,14}(?:a |de )#(?= del? (?!profundidad|altura))", "I1": r"#", "b1": r"#", "P": r"potencia[^@#]{0,14}#", "d": r"$^", "I2": r"$^", "b2": r"$^"},
        "asks": {"P": r"(?:la|que|su) potencia", "b2": r"nivel[^.;]{0,60}(?:segundo|otro|barco b|punto b|\bb\b)", "I2": r"intensidad(?! sonora)[^.;]{0,40}(?:segundo|otro|barco b|\bb\b)", "h": r"(?:que|la) (?:profundidad|altura)"}, "never": r"\beco\b|doppler|refleja"}),
    ("espira_dentro_de_solenoide", r"(?=.*solenoide)(?=.*(?:interior|dentro)[^.]*\bespira\b|.*\bespira\b[^.]*(?:interior|dentro))(?=.*(?:electromotriz|\bfem\b|flujo))", {
        "cues": {"N": r"#", "L": r"(?:solenoide|longitud)[^@#]{0,24}#", "R": r"(?:espiras|solenoide|bobina|vueltas)\b[^@#]{0,14}(?:radio[^@#]{0,6}#|#[^@#]{0,3}de radio)", "r": r"\bespira\b[^@#]{0,20}(?:radio[^@#]{0,6}#|#[^@#]{0,3}de radio)", "I": r"#", "B": r"#", "F": r"flujo[^@#]{0,50}#", "t": r"#", "f": r"$^", "e": r"$^"},
        "asks": {"e": r"electromotriz|\bfem\b", "I": r"(?:la|que) (?:intensidad|corriente)(?: de corriente)? que circula por el solenoide\b(?! se)", "B": r"(?:el|que) campo magnetico", "f": r"flujo[^.;]{0,40}espira (?:interior|de dentro)"}, "never": r"gira|°|sen\(|cos\(|autoinduc|se duplica|a la mitad"}),
    ("alejarse_del_sonido", r"(?=.*(?:decibel|\bdb\b))(?=.*(?:alejar|alejamos|alejo|aleja\b|retirar|dejar de oir|dejemos de oir))(?=.*(?:potencia|\d ?[µμm]?w\b))", {
        "cues": {"P": r"#", "b1": r"(?:detecta|mide|percib|nivel|oye|oimos)[^@#]{0,40}#", "b2": r"(?:hasta|baje|sea|reduzca)[^@#]{0,20}#", "r1": r"$^", "r2": r"$^", "D": r"$^", "I1": r"$^", "I2": r"$^"},
        "asks": {"D": r"(?:distancia|cuanto|cuantos metros)[^.;|]{0,30}(?:alej|retir)", "r1": r"a que distancia (?:esta|estamos|nos encontramos)"}, "given": ((r"dej\w+ de oir|no se oiga|umbral de audicion", "b2", 0.0, "se deja de oír: 0 dB"),), "never": r"\bfuentes\b|altavoces|numero minimo"}),
    ("planetas_de_dos_estrellas", r"(?=.*(?:exoplaneta|(?:otra|una) estrella))(?=.*(?:tierra|jupiter|sol))(?=.*veces (?:menor|mayor))(?=.*orbita)", {
        "cues": {"T1": r"(?:periodo|tarda)[^#]{0,30}(?:jupiter|tierra|saturno|marte)[^@#]{0,14}#", "T2": r"exoplaneta[^@#]{0,14}#", "p": r"masa # veces mayor", "q": r"(?:orbita|radio)[^@#]{0,20}# veces menor", "M1": r"masa del sol[^@#]{0,14}#", "m1": r"masa de (?:jupiter|la tierra|saturno|marte)[^@#]{0,14}#", "r1": r"radio (?:de la orbita )?de (?:jupiter|la tierra)[^@#]{0,20}#", "M2": r"$^", "r2": r"$^", "v2": r"$^", "E2": r"$^", "m2": r"$^"},
        "asks": {"M2": r"masa de la estrella", "E2": r"energia mecanica", "v2": r"velocidad (?:orbital )?(?:de|con)", "r2": r"radio de (?:la|su) orbita"}, "given": ((r"^(?!.*masa del sol)", "M1", 1.989e30, "la masa del Sol"),), "never": r"elipti|perihelio|satelite"}),
    ("dos_lentes_iguales", r"(?=.*dos lentes)(?=.*(?:cada una|iguales|identicas))(?=.*focal)", {
        "cues": {"f": r"focal[^@#]{0,20}#", "L": r"separad\w*[^@#]{0,14}#", "y": r"objeto[^@#]{0,20}#|#[^@#]{0,8}de alto", "s1": r"(?:situad\w*|colocad\w*)[^@#]{0,14}#|#[^@#]{0,20}(?:izquierda|delante|primera|sistema)", "i1": r"$^", "s2": r"$^", "i2": r"$^", "y1": r"$^", "y2": r"$^", "M": r"$^"},
        "asks": {"y2": r"tamano de la imagen|altura de la imagen", "i2": r"posicion de la imagen|donde se forma", "M": r"\baumento"}, "never": r"divergente|dibujo|trazado de rayos"}),
    ("dos_masas_gravitacion", r"(?=.*(?:dos (?:particulas|masas)|m_?[₁1] ?=))(?=.*(?:gravitatori|fuerza sobre ella|fuerza.{0,20}cero))(?=.*separad)", {
        "cues": {"m1": r"m_?[₁1] ?= ?#|primera masa[^@#]{0,14}#", "m2": r"m_?[₂2] ?= ?#|y m_?[₂2] ?= ?#", "r1": r"(?:vacio )?separad\w* #", "r2": r"(?:aumentar.{0,60}a|cuando estas estan separad\w*) #", "U1": r"$^", "U2": r"$^", "W": r"$^", "x1": r"$^", "x2": r"$^"},
        "asks": {"U1": r"energia potencial gravitatoria", "W": r"trabajo realizado por la fuerza gravitatoria", "x1": r"donde habria que situar|fuerza sobre ella.{0,40}cero"}, "never": r"orbita|planeta|satelite|campo electrico|carga"}),
)

_NUM = r"\d+(?:[.,]\d+)?(?:\s?·\s?10(?:\^\(?[-−]?\d+\)?|[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+))?"
_POWERS = str.maketrans("²³⁴⁵", "2345")
#: «B = 3t² (B en teslas y t en segundos)»
_GROWS = re.compile(rf"\bB\s?(?:\(t\)\s?)?=\s?(?P<k>{_NUM})\s?[·*]?\s?t(?P<n>[²³⁴⁵]|\^[2-9])?(?![\w/^²³]|\s?[-−+·*])\s?(?:\(?(?P<u>[mµμ]?T)\b\)?)?")


def grown(text: str) -> str:
    """La misma frase con el campo que crece dicho con palabras, para que cada número tenga su sitio."""
    def said(m: re.Match) -> str:
        k = D.amounts(m["k"] + (" " + m["u"] if m["u"] else " T"))
        if len(k) != 1:
            return m[0]
        size = k[0].value * {"m": 1e-3, "µ": 1e-6, "μ": 1e-6}.get((m["u"] or "T")[:-1], 1.0)
        return f"va con un coeficiente {size:.12g} y con un exponente {(m['n'] or '1').lstrip('^').translate(_POWERS)} ".replace(".", ",")

    if len(_GROWS.findall(text)) != 1 or re.search(r"\bB\b[^.;]{0,30}\b(?:en|expresado en) (?:mT|militeslas|gauss|G)\b|\bt en (?:ms|min)", text):
        return text
    return re.sub(r"\(\s?B (?:expresado )?en (?:teslas|T) y (?:el tiempo )?t en (?:segundos|s)\s?\)|,? (?:con|donde) B en (?:teslas|T) y t en (?:segundos|s)\b", " ", _GROWS.sub(said, text))


# -- niveles de energía
_ORDINALS = {"fundamental": 1, "primer": 1, "primero": 1, "segundo": 2, "tercer": 3, "tercero": 3, "cuarto": 4, "quinto": 5}
_ORD = "|".join(_ORDINALS)
_EV = rf"([-−]?\s?{_NUM})\s?eV"


def _level(word: str) -> int:
    return int(word) if word.isdigit() else _ORDINALS[word]


def _ev(text: str) -> float:
    got = D.amounts(re.sub(r"[-−]\s?", "", text, count=1) + " eV")
    return (-1.0 if re.match(r"\s*[-−]", text) else 1.0) * got[0].value


def levels(text: str) -> D.Reading | None:
    """«El segundo y el tercer nivel están a 2,07 eV y 2,76 eV del primero… transición 1 → 3»; «E₁ = −13,6 eV y E₂ = −3,4 eV»."""
    from academic_core.application.physics_phrases import _amounts, _question

    said = re.sub(r"\s+", " ", D.fold(text.translate(str.maketrans("₁₂₃₄₅", "12345")).replace("→", " → ").replace("->", " → ")))
    if not re.search(r"\bnivel(?:es)?\b", said) or re.search(r"nivel(?:es)? de intensidad|sonor|decibel|colision|temperatura|constante de rydberg", said):
        return None
    where: dict[int, float] = {}
    for m in re.finditer(rf"\be_?(\d) ?= ?{_EV.lower()}", said):
        where[int(m[1])] = _ev(m[2])
    if m := re.search(rf"\b({_ORD}) (?:nivel )?y (?:el )?({_ORD}) nivel(?:es)?\b[^.\d]{{0,60}}? {_EV.lower()} y (?:a )?{_EV.lower()}", said):
        if not re.search(r"(?:con respecto|respecto|por encima|sobre|desde|del) (?:al? |del? )?(?:el )?(?:primer|primero|nivel fundamental|estado fundamental|fundamental)\b", said):
            return None
        where |= {1: 0.0, _level(m[1]): _ev(m[3]), _level(m[2]): _ev(m[4])}
    asked = _question(said)
    order = re.search(r"\b(?:halle|calcul\w*|determin\w*|obten\w*|hall\w+)\b.*|¿.*", said)
    jumps = [(_level(a), _level(b)) for a, b in re.findall(rf"\b(?:transicion|salto|pasa|pasar)[^.\d]{{0,30}}?(?:del? (?:nivel )?)?\b(\d|{_ORD}) (?:nivel )?(?:→|al?|hasta el) (?:nivel )?(\d|{_ORD})\b", order[0] if order else said)]
    if len(where) < 2 or len(set(jumps)) != 1 or not set(jumps[0]) <= set(where) or jumps[0][0] == jumps[0][1]:
        return None
    asks = {k: m.start() for k, how in (("lam", r"longitud de onda"), ("f", r"frecuencia"), ("E", r"energia (?:del|de cada|de un) foton|que energia"), ("P", r"\bpotencia")) if (m := re.search(how, asked))}
    if not asks or re.search(r"cuantos fotones|numero de fotones|velocidad|masa|momento", asked):
        return None
    letters = {v.letra: v for v in temas()["salto_entre_niveles"].letras}
    low, high = sorted((where[i] for i in jumps[0]))
    entry: dict[str, object] = {"tema": "salto_entre_niveles", **{v.clave: None for v in letters.values()}, letters["Ea"].clave: low, letters["Eb"].clave: high}
    names = {where[i]: i for i in jumps[0]}
    show = lambda e: ("−" if e < 0 else "") + f"{abs(e):.10g}".replace(".", ",") + " eV"  # noqa: E731
    taken = [D.Taken(letters[k].clave, letters[k].nombre, f"nivel {names[e]}: {show(e)}", e, True) for k, e in (("Ea", low), ("Eb", high))]
    rates = [float(D.amounts(m[1])[0].value) for m in re.finditer(rf"({_NUM}) fotones ?(?:/ ?s|por segundo|s⁻¹|cada segundo)", said)]
    if len(rates) == 1:
        entry[letters["n"].clave] = rates[0]
        taken.append(D.Taken(letters["n"].clave, letters["n"].nombre, re.search(rf"({_NUM}) fotones", said)[1] + " fotones/s", rates[0], True))
    if "P" in asks and len(rates) != 1:
        return None
    used = len(re.findall(_EV.lower(), said)) + len(rates)
    if len([a for a in _amounts(text) if a.unit in ("eV", "nm", "m", "Hz", "W", "J")]) > used:
        return None                                         # hay algo más que no se ha colocado
    entry["pide"] = ",".join(letters[k].clave for k in sorted(asks, key=asks.__getitem__))
    return D.Reading("despeje_de_formulas", "salto_entre_niveles", "fotón de un salto entre dos niveles", entry, tuple(taken), (), ())


__all__ = ["EXAM", "grown", "levels"]
