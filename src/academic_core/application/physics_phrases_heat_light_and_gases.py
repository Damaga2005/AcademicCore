# SPDX-License-Identifier: MIT
"""Cómo se pregunta por tirar con la cuerda inclinada, el primer principio, el hielo que acaba en agua, las franjas de dos rendijas, los tubos y los átomos de un trozo."""

from __future__ import annotations

_G = (r"", "g", 9.8, "la gravedad en la Tierra")
_SOUND = (r"^(?!.*(?:velocidad|helio|agua|\d ?m/s))", "v", 340.0, "la velocidad del sonido en el aire (unos 340 m/s)")
#: masa molar de unos cuantos elementos, en g/mol (pesos atómicos estándar de la IUPAC, redondeados)
_ELEMENTS = (("carbono[- ]?12", 12.0), ("carbono(?![- ]?1[234])", 12.011), ("hierro", 55.845), ("cobre", 63.546), ("oro", 196.967), ("plata", 107.868), ("aluminio", 26.982), ("sodio", 22.990), ("helio", 4.0026),
             ("plomo", 207.2), ("mercurio", 200.59), ("silicio", 28.085), ("azufre", 32.06), ("calcio", 40.078), ("magnesio", 24.305), ("cinc|zinc", 65.38), ("estano", 118.71))
_LIQUIDS = tuple((rf"\b{w}\b", "rho", x, f"la densidad {say}") for w, x, say in (("agua(?! de mar| salada)", 1000.0, "del agua"), ("agua (?:de mar|salada)", 1025.0, "del agua de mar (unos 1025 kg/m³)"), ("mercurio", 13595.0, "del mercurio (13 595 kg/m³)")))
_TUBE = {"L": r"#", "v": r"#", "f1": r"(?:fundamental|suena)[^@#]{0,20}#", "f2": r"$^", "f3": r"$^"}
_NOTE = {"f1": r"(?:frecuencia|modo|nota|sonido|armonico) (?:de la |del )?(?:\w+ )?fundamental|que (?:frecuencia|nota)|frecuencia mas baja", "f3": r"tercer armonico", "L": r"que longitud|cuanto mide|como de largo"}

