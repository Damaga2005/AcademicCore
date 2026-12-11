# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: asistente de enunciado (recomendar operacion + borrador de datos).

Determinista y sin red: puntua las operaciones registradas contra el
texto del enunciado (identificador, modulo, docstring, claves de la
muestra canonica y alias curados ES/CA) y extrae numeros con unidad y
contexto asignandolos a las claves de la muestra solo cuando la unidad
o el contexto los identifican sin ambiguedad. Nunca inventa datos: lo
no asignado vuelve en `sin_asignar` y lo no cubierto en `faltantes`.
No interpreta figuras ni PDF y no es una operacion del registro.
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass

from academic_core.domain.circuits.physics.calculadoras import OPERACIONES
from academic_core.domain.circuits.physics.muestras import MUESTRAS

_STOP = {
    "de", "del", "la", "el", "los", "las", "un", "una", "en", "con", "por",
    "para", "que", "se", "su", "al", "es", "como", "mas", "pero", "sus",
    "les", "els", "amb", "una", "per", "dels", "una", "que", "del",
}

# Frase normalizada (sin acentos) -> operaciones a las que apunta.
ALIAS: dict[str, tuple[str, ...]] = {
    "cruce del rio": ("cruce_rio_relativo",),
    "cruzar el rio": ("cruce_rio_relativo",),
    "rio": ("cruce_rio_relativo",),
    "barca": ("cruce_rio_relativo",),
    "curva peraltada": ("curva_peraltada_rozamiento",),
    "muro de la muerte": ("curva_peraltada_rozamiento",),
    "pendulo vertical": ("pendulo_vertical_huygens",),
    "pendulo": ("pendulo_vertical_huygens",),
    "cupula esferica": ("despegue_cupula_esferica",),
    "lennard": ("potencial_lennard_jones",),
    "escalera apoyada": ("escalera_apoyada_estatica",),
    "atwood": ("atwood_con_inercia_polea",),
    "polea": ("atwood_con_inercia_polea",),
    "billar": ("rodadura_billar",),
    "centro de masas": ("centro_de_masas_discreto",),
    "steiner": ("teorema_steiner",),
    "momento de inercia": ("momento_inercia_geometrias", "teorema_steiner"),
    "choque elastico": ("colision_dos_cuerpos_1d",),
    "colision elastica": ("colision_dos_cuerpos_1d",),
    "efecto doppler": ("calculadora_doppler_acustic",),
    "doppler": ("calculadora_doppler_acustic",),
    "cuerda vibrante": ("calculadora_ona_mecanica_corda",),
    "tubos sonoros": ("calculadora_ones_estacionaries_tubs",),
    "decibelios": ("calculadora_acustica_i_decibels",),
    "equilibrio termico": ("equilibrio_termico_contacto",),
    "principio cero": ("equilibrio_termico_contacto",),
    "conduccion termica": ("conduccion_termica_fourier",),
    "ciclo otto": ("ciclo_otto",),
    "ciclo carnot": ("ciclo_carnot",),
    "ciclo diesel": ("calculadora_termodinamica_processos_cicles_general",),
    "entropia de boltzmann": ("entropia_boltzmann",),
    "entropia": ("variacion_entropia_gas_ideal",),
    "maxwell-boltzmann": ("distribucion_maxwell_boltzmann_velocidades",),
    "atmosfera barometrica": ("atmosfera_barometrica_distribucion",),
    "gas ideal": ("gas_ideal_estado",),
    "ley de los gases": ("gas_ideal_estado",),
    "efecto fotoelectrico": ("calculadora_efecte_fotoelectric_compton",),
    "fotoelectrico": ("calculadora_efecte_fotoelectric_compton",),
    "compton": ("calculadora_efecte_fotoelectric_compton",),
    "cuerpo negro": ("calculadora_radiacio_cos_negre_planck",),
    "stefan-boltzmann": ("radiacion_stefan_boltzmann",),
    "ley de wien": ("ley_desplazamiento_wien",),
    "schrodinger": ("calculadora_schrodinger_pou_i_tunel",),
    "efecto tunel": ("calculadora_schrodinger_pou_i_tunel",),
    "pozo infinito": ("calculadora_schrodinger_pou_i_tunel",),
    "pozo de potencial": ("analisis_pozo_potencial_1d",),
    "semiconductor": ("calculadora_semiconductors_fermi_i_dopatge",),
    "nivel de fermi": ("calculadora_semiconductors_fermi_i_dopatge",),
    "fuerza de lorentz": ("forca_lorentz_particula_i_fil",),
    "selector de velocidades de wien": ("selector_velocitats_wien",),
    "ciclotron": ("ciclotro_energia_i_frequencia",),
    "efecto hall": ("moment_dipolar_magnetic_i_efecte_hall",),
    "ley de faraday": ("llei_faraday_camp_induit_no_conservatiu",),
    "fem inducida": ("llei_faraday_camp_induit_no_conservatiu",),
    "varilla movil": ("fem_moviment_vareta_rails_frenat",),
    "railes": ("fem_moviment_vareta_rails_frenat",),
    "autoinduccion": ("autoinduccio_geometries_canoniques",),
    "inductancia mutua": ("inductancia_mutua_solenoides",),
    "circuito rl": ("transitori_circuit_rl_i_superconductivitat",),
    "corriente de desplazamiento": ("corrent_desplacament_camp_induit_condensador",),
    "vector de poynting": ("vector_poynting_i_intensitat",),
    "presion de radiacion": ("pressio_radiacio_i_propulsio_fotonica",),
    "dipolo": ("dipol_electric_eixos",),
    "condensador": ("capacitat_geometries_fonamentals",),
    "ley de kirchhoff": ("lleis_kirchhoff_malles_nusos",),
    "circuito rc": ("transitori_circuit_rc_carrega_descarrega",),
    "galvanometro": ("adaptacio_galvanometre_amperimetre_voltimetre",),
    "ley de snell": ("calculadora_snell_reflexio_total",),
    "reflexion total": ("calculadora_snell_reflexio_total",),
    "lente delgada": ("calculadora_lents_primes_i_dioptres",),
    "matriz abcd": ("calculadora_optica_matricial_abcd",),
    "experimento de young": ("calculadora_interferencia_young_films",),
    "young": ("calculadora_interferencia_young_films",),
    "difraccion": ("calculadora_difraccio_fraunhofer_i_xarxes",),
    "ley de malus": ("calculadora_polaritzacio_malus_brewster",),
    "brewster": ("calculadora_polaritzacio_malus_brewster",),
    "tiro parabolico": ("calculadora_cinematica_mru_mrua_parabolico",),
    "movimiento circular uniforme": ("calculadora_moviment_circular_mcu_mcua",),
    "maniobra de hohmann": ("calculadora_maniobres_hohmann",),
    "hohmann": ("calculadora_maniobres_hohmann",),
    "kepler": ("calculadora_gravitacio_kepler_orbites",),
    "efecto bernoulli": ("calculadora_hidrodinamica_bernoulli_poiseuille",),
    "principio de arquimedes": ("calculadora_hidrostatica_arquimedes",),
    "dilatacion del tiempo": ("calculadora_fisica_relativista_especial",),
    "relatividad especial": ("calculadora_fisica_relativista_especial",),
    "semidesintegracion": ("calculadora_fisica_nuclear_i_particules",),
    "defecto de masa": ("calculadora_fisica_nuclear_i_particules",),
    "propagacion de errores": ("propagacion_errores",),
    "oscilador armonico": ("oscilador_armonico_simple",),
    "oscilador amortiguado": ("oscilador_amortiguado",),
    "oscilador forzado": ("oscilador_forzado_estacionario",),
    "friccion viscosa": ("friccion_viscosa_1d",),
    "radar": ("radar_pulsat_abast_atenuacio_i_ambiguitat",),
    "guia de ondas": ("calculadora_guia_ones_rectangular_i_slab",),
    "medios con perdidas": ("calculadora_medis_amb_perdues_general",),
}

