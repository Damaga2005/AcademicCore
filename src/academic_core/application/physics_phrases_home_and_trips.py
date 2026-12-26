# SPDX-License-Identifier: MIT
"""Con qué palabras se cuentan los temas de ``formulas_de_casa_y_viajes``. Mismas reglas que ``physics_phrases_topics``."""

from __future__ import annotations

_G = (r"^(?!.*(?:\bluna\b|\bmarte\b))", "g", 9.8, "la gravedad en la Tierra")

_GT = (r"^(?!.*gravedad[^.?]{0,30}\d)", "gT", 9.8, "la gravedad en la Tierra")
#: «el doble de masa que la Tierra y la mitad de radio»
_TIMES = tuple(row for word, x, say in (("doble", 2.0, "el doble"), ("triple", 3.0, "el triple"), ("cuadruple", 4.0, "cuatro veces"), ("mitad", 0.5, "la mitad"), ("cuarta parte", 0.25, "la cuarta parte"), ("mism[oa]", 1.0, "igual"))
               for row in ((rf"\b{word} (?:de )?(?:la )?masa\b|\bmasa (?:es |que es )?(?:de |el |la )*{word}\b", "a", x, f"{say} que la de la Tierra"),
                           (rf"\b{word} (?:de |del )?(?:el )?radio\b|\bradio (?:es |que es )?(?:de |el |la )*{word}\b", "b", x, f"{say} que el de la Tierra")))

