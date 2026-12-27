# SPDX-License-Identifier: MIT
"""De un enunciado de Física a la operación que lo resuelve y los datos que trae.

Propone, no decide: devuelve las posibles por orden, de dónde sale cada dato y qué falta. Lo que falta no se inventa: se dice.
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache

from academic_core.application.physics_terms import term
from academic_core.application.physics_titles import TITLES
from academic_core.application.statement_text import bare_statement, whole_amounts
from academic_core.domain.circuits.physics.unidades import convertir, convertir_salto, parse_unidad
from academic_core.domain.circuits.physics.variantes import VARIANTES, casos, datos

EXAMPLES = ("Se deja caer una piedra desde 45 m. ¿Cuánto tarda en llegar al suelo?", "Una lente de 20 cm de focal y un objeto a 30 cm. ¿Dónde se forma la imagen?",
            "Un bloque de 5 kg baja por un plano inclinado 30° con rozamiento 0,2", "Un condensador de 10 µF se carga con 1 kΩ y 12 V", "Luz de 400 nm sobre un metal con trabajo de extracción 2,3 eV",
            "Un protón a 2·10⁶ m/s entra en un campo magnético de 0,5 T", "Un péndulo tiene un periodo de 2 s. ¿Qué longitud tiene?")

#: operación[:caso] | palabras (o principios de palabra) que la señalan; «;» separa alternativas y «-» excluye.
_RULES = """
calculadora_cinematica_mru_mrua_parabolico:caida_libre | deja caer; dejan caer; caida libre; cae desde; suelta desde altura
calculadora_cinematica_mru_mrua_parabolico:tiro_vertical | lanza vertical; lanza hacia arriba; lanzamiento vertical; tiro vertical
calculadora_cinematica_mru_mrua_parabolico:tiro_parabolico | proyectil lanza; proyectil angulo; tiro parabolico; tiro oblicuo; lanza angulo; lanza horizontal; dispara angulo; chuta angulo; alcance maximo -radar
calculadora_cinematica_mru_mrua_parabolico:mrua | arranca aceler; coche aceler; frena aceler; movil aceler; aceleracion constante; mrua; tren aceler
calculadora_cinematica_mru_mrua_parabolico:mru | velocidad constante distancia; velocidad constante recorr; mru
calculadora_moviment_circular_mcu_mcua:mcu | gira rpm; movimiento circular uniforme; mcu; disco gira; noria gira
calculadora_moviment_circular_mcu_mcua:mcua | circular aceleracion angular; gira aceleracion angular; mcua
cruce_rio_relativo | barca rio; cruzar rio; nadador rio
leyes_newton | segunda ley newton; fuerzas masa aceleracion; suma fuerzas aceleracion
calculadora_dinamica_newton_general | plano inclinado bloque; plano inclinado rozamiento; bloque desliza; bloque inclinad; caja plano inclinad; rampa bloque; rampa caja
curva_peraltada_rozamiento | curva peralt; coche curva radio; peralte
escalera_apoyada_estatica | escalera apoya; escalera pared
viga_biapoyada_cargas | viga apoy; viga carga reacci; flector; cortante viga
impulso_y_momento_lineal | impulso; cantidad movimiento fuerza media; golpea pelota tiempo contacto
masa_variable_general | cohete gases; cohete expulsa; masa variable; velocidad de escape gases
friccion_viscosa_1d | frenado viscoso; rozamiento viscoso
trabajo_y_potencia:fuerza_constante | trabajo fuerza desplaza; trabajo realiza fuerza; fuerza desplaza; fuerza trabajo
pendulo_vertical_huygens | pendulo suelta angulo; pendulo tension cuerda
calculadora_vibracions_ones_harmonica_optica:pendulo | pendulo; pendulo periodo; pendulo simple
calculadora_vibracions_ones_harmonica_optica:onda | onda viajera; onda armonica; onda propaga longitud velocidad
calculadora_vibracions_ones_harmonica_optica:onda_f | onda frecuencia longitud -electromagnetic; onda longitud velocidad propaga frecuencia
oscilador_amortiguado | oscil amortigu; muelle amortigu
oscilador_forzado_estacionario | oscilador forzado; oscilacion forzada; resonancia fuerza oscil
oscilador_armonico_simple:muelle | muelle oscil; muelle constante masa amplitud; resorte oscil; movimiento armonico simple; mas amplitud; oscila amplitud
calculadora_sistemes_particules_colisions_general:colision_1d | choque; choca; colision; chocan; coeficiente restitucion
choque_con_muelle_1d | choque muelle; choca muelle
atwood_con_inercia_polea | atwood; polea masas cuerda; dos masas polea
rodadura_plano_inclinado | rueda sin deslizar plano; esfera rueda plano inclin; cilindro rueda plano inclin
energia_solido_rodante | baja rodando altura; rueda desde altura
momento_inercia_geometrias | momento inercia
teorema_steiner | steiner; ejes paralelos inercia
calculadora_camp_gravitatori_newtonia:satelite_orbita | satelite altura; satelite orbita; satelite periodo; orbita altura tierra
calculadora_camp_gravitatori_newtonia:geoestacionario | geoestacionari
calculadora_maniobres_hohmann | hohmann; transferencia orbita
calculadora_gravitacio_kepler_orbites | kepler; periapsis; apoapsis; perihelio; afelio; orbita eliptica
gravedad_efectiva | gravedad altura; peso altura
calculadora_hidrostatica_arquimedes | arquimedes; empuje sumerg; prensa hidraulica; flota densidad; cuerpo sumergid
calculadora_hidrodinamica_bernoulli_poiseuille | bernoulli; venturi; tuberia estrech; tuberia seccion velocidad; poiseuille tuberia
fuerza_hidrostatica_plana | compuerta; presa fuerza agua
perdida_carga_darcy:turbulento | perdida carga; darcy
tension_superficial_presion:gota | gota tension superficial; presion gota
tension_superficial_presion:burbuja_jabon | pompa; burbuja jabon
elasticidad_deformacion:traccion | barra traccion; alambre alarg; barra estira; modulo young barra; cable alarg young
elasticidad_deformacion:torsion | torsion; par torsor
elasticidad_deformacion:voladizo | voladizo; mensula
gas_ideal_estado:presion | gas ideal que presion; gas ideal halla presion; gas que presion; gas ideal calcula presion
gas_ideal_estado:volumen | gas ideal que volumen; gas que volumen; volumen ocupan mol; volumen ocupa mol
gas_ideal_estado:temperatura | gas ideal que temperatura; gas a que temperatura
gas_ideal_estado:moles | gas cuantos moles; gas ideal; gas perfecto
proceso_termodinamico:isotermo | gas isoterm
proceso_termodinamico:adiabatico | gas adiabat
proceso_termodinamico:isobaro | gas isobar; gas presion constante
proceso_termodinamico:isocoro | gas isocor; gas volumen constante
ciclo_carnot | carnot; maquina termica foco; maquina entre foco
ciclo_otto | ciclo otto; motor otto; motor gasolina compresion
ciclos_termicos_avanzados:diesel | diesel
ciclos_termicos_avanzados:brayton | brayton; turbina gas
ciclos_termicos_avanzados:stirling | stirling
rankine_sobrecalentado | rankine; central vapor
equilibrio_termico_contacto:masas | mezcla agua; mezclan agua; calor especifico equilibrio; masa calor especifico mezcla
equilibrio_termico_contacto:capacidades | equilibrio termico; se mezclan temperatura; contacto termico
cambio_fase_energia | funde hielo; calor latente; evapora; vaporiz agua calor; cambio fase; calentar hielo; hielo calienta; hielo funde; hielo hasta
conduccion_termica_fourier | conduccion calor; pared calor conductividad; ventana calor conductividad; conductividad termica
conveccion_termica | conveccion
radiacion_stefan_boltzmann | radia calor; stefan; radiacion emisividad
ley_desplazamiento_wien:temperatura | wien; longitud onda maxima emision
distribucion_maxwell_boltzmann_velocidades | moleculas velocidad temperatura; velocidad cuadratica media; maxwell boltzmann; velocidad molecul
intercambiador_calor_ntu | intercambiador
calculadora_acustica_i_decibels | decibel; nivel sonoro; intensidad sonora; nivel intensidad; velocidad sonido aire temperatura
calculadora_doppler_acustic | doppler; ambulancia; sirena; fuente sonora acerca; oye acerca
calculadora_ones_estacionaries_tubs:tub_obert_obert | tubo abierto; tubo armonic; flauta
calculadora_ones_estacionaries_tubs:tub_obert_tancat | tubo cerrado; clarinete; tubo un extremo
calculadora_ones_estacionaries_tubs:corda_tensada | cuerda tension -gira; cuerda masa vibra; cuerda tensa
calculadora_ones_estacionaries_tubs:corda_fixa_fixa | cuerda extremos fijos; cuerda armonic; cuerda guitarra; onda estacionaria cuerda
ecuacion_de_onda | ecuacion onda elongacion fase; expresion onda elongacion; ecuacion onda instante
calculadora_ona_mecanica_corda | onda cuerda tension; onda cuerda amplitud; cuerda tensa onda
batidos_ondas | batidos; pulsaciones frecuencias
cuerpos_en_el_plano | cargas trabajo campo; cargas fuerza total; masas punto equilibrio; masas campo gravitatorio punto
potencial_sistema_carregues_puntuals | dos cargas; cargas puntuales; tres cargas
calculadora_electrostatica_continua_simetries:esferica | esfera cargada; esfera densidad carga; gauss esfera
potencial_distribucions_continues_canoniques:anell | anillo cargado; anillo carga
potencial_distribucions_continues_canoniques:disc | disco cargado
potencial_distribucions_continues_canoniques:pla_infinit | plano infinito carga; plano cargado
potencial_distribucions_continues_canoniques:linia_infinita | hilo infinito carga; hilo cargado
capacitat_geometries_fonamentals:plaques_paraleles | condensador placas; condensador plano; placas paralelas capacidad
capacitat_geometries_fonamentals:cilindric | condensador cilindric
capacitat_geometries_fonamentals:esferic | condensador esferic
condensador_amb_dielectric_polaritzacio:bateria_desconnectada | condensador dielectric; dielectrico condensador
associacio_condensadors_circuits:paral-lel | condensadores paralelo
associacio_condensadors_circuits:serie | condensadores serie
associacio_resistencies_xarxes:paral_lel | resistencias paralelo; resistores paralelo
associacio_resistencies_xarxes:serie | resistencias serie; resistores serie
associacio_resistencies_xarxes:divisor_tensio | divisor tension
transitori_circuit_rc_carrega_descarrega:carrega | condensador carga traves resistencia; condensador resistencia bateria; circuito rc; condensador carga con; condensador se carga
transitori_circuit_rc_carrega_descarrega:descarrega | condensador descarga; rc descarga
transitori_circuit_rl_i_superconductivitat:transitori_rl | circuito rl; bobina resistencia bateria
resistencia_geometria_temperatura:fil_longitudinal | cable resistencia; hilo resistencia; resistividad; conductor longitud seccion; cobre resistencia
lleis_kirchhoff_malles_nusos | kirchhoff; dos mallas
balanc_potencia_fem_bateria | bateria resistencia interna; pila resistencia interna; fem resistencia interna
maxima_transferencia_potencia | maxima transferencia potencia; maxima potencia carga
velocitat_deriva_densitat_corrent | velocidad deriva
moviment_carrega_camp_magnetic | carga campo magnetico radio; proton campo magnetico; electron campo magnetico; particula campo magnetico; ion campo magnetico
forca_lorentz_particula_i_fil:fil | fuerza hilo campo magnetico; conductor campo magnetico fuerza; hilo corriente campo magnetico fuerza
selector_velocitats_wien | selector velocidad
espectrometre_masses_separacio_isotops | espectrometro; isotopos campo
ciclotro_energia_i_frequencia | ciclotron
moment_dipolar_magnetic_i_efecte_hall:efecte_hall | efecto hall; tension hall
camp_fil_rectilini_i_espira_poligonal:fil_infinit | hilo rectilineo campo; hilo recto corriente; campo hilo infinito; hilo corriente distancia
espira_circular_i_bobina_helmholtz | espira circular corriente; espira radio corriente; helmholtz
solenoide_camp_interior_i_extrems | solenoide campo; solenoide espiras corriente; bobina larga campo
forca_entre_fils_paral_lels_i_balanca_corrent:dos_fils | hilos paralelos; conductores paralelos; dos hilos corriente
llei_ampere_geometries_simetriques:toroide | toroide
fem_moviment_vareta_rails_frenat | varilla railes; barra railes; varilla campo magnetico velocidad; barra desliza railes
generador_corrent_altern_i_bobina_giratoria:generador_ca | espira gira campo; bobina gira campo; generador alterna; alternador
autoinduccio_geometries_canoniques:solenoide | autoinduccion; inductancia solenoide; coeficiente autoinduccion
energia_densitat_magnetica_inductor | energia bobina; energia inductor
espectre_freq_i_propagacio_medi | onda medio permitividad relativa; longitud onda medio frecuencia; onda dielectrico frecuencia; onda plana permitividad
ona_electromagnetica_plana_relacions | onda electromagnetica amplitud; onda electromagnetica campo electrico
profundidad_penetracion_em | profundidad penetracion; efecto pelicular
vector_poynting_i_intensitat | poynting; intensidad onda electromagnetica
pressio_radiacio_i_propulsio_fotonica:absorbent | presion radiacion; vela solar
calculadora_guia_ones_rectangular_i_slab:TE10 | guia onda rectangular; guia onda; frecuencia corte guia
fibra_optica_parametros | fibra optica; apertura numerica fibra
fibra_dispersion_modal | dispersion fibra
calculadora_snell_reflexio_total:superficie | refrac angulo; snell; reflexion total; angulo limite; incide angulo indice; incide angulo agua; incide angulo vidrio; incide angulo aire; rayo pasa agua
calculadora_snell_reflexio_total:prisma | prisma
calculadora_lents_primes_i_dioptres:lente_delgada | lente; lente convergente; lente divergente; lente focal objeto
calculadora_lents_primes_i_dioptres:dioptrio_esferico | dioptrio
calculadora_vibracions_ones_harmonica_optica:espejo | espejo concav; espejo convex; espejo esferic; espejo radio
instrumentos_opticos_aumentos:lupa | lupa
instrumentos_opticos_aumentos:telescopio | telescopio; anteojo
instrumentos_opticos_aumentos:microscopio | microscopio
calculadora_interferencia_young_films:doble_rendija | dos rendijas; doble rendija; young rendija
calculadora_interferencia_young_films:pelicula_delgada | pelicula delgada; antirreflect; lamina jabon
calculadora_difraccio_fraunhofer_i_xarxes:red_difraccion | red difraccion; lineas milimetro; red rendijas
calculadora_difraccio_fraunhofer_i_xarxes:rendija_simple | una rendija; rendija anchura; rendija simple
calculadora_difraccio_fraunhofer_i_xarxes:abertura_circular | abertura circular; poder resolucion; airy
calculadora_polaritzacio_malus_brewster:ley_malus | polarizador; malus
calculadora_polaritzacio_malus_brewster:brewster | brewster
calculadora_radiacio_cos_negre_planck | cuerpo negro; estrella temperatura superficie
calculadora_efecte_fotoelectric_compton | fotoelectr; trabajo extraccion; compton
calculadora_schrodinger_pou_i_tunel | pozo infinito; pozo potencial electron; efecto tunel; barrera potencial electron
calculadora_fisica_nuclear_i_particules:radiactividad | radiactiv; semidesinteg; semivida; periodo desintegracion; carbono 14
calculadora_fisica_nuclear_i_particules:bohr | atomo bohr; hidrogeno nivel; transicion hidrogeno; hidrogeno salta
calculadora_fisica_nuclear_i_particules:defecto_masa | defecto masa; energia enlace nucleo
calculadora_fisica_nuclear_i_particules:reaccion_nuclear | reaccion nuclear; fision; fusion nuclear
calculadora_fisica_relativista_especial | relativ velocidad luz; dilatacion tiempo; contraccion longitud; nave velocidad luz; 0 8c
semiconductor_canonico | semiconductor dop; silicio dop
union_pn_canonica | union pn; diodo pn
cristalografia_reticular | miller; red cristalina; cubica centrada
niveles_atomicos_hidrogenoides | hidrogenoide
regresion_experimental | recta regresion; ajuste recta datos
propagacion_errores:producto | propagacion error; propagar error; incertidumbre producto
"""

_STOP = frozenset("de del la el los las un una unos unas y o a en con por para que se su sus al es son esta este cual cuales cuanto cuanta cuantos calcula calcular halla hallar determina si como sobre desde hasta tiene hay lo".split())
_WORD_UNITS = {"segundo": "s", "metro": "m", "kilo": "kg", "tonelada": "Mg", "kilogramo": "kg", "gramo": "g", "kilometro": "km", "centimetro": "cm", "milimetro": "mm", "newton": "N", "julio": "J", "vatio": "W", "voltio": "V", "amperio": "A", "ohmio": "Ω", "tesla": "T", "hercio": "Hz", "grado": "°", "kelvin": "K",
               "litro": "l", "hora": "h", "minuto": "min", "dia": "d", "atmosfera": "atm", "mol": "mol", "mole": "mol", "faradio": "F", "henrio": "H", "culombio": "C", "nanometro": "nm", "radian": "rad", "dioptria": "1/m", "milisegundo": "ms", "microsegundo": "µs", "nanosegundo": "ns", "micrometro": "µm", "milivoltio": "mV", "miliamperio": "mA", "militesla": "mT", "kilohercio": "kHz", "megahercio": "MHz", "kilovoltio": "kV", "kilovatio": "kW", "megavatio": "MW", "kilojulio": "kJ"}
_NOT_UNITS = {"e", "in", "a", "y", "da", "ha", "mi", "d", "o", "h/", "as", "al"}
#: palabras que dicen lo mismo: a la izquierda la del enunciado, a la derecha las del dato
_SAME = {"dilucion": "volumen", "ocupa": "volumen", "tarda": "tiempo", "vibra": "frecuencia", "suena": "frecuencia", "mm": "milimetro", "dura": "tiempo", "durante": "tiempo", "cabo": "tiempo", "lanza": "inicial velocidad", "sale": "inicial", "arranca": "inicial", "pesa": "masa", "masa": "masa m", "bola": "masa", "bloque": "masa", "cuerpo": "masa", "bateria": "fuerza electromotriz tension fem", "pila": "fuerza electromotriz tension fem",
         "extraccion": "extraccion trabajo", "separadas": "separacion", "separados": "separacion", "separacion": "separacion", "pantalla": "pantalla", "luz": "onda longitud lambda", "onda": "onda longitud lambda", "focal": "focal", "objeto": "objeto", "orbita": "altura", "sirena": "fuente", "ambulancia": "fuente", "emite": "fuente", "emitiendo": "fuente frecuencia", "observador": "observador",
         "semidesintegracion": "semidesintegracion periodo", "semivida": "semidesintegracion periodo", "inclinado": "plano angulo", "inclinacion": "plano angulo", "angulo": "angulo", "rozamiento": "rozamiento", "friccion": "rozamiento", "constante": "constante", "seccion": "area seccion", "grosor": "espesor diametro", "largo": "longitud", "larga": "longitud",
         "calienta": "temperatura", "ancho": "ancho anchura", "anchura": "ancho anchura", "indice": "indice", "agua": "", "vidrio": "", "espiras": "espiras", "vueltas": "espiras vueltas", "restitucion": "restitucion", "compresion": "compresion", "corte": "corte", "altura": "altura", "alto": "altura", "desde": "inicial", "hasta": "final", "gases": "escape", "expulsa": "escape", "velocidad": "velocidad", "reposo": "velocidad inicial"}


#: datos que solo se llenan si el enunciado nombra lo que son
_ONLY = {"altura_objeto_y_m": ("altura", "alto", "alta", "tamano", "mide"), "y_objeto_m": ("altura", "alto", "alta", "tamano", "mide"), "posicion_y_m": ("altura", "posicion", "centro"),
         "x0": ("inicial", "origen"), "velocidad_observador_m_s": ("observador", "oyente", "persona"), "velocidad_sonido_m_s": ("sonido",), "numero_lineas_iluminadas": ("iluminad",), "distancia_observacion_m": ("proximo", "ojo", "vision")}
_HEIGHTS = ("altura_objeto_y_m", "y_objeto_m")
_YEARS = {"año": (31557600.0, "s"), "año luz": (9.4607304725808e15, "m")}
_E = 1.602176634e-19
#: medio → índice de refracción (luz visible)
_MEDIA = {"aire": 1.0, "vacio": 1.0, "agua": 1.33, "vidrio": 1.5, "diamante": 2.42, "hielo": 1.31}
_ORDINALS = {"primer": 1, "segund": 2, "tercer": 3, "cuart": 4, "quint": 5, "sext": 6}
#: partícula → (masa en kg, carga en C)
_PARTICLES = {"proton": (1.67262192369e-27, _E), "electron": (9.1093837015e-31, -_E), "positron": (9.1093837015e-31, _E), "neutron": (1.67492749804e-27, 0.0), "alfa": (6.6446573357e-27, 2 * _E), "deuteron": (3.3435837724e-27, _E)}


_WORD_RE = re.compile(r"[a-z0-9]+")


@lru_cache(maxsize=4096)
def _fold_non_ascii(text: str) -> str:
    out = []
    for c in text:
        d = unicodedata.normalize("NFD", c)
        out.append(d[0].lower() if len(d) > 1 and unicodedata.combining(d[1]) else c.lower() if len(c.lower()) == 1 else c)
    return "".join(out)


def fold(text: str) -> str:
    """Minúsculas y sin tildes, con la misma longitud."""
    if text.isascii():
        return text.lower()
    return _fold_non_ascii(text)


@dataclass(frozen=True)
class Amount:
    """Una cantidad del enunciado y las palabras que la rodean."""

    text: str
    value: float
    unit: str
    before: tuple[str, ...]
    after: tuple[str, ...]
    sign: str = ""                                          # «m1» en «m1 = 2 kg»


@dataclass(frozen=True)
class Taken:
    """Un dato puesto desde el enunciado."""

    path: str
    label: str
    text: str
    value: float
    read: bool = False                                      # lo dice el enunciado, aunque no con ese texto seguido


@dataclass(frozen=True)
class Back:
    """Un problema al revés: el dato que hace que un resultado valga lo que dice el enunciado."""

    path: str                                               # el dato que se pide
    result: str                                             # el resultado que se conoce
    name: str
    text: str                                               # como lo dice el enunciado
    found: tuple[float, ...]                                # las soluciones, comprobadas por el motor
    leans: tuple[str, ...] = ()                             # datos que faltan y de los que depende


@dataclass(frozen=True)
class Reading:
    op: str
    case: str
    why: str
    entry: dict = field(hash=False)
    taken: tuple[Taken, ...] = ()
    missing: tuple[str, ...] = ()                           # claves que se quedan con el valor del ejemplo
    spare: tuple[str, ...] = ()                             # cantidades del enunciado que no encajan
    back: Back | None = None                                # si lo que se pregunta es un dato de la operación


_NUMBER = re.compile(r"(?<![\w.,])([-−+]?\d+(?:[.,]\d+)?)(?:\s*(?:[·x×*]\s*10\s*\^?\s*([-−]?\d+|[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)|[eE]([-+]?\d+)))?")
_UP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺−", "0123456789-+-")
_UNIT = re.compile(r"\s*([A-Za-zµμΩÅ°%][A-Za-záéíóúñµμΩÅ°%/·²³⁴⁻¹^0-9]*(?:/?\([^)]{1,14}\))?)")


_ORDINAL = re.compile(r"(\d+(?:[.,]\d+)?)(\s?)º(?=(\s?[Cc]\b)?)")


_HEAT = re.compile(r"\b(?:temperatura|calor|calent\w+|enfri\w+|calient\w+|hielo|hierv\w+|hervir|dilata\w*)\b")


def degrees(text: str) -> str:
    """Los grados escritos con la «º» del teclado («30º», «20 ºC») con su signo, «°». Lo demás («el 2º objeto») se deja como está."""
    def sign(m: re.Match) -> str:
        before = fold(text[max(0, m.start() - 70):m.start()]).rsplit(". ", 1)[-1]
        turn = (m[3] or len(m[1]) > 1 or re.search(r"angul|inclin|incid|forma|\bgir|fase|refract|refrac|elevacion|peralte|pendiente|latitud|temperatura|desvi", before)
                and re.search(r"(?:\b(?:de|a|en|es|son|mide|vale|forma|unos|y|hasta)|[=,(])\s*$", before))
        return f"{m[1]}{m[2]}°" if turn else m[0]

    text = _ORDINAL.sub(sign, text) if "º" in text else text
    if re.search(r"\d\s?grados\b", text) and _HEAT.search(fold(text)) and not re.search(r"angul|inclin|incid|refract|\bplano\b|\bgir|horizontal|vertical|latitud", fold(text)):      # «agua de 20 a 100 grados»: hablando de calor, son °C
        text = re.sub(r"(?<=\d)\s?grados\b(?:\s+(?:cent[ií]grados|celsius)\b)?", " °C", text, flags=re.IGNORECASE)
    return re.sub(r"(?<=\d)(\s?)°\s+C\b", r"\1°C", text)                   # «30 ° C» es una temperatura, no un ángulo


def _unit_at(text: str, at: int) -> tuple[str, int]:
    m = _UNIT.match(text, at)
    if not m:
        return "", at
    raw = m[1].rstrip("./·^")
    word = fold(raw)
    for plain in (word, word.removesuffix("s"), word.removesuffix("es")):
        if plain in _WORD_UNITS:
            rest = re.match(r"\s+(?:por|/)\s+(segundo|hora|minuto)(?:\s+(cuadrado|al cuadrado))?", fold(text[m.end():]))
            if rest:
                return f"{_WORD_UNITS[plain]}/{_WORD_UNITS[rest[1]]}{'²' if rest[2] else ''}", m.end() + rest.end()
            c = re.match(r"\s+(?:centigrados|celsius|c)\b", fold(text[m.end():])) if plain == "grado" else None
            return ("°C", m.end() + c.end()) if c else (_WORD_UNITS[plain], m.end())
    if word == "anos":
        light = re.match(r"\s+luz\b", fold(text[m.end():]))
        return ("año luz", m.end() + light.end()) if light else ("año", m.end())
    if raw == "c" and at == m.start(1):                      # «0,8c»
        return "c", m.end(1)
    if raw in _NOT_UNITS or parse_unidad(raw) is None and raw not in ("dB",):
        return "", at
    return raw, m.start(1) + len(raw)


#: «10^6» y «10⁻⁵» a secas, sin nada delante
_TEN = re.compile(r"\s*\^\s*\(?([-−]?\d+)\)?|([⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)")
#: «de 20 a 80 °C», «de 10, 20 y 30 Ω»: la unidad del último vale para todos
_SHARED = re.compile(r"(?:\s*,\s*[-−]?\d+(?:[.,]\d+)?(?=\s*[,y]))*\s+(?:a|y|hasta(?: los)?)\s+(?:de |los )?[-−]?\d+(?:[.,]\d+)?(?=\s*[A-Za-zµμΩÅ°%])")
_PURE = ("rozamiento", "indice", "coeficiente", "restitucion", "n", "emisividad", "numero")


_PI = re.compile(r"\s*·?\s*(?:π|pi\b)([²³])?(?![\w])(?:\s*/\s*(\d+)(?![\d.,]*\d))?")
_AFTER_PI = re.compile(r"\s*[·x×*]\s*10(?:\^\s*\(?([-−]?\d+)\)?|([⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+))")
#: «π/2 rad/s» y «π rad»: un π sin número delante
_BARE_PI = re.compile(r"(?<![\w·*π²³])(?<![·*] )(?:π|pi\b)(?![\w²³])(?:\s*/\s*(\d+)(?![\d.,]*\d))?")
_LINK = re.compile(r"(?:^\s*|[ ·*]\s*|\s+)([A-Za-zµμΩ°]{1,4})(?:([⁻⁺]?[¹²³⁴])|\^?\(?([-−]?[1-4])\)?)?(?![\w⁻⁰¹²³⁴⁵⁶⁷⁸⁹])")


def _chain_at(text: str, at: int) -> tuple[str, int] | None:
    """«5,2 m s⁻²» y «6,67·10⁻¹¹ N m² kg⁻²»: unidades seguidas con exponentes. Solo si alguno es negativo; si no, «5 m a» no se distingue."""
    up, down, here, end = [], [], at, None
    while m := _LINK.match(text[here:]):
        power = int((m[2] or m[3] or "1").translate(_UP))
        if parse_unidad(m[1]) is None:
            break
        here += m.end()
        (up if power > 0 else down).append(m[1] + {1: "", 2: "²", 3: "³", 4: "⁴"}[abs(power)])
        if power < 0:
            end = here
            unit = "·".join(up) or "1", "·".join(down)
    if end is None:
        return None
    return unit[0] + "/" + (f"({unit[1]})" if "·" in unit[1] else unit[1]), end


def amounts(text: str) -> list[Amount]:
    out: list[Amount] = []
    done = 0
    for m in sorted((*_NUMBER.finditer(text), *_BARE_PI.finditer(text)), key=lambda m: m.start()):
        if m.start() < done:
            continue
        bare = m.re is _BARE_PI
        if bare and not (_chain_at(text, m.end()) or _unit_at(text, m.end()))[0]:       # «π·r²» no es una cantidad
            continue
        power = "" if bare else (m[2] or "").translate(_UP) or m[3] or ""
        value, at = (math.pi / float(m[1] or 1), m.end()) if bare else (float(m[1].translate(_UP).replace(",", ".")) * 10.0 ** int(power or 0), m.end())
        if not bare and not power and m[1].lstrip("+-−") == "10" and (ten := _TEN.match(text, at)):
            value, at = math.copysign(10.0 ** int((ten[1] or ten[2]).translate(_UP)), value), ten.end()
        if not bare and (pi := _PI.match(text, at)):        # «10π² cm/s²», «3π/2 rad»
            value, at = value * math.pi ** (int(pi[1].translate(_UP)) if pi[1] else 1) / float(pi[2] or 1), pi.end()
            if ten := _AFTER_PI.match(text, at):            # «4π·10⁻⁷ N A⁻²»
                value, at = value * 10.0 ** int((ten[1] or ten[2]).translate(_UP)), ten.end()
        unit, end = _chain_at(text, at) or _unit_at(text, at)
        done = end
        if not unit and (more := _SHARED.match(text, at)) and not set(re.findall(r"[a-z]+", fold(text[:m.start()]))[-4:]) & set(_PURE):
            unit = _unit_at(text, more.end())[0]
        clause = re.split(r"[.;:?¿](?=\s|$)|[?¿]", text[:m.start()])[-1]
        sign = re.search(r"([A-Za-zα-ωΑ-Ω]\w{0,3})\s*=\s*$", text[:m.start()])
        tail = re.split(r"[.;,:?]", text[end:])[0]
        out.append(Amount(text[m.start():end].strip(), value, unit, tuple(re.findall(r"[a-z0-9]+", fold(clause)))[-7:], tuple(re.findall(r"[a-z0-9]+", fold(tail)))[:3], sign[1] if sign else ""))
    return out


@lru_cache(maxsize=1)
def _rules() -> list[tuple[str, str, list[tuple[tuple[str, ...], tuple[str, ...]]]]]:
    out = []
    for line in _RULES.strip().splitlines():
        head, _, tail = line.partition(" | ")
        op, _, case = head.partition(":")
        out.append((op, case, [(tuple(w for w in alt.split() if w[0] != "-"), tuple(w[1:] for w in alt.split() if w[0] == "-")) for alt in tail.split(";")]))
    return out


def _tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", fold(text)) if w not in _STOP and len(w) > 1]


@lru_cache(maxsize=1)
def _titles() -> tuple[dict[str, set[str]], dict[str, int]]:
    words = {op: set(_tokens(name + " " + " ".join(n for _v, n in casos(op)))) for op, name in TITLES.items()}
    count: dict[str, int] = {}
    for ws in words.values():
        for w in ws:
            count[w] = count.get(w, 0) + 1
    return words, count


def _scores(text: str) -> dict[tuple[str, str], tuple[float, str]]:
    words = _WORD_RE.findall(fold(text))
    word_set = set(words)
    found: dict[tuple[str, str], tuple[float, str]] = {}
    for op, case, alts in _rules():
        for need, never in alts:
            hits = []
            ok = True
            for n in need:
                if n in word_set:
                    hits.append(n)
                elif len(n) > 2:
                    h = next((w for w in words if w.startswith(n)), "")
                    if not h:
                        ok = False
                        break
                    hits.append(h)
                else:
                    ok = False
                    break
            if ok and not any(w.startswith(n) for n in never for w in words):
                score = 10.0 + 6.0 * len(need)
                if score > found.get((op, case), (0.0, ""))[0]:
                    found[(op, case)] = (score, ", ".join(dict.fromkeys(hits)))
    titles, count = _titles()
    said = set(_tokens(text))
    said_pref5 = {s[:5] for s in said if len(s) > 4}
    for op, ws in titles.items():
        if op in ("despeje_de_formulas", "ecuacion_de_onda", "cuerpos_en_el_plano"):  # esas las lee physics_phrases, que no supone datos
            continue
        both = {w for w in ws if w in said or (len(w) > 4 and w[:5] in said_pref5)}
        if both:
            extra = sum(4.0 / math.sqrt(count[w]) for w in both)
            mine = [k for k in found if k[0] == op]
            for k in mine:
                found[k] = (found[k][0] + extra, found[k][1])
            if not mine and extra >= 4.0 and (len(both) > 1 or max(map(len, both)) >= 8 and both <= said):
                found[(op, _case(op, said))] = (extra, ", ".join(sorted(both)))
    return found


def _case(op: str, said: set[str]) -> str:
    rows = [(len(said & set(_tokens(name))), -i, v) for i, (v, name) in enumerate(casos(op))]
    return max(rows)[2] if rows and max(rows)[0] else ""


def _fits(a: Amount, unit: str, key: str = "") -> float | None:
    if a.unit == "c":
        return a.value if key == "beta" else convertir(a.value * 299792458.0, "m/s", unit) if unit else None
    if a.unit in _YEARS:
        return convertir(a.value * _YEARS[a.unit][0], _YEARS[a.unit][1], unit) if unit else None
    if key == "densidad_lineas_por_mm":
        return a.value if not a.unit and a.after[:1] in (("lineas",), ("rendijas",), ("trazos",)) and a.after[-1].startswith(("milim", "mm")) else None
    if not unit:
        return a.value / 100 if a.unit == "%" else a.value if not a.unit else None
    if not a.unit:
        return None
    if key.startswith(("delta_T", "salto")) and (step := convertir_salto(a.value, a.unit)) is not None:
        return step if unit in ("K", "°C") else None         # 20 °C de diferencia son 20 K, no 293
    return convertir(a.value, a.unit, unit)


def _match(a: Amount, name: str, sign: str, key: str) -> float:
    label = {w[:6] for w in _tokens(name + " " + key.replace("_", " "))}
    near = [w for w in a.before if w not in _STOP or w in _SAME]
    score = 0.0
    for i, w in enumerate(reversed(near)):
        same = {w, *_SAME.get(w, "").split()} | ({"velocidad", "inicial"} if w.startswith("lanz") else set())
        hit = sum(s[:6] in label for s in same if s)
        score += hit * (3.0 / (1 + i))
    for w in a.after:
        if w not in _STOP and ({w, *_SAME.get(w, "").split()} and any(s[:6] in label for s in {w, *_SAME.get(w, "").split()} if s)):
            score += 2.5
    if a.before[-2:] == ("objeto", "de") and key in _HEIGHTS:          # «un objeto de 5 cm»: su tamaño, no dónde está
        score += 8
    if a.sign and fold(a.sign) in {fold(sign), fold(key), fold(key.split("_")[0]), fold(sign.translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")))}:
        score += 12
    elif a.sign and fold(a.sign) == fold(_family(key)):
        score += 6
    return score


def _family(key: str) -> str:
    """La clave sin su número o letra: diametro_1_m y diametro_2_m son la misma."""
    return re.sub(r"(?<=[_a-zA-Z])\d(?=_|$)|_[AB](?=_|$)", "", key)


#: la magnitud que se da por supuesta con esa unidad cuando no se nombra
_USUAL = ("v0", "v", "velocidad_1_m_s", "masa_kg", "m_kg", "m", "T", "T_inicial_K", "L", "longitud_L_m", "R", "ancho_pozo_nm", "t", "t_s", "posicion_objeto_s_m", "delta_T")


def _usual(free: list) -> list:
    return [p for u in _USUAL for p in free if p[0] == u][:1]


def fill(op: str, case: str, text: str, unknown: str = "", apart: int = -1) -> tuple[dict, tuple[Taken, ...], tuple[str, ...], tuple[str, ...]]:
    """Los datos del caso con los del enunciado puestos; qué se ha puesto, qué falta y qué sobra.

    ``unknown`` es el dato que se busca y no se rellena; ``apart``, la cantidad del enunciado que no es un dato sino un resultado.
    """
    entry = datos(op, case)
    chosen = VARIANTES[op][0] if op in VARIANTES else ""
    keys = [k for k, v in entry.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and k != unknown]
    found = amounts(text)
    pairs = []
    for i, a in enumerate(found):
        if i == apart:
            continue
        for j, k in enumerate(keys):
            t = term(k, op)
            v = _fits(a, t.unit, k)
            if k in _ONLY and not (a.before[-2:] == ("objeto", "de") and k in _HEIGHTS) and not any(w.startswith(o) for w in (*a.before, *a.after) for o in _ONLY[k]):
                continue
            if k == "t_s" and "periodo" in a.before:
                continue
            if v is not None:
                near = _match(a, t.name, t.symbol, k)
                if a.unit or near >= 1.5 or k == "densidad_lineas_por_mm":
                    pairs.append((near, -i, -j, i, k, v))
    used, taken = {apart} - {-1}, {}
    for near, _i, _j, i, k, v in sorted(pairs, reverse=True):
        if near > 0 and i not in used and k not in taken:
            used.add(i)
            taken[k] = (i, v)
    for i, a in enumerate(found):                           # sin palabras que lo digan: solo si no hay duda
        free = [(k, v) for near, _i, _j, n, k, v in pairs if n == i and k not in taken]
        if i in used or not free:
            continue
        kin = [p for p in free if _family(p[0]) in {_family(k) for k in taken}]
        rivals = [n for n in range(len(found)) if n != i and n not in used and any(p[3] == n and p[4] == free[-1][0] for p in pairs)]
        same = len({_family(k) for k, _v in free}) == 1     # m₁ y m₂: en el orden en que se cuentan
        if len(free) == 1 or same or len(kin) == 1 or not rivals and _usual(free):
            k, v = min(free, key=lambda p: keys.index(p[0])) if same else kin[0] if len(kin) == 1 else _usual(free)[0]
            used.add(i)
            taken[k] = (i, v)
    out = dict(entry)
    for k, (_i, v) in taken.items():
        out[k] = int(v) if isinstance(entry[k], int) and v == int(v) else v
    if "posicion_objeto_s_m" in taken and out["posicion_objeto_s_m"] > 0:          # el motor pone el objeto a la izquierda
        out["posicion_objeto_s_m"] *= -1
    if "s_objeto_m" in taken and out["s_objeto_m"] > 0:
        out["s_objeto_m"] *= -1
    if "distancia_focal_f_m" in taken and out["distancia_focal_f_m"] > 0 and re.search(r"divergente|biconcava", fold(text)) and "convergente" not in fold(text):
        out["distancia_focal_f_m"] *= -1                    # la de una lente divergente es negativa
    if "radio_curvatura_R_m" in taken and out["radio_curvatura_R_m"] > 0 and re.search(r"espejo[^.]{0,30}concav", fold(text)):
        out["radio_curvatura_R_m"] *= -1                    # el centro de un espejo cóncavo está delante, como el objeto
    if "en_kelvin" in out and any(found[i].unit in ("°C", "K") for i, _v in taken.values()):
        out["en_kelvin"] = all(found[i].unit != "°C" for i, _v in taken.values())
        for k, (i, _v) in taken.items():
            if found[i].unit in ("°C", "K"):                # en la escala de la casilla
                out[k] = convertir(found[i].value, found[i].unit, "K" if out["en_kelvin"] else "°C")
    if "en_kmh" in out and (fast := [k for k, (i, _v) in taken.items() if term(k, op).unit == "m/s"]):
        out["en_kmh"] = all(found[taken[k][0]].unit == "km/h" for k in fast)
        for k in fast:
            out[k] = convertir(out[k], "m/s", "km/h" if out["en_kmh"] else "m/s")
    rows = [Taken(k, term(k, op).name, found[i].text, out[k]) for k, (i, _v) in sorted(taken.items(), key=lambda p: p[1][0])]
    rows += _implied(op, out, taken, text)
    rows += _lists(op, out, found, used, text)
    warm = [(i, a) for i, a in enumerate(found) if a.unit in ("°C", "K", "°F")]
    if "delta_T" in out and len(warm) == 2:                 # dos temperaturas y el dato es su diferencia
        out["delta_T"] = abs(convertir(warm[0][1].value, warm[0][1].unit, "K") - convertir(warm[1][1].value, warm[1][1].unit, "K"))
        rows = [r for r in rows if r.path != "delta_T"] + [Taken("delta_T", term("delta_T", op).name, f"{warm[0][1].text} y {warm[1][1].text}", out["delta_T"], True)]
        used.update(i for i, _a in warm)
    given = {r.path for r in rows}
    missing = tuple(k for k in entry if k not in given and k != chosen and not isinstance(entry[k], (str, bool)))
    return out, tuple(rows), missing, tuple(a.text for i, a in enumerate(found) if i not in used and (a.unit or len(a.text) > 1))


def _implied(op: str, out: dict, taken: dict, text: str) -> list[Taken]:
    """Lo que el enunciado dice sin número: una partícula conocida, algo en reposo, un solo coeficiente de rozamiento."""
    said, rows = fold(text), []

    def put(key: str, value: float, why: str) -> None:
        out[key] = value
        rows.append(Taken(key, term(key, op).name, why, value))

    kind = next((p for p in _PARTICLES if re.search(rf"\b{p}(?:es)?\b", said)), "")
    if kind:
        for keys, value in ((("m", "m_kg", "masa_kg", "masa_m_kg"), _PARTICLES[kind][0]), (("q", "q_C", "carga_q_C", "carga_C"), _PARTICLES[kind][1])):
            for k in keys:
                if k in out and k not in taken:
                    put(k, value, kind.replace("proton", "protón").replace("electron", "electrón"))
    if re.search(r"\breposo\b|\bdeja(?:n)? caer\b|\barranca\b|\bparad[oa]\b", said):
        for k in ("v2_inicial_m_s", "v0"):
            if k in out and k not in taken and isinstance(out[k], (int, float)):
                put(k, 0.0, "parte del reposo")
                break
    media = [m for m in re.findall(r"\b(?:del|de|desde|en|al|a) (?:el |la |un )?(" + "|".join(_MEDIA) + r")\b", said)]
    if {"n1", "n2"} <= set(out):
        for k, m in zip(("n1", "n2"), media):
            if k not in taken:
                put(k, _MEDIA[m], m)
    nth = next((n for w, n in _ORDINALS.items() if re.search(rf"\b{w}\w* (?:armonic|orden|nivel|modo)|\b(?:orden|nivel|armonico) {w}", said)), 0)
    if not nth and re.search(r"\bfundamental\b", said):
        nth = 1
    for k in ("armonico_n", "orden_m", "nivel_n"):
        if nth and k in out and k not in taken:
            put(k, nth, "lo dice con palabras")
    for i, side in enumerate("AB"):                         # «200 g de agua»
        k = f"calor_especifico_{side}_J_kgK"
        if k in out and k not in taken and said.count("agua") > i:
            put(k, 4186.0, "agua")
    if op == "cambio_fase_energia" and "hielo" in said:
        for k, x in (("cp_liquido_J_kgK", 2090.0), ("T_fusion_K", 273.15), ("calor_latente_J_kg", 334000.0), ("cp_vapor_J_kgK", 4186.0)):
            if k not in taken:
                put(k, x, "hielo que funde")
    still, moving = "coeficiente_rozamiento_estatico", "coeficiente_rozamiento_cinetico"
    if {still, moving} <= set(out) and (still in taken) != (moving in taken) and not re.search(r"estatic|cinetic|dinamic", said):
        a, b = (still, moving) if still in taken else (moving, still)
        put(b, out[a], "el mismo que el otro coeficiente")
    return rows


def _lists(op: str, out: dict, found: list[Amount], used: set[int], text: str) -> list[Taken]:
    """Datos que son una lista: varias resistencias, varios condensadores, varias cargas en fila."""
    rows = []
    for k, v in out.items():
        if isinstance(v, list) and v and all(isinstance(x, (int, float)) for x in v) and k not in ("punto", "pos") and term(k, op).unit:
            fit = [(i, _fits(a, term(k, op).unit)) for i, a in enumerate(found) if i not in used]
            fit = [(i, x) for i, x in fit if x is not None]
            if len(fit) >= 2:
                out[k] = [x for _i, x in fit]
                used.update(i for i, _x in fit)
                rows.append(Taken(k, term(k, op).name, "; ".join(found[i].text for i, _x in fit), float(len(fit)), True))
    if op == "trabajo_y_potencia" and isinstance(out.get("F"), list):
        left = {u: next(((i, x) for i, a in enumerate(found) if i not in used and a.unit and (x := convertir(a.value, a.unit, u)) is not None), None) for u in ("N", "m", "rad")}
        if left["N"] and left["m"]:
            turn = left["rad"][1] if left["rad"] else 0.0
            out.update(F=[left["N"][1] * math.cos(turn), left["N"][1] * math.sin(turn), 0.0], r_inicial=[0.0] * 3, r_final=[left["m"][1], 0.0, 0.0])
            used.update(p[0] for p in left.values() if p)
            rows.append(Taken("F", "Fuerza, con su ángulo", " y ".join(found[p[0]].text for p in (left["N"], left["rad"]) if p), left["N"][1], True))
            rows.append(Taken("r_final", "Desplazamiento, sobre el eje x", found[left["m"][0]].text, left["m"][1]))
            rows.append(Taken("r_inicial", "Punto de partida", "el origen", 0.0))
    charges = [(i, convertir(a.value, a.unit, "C")) for i, a in enumerate(found) if i not in used and a.unit]
    charges = [(i, q) for i, q in charges if q is not None]
    if isinstance(out.get("cargas"), list) and isinstance(out["cargas"][0], dict) and "pos" in out["cargas"][0] and len(charges) >= 2:
        gap = next(((i, x) for i, a in enumerate(found) if i not in used and a.unit and (x := convertir(a.value, a.unit, "m")) is not None), None)
        if gap:
            dim = len(out["cargas"][0]["pos"])
            out["cargas"] = [{**out["cargas"][0], "q": q, "pos": [n * gap[1], *[0.0] * (dim - 1)]} for n, (_i, q) in enumerate(charges)]
            used.update([gap[0], *(i for i, _q in charges)])
            rows.append(Taken("cargas", "Cargas, en fila sobre el eje x", "; ".join(found[i].text for i in [*(i for i, _q in charges), gap[0]]), float(len(charges)), True))
            if "punto" in out and re.search(r"punto medio|centro|mitad", fold(text)):
                out["punto"] = [(len(charges) - 1) * gap[1] / 2, *[0.0] * (dim - 1)]
                rows.append(Taken("punto", "Punto", "el punto medio", out["punto"][0]))
    return rows


def detect(text: str, limit: int = 5) -> list[Reading]:
    from academic_core.application.physics_inverse import turned      # aquí, porque esos módulos usan este
    from academic_core.application.physics_phrases import answers, by_topic

    if not text.strip():
        return []
    text = degrees(whole_amounts(bare_statement(re.sub(r"\s+", " ", text))))
    scored = []
    for (op, case), (score, why) in _scores(text).items():
        case = case or (casos(op)[0][0] if casos(op) else "")
        entry, taken, missing, spare = fill(op, case, text)
        scored.append((score + 3.0 * len(taken) - 2.0 * len(spare) - 0.4 * len(missing), Reading(op, case, why, entry, taken, missing, spare)))
    scored.sort(key=lambda p: -p[0])
    for i, (score, r) in enumerate(scored[:limit]):         # ¿pregunta por un dato en vez de por un resultado?
        if r.case == "descarrega" and re.search(r"\bcargad[oa]\b", fold(text)):       # «cargado a 10 V» es el dato, no el resultado
            continue
        if back := turned(r.op, r.case, text, r.why):
            scored[i] = (score + 3.0 * (len(back.taken) + 2 - len(r.taken)) - 2.0 * (len(back.spare) - len(r.spare)), back)
    if any(a.unit for a in amounts(text)):                  # donde no cabe ningún dato del enunciado se contestaría solo con el ejemplo
        scored = [p for p in scored if p[1].taken or p[1].back or not p[1].spare]
    if re.search(r"\bprisma", fold(text)):                  # el ángulo de un prisma sin usar: se contestaría como si fuera una sola cara
        scored = [p for p in scored if not any(re.search(r"\d ?[°º]$", x) for x in p[1].spare)]
    scored.sort(key=lambda p: -p[0])
    out, seen = [], set()
    for _s, r in scored:
        if (r.op, r.case) not in seen:
            seen.add((r.op, r.case))
            out.append(r)
    if topic := by_topic(text):                             # va delante salvo que lo primero ya conteste lo mismo
        out.insert(1 if out and answers(out[0], topic) else 0, topic)
    if not re.search(r"capacidad|condensador|carga|potencial|electri|faradi|tension|\bv\b", fold(text)):       # «volumen de una esfera de 3 cm» no pide su capacidad eléctrica
        out = [r for r in out if r.op != "capacitat_geometries_fonamentals"]
    if re.search(r"\bse descarg", fold(text)):              # un condensador que se vacía no se está cargando
        out = [r for r in out if r.case != "carrega"]
    from academic_core.application.physics_networks import only_what_it_is
    return only_what_it_is(text, out)[:limit]


__all__ = ["Amount", "Back", "EXAMPLES", "Reading", "Taken", "amounts", "detect", "fill", "fold"]