# Palabra de contexto -> fragmentos de clave que puede identificar.
_ALIAS_CLAVE: dict[str, frozenset[str]] = {
    w: frozenset(v.split())
    for w, v in {
        "masa": "m masa",
        "velocidad": "v v0 velocidad",
        "rapidez": "v v0",
        "angulo": "angulo theta",
        "ancho": "ancho",
        "altura": "altura h v0",
        "nivel": "nivel",
        "barrera": "barrera v0",
        "energia": "e energia",
        "particula": "particula",
        "radio": "radio r",
        "tiempo": "tiempo t",
        "corriente": "i corriente",
        "carga": "q carga",
        "frecuencia": "frecuencia f",
        "longitud": "longitud l",
        "densidad": "densidad rho",
        "temperatura": "temperatura t",
    }.items()
}

_GRUPOS: tuple[dict[str, float], ...] = (
    {"m": 1.0, "cm": 0.01, "mm": 0.001, "nm": 1e-9, "km": 1000.0},
    {"kg": 1.0, "g": 1e-3, "mg": 1e-6},
    {"s": 1.0, "min": 60.0, "h": 3600.0},
    {"m/s": 1.0, "km/h": 1.0 / 3.6, "cm/s": 0.01},
    {"j": 1.0, "ev": 1.602176634e-19, "kev": 1.602176634e-16},
    {"rad": 1.0, "deg": math.pi / 180.0},
)

