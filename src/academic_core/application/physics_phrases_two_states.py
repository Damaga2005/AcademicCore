# SPDX-License-Identifier: MIT
"""Con qué palabras se cuentan los problemas en los que algo se mide dos veces o se ve en dos sitios.

La misma fuente de sonido oída de cerca y de lejos, una muestra radiactiva medida en dos momentos, una lente con el objeto en dos sitios,
una órbita con su punto más cercano y el más lejano, y la luz que pasa de un medio a una lámina y de ella a otro.
Mismas reglas que ``physics_phrases_topics``: «#» es la cantidad que se está colocando y «@» cualquier otra.
"""

from __future__ import annotations

_SOURCES = r"(?:altavoces|maquinas|violines|perros|motos|personas|motores|instrumentos|aviones|coches|trompetas|cantantes|fuentes|explosiones|sirenas|alumnos|musicos)"
_CLOSER = r"(?:mas cercan[oa]|mas proxim[oa]|perigeo|perihelio|periapsis)"
_FARTHER = r"(?:mas (?:lejan[oa]|alejad[oa])|apogeo|afelio|apoapsis)"
_EARTH = r"^(?!.*(?:marte|luna|jupiter|\bsol\b|venus|saturno|cometa))(?=.*(?:tierra|terrestre|satelite))"
#: «que el nivel baje a la mitad»: es el nivel, en decibelios, no la intensidad
_TIMES = ((r"\bdoble\b", 2.0, "el doble de nivel"), (r"(?:la |una )mitad", 0.5, "la mitad de nivel"), (r"(?:la |una )?(?:cuarta parte)", 0.25, "la cuarta parte de nivel"), (r"(?:la |una )?tercera parte", 1 / 3, "la tercera parte de nivel"))
_GLASS = r"(?:lamina|placa|vidrio|cristal)"
_LAST = tuple((rf"(?:por encima|al otro lado|sal\w+|hacia)[^.]{{0,60}}\b{w}\b|\b{w}\b[^.]{{0,40}}(?:al otro lado|por encima)", "n3", n, say) for w, n, say in (("aire", 1.0, "al otro lado está el aire (índice 1)"), ("agua", 1.33, "al otro lado está el agua (índice 1,33)")))