HEAT_LIGHT_AND_GASES: tuple[tuple[str, str, dict], ...] = (
    ("tirar_en_angulo", r"(?=.*\b(?:tir|arrastr)\w*)(?=.*(?:caja|trineo|maleta|bloque|cuerpo|cajon|carro|mueble|saco|baul|objeto))(?=.*\d ?(?:°|grados))(?=.*(?:horizontal|con el suelo))", {
        "cues": {"F": r"#", "al": r"#", "m": r"#", "mu": r"#", "N": r"$^", "Fr": r"$^", "a": r"$^"}, "asks": {"a": r"aceleracion", "N": r"\bnormal\b", "Fr": r"fuerza de rozamiento"},
        "given": ((r"^(?!.*(?:coeficiente|rozamiento de \d)).*sin (?:rozamiento|friccion)|despreci\w+ el rozamiento", "mu", 0.0, "sin rozamiento"), _G), "never": r"plano inclinado|rampa|cuesta|pendiente|trabajo|velocidad|polea|hacia abajo|cuelga|campo|dispara"}),
    ("primer_principio", r"(?=.*(?:\bgas\b|\bsistema\b|\bgas ideal))(?=.*(?:energia interna))(?=.*\d ?(?:j|kj|cal|kcal)\b)", {
        "cues": {"Q": r"(?:absorbe|recibe|se le (?:da|dan|suministra\w*|comunica\w*)|calor|suministra\w*)[^@#]{0,24}#|#[^@#]{0,8}de calor", "W": r"(?:realiza|hace|efectua|trabajo)[^@#]{0,20}#|#[^@#]{0,8}de trabajo", "dU": r"energia interna[^@#]{0,24}#"},
        "asks": {"dU": r"energia interna(?! [^.|?]{0,20}\d)", "Q": r"(?:que|cuanto|el) calor", "W": r"(?:que|cuanto|el) trabajo"}, "never": r"cede|desprende|pierde|expulsa|sobre el (?:gas|sistema)|se comprime|compresion|adiabatic|isoterm|isobar|isocor|moles|\bmol\b|presion|ciclo|temperatura"}),
    ("hielo_a_agua", r"(?=.*\bhielo\b)(?=.*\ba @ ?|.*\ba [-−]?\d)(?=.*(?:pasar|convertir\w*|transformar\w*|obtener|tener|conseguir)[^?]{0,50}(?:agua|liquid))", {
        "cues": {"m": r"#", "T1": r"hielo[^@#]{0,30}#|hielo[^#]{0,20}@[^@#]{0,8}#(?=.*agua)", "T2": r"agua(?: liquida)?[^@#]{0,8} a #", "ch": r"hielo[^@#]{0,14}#", "ca": r"agua[^@#]{0,14}#", "Lf": r"fusion[^@#]{0,20}#", "Q": r"$^", "Q1": r"$^", "Q2": r"$^", "Q3": r"$^"},
        "asks": {"Q": r"(?:que|cuant[oa]|el|la) (?:cantidad de )?(?:calor|energia)"}, "told": ("ch", "ca", "Lf"),
        "given": ((r"", "ch", 2090.0, "el calor específico del hielo (2090 J/(kg·K))"), (r"", "Lf", 334000.0, "el calor latente de fusión del hielo (334 kJ/kg)"), (r"", "ca", 4180.0, "el calor específico del agua (4180 J/(kg·K))")),
        "never": r"vapor|mezcl|se (?:echa|introduce|anade)|potencia|\bw\b|minutos|recipiente|calorimetro|se extrae|agua a \d+[^.?]{0,12} en hielo"}),
    ("franjas_de_dos_rendijas", r"(?=.*(?:rendijas|young))(?=.*(?:franjas|maximos|interfranja))", {
        "cues": {"lam": r"#", "d": r"(?:rendijas|separad\w+|separacion)[^@#]{0,40}#", "L": r"pantalla[^@#]{0,30}#|#[^@#]{0,20}(?:de|hasta) (?:la|una) pantalla", "dy": r"(?:franjas|maximos|interfranja)[^@#]{0,40}#"},
        "asks": {"dy": r"(?:separacion|distancia)[^.|?]{0,24}(?:franjas|maximos)|interfranja|que separacion|separad\w+ [^.|?]{0,14}(?:franjas|maximos)", "lam": r"longitud de onda", "d": r"(?:separacion|distancia)[^.|?]{0,24}rendijas"}, "never": r"indice|agua|lamina|angulo|°|anchura|central y el (?!primer)|minimo|orden|segund|tercer|cuart|quint"}),
    ("tubo_abierto", r"\btubo\b[^.?]{0,30}(?:abierto|dos extremos abiertos)", {"cues": _TUBE, "asks": _NOTE | {"f2": r"segundo armonico"}, "given": (_SOUND,), "never": r"cerrado|en u\b|agua|un extremo|temperatura"}),
    ("tubo_cerrado", r"\btubo\b[^.?]{0,40}(?:cerrado|abierto (?:por|en) un)", {"cues": _TUBE, "asks": _NOTE, "given": (_SOUND,), "never": r"dos extremos|ambos|en u\b|agua|temperatura|cerrado por los|segundo armonico"}),
    ("mover_una_carga", r"(?=.*\btrabajo)(?=.*\bcarga)(?=.*(?:diferencia de potencial|\d ?[km]?v\b))", {
        "cues": {"q": r"#", "V": r"#", "W": r"trabajo[^@#]{0,14}#"}, "asks": {"W": r"trabajo", "V": r"diferencia de potencial"}, "never": r"campo|velocidad|condensador|infinito|\bdos cargas|distancia|\d ?[cm]?m\b|energia cinetica|electron|proton|electrico|fuerza"}),
    ("atomos_de_un_elemento", r"(?=.*(?:cuantos atomos|numero de atomos))(?=.*\d ?(?:kg|g|mg)\b)", {
        "cues": {"m": r"#", "Mm": r"#", "n": r"$^", "N": r"$^"}, "asks": {"N": r"atomos"}, "given": tuple((rf"\b(?:de|del) (?:{w})\b", "Mm", mm, "la masa molar de ese elemento") for w, mm in _ELEMENTS),
        "never": r"presion|temperatura|volumen|litro|atm|°|mezcla|moleculas|desintegr|actividad|quedan|hidrogeno|oxigeno|nitrogeno"}),
    ("peso_de_un_volumen", r"(?=.*(?:\bpeso de|cuanto pesan?)\b)(?=.*(?:litros?|\d ?(?:l|ml|cm³|m³|dm³))\b)(?=.*\b(?:agua|mercurio)\b)", {
        "cues": {"V": r"#", "rho": r"densidad[^@#]{0,14}#", "m": r"$^", "P": r"$^"}, "asks": {"P": r"(?:que|el|cual es el) peso|cuanto pesan?"}, "given": ((r"\bun litro\b", "V", 0.001, "un litro"), *_LIQUIDS, (r"", "g", 9.8, "la gravedad en la Tierra")), "never": r"sumerg|flota|dentro|botella|deposito|\bkg\b|cubo|\d ?g\b"}),
    ("globo_que_levanta", r"(?=.*\bglobo)(?=.*\bhelio)(?!.*(?:densidad|kg/m))(?=.*(?:levantar|elevar|sostener|carga|fuerza ascen))", {
        "cues": {"V": r"#", "mg": r"$^", "me": r"$^", "F": r"$^", "m": r"$^"}, "asks": {"m": r"(?:que|cuanta) (?:masa|carga)|cuantos kilos|cuanto (?:peso )?puede", "F": r"que fuerza|la fuerza"},
        "given": ((r"", "rho", 1.2, "la densidad del aire a 20 °C (unos 1,2 kg/m³)"), (r"", "rg", 0.166, "la densidad del helio a 20 °C (unos 0,166 kg/m³)"), _G), "never": r"°|\d ?k\b|presion|cesta|tela|barquilla|\d ?kg\b|\d ?g\b|aceler|radio|diametro"}),
    ("calor", r"(?=.*\b(?:microondas|calentador|resistencia|hervidor|cocina|placa|termo)\b)(?=.*\d ?(?:k?w)\b)(?=.*(?:cuanto|que) (?:sube|aumenta|se calienta|aumento|se eleva))", {
        "cues": {"P": r"#", "m": r"#", "V": r"#", "t": r"#", "T1": r"$^", "T2": r"$^", "Q": r"$^"}, "asks": {"dT": r"(?:cuanto|que) (?:sube|aumenta|se calienta|aumento|se eleva)"},
        "given": ((r"\blitros?\b.{0,12}agua|\d l\b.{0,12}agua", "rho", 1000.0, "la densidad del agua"), (r"\bagua\b", "ce", 4180.0, "el calor específico del agua (4180 J/(kg·K))")), "never": r"rendimiento|hielo|vapor|ω|voltio|\d ?v\b"}),
    ("frigorifico", r"(?=.*(?:frigorific|nevera|refrigerador|congelador|bomba de calor|aire acondicionado))(?=.*(?:cop|eficiencia))(?=.*\d ?k?w\b)", {
        "cues": {"P": r"#", "t": r"#", "ef": r"^(?!.*bomba de calor).*(?:eficiencia|cop)[^@#]{0,14}#", "ec": r"bomba de calor.*(?:eficiencia|cop)[^@#]{0,14}#|(?:eficiencia|cop)[^@#]{0,14}#.*bomba de calor", "Qf": r"$^", "Qc": r"$^", "W": r"$^"},
        "asks": {"Qf": r"calor[^.|?]{0,24}(?:absorbe|extrae|saca|quita|toma)", "Qc": r"calor[^.|?]{0,24}(?:cede|expulsa|echa|entrega|aporta|da)"}, "given": ((r"\b(?:por|cada|en una|a la) hora\b", "t", 3600.0, "una hora"), (r"\b(?:por|cada|al) (?:dia)\b", "t", 86400.0, "un día"), (r"\b(?:por|cada) segundo\b", "t", 1.0, "un segundo")), "never": r"temperatura|°|\d k\b|carnot"}),
)

__all__ = ["HEAT_LIGHT_AND_GASES"]