_NUM_RE = re.compile(
    r"(?P<num>[-+]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][-+]?\d+)?)"
    r"(?:\s*(?P<unit>km/h|m/s|cm/s|nm|µm|um|mm|cm|km|kg|mg|ev|kev|kj|kn|kw|kv|mhz|khz|hz|rad|deg|grados?|min|°c|°|%|[a-z])(?![a-záéíóúü]))?",
    re.IGNORECASE,
)


def _normalizar(texto: str) -> str:
    descomp = unicodedata.normalize("NFKD", texto)
    sin = "".join(c for c in descomp if not unicodedata.combining(c))
    return sin.lower()


def _tokens(texto: str) -> set[str]:
    return {
        t for t in re.findall(r"[a-z0-9]+", _normalizar(texto))
        if len(t) >= 2 and t not in _STOP
    }


@dataclass(frozen=True)
class Sugerencia:
    operacion: str
    puntuacion: int
    terminos: tuple[str, ...]


@dataclass(frozen=True)
class Extraccion:
    entrada: dict
    faltantes: tuple[str, ...]
    sin_asignar: tuple[str, ...]


@dataclass(frozen=True)
class BorradorEnunciado:
    candidatos: tuple[Sugerencia, ...]
    operacion: str | None
    entrada_extraida: dict
    faltantes: tuple[str, ...]
    sin_asignar: tuple[str, ...]


_INDICE: dict[str, tuple[set[str], set[str], set[str], set[str]]] | None = None


def _indice() -> dict[str, tuple[set[str], set[str], set[str], set[str]]]:
    global _INDICE
    if _INDICE is not None:
        return _INDICE
    indice = {}
    for op, fn in OPERACIONES.items():
        id_tok = set(op.split("_"))
        mod_tok = set(fn.__module__.rsplit(".", 1)[-1].split("_"))
        doc = (fn.__doc__ or "")[:400]
        doc_tok = {t for t in _tokens(doc) if len(t) >= 4}
        key_tok: set[str] = set()
        plantilla = MUESTRAS[op] if op in MUESTRAS else {}
        for clave in plantilla:
            key_tok.update(clave.split("_"))
        indice[op] = (id_tok, mod_tok, doc_tok, key_tok)
    _INDICE = indice
    return indice


def recomendar_operaciones(texto: str, limite: int = 5) -> tuple[Sugerencia, ...]:
    """Operaciones que mejor casan con el texto, de mayor a menor puntuacion."""
    if not texto or not texto.strip() or limite <= 0:
        return ()
    normal = _normalizar(texto)
    consulta = _tokens(texto)
    puntuaciones: dict[str, int] = {}
    terminos: dict[str, set[str]] = {}

    def suma(op: str, puntos: int, termino: str) -> None:
        if op in OPERACIONES:
            puntuaciones[op] = puntuaciones[op] + puntos if op in puntuaciones else puntos
            terminos.setdefault(op, set()).add(termino)

    for frase, ops in ALIAS.items():
        if re.search(r"\b" + re.escape(frase) + r"\b", normal):
            for op in ops:
                suma(op, 10 + 2 * len(frase.split()), frase)

    indice = _indice()
    for op, (id_tok, mod_tok, doc_tok, key_tok) in indice.items():
        puntos = 0
        ganadores: set[str] = set()
        for tok in consulta:
            peso = 0
            if tok in id_tok:
                peso = 3
            elif tok in mod_tok or tok in key_tok:
                peso = 2
            elif tok in doc_tok:
                peso = 1
            if peso:
                puntos += peso
                ganadores.add(tok)
        if puntos:
            suma(op, puntos, " ".join(sorted(ganadores)))

    ordenadas = sorted(puntuaciones.items(), key=lambda kv: (-kv[1], kv[0]))
    return tuple(
        Sugerencia(op, pts, tuple(sorted(terminos[op]))) for op, pts in ordenadas[:limite]
    )


def _unidad_clave(clave: str) -> str | None:
    if "_" not in clave:
        return None
    sufijo = clave.rsplit("_", 1)[-1].lower()
    for grupo in _GRUPOS:
        if sufijo in grupo:
            return sufijo
    return None