TWO_STATES: tuple[tuple[str, str, dict], ...] = (
    ("sonidos_iguales", r"(?:decibel|\bdb\b).*(?:decibel|\bdb\b|que nivel|a que distancia|la distancia a la que|numero (?:minimo|maximo))", {
        "cues": {"b": r"(?:sobrepas\w*|supera\w*|limite|maximo)[^@#]{0,30}#|(?:enter[oa]|conjunto|a la vez|juntos|simultanea\w*)[^@#]{0,80}#|(?:se reduzca|baje|disminuya|sea|se oiga)[^@#]{0,24}#", "b1": r"#", "N": r"#",
                 "r": r"(?:casa|vivienda|vecin\w*|poblacion|pueblo|oyente)[^@#]{0,20}mas (?:cercan[oa]|proxim[oa])[^@#]{0,90}#|(?:que|cual|cuant[oa]s)[^@#]{0,70}\ba (?:una distancia de )?#|(?:ahora|se aleja|nos alejamos)[^@#]{0,30}#", "r1": r"#", "P1": r"$^", "I": r"$^", "I1": r"$^", "q": r"$^", "x": r"$^"},
        "asks": {"N": rf"(?:numero (?:maximo |minimo )?de|cuant[oa]s) {_SOURCES}", "r": r"a que distancia|que distancia|la distancia a la que|radio de la (?:semi)?circunferencia", "P1": r"potencia[^.|]{0,30}(?:cada (?:un[oa]|cantante)|de (?:la|una) (?:sola )?(?:fuente|explosion))", "b": r"que nivel|cuantos (?:decibel|db)|(?:el|su) nivel (?:de intensidad|sonoro)"},
        "given": ((rf"^(?!.*(?:\d+|dos|tres|cuatro|varias|varios|todos los|todas las|cada un[oa] de l[oa]s|identic\w+|iguales) ?{_SOURCES})(?!.*(?:identic|iguales|cada un[oa]))", "N", 1.0, "una sola fuente"),
                  *((rf"(?:nivel|intensidad sonora)[^.?]{{0,80}}{w}|{w}[^.?]{{0,30}}nivel", "x", x, say) for w, x, say in _TIMES), (r"mismo punto|mismo sitio|misma distancia|sin mover", "q", 1.0, "en el mismo sitio")),
        "never": r"dos (?:altavoces|fuentes) (?:distint|difer)|\bdb/|atenua|absor|reflej|umbral de dolor"}),
    ("sonido", r"(?:superficie|area|microfono|timpano).{0,160}potencia[^.?]{0,40}(?:detect|recib|recog|lleg|capt)|potencia (?:que )?[^.?]{0,40}(?:detect|recib|recog|lleg|capt)[^.?]{0,120}(?:microfono|timpano|superficie|area)", {
        "cues": {"S": r"(?:superficie|area|seccion)[^@#]{0,20}#|#[^@#]{0,8}(?:de superficie|de area)", "Pr": r"$^", "N": r"$^", "P1": r"$^", "P": r"#", "r": r"#", "b": r"#", "I": r"#"},
        "asks": {"Pr": r"potencia[^.?]{0,40}(?:detect|recib|recog|lleg|capt)"}}),
    ("actividad_dos_medidas", r"(?:actividad|\d ?[kmg]?bq\b).*(?:lecturas|medidas?|horas|\bh\b|dias|minutos)", {
        "cues": {"t1": r"^(?!.*(?:al cabo de|y a l[oa]s [@#]|despues|tras)).*#.?", "t2": r"#.?", "A1": r"#.?", "A2": r"#.?", "T": r"$^", "k": r"$^", "A0": r"$^", "N0": r"$^", "m0": r"$^", "Mm": r"(?:masa (?:atomica|molar)|peso atomico)[^@#]{0,30}#|#.{0,4}/mol"},
        "asks": {"T": r"periodo|semivida", "A0": r"actividad (?:inicial|al principio|original)|actividad[^.]{0,40}(?:se (?:creo|preparo)|instante inicial)", "m0": r"(?:que|la|cual es la) (?:masa|cantidad)(?! (?:atomica|molar))", "k": r"constante (?:de desintegracion|radiactiva)", "N0": r"numero de (?:nucleos|atomos)"},
        "given": ((r"al cabo de|y a l[oa]s \d|despues|tras \d", "t1", 0.0, "se cuenta desde la primera medida"),), "never": r"carbono|(?:semidesintegracion|semivida)[^.@#]{0,14}(?:es|de) (?:de )?\d"}),
    ("lente_dos_posiciones", r"\blente\b.*(?:situacion b|a continuacion|despues|luego|ahora|nueva posicion|segund[oa])", {
        "cues": {"y1": r"imagen[^@#]{0,70}(?:altura|tamano|mide|alto) (?:de )?#", "i1": r"imagen[^@#]{0,40} a #", "s1": r"\ba (?:una distancia de )?#[^@#]{0,34}(?:de|ante) (?:una|la) lente", "s2": r"(?:hasta|ahora|aleja|acerca|coloca|situa|mueve)[^@#]{0,40} a #|hasta #|\ba (?:una distancia de )?#[^@#]{0,34}de la lente", "y": r"objeto (?:luminoso |vertical )?de #|#[^@#]{0,8}de (?:altura|alto)", "f": r"focal[^@#]{0,14}#", "P": r"#", "M1": r"$^", "M2": r"$^", "i2": r"$^", "y2": r"$^"},
        "asks": {"f": r"(?:que|la|su) distancia focal|la focal", "P": r"potencia", "M2": r"aumento", "i2": r"(?:posicion|donde|a que distancia)[^.]{0,40}imagen", "y2": r"tamano de la (?:nueva |segunda )?imagen"},
        "turns": ((r"^(?:(?!situacion a\b|a continuacion|despues|luego|ahora).)*imagen[^.]{0,40}(?:invertida|\breal\b)", "y1"),), "never": r"dos lentes|segunda lente|otra lente|espejo|microscopio|telescopio|divergente"}),
    ("orbita_eliptica", rf"eliptic|{_CLOSER}.{{0,300}}(?:orbita|satelite|cometa|planeta)|(?:orbita|satelite|cometa|planeta).{{0,300}}{_CLOSER}", {
        "cues": {"hp": rf"{_CLOSER}[^@#]{{0,60}}#[^@#]{{0,12}}(?:de|sobre) la superficie|{_CLOSER}[^@#]{{0,30}}(?:altura|altitud)[^@#]{{0,20}}#|{_CLOSER}[^@#]{{0,40}}# de (?:altura|altitud)", "ha": rf"{_FARTHER}[^@#]{{0,60}}#[^@#]{{0,12}}(?:de|sobre) la superficie|{_FARTHER}[^@#]{{0,30}}(?:altura|altitud)[^@#]{{0,20}}#|{_FARTHER}[^@#]{{0,40}}# de (?:altura|altitud)",
                 "rp": rf"{_CLOSER}[^@#]{{0,60}}#|\ba #[^@#]{{0,12}}(?:del sol|de la tierra|de la estrella|del centro)[^@#.]{{0,20}}{_CLOSER}|#[^@#.]{{0,14}}perihelio", "ra": rf"{_FARTHER}[^@#]{{0,60}}#|#[^@#.]{{0,14}}afelio", "vp": rf"{_CLOSER}[^#]{{0,120}}#|#[^@#]{{0,30}}{_CLOSER}", "va": rf"{_FARTHER}[^#]{{0,120}}#|#[^@#]{{0,30}}{_FARTHER}", "T": r"periodo[^@#]{0,14}#|cada #", "a": r"semieje[^@#]{0,14}#", "m": r"(?:satelite|sonda|nave|cometa)[^@#]{0,30}#",
                 "M": r"masa (?:de la|del|de)[^@#]{0,24}#", "R": r"radio (?:de la|del|de|terrestre)[^@#]{0,24}#", "L": r"momento angular[^@#]{0,14}#", "Em": r"energia[^@#]{0,14}#", "W": r"$^", "rhos": r"#", "rs": r"(?:tiene un (?:diametro|radio)|su (?:radio|diametro))[^@#]{0,14}#"}, "told": ("rhos", "rs"),
        "asks": {"Em": r"energia(?! (?:cinetica|potencial))", "L": r"momento angular", "ra": rf"maxima distancia|distancia maxima|(?:distancia|separacion)[^.|]{{0,30}}{_FARTHER}", "va": rf"velocidad[^.|]{{0,40}}(?:dicho punto|ese punto|{_FARTHER})", "vp": rf"velocidad[^.|]{{0,40}}{_CLOSER}", "rp": rf"minima distancia|distancia minima|distancia[^.|]{{0,30}}{_CLOSER}", "W": rf"trabajo[^.|]{{0,80}}{_FARTHER}[^.|]{{0,14}}{_CLOSER}|trabajo[^.|]{{0,50}}(?:gravedad|gravitatori[ao])", "T": r"(?:que|el|su) periodo|cuanto tarda", "a": r"semieje"},
        "given": ((_EARTH, "M", 5.9722e24, "la masa de la Tierra"), (_EARTH, "R", 6.371e6, "el radio de la Tierra"), (r"(?:alrededor del|respecto al|del) sol\b", "M", 1.989e30, "la masa del Sol")), "never": rf"electron|atomo|transfer|circular|trabajo[^.]{{0,90}}{_CLOSER} (?:al|hasta) (?:el )?(?:punto )?{_FARTHER}"}),
    ("lamina", r"(?:lamina|placa)\b.*indice|indice.*(?:lamina|placa)\b", {
        "cues": {"n2": rf"{_GLASS}[^.@#]{{0,60}}(?:indice[^@#]{{0,34}}|\bn ?=? ?|\()#|#[^@#]{{0,8}}(?:de|para) (?:el |la )?{_GLASS}", "n1": r"(?:agua|liquido|aceite|aire|medio)(?:(?!lamina|placa|vidrio|cristal)[^.@#]){0,40}(?:indice[^@#]{0,34}|\bn ?=? ?|\()#", "n3": r"$^", "f": r"#", "lam0": r"#", "i": r"(?:incidencia|incide|formando)[^@#]{0,40}#", "r": r"$^", "x": r"(?:distancia horizontal|desplaz\w*|separad\w*)[^@#]{0,16}#", "d": r"(?:espesor|grosor)[^@#]{0,14}#|#[^@#]{0,8}de (?:espesor|grosor)", "iL": r"$^", "lam1": r"$^", "lam2": r"$^", "v2": r"$^", "t": r"$^"},
        "asks": {"lam1": r"longitud(?:es)? de onda[^.|]{0,50}(?:agua|aceite|liquido|primer medio)", "lam2": rf"longitud(?:es)? de onda[^.|]{{0,60}}{_GLASS}", "d": r"(?:el|que) (?:espesor|grosor)", "t": r"tiempo|cuanto tarda", "r": r"angulo de refraccion|angulo[^.|]{0,30}dentro", "x": r"distancia horizontal|desplazamiento", "v2": r"velocidad",
                 "iL": r"angulo[^.|]{0,40}(?:minimo|limite|critico)|a partir de que angulo"},
        "given": (*_LAST, (r"desde el aire|del aire|en el aire", "n1", 1.0, "viene del aire (índice 1)")), "never": r"dos (?:laminas|placas)|interferenc|pelicula|condensador|lente|prisma"}),
)

__all__ = ["TWO_STATES"]