HOME_AND_TRIPS: tuple[tuple[str, str, dict], ...] = (
    ("ir_y_volver", r"(?=.*\bvuelve)(?=.*velocidad media)", {
        "cues": {"d": r"#", "v1": r"^(?!.*vuelve.*#).*#", "v2": r"vuelve[^@#]{0,24}#", "t": r"$^", "vm": r"$^", "t1": r"$^", "t2": r"$^"}, "asks": {"vm": r"velocidad media", "t": r"tiempo total|cuanto (?:tiempo )?tarda"},
        "never": r"desplazamiento|para(?:do|da)? \d|descans|minutos|vectorial|en tardar"}),
    ("encuentro", r"(?=.*\b(?:dos|uno)\b)(?=.*(?:separad|distan\b|distantes|distancia))(?=.*(?:se cruzan|se encuentran|se encontraran|se cruzaran))", {
        "cues": {"d": r"#", "v1": r"\b(?:a|de) #(?= y (?:a )?@)|(?:uno|el primero|primera)[^@#]{0,14}#", "v2": r"@ y (?:a |el otro a |otro a |la otra a )?#|(?:el otro|el segundo|la otra)[^@#]{0,14}#", "x": r"$^", "t": r"$^"},
        "asks": {"t": r"cuando|cuanto (?:tiempo )?(?:tarda|tardaran)|que tiempo", "x": r"donde|a que distancia"},
        "never": r"mismo sentido|misma direccion|aceler|reposo|mas tarde|despues|antes|carga|proton|electron|minutos|sale(?:n)? a las|sentidos? contrari|uno hacia (?:el )?otro|al encuentro"}),
    ("gasolina", r"(?=.*\blitros)(?=.*(?:cada|a los|/|por) ?@? ?100 ?k(?:m|ilometros))(?=.*\b(?:coche|moto|furgoneta|camion|autobus|gasolina|gasoil))", {
        "cues": {"c": r"#(?=[^@#]{0,12}(?:cada|a los|/|por))", "d": r"(?:en|recorr\w*|viaje de|hacer|para) (?:unos )?#", "p": r"(?:cuesta|vale|precio|a) (?:el litro )?(?:a )?#|#.{0,12}(?:el |por |/ ?)litro", "V": r"(?:deposito|tiene|quedan|con)[^@#]{0,14}#", "C": r"$^"},
        "asks": {"V": r"cuantos litros|cuanta gasolina|cuanto (?:gasta|consume|gastara)(?!.{0,20}(?:dinero|euros))", "C": r"cuanto cuesta|cuanto dinero|cuantos euros", "d": r"cuantos kilometros|que distancia|cuanto puede recorrer"},
        "defines": {}, "apart": r"(?:cada|a los|por) #", "never": r"ahorr|otro coche|energia|\bj/|poder calorifico|rendimiento|velocidad"}),
    ("aire_de_una_habitacion", r"(?=.*(?:habitacion|aula|clase|salon|sala|dormitorio))(?=.*\baire\b)(?=.*(?:pesa|masa|peso))", {
        "cues": {"a": r"^[^@#]*#", "b": r"^[^@#]*@[^@#]*#", "h": r"^[^@#]*@[^@#]*@[^@#]*#", "V": r"#", "rho": r"#", "m": r"$^", "P": r"$^"},
        "asks": {"m": r"(?:que|la) masa|cuantos kilos|cuanto pesa", "P": r"(?:que|el) peso|cuanto pesa"}, "given": ((r"^(?!.*densidad)", "rho", 1.2, "la densidad del aire a 20 °C (unos 1,2 kg/m³)"), _G), "never": r"presion|temperatura|humedad|calent|°"}),
    ("calorias", r"\b(?:cuantos julios|cuantas (?:kilo)?calorias|cuantas kcal|cuantos kj|pasa\b.*\b(?:julios|calorias|kcal)|convierte\b.*\b(?:julios|calorias|kcal))\b(?!.*(?:°|masa|kg|calent|litro))", {
        "cues": {"K": r"^(?!.*(?:cuantas|a|en) (?:kilo)?(?:calorias|kcal)\b(?! (?:a|en)\b)).*#", "E": r"^(?=.*(?:cuantas|a|en) (?:kilo)?(?:calorias|kcal)\b(?! (?:a|en)\b)).*#", "W": r"$^"}, "asks": {"E": r"(?:cuantos|a|en) (?:kilo)?(?:julios|kj)\b", "K": r"(?:cuantas|a|en) (?:kilocalorias|calorias|kcal)"}, "never": r"\bquem|velocidad|potencia|tiempo|minutos|horas"}),
    ("central_hidroelectrica", r"(?=.*(?:hidroelectrica|turbina|presa|central))(?=.*(?:m³/s|m\^?3/s|litros por segundo|l/s|metros cubicos por segundo))(?=.*\bpotencia)", {
        "cues": {"q": r"#", "h": r"#", "eta": r"rendimiento[^@#]{0,14}#|#[^@#]{0,6}de rendimiento", "Pa": r"$^", "P": r"$^", "rho": r"$^"}, "told": ("rho",),
        "asks": {"Pa": r"potencia(?! electrica)"}, "given": ((r"agua|hidroelectrica|turbina|presa", "rho", 1000.0, "la densidad del agua"), _G), "never": r"viento|vapor|nuclear|presion|velocidad|bomba|rendimiento"}),
    ("central_hidroelectrica", r"(?=.*(?:hidroelectrica|turbina|presa|central))(?=.*(?:m³/s|m\^?3/s|litros por segundo|l/s|metros cubicos por segundo))(?=.*\bpotencia)(?=.*rendimiento)", {
        "cues": {"q": r"#", "h": r"#", "eta": r"rendimiento[^@#]{0,14}#|#[^@#]{0,6}de rendimiento", "Pa": r"$^", "P": r"$^", "rho": r"$^"}, "told": ("rho",),
        "asks": {"P": r"potencia"}, "given": ((r"agua|hidroelectrica|turbina|presa", "rho", 1000.0, "la densidad del agua"), _G), "never": r"viento|vapor|nuclear|presion|velocidad|bomba"}),
    ("dos_cuerdas", r"(?=.*(?:cuelga|colgad|suspendid|sujet))(?=.*(?<!\d)45 ?(?:°|grados))(?=.*\bdos (?:cuerdas|cables|hilos))(?=.*\btension)", {
        "cues": {"m": r"#", "P": r"\bpesa #|peso de #", "al": r"#", "be": r"$^", "T": r"$^"}, "asks": {"T": r"\btension"}, "given": (_G,), "never": r"horizontal.*vertical|vertical.*horizontal|\by (?:a |de )?@? ?\d+ ?(?:°|grados)|distint|entre (?:si|ellas|las dos)|carga|campo|gira|°[^.]{0,20}°"}),
    ("dos_cuerdas", r"(?=.*(?:cuelga|colgad|suspendid|sujet))(?=.*\bdos (?:cuerdas|cables|hilos))(?=.*\btension)", {
        "cues": {"m": r"#", "P": r"\bpesa #|peso de #", "al": r"^(?!.*vertical)(?=.*(?:horizontal|techo)).*#", "be": r"^(?=.*vertical).*#", "T": r"$^"}, "asks": {"T": r"\btension"}, "given": (_G,), "never": r"horizontal.*vertical|vertical.*horizontal|\by (?:a |de )?@? ?\d+ ?(?:°|grados)|distint|entre (?:si|ellas|las dos)|carga|campo|gira|°[^.]{0,20}°"}),
    ("atravesar_y_frenar", r"(?=.*\b(?:bala|proyectil|flecha)\b)(?=.*(?:atraviesa|penetra|se incrusta|se clava))(?=.*(?:fuerza|resistencia))", {
        "cues": {"m": r"#", "v0": r"(?:de|desde|a) #", "v": r"(?:a|hasta) #(?!.*(?:contra|sobre))|sale[^@#]{0,14}#", "d": r"#", "W": r"$^", "F": r"$^", "a": r"$^", "t": r"$^"}, "order": ("v", "v0"),
        "asks": {"F": r"(?:que|la|cual es la) (?:fuerza|resistencia)", "W": r"energia"}, "given": ((r"se incrusta|se clava|penetra", "v", 0.0, "se queda dentro"),), "never": r"bloque de|muelle|pendulo|altura|electr|campo|quedan? (?:juntos|unidos)"}),
    ("iman_de_corriente", r"(?=.*\bbobina|.*autoinduc)(?=.*\benergia)(?=.*\d ?m?h\b)", {
        "cues": {"L": r"#", "I": r"#", "E": r"#", "F": r"$^"}, "asks": {"E": r"energia", "I": r"que (?:corriente|intensidad)", "L": r"autoinduccion(?! (?:de|es) ?\d)"}, "never": r"condensador|resistencia|alterna|hz\b|espiras|varia|\bkwh|horas|baja|pasa de"}),
    ("ascensor", r"(?=.*(?:cuelga|colgad|suspendid)\w* (?:del techo|de una cuerda|de un (?:hilo|cable)|de la cuerda))(?=.*\btension)", {
        "cues": {"m": r"#", "a": r"$^", "T": r"$^"}, "asks": {"T": r"\btension"}, "given": (_G, (r"", "a", 0.0, "está quieto")), "never": r"dos |acelera|sube|baja|gira|oscila|pendulo|angulo|°|campo|carga|vuelta|suelta|agua|liquido|polea|\bpesa \d|\d ?n\b"}),
    ("circular", r"(?=.*\b(?:una|la|cada) vuelta\b)(?=.*(?:alrededor|\bluna\b|satelite|planeta|circular|circunferencia|\bradio\b|diametro))(?=.*velocidad)", {
        "cues": {"r": r"#", "T": r"#", "f": r"$^", "v": r"$^", "w": r"$^", "ac": r"$^", "F": r"$^", "m": r"$^"}, "asks": {"v": r"velocidad(?! angular)", "w": r"velocidad angular"},
        "never": r"altura|sobre la superficie|\bmasa\b|\bkg\b|aceler|rpm|vueltas|perimetro|longitud"}),
    ("consumo", r"(?=.*\d ?k?w\b)(?=.*horas? (?:al|cada|por) dia)(?=.*(?:energia|consum\w*|gasta))", {
        "cues": {"P": r"#", "td": r"#", "D": r"(?:durante|en) (?:un mes de )?#", "t": r"$^", "E": r"$^", "K": r"$^", "p": r"$^", "C": r"$^"}, "asks": {"K": r"(?:que|cuanta|la) energia|cuanto (?:consume|gasta)"},
        "given": ((r"\b(?:un|al|cada) mes\b(?! de)", "D", 2592000.0, "un mes de 30 días"), (r"\b(?:un|al|cada) ano\b(?! de)", "D", 31536000.0, "un año de 365 días"), (r"\b(?:una|a la|cada) semana\b", "D", 604800.0, "una semana")),
        "never": r"rendimiento|%|m²|w/m|€|euros|cuesta|\bplacas\b|\bpaneles\b|\b(?:dos|tres|cuatro|cinco|\d+) (?:bombillas|lamparas|radiadores|placas|focos)"}),
    ("presion_de_un_peso", r"(?=.*\bpresion)(?=.*\d ?(?:kg|g|t|toneladas|kilos)\b)(?=.*(?:\bcm²|\bm²|\bmm²|cm2|m2))", {
        "cues": {"m": r"#", "S1": r"#", "n": r"$^", "p": r"$^", "P": r"$^"}, "asks": {"p": r"presion"},
        "given": (_G, (r"^(?!.*(?:cada un[oa]|cada (?:pie|pata|rueda|apoyo|zapato|esqui)))", "n", 1.0, "toda la superficie en un solo apoyo"),
                  *((rf"\b{w} \w+(?: \w+)?(?: de| tienen)? .*(?:cada un[oa])", "n", float(k), f"{w} apoyos iguales") for w, k in (("dos", 2), ("tres", 3), ("cuatro", 4), ("seis", 6)))),
        "never": r"agua|liquido|profundidad|gas\b|embolo|prensa|\bfuerza\b|atmosferica|radio|diametro|inclinad|aceler"}),
    ("impulso", r"(?=.*\b(?:golpea|chuta|patea|da una patada|remata|saca)\b)(?=.*\bsale\b)(?=.*(?:contacto|dura)\b)(?=.*fuerza)", {      # la bola estaba quieta: no se dice que llegue
        "cues": {"m": r"#", "v": r"sale[^@#]{0,24}#", "t": r"(?:contacto|dura)[^@#]{0,24}#", "v0": r"$^", "F": r"$^", "J": r"$^"}, "asks": {"F": r"fuerza"},
        "given": ((r"", "v0", 0.0, "se supone que estaba parada"),), "never": r"llega|viene|venia|\biba\b|devuelve|rebot|inicial|contrario|hacia atras"}),
    ("elevar", r"(?=.*(?:ciclista|escalador|montaner|excursionista|corredor|persona|alpinista))(?=.*\bsub\w*)(?=.*(?:desnivel|altura|\balto\b|escaleras))(?=.*potencia)", {
        "cues": {"m": r"#", "h": r"#", "t": r"#", "P": r"$^", "W": r"$^", "v": r"$^"}, "asks": {"P": r"potencia"}, "given": (_G,), "never": r"rozamiento|rendimiento|km/h|m/s|aceler|pendiente|%|km\b"}),
    ("empuje", r"(?=.*\bempuje)(?=.*(?:sumerg|dentro del? agua|hunde))(?=.*(?:kg|\bg\b))", {      # la masa no hace falta
        "cues": {"V": r"#", "rho": r"densidad[^@#]{0,20}#", "P": r"$^", "Pa": r"$^", "E": r"$^"}, "asks": {"E": r"empuje"}, "apart": r"#(?= y (?:de )?volumen)",
        "given": ((r"\bagua\b(?! (?:de mar|salada))(?!.{0,20}densidad)", "rho", 1000.0, "la densidad del agua"), (r"agua de mar|agua salada|\bmar\b", "rho", 1025.0, "la densidad del agua de mar (unos 1025 kg/m³)"), _G), "never": r"flota|parte|fraccion|mitad|hueco|densidad del (?:cuerpo|objeto|solido)|peso aparente|acelera|cuerda|tension"}),
    ("empuje", r"(?=.*\bempuje)(?=.*\bglobo)", {
        "cues": {"V": r"#", "rho": r"densidad del aire[^@#]{0,14}#", "P": r"$^", "Pa": r"$^", "E": r"$^"}, "asks": {"E": r"empuje"},
        "given": ((r"^(?!.*densidad)", "rho", 1.2, "la densidad del aire a 20 °C (unos 1,2 kg/m³)"), _G), "never": r"agua|°|presion|altitud|\bkg\b(?!/)|radio|diametro"}),
    ("central_hidroelectrica", r"(?=.*(?:salto de agua|catarata|cascada))(?=.*(?:m³/s|m\^?3/s|litros por segundo|l/s|metros cubicos por segundo))(?=.*\bpotencia)", {
        "cues": {"q": r"#", "h": r"#", "eta": r"$^", "Pa": r"$^", "P": r"$^", "rho": r"$^"}, "asks": {"Pa": r"potencia"}, "given": ((r"", "rho", 1000.0, "la densidad del agua"), _G), "never": r"presion|velocidad|bomba|rendimiento|%"}),
    ("mru", r"(?=.*\brayo\b)(?=.*\btrueno\b)", {
        "cues": {"t": r"#", "v": r"#", "d": r"#"}, "asks": {"d": r"a que distancia|que distancia|como de lejos", "t": r"cuanto (?:tiempo )?tarda"}, "given": ((r"^(?!.*(?:m/s|km/h))", "v", 340.0, "la velocidad del sonido en el aire (unos 340 m/s); la luz llega casi al instante"),), "never": r"temperatura|frecuencia"}),
    ("muelle", r"(?=.*(?:muelle|resorte))(?=.*(?:estira|comprime|alarga|encoge))(?=.*energia)(?=.*\d ?n/c?m)", {
        "cues": {"k": r"#", "x": r"#", "T": r"$^", "w": r"$^", "f": r"$^", "F": r"$^", "m": r"$^"}, "asks": {"Ep": r"energia"}, "never": r"lanza|velocidad|cinetica|oscil|masa|cuelga|\bkg\b|\d g\b|de @ a @|mas\b"}),
    ("ohm", r"(?=.*(?:placa solar|panel solar|aerogenerador|molino|central))(?=.*\bfunciona|.*horas)(?=.*\benergia)", {
        "cues": {"P": r"#", "t": r"#", "E": r"$^"}, "asks": {"E": r"energia"}, "never": r"al dia|cada dia|diari|rendimiento|%|metros cuadrados|m²|w/m|€|euros|voltios|\d ?v\b"}),
    ("consumo", r"(?=.*(?:placas? solar|panel(?:es)? solar))(?=.*horas)(?=.*\benergia)(?=.*(?:al dia|cada dia|diarias))", {
        "cues": {"P": r"#", "td": r"#", "D": r"durante #", "t": r"$^", "E": r"$^", "K": r"$^", "p": r"$^", "C": r"$^"}, "asks": {"K": r"energia"}, "given": ((r"\b(?:un|al|cada) mes\b", "D", 2592000.0, "un mes de 30 días"), (r"\b(?:un|al|cada) ano\b", "D", 31536000.0, "un año de 365 días")),
        "never": r"rendimiento|%|m²|w/m|€|euros|\bplacas\b|\bpaneles\b"}),
    ("resistencia_que_calienta", r"(?=.*\bresistencia)(?=.*(?:calienta|calentar))(?=.*(?:agua|kg\b|litros?\b))(?=.*\d ?(?:Ω|ohm|ω|v\b|voltios))", {
        "cues": {"U": r"#", "R": r"#", "I": r"#", "m": r"#", "V": r"#", "T1": r"(?:\bde|desde) #", "T2": r"(?:\ba|hasta) #", "ce": r"calor especifico[^@#]{0,30}#", "t": r"(?:en|durante) #", "P": r"$^", "Q": r"$^", "rho": r"$^"}, "order": ("T1", "T2"),
        "asks": {"t": r"cuanto (?:tiempo )?tarda|que tiempo|cuanto tiempo", "Q": r"(?:que|cuanto) calor", "R": r"que resistencia"},
        "given": ((r"\d (?:litros?|l|ml|cl)\b(?=.*agua)", "rho", 1000.0, "la densidad del agua"), (r"^(?!.*calor especifico).*\bagua\b", "ce", 4180.0, "el calor específico del agua (4180 J/(kg·K))")), "never": r"rendimiento|%|vapor|hielo|hierv|evapor|serie|paralelo|dos resist|vaso|calorimetro|recipiente de|gas\b"}),
    ("flota_o_se_hunde", r"(?:¿|\b)(?:flota|flotara|se hunde|se hundira|flota o se hunde)\b[^.|]{0,30}(?:[?|]|$)", {
        "cues": {"m": r"#", "V": r"#", "a": r"(?:cubo|lado|arista)[^@#]{0,14}#|#[^@#]{0,8}de (?:lado|arista)", "rho": r"densidad[^@#]{0,14}#(?!.*liquido)", "rl": r"(?:liquido|aceite|agua)[^@#]{0,20}densidad[^@#]{0,8}#", "d": r"$^"}, "asks": {"d": r"\bflota|\bhund"},
        "given": ((r"\bagua\b(?! de mar| salada)(?!.{0,20}densidad)", "rl", 1000.0, "la densidad del agua"), (r"agua de mar|agua salada|\bmar\b", "rl", 1025.0, "la densidad del agua de mar (unos 1025 kg/m³)")), "never": r"hueco|dentro lleva|cuerda|encima|esfera|cilindro|que (?:parte|fraccion)|por que|barco|persona"}),
    ("fuente_que_emite", r"(?=.*(?:emite|irradia|radia))(?=.*intensidad)(?=.*\bfuente|.*\bbombilla|.*\bfoco puntual|.*\baltavoz|.*\btodas (?:las )?direcciones)", {
        "cues": {"P": r"#", "r": r"#", "I": r"#"}, "asks": {"I": r"(?:que|la) intensidad"}, "never": r"\bdb\b|decibel|nivel|foton|nm\b|hz\b|sonor|sonido|superficie|rendimiento|%|laser|haz\b|corriente|electron"}),
    ("pendulo_conico", r"pendulo conico", {
        "cues": {"L": r"#", "al": r"^(?!.*horizontal).*#", "r": r"radio[^@#]{0,12}#|#[^@#]{0,6}de radio", "m": r"#", "v": r"#", "T": r"(?:periodo|vuelta)[^@#]{0,14}#", "w": r"#", "Fc": r"$^"}, "asks": {"T": r"periodo|cuanto tarda", "v": r"velocidad(?! angular)", "w": r"velocidad angular", "Fc": r"\btension", "al": r"que angulo|\bel angulo", "r": r"(?:que|el) radio"}, "given": (_G,)}),
    ("rueda_que_acelera", r"(?=.*(?:rueda|disco|motor|ventilador|volante|gira|centrifug|\brpm))(?=.*(?:aceleracion angular|acelera|\bfrena|\bpar[ae]|pasa de|alcanza|parad[oa]|reposo|se detiene))(?=.*\d ?(?:rpm|rad/s|r\.p\.m|hz|vueltas))", {
        "cues": {"w0": r"(?:de|desde|\ba|gira a) #", "w": r"(?:\ba|hasta|alcanza(?: las| los)?) #", "t": r"(?:en|durante|tarda|al cabo de|tras) (?:en \w+ )?#|(?:para|parar|detiene)[^@#]{0,14}#", "a": r"#", "n": r"#"}, "order": ("w0", "w"),
        "asks": {"a": r"aceleracion(?: angular)?", "n": r"cuantas vueltas", "t": r"cuanto (?:tiempo )?tarda|que tiempo", "w": r"que velocidad angular|velocidad angular (?:final|al final)"},
        "given": ((r"(?:parte|partiendo) del reposo|desde el reposo|\barranca|esta parad[oa]", "w0", 0.0, "parte del reposo"), (r"se para\b|se detiene|hasta parar|hasta detener|en (?:pararse|detenerse|parar\b)", "w", 0.0, "acaba parada")), "turns": ((r"\bfrena\b", "a"),), "never": r"radio|\bnormal|centripet|tangencial|inercia|momento|\bkg\b|\bpar de|\d ?n\b|n·m|\d ?m/s|km/h|borde|cm\b|\d ?m\b|espira|bobina|campo|electron"}),
    ("empujarse", r"(?=.*(?:patinador|patinan|astronaut|barca|cano|fusil|escopeta|rifle|pistola|canon))(?=.*(?:empuja|retroce|dispara|lanza))(?=.*(?:retroces|retrocede|hacia atras))", {
        "cues": {"m1": r"#", "m2": r"\bal? otr[oa][^@#]{0,14}#|(?:bala|proyectil|pelota|objeto|herramienta|llave)[^@#]{0,14}#|(?:lanza|dispara)[^@#]{0,24}#", "v2": r"(?:sale|a|velocidad de)[^@#]{0,10}#", "v1": r"$^", "E": r"$^"}, "asks": {"v1": r"velocidad (?:de(?:l)? )?(?:retroce|con que retro|a la que retro)|velocidad[^|]{0,30}retroce|retroce\w*[^|]{0,30}velocidad"},
        "never": r"rozamiento|°|segundos|\d ?s\b|cuanto (?:tiempo|recorre)|distancia|fuerza|iba|se movia|se mueve a|balas"}),
    ("choque_en_recta", r"(?=.*cho(?:ca|que))(?=.*(?:otra|otro|segund[oa]))(?=.*(?:parad[oa]|quiet[oa]|reposo))(?=.*(?:se para\b|se queda (?:parad|quiet)|se detiene|sigue|queda parad))", {
        "cues": {"m1": r"^[^@#]*#", "m2": r"(?:otr[oa]|segund[oa])[^@#]{0,24}#", "v1": r"#(?=.*cho(?:ca|que))", "w1": r"(?:sigue|continua)[^@#]{0,24}#", "w2": r"$^", "v2": r"$^", "Q": r"$^"},
        "asks": {"w2": r"velocidad[^|]{0,30}(?:la otra|el otro|la segunda|el segundo)|(?:la otra|el otro|la segunda|el segundo)[^|]{0,30}velocidad", "Q": r"energia (?:se )?pierd"},
        "given": ((r"parad[oa]|quiet[oa]|reposo", "v2", 0.0, "la segunda está quieta"), (r"(?:se para\b|se queda (?:parad|quiet)|se detiene|queda parad)", "w1", 0.0, "la primera se queda quieta")), "never": r"°|angulo|pegad|junt[oa]s|unid[oa]s|muelle|pared\b|elastic|rebota|hacia atras|pendulo|rozamiento|recorre"}),
    ("choque_de_iguales", r"(?=.*cho(?:ca|que))(?=.*(?:otra igual|otro igual|otra identica|otro identico))(?=.*(?:parad[oa]|quiet[oa]|reposo))(?=.*(?:se para\b|se queda (?:parad|quiet)|se detiene|sigue|queda parad))", {
        "cues": {"m": r"#", "v": r"^[^@#]*(?:@[^@#]*)?\ba #(?=.*cho)|#(?=.*cho(?:ca|que))", "w1": r"sigue[^@#]{0,20}#", "w2": r"$^", "Q": r"$^"}, "asks": {"w2": r"(?:que|la) velocidad[^|]{0,30}(?:la otra|el otro|la segunda|el segundo)|(?:la otra|el otro|la segunda|el segundo)[^|]{0,30}velocidad", "Q": r"energia (?:se )?pierd"},
        "given": ((r"(?:se para\b|se queda (?:parad|quiet)|se detiene|queda parad)", "w1", 0.0, "la primera se queda quieta"),), "never": r"°|angulo|pegad|junt[oa]s|unid[oa]s|muelle|pared"}),
    ("caida", r"(?=.*(?:saltador|bañista|banista|nadador|trampolin|clavadista|acantilado))(?=.*(?:se tira|se deja caer|se lanza al|salta))(?=.*\d ?m\b)(?=.*(?:velocidad|tarda))", {
        "cues": {"h": r"#", "t": r"$^", "v": r"$^", "v0": r"$^", "g": r"$^"}, "asks": {"v": r"velocidad", "t": r"cuanto (?:tiempo )?tarda"}, "given": ((r"^(?!.*(?:m/s|km/h|impuls|hacia arriba))", "v0", 0.0, "se deja caer"), _G), "never": r"m/s|km/h|horizontal|hacia arriba|°|impuls|cuerda|elastic|paracaid|profundidad|fuerza"}),
    ("gas_misma_temperatura", r"(?=.*\bgas\b)(?=.*\bocupa)(?=.*\d ?(?:atm|bar|kpa|pa|mmhg)\b)(?!.*(?:°|\d ?k\b|temperatura|\bmol|\d ?g\b))", {
        "cues": {"V1": r"#", "p1": r"^[^|¿]*#", "p2": r"(?:\ba|hasta|si|de) #", "V2": r"$^"}, "order": ("p1", "p2"), "asks": {"V2": r"que volumen|cuanto ocupa"}, "never": r"calient|enfri|adiabat|moles|trabajo|presion constante"}),
    ("gas_mismo_volumen", r"(?=.*(?:neumatic|rueda|balon))(?=.*presion)(?=.*(?:°|\d ?k\b))", {
        "cues": {"p1": r"#", "T1": r"^[^@#]*(?:@[^@#]*)?#", "T2": r"(?:\ba|hasta|si|de) #", "p2": r"$^"}, "order": ("T1", "T2"), "asks": {"p2": r"(?:que|la) presion"}, "never": r"manometr|volumen (?:aumenta|cambia|crece)|litros?\b|moles|\bmasa|fuerza"}),
    ("atraccion", r"\b(?:la )?tierra y la luna\b(?!.*\d)", {
        "cues": {}, "asks": {"F": r"fuerza"}, "given": ((r"", "m1", 5.972e24, "la masa de la Tierra (5,972·10²⁴ kg)"), (r"", "m2", 7.342e22, "la masa de la Luna (7,342·10²² kg)"), (r"", "d", 3.844e8, "la distancia media entre las dos (384 400 km)"))}),
    ("globo_que_levanta", r"(?=.*\bglobo)(?=.*(?:densidad|kg/m))(?=.*(?:levantar|elevar|sostener|carga|fuerza ascen))", {
        "cues": {"V": r"#", "rho": r"(?:aire (?:de fuera|exterior|frio|de alrededor|ambiente)|atmosfera)[^@#]{0,20}#", "rg": r"(?:aire caliente|helio|hidrogeno|dentro|interior|\bgas\b)[^@#]{0,24}#", "mg": r"$^", "me": r"$^", "F": r"$^", "m": r"$^"}, "asks": {"m": r"(?:que|cuanta) (?:masa|carga)|cuantos kilos|cuanto (?:peso )?puede", "F": r"que fuerza|la fuerza"},
        "given": ((r"^(?!.*(?:de fuera|exterior|aire frio|de alrededor|ambiente|atmosfera))", "rho", 1.2, "la densidad del aire a 20 °C (unos 1,2 kg/m³)"), _G), "never": r"°|\d ?k\b|presion|cesta|tela|barquilla|\d ?kg\b(?! ?/)|\d ?g\b|aceler"}),
    ("globo_con_cesta", r"(?=.*\bglobo)(?=.*\b(?:helio|hidrogeno|aire caliente|densidad)\b)(?=.*\d ?(?:kg|g)\b(?! ?/))(?=.*(?:levant|elev|sostener|carga|fuerza ascen|aceler|cuelga|sub))", {
        "cues": {"V": r"#", "rho": r"(?:aire (?:de fuera|exterior|frio|de alrededor|ambiente)|atmosfera|densidad del aire)[^@#]{0,20}#", "rg": r"(?:aire caliente|helio|hidrogeno|dentro|interior|\bgas\b)[^@#]{0,24}#", "mt": r"#", "m": r"$^", "F": r"$^", "a": r"$^"},
        "asks": {"m": r"(?:que|cuanta) (?:masa|carga|peso)|cuantos kilos|cuanto (?:peso )?puede", "F": r"que fuerza|la fuerza", "a": r"aceleracion"},
        "given": ((r"^(?!.*(?:de fuera|exterior|aire frio|de alrededor|ambiente|atmosfera|densidad del aire))", "rho", 1.2, "la densidad del aire a 20 °C (unos 1,2 kg/m³)"),
                  (r"\bhelio\b(?!.*densidad del helio)", "rg", 0.17, "la densidad del helio a 20 °C (unos 0,17 kg/m³)"), (r"\bhidrogeno\b(?!.*densidad del hidrogeno)", "rg", 0.084, "la densidad del hidrógeno a 20 °C (unos 0,084 kg/m³)"), _G),
        "never": r"°|\d ?k\b|presion|cuerda|tension|masa (?:del|de) (?:helio|hidrogeno|gas|aire)|(?:kg|g) de (?:helio|hidrogeno|gas|aire)"}),
    ("presion_absoluta_liquido", r"(?=.*presion (?:total|absoluta))(?=.*(?:profundidad|fondo|buzo|submarino|bajo el agua))(?=.*(?:\bagua\b|\bmar\b|\blago\b|piscina|embalse|pantano|densidad|buzo|submarino))", {
        "cues": {"pt": r"presion (?:total|absoluta)[^@#]{0,30}#", "p0": r"(?:presion (?:atmosferica|del aire|en la superficie)|atmosfera)[^@#]{0,20}#", "p": r"$^", "h": r"#", "rho": r"#"}, "asks": {"pt": r"presion (?:total|absoluta)(?! (?:de|es) ?(?:de )?\d)", "h": r"que profundidad"},
        "given": ((r"^(?!.*(?:presion atmosferica|en la superficie))", "p0", 101325.0, "la presión normal del aire (101 325 Pa)"), (r"\bmar\b|agua salada", "rho", 1025.0, "la densidad del agua de mar (unos 1025 kg/m³)"),
                  (r"^(?!.*(?:\bmar\b|agua salada|aceite|mercurio|alcohol|gasolina|glicerina)).*(?:\bagua\b|\blago\b|piscina|embalse|pantano)", "rho", 1000.0, "la densidad del agua"), _G),
        "never": r"fuerza|compuerta|tuberia|velocidad|vapor|\bluna\b|marte|burbuja|volumen"}),
    ("manguera", r"(?=.*(?:manguera|tuberia|grifo|\btubo\b))(?=.*\blitros por minuto\b)", {
        "cues": {"D": r"diametro[^@#]{0,10}#|#[^@#]{0,8}de diametro", "S": r"seccion[^@#]{0,10}#|#[^@#]{0,8}de seccion", "v": r"#", "Q": r"$^", "q": r"$^"}, "asks": {"q": r"litros por minuto"}, "never": r"presion|altura|estrech|radio"}),
    ("gravedad_comparada", r"(?=.*\bplaneta)(?=.*(?:doble|triple|cuadruple|mitad|tercera parte|cuarta parte|veces|mism[oa]))(?=.*\bmasa)(?=.*\bradio)(?=.*\btierra)(?=.*gravedad)", {
        "cues": {"a": r"$^", "b": r"$^", "n": r"$^", "gT": r"gravedad[^@#]{0,30}#", "gp": r"$^"}, "asks": {"gp": r"gravedad"}, "given": (*_TIMES, _GT), "never": r"veces|densidad|satelite|escape|peso|pesa\b|periodo|altura|\bdos planetas"}),
    ("planeta", r"velocidad de escape[^.]{0,16}\bla luna\b(?!.*\d)", {
        "cues": {}, "asks": {"ve": r"velocidad de escape"}, "given": ((r"", "M", 7.346e22, "la masa de la Luna"), (r"", "R", 1.7374e6, "el radio de la Luna"))}),
    ("carga_rc", r"(?=.*condensador)(?=.*descarg)(?=.*constante de tiempo)", {"cues": {"R": r"#", "C": r"#", "V": r"#", "tau": r"$^", "u": r"$^", "I": r"$^", "Q": r"$^", "t": r"$^"}, "asks": {"tau": r"constante de tiempo"}, "never": r"serie|paralelo|dos "}),
)

__all__ = ["HOME_AND_TRIPS"]