def _grupo(unidad: str) -> dict[str, float] | None:
    for grupo in _GRUPOS:
        if unidad in grupo:
            return grupo
    return None


def _nivel_contexto(clave: str, contexto: set[str]) -> int:
    """2 = todos los tokens de la clave estan en el contexto; 1 = alias parcial; 0 = nada."""
    trozos = set(clave.split("_"))
    unidad = _unidad_clave(clave)
    if unidad:
        trozos.discard(unidad)
    if trozos and trozos <= contexto:
        return 2
    for palabra in contexto:
        fragmentos = _ALIAS_CLAVE[palabra] if palabra in _ALIAS_CLAVE else ()
        for frag in fragmentos:
            if frag == clave or frag in trozos or clave.startswith(frag + "_"):
                return 1
    return 0


@dataclass
class _Candidato:
    texto: str
    valor: float
    unidad: str
    contexto: set[str]
    palabras: tuple[str, ...]


def _candidatos(texto: str) -> list[_Candidato]:
    salida: list[_Candidato] = []
    for m in _NUM_RE.finditer(texto):
        crudo = m.group("num")
        try:
            valor = float(crudo.replace(",", "."))
        except ValueError:
            continue
        unidad_raw = m.group("unit") or ""
        unidad = unidad_raw.strip().lower()
        if unidad in ("um", "µm"):
            unidad = "um"
        if unidad in ("°", "grados", "grado"):
            unidad = "deg"
        if unidad == "°c":
            unidad = ""
        palabras = tuple(re.findall(r"[a-z0-9]+", _normalizar(texto[: m.start()])))
        previas = {p for p in palabras[-8:] if len(p) >= 2 and p not in _STOP}
        salida.append(_Candidato(m.group(0).strip(), valor, unidad, previas, palabras[-6:]))
    return salida


def extraer_datos(texto: str, operacion: str) -> Extraccion:
    """Asigna numeros del texto a las claves de la muestra de `operacion`."""
    if operacion not in MUESTRAS:
        raise ValueError(f"operacion no registrada o sin muestra: {operacion}")
    plantilla = MUESTRAS[operacion]
    candidatos = _candidatos(texto)
    pares: list[tuple[int, int, str, float]] = []
    for idx, cand in enumerate(candidatos):
        for clave in plantilla:
            nivel = _nivel_contexto(clave, cand.contexto)
            valor = cand.valor
            unidad_clave = _unidad_clave(clave)
            if cand.unidad:
                grupo = _grupo(cand.unidad) if cand.unidad != "um" else None
                if grupo is None:
                    if cand.unidad in ("um", "µm"):
                        grupo = _GRUPOS[0]
                        cand_unidad = "um"
                    else:
                        continue
                else:
                    cand_unidad = cand.unidad
                if unidad_clave is None:
                    if nivel == 0:
                        continue
                    puntos = 2 + nivel
                elif unidad_clave in grupo:
                    if cand_unidad == "um":
                        factor = 1e-6
                    else:
                        factor = grupo[cand_unidad]
                    valor = cand.valor * factor / grupo[unidad_clave]
                    puntos = 3 + nivel
                else:
                    continue
            else:
                if nivel == 0:
                    continue
                puntos = 1 + nivel
            pares.append((puntos, idx, clave, valor))
    pares.sort(key=lambda p: (-p[0], p[1], p[2]))
    entrada: dict[str, float | int] = {}
    usados: set[int] = set()
    for _puntos, idx, clave, valor in pares:
        if idx in usados or clave in entrada:
            continue
        usados.add(idx)
        if (clave == "n" or clave.endswith("_n") or "nivel" in clave) and float(valor).is_integer():
            entrada[clave] = int(valor)
        else:
            entrada[clave] = valor
    sin_asignar = tuple(
        f"{c.texto} (contexto: {' '.join(c.palabras)})"
        for i, c in enumerate(candidatos) if i not in usados
    )
    faltantes = tuple(k for k in plantilla if k not in entrada)
    return Extraccion(entrada, faltantes, sin_asignar)


def proponer_borrador(texto: str, limite: int = 5) -> BorradorEnunciado:
    """Sugerencia principal + datos extraidos para esa operacion."""
    candidatos = recomendar_operaciones(texto, limite=limite)
    if not candidatos:
        return BorradorEnunciado((), None, {}, (), ())
    operacion = candidatos[0].operacion
    ext = extraer_datos(texto, operacion)
    return BorradorEnunciado(candidatos, operacion, ext.entrada, ext.faltantes, ext.sin_asignar)