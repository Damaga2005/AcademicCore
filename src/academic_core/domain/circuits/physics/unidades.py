# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: adaptador al motor comun de unidades (CORE-002, §9.3.3).

Las dimensiones y factores de los tokens simples salen del motor comun
``domain/circuits/units.py`` (`parse_unit`); este modulo solo anade el
parseo de cadenas compuestas de aula (``m/s``, ``kg/m3``, ``rad/s2``...)
y los tokens escolares que el motor no registra (``eV``, ``MeV``,
``cal``, ``atm``, ``bar``, ``kPa``, ``rpm``, ``rev``, ``deg``/grados,
``%``, ``mol``, ``min``, ``d``, imperiales (``in``/``ft``/``yd``/``mi``), ``cd``/``lm``/``lx``, ``T``/``Wb``, ``torr``/``psi``, ``hp``/``CV``, ``Ah``/``mAh``, ``grad``, ``ha``/``L``/``gal``, ``°F`` afine (como ``°C``) y la hora ``h`` — el motor reserva ``h``/``H``
para el henry, aqui ``h`` minuscula es hora y ``H`` sigue siendo henry).
"""

from __future__ import annotations

import math
import re

from academic_core.domain.circuits.units import parse_unit

_ADIM = (0, 0, 0, 0, 0, 0, 0)
_TIME = (0, 0, 1, 0, 0, 0, 0)
_ENERGY = (1, 2, -2, 0, 0, 0, 0)
_PRESSURE = (1, -1, -2, 0, 0, 0, 0)
_FREQ = (0, 0, -1, 0, 0, 0, 0)
_AMOUNT = (0, 0, 0, 0, 0, 1, 0)
_TEMP = (0, 0, 0, 0, 1, 0, 0)
_OHM = (1, 2, -3, -2, 0, 0, 0)
_LENGTH = (0, 1, 0, 0, 0, 0, 0)
_MASS = (1, 0, 0, 0, 0, 0, 0)
_CHARGE = (0, 0, 1, 1, 0, 0, 0)
_TESLA = (1, 0, -2, -1, 0, 0, 0)
_WEBER = (1, 2, -2, -1, 0, 0, 0)
_LUM = (0, 0, 0, 0, 0, 0, 1)
_LUX = (0, -2, 0, 0, 0, 0, 1)
_AREA = (0, 2, 0, 0, 0, 0, 0)
_VOL = (0, 3, 0, 0, 0, 0, 0)
_POWER = (1, 2, -3, 0, 0, 0, 0)

_ESPECIALES: dict[str, tuple[tuple[int, ...], float]] = {
    "ev": (_ENERGY, 1.602176634e-19),
    "mev": (_ENERGY, 1.602176634e-13),
    "cal": (_ENERGY, 4.184),
    "atm": (_PRESSURE, 101325.0),
    "bar": (_PRESSURE, 1e5),
    "kpa": (_PRESSURE, 1000.0),
    "mpa": (_PRESSURE, 1e6),
    "pa": (_PRESSURE, 1.0),
    "rpm": (_FREQ, 2.0 * math.pi / 60.0),
    "rev": (_ADIM, 2.0 * math.pi),
    "deg": (_ADIM, math.pi / 180.0),
    "grados": (_ADIM, math.pi / 180.0),
    "grado": (_ADIM, math.pi / 180.0),
    "%": (_ADIM, 0.01),
    "mol": (_AMOUNT, 1.0),
    "min": (_TIME, 60.0),
    "ohm": (_OHM, 1.0),
    "ω": (_OHM, 1.0),
    "k": (_TEMP, 1.0),
    "°c": (_TEMP, 1.0),
    "in": (_LENGTH, 0.0254), "ft": (_LENGTH, 0.3048), "yd": (_LENGTH, 0.9144),
    "mi": (_LENGTH, 1609.344), "au": (_LENGTH, 149597870700.0), "ua": (_LENGTH, 149597870700.0),
    "ly": (_LENGTH, 9460730472580800.0), "angstrom": (_LENGTH, 1e-10), "å": (_LENGTH, 1e-10),
    "lb": (_MASS, 453.59237), "oz": (_MASS, 28.349523125),
    "da": (_MASS, 1.66053906660e-24),  # Da dalton (exacto via 12C: valor CODATA redondeado)
    "d": (_TIME, 86400.0), "día": (_TIME, 86400.0), "días": (_TIME, 86400.0), "dia": (_TIME, 86400.0), "dias": (_TIME, 86400.0), "año": (_TIME, 31557600.0), "años": (_TIME, 31557600.0),
    "hora": (_TIME, 3600.0), "horas": (_TIME, 3600.0), "minuto": (_TIME, 60.0), "minutos": (_TIME, 60.0),
    "np": (_ADIM, 1.0), "barn": (_AREA, 1e-28),
    "cd": (_LUM, 1.0), "lm": (_LUM, 1.0), "lx": (_LUX, 1.0),
    "wb": (_WEBER, 1.0), "gauss": (_TESLA, 1e-4),
    "torr": (_PRESSURE, 101325.0 / 760.0), "mmhg": (_PRESSURE, 101325.0 / 760.0),
    "psi": (_PRESSURE, 0.45359237 * 9.80665 / 0.0254 ** 2),
    "erg": (_ENERGY, 1e-7), "kwh": (_ENERGY, 3.6e6), "btu": (_ENERGY, 1055.05585262),
    "hp": (_POWER, 550 * 0.45359237 * 9.80665 * 0.3048), "cv": (_POWER, 735.49875),
    "ah": (_CHARGE, 3600.0), "mah": (_CHARGE, 3.6), "e": (_CHARGE, 1.602176634e-19),
    "grad": (_ADIM, math.pi / 200.0), "gon": (_ADIM, math.pi / 200.0),
    "ha": (_AREA, 1e4), "l": (_VOL, 1e-3), "gal": (_VOL, 0.003785411784),
    "celsius": (_TEMP, 1.0), "fahrenheit": (_TEMP, 1.0), "°f": (_TEMP, 1.0),
    "sr": (_ADIM, 1.0), "bq": (_FREQ, 1.0),
    "gy": ((0, 2, -2, 0, 0, 0, 0), 1.0), "sv": ((0, 2, -2, 0, 0, 0, 0), 1.0),
    "kat": ((0, 0, -1, 0, 0, 1, 0), 1.0),
    "arcmin": (_ADIM, math.pi / 10800.0), "arcsec": (_ADIM, math.pi / 648000.0),
}
_PREFIJOS = {"k": 1e3, "M": 1e6, "m": 1e-3, "c": 0.01, "n": 1e-9, "µ": 1e-6, "u": 1e-6, "G": 1e9,
             "h": 1e2, "d": 1e-1, "a": 1e-18, "z": 1e-21, "y": 1e-24, "r": 1e-27, "q": 1e-30,
             "P": 1e15, "E": 1e18, "Z": 1e21, "Y": 1e24, "R": 1e27, "Q": 1e30}
_EXPONENTES = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻−", "0123456789--")
_TROZO = re.compile(r"[A-Za-zµμΩω%°åÅáíéñ]+(?:\^?-?\d+)?|[/*·() ]|\b1\b")
_BASES_MAGNITUD = ("kg", "m", "s", "A", "K", "mol", "cd")


_TABLA_SUFIJOS = """
W_m2K W/(m²·K);kg_m_s2 kg·m/s²;kJ_kgK kJ/(kg·K);kJ_kg kJ/kg;mW_cm2 mW/cm²;mA_cm mA/cm;N_kg N/kg;N_m2_C N·m²/C;l_s L/s;s_m S/m;Wb_s Wb/s;mm_s mm/s;J_m J/m;T_m T·m;kWh kWh;W_mK W/(m·K);J_kgK J/(kg·K);J_kg_K J/(kg·K);J_molK J/(mol·K);J_mol_K J/(mol·K);J_kg J/kg;kg_m3 kg/m³;g_cm3 g/cm³;m_s2 m/s²;rad_s2 rad/s²;m3_s2 m³/s²;m2_s m²/s;m3_s m³/s;kg_m_s kg·m/s
m_s m/s;km_s km/s;rad_s rad/s;rad_m rad/m;N_m N/m;V_m V/m;kV_m kV/m;A_m A/m;A_m2 A/m²;A_s A/s;C_m3 C/m³;C_m2 C/m²;C_m C/m;S_m S/m;W_m2 W/m²;mW_m2 mW/m²;kg_m2 kg·m²;kg_m kg/m;kg_mol kg/mol;kg_s kg/s;J_mol J/mol;J_K J/K;JK J/K;J_T J/T
eV_K eV/K;mJ_cm2 mJ/cm²;cm2_Vs cm²/(V·s);m2_Vs m²/(V·s);ps_nm_km ps/(nm·km);A_W A/W;Np_m Np/m;Ohm_m Ω·m;J_m2 J/m²;J_m3 J/m³;db_km dB/km;dB_km dB/km;dB_m dB/m;m_inv 1/m;m1 1/m;m2 m²;m3 m³;m4 m⁴;mm2 mm²;cm2 cm²;cm3 cm³;WK W/K;1_s 1/s;cm1 cm⁻¹;N_C N/C;F_m F/m;H_m H/m
deg_cm3_g_dm °·cm³/(g·dm);g_ml g/mL;kgK kg·K;Wb_m Wb/m;T_por_A_m T/(A/m);por_mm 1/mm;eV_nm eV·nm;K_W K/W;m2K_W m²·K/W;W_m W/m;Pa_s Pa·s;pa_s Pa·s;N_m2 N/m²;V_K V/K;rad_s1 rad/s;uJ_m2 µJ/m²;nJ_m2 nJ/m²;pct %;porcentaje %
kg kg;mg mg;m m;cm cm;mm mm;um µm;nm nm;km km;dm dm;s s;ms ms;us µs;ns ns;ps ps;fs fs;K K;J J;kJ kJ;MJ MJ;mJ mJ;uJ µJ;nJ nJ;pJ pJ;MeV MeV;keV keV;GeV GeV;eV eV;ev eV;meV meV;W W;w W;kW kW;MW MW;mW mW;uW µW;nW nW;pW pW;N N;n_N N;mN mN;uN µN;kN kN
Pa Pa;bar bar;pa Pa;kPa kPa;kpa kPa;MPa MPa;atm atm;V V;v V;mV mV;kV kV;uV µV;A A;mA mA;uA µA;nA nA;T T;mT mT;uT µT;Wb Wb;H H;mH mH;uH µH;nH nH;F F;mF mF;uF µF;nF nF;pF pF;C C;uC µC;nC nC;pC pC;Hz Hz;hz Hz;kHz kHz;MHz MHz;GHz GHz;THz THz;rad rad;deg °;grados °;dB dB;dBm dBm
Ohm Ω;ohm Ω;mOhm mΩ;kOhm kΩ;S S;mol mol;barn barn;Ah A·h;minutos min;hores h;horas h;dias días
"""
#: sufijo de una clave → la unidad, bien escrita
SUFIJOS: dict[str, str] = dict(p.split(" ", 1) for line in _TABLA_SUFIJOS.strip().splitlines() for p in line.split(";"))
_POR_VOLUMEN = ("n", "ni", "p", "Nd", "Na", "Nc", "Nv", "nc", "nv", "nd", "na", "n0", "p0", "numero", "densidad", "concentracion", "NC", "NV", "N", "electrones", "huecos")
#: una letra sola al final solo es unidad si la magnitud lo admite: «fuerza_N» sí, «numero_espiras_N» no
_ADMITE = {
    "N": "fuerza|peso|tension|empuje|normal|rozamiento|reaccion|forca|F|f|fuerzas|cortante|cargas?|resultante|resist", "s": "tiempo|periodo|t|T|tau|duracion|retardo|retard|vida|fwhm|dt|paso|temps|periode|tiempos|constante|intervalo|semivida|delta",
    "A": "corriente|I|corrent|Ic|corrientes", "T": "campo|B|camp|induccion|B1|B2|B0|Bc|magnetizacion|remanencia", "V": "tension|voltaje|caida|V|fem|potencial|diferencia|voltajes|V0|Vbi|voltatge|barrera|tensio",
    "F": "capacidad|C|capacitat", "C": "carga|Q|q|T|temperatura|carrega|cargas|Q1|Q2|temperaturas", "K": "temperatura|T|delta|salto|temperaturas|Tc|T1|T2|T0|resolucion|incremento|debye",
    "J": "energia|trabajo|calor|W|E|Q|U|exergia|energias|treball|diferencia|potencial|perdida|cuanto|barrera|accion|separacion|umbral|ligada|desplazamiento|amplitud|profundidad|constante|valor|hueco|h11|h22|h12|h33|h13|h23|hamiltoniano",
    "W": "potencia|P|flujo|calor|potencies|perdidas|perdida|caudal", "H": "inductancia|L|M|autoinduccion|autoinduccio", "S": "conductancia|G", "s_m": r"conductivi\w*|sigma\w*",
}


def _info_token(token: str) -> tuple[tuple[int, ...], float] | None:
    if token == "h":  # hora escolar; el motor reserva h/H para el henry
        return _TIME, 3600.0
    if token in ("UA", "AU"):  # unidad astronómica; con el prefijo en mayúscula salía «microamperio»
        return _ESPECIALES["ua"]
    if token == "T":  # tesla (la t minuscula es tonelada, abajo)
        return _TESLA, 1.0
    if token == "t":  # tonelada (el motor no la registra)
        return _MASS, 1000000.0
    if token in ("mT", "mt"):  # militesla
        return _TESLA, 1e-3
    if token in ("meV", "mPa"):  # mili; MeV y MPa (y sus claves en minúsculas) son mega
        return _ESPECIALES[token[1:].lower()][0], 1e-3 * _ESPECIALES[token[1:].lower()][1]
    if token == "Mt":  # megatesla
        return _TESLA, 1e6
    try:
        unidad_motor = parse_unit(token)
        return tuple(unidad_motor.dimension), float(unidad_motor.factor)
    except Exception:
        pass
    clave = token.lower()
    if clave in _ESPECIALES:
        return _ESPECIALES[clave]
    if len(token) > 2 and token.startswith("da"):  # deca (Da solo es dalton, en _ESPECIALES)
        resto_da = _info_token(token[2:])
        if resto_da is not None:
            return resto_da[0], 10.0 * resto_da[1]
    if len(token) >= 2 and token[0] in _PREFIJOS:
        resto = _info_token(token[1:])
        if resto is not None:
            return resto[0], _PREFIJOS[token[0]] * resto[1]
    return None


def parse_unidad(unidad: str) -> tuple[tuple[int, ...], float] | None:
    """(dimension, factor a SI) de una cadena de unidad, o None si no se reconoce."""
    if not unidad:
        return None
    texto = unidad.strip().replace("**", "^").translate(_EXPONENTES).replace("Ω", "Ω").replace("\u03bc", "\u00b5")
    texto = re.sub(r"°(?![CcFf])", "deg", re.sub(r"\s*([/*·()])\s*", r"\1", texto))
    partes = re.findall(_TROZO, texto)
    if not partes or re.sub(_TROZO, "", texto):             # queda algo que no es una unidad
        return None
    dim = [0] * 7
    factor = 1.0
    signo, grupos, nueva = 1, [], False                     # ``grupos``: el signo de fuera de cada paréntesis
    for parte in partes:
        if parte == "/":
            signo = -1 if not grupos else -grupos[-1]
            continue
        if parte in ("*", " "):                             # «·» tras una barra sigue abajo: J/mol·K
            signo = 1 if not grupos else grupos[-1]
            continue
        if parte == "(":
            grupos.append(signo)
            continue
        if parte == ")":
            if not grupos:
                return None
            signo = grupos.pop()
            continue
        if parte in ("·", "1"):
            continue
        base, exp_txt = re.fullmatch(r"(\D+?)\^?(-?\d*)", parte).groups()
        info = _info_token(base)
        if info is None:
            return None
        dim_tok, factor_tok = info
        if dim_tok == _MASS:
            factor_tok /= 1000.0  # el motor de unidades cuenta la masa en gramos; aquí la base SI es el kg
        potencia = signo * int(exp_txt or 1)
        for i in range(7):
            dim[i] += dim_tok[i] * potencia
        factor *= factor_tok ** potencia
        nueva = True
    if grupos or not nueva and "1" not in partes:
        return None
    return tuple(dim), factor


def _de_ciclos(unidad: str) -> bool:
    """Si cuenta vueltas o ciclos cada segundo (hercios), y no radianes."""
    return bool(re.fullmatch(r"[kMGTmµu]?Hz", unidad.strip()))


def convertir(valor: float, unidad_origen: str, unidad_destino: str) -> float | None:
    """Convierte entre unidades de la misma dimension; None si no comparables."""
    if not unidad_origen or not unidad_destino:
        return None
    if unidad_origen.strip() == unidad_destino.strip():     # también las que no son SI, como dB
        return valor
    info_o = parse_unidad(unidad_origen)
    info_d = parse_unidad(unidad_destino)
    if info_o is None or info_d is None or info_o[0] != info_d[0]:
        return None
    if _de_ciclos(unidad_origen) != _de_ciclos(unidad_destino):      # un hercio y un radián por segundo tienen las mismas dimensiones, pero no son lo mismo
        otra = (unidad_destino if _de_ciclos(unidad_origen) else unidad_origen).strip()
        if otra.startswith("rad"):
            return None
        if otra == "rpm" or otra.startswith("rev"):          # vueltas, que el motor cuenta en radianes
            valor = valor * 2.0 * math.pi if _de_ciclos(unidad_origen) else valor / (2.0 * math.pi)
    uo = unidad_origen.strip().lower()
    ud = unidad_destino.strip().lower()
    if uo in ("°c", "celsius") and ud in ("k", "kelvin"):
        return valor + 273.15
    if ud in ("°c", "celsius") and uo in ("k", "kelvin"):
        return valor - 273.15
    if uo in ("°f", "fahrenheit") and ud in ("k", "kelvin"):
        return (valor - 32.0) * 5.0 / 9.0 + 273.15
    if ud in ("°f", "fahrenheit") and uo in ("k", "kelvin"):
        return (valor - 273.15) * 9.0 / 5.0 + 32.0
    if uo in ("°f", "fahrenheit") and ud in ("°c", "celsius"):
        return (valor - 32.0) * 5.0 / 9.0
    if ud in ("°f", "fahrenheit") and uo in ("°c", "celsius"):
        return valor * 9.0 / 5.0 + 32.0
    return float(f"{valor * (info_o[1] / info_d[1]):.15g}")


def partir_clave(clave: str) -> tuple[list[str], str]:
    """Las palabras de una clave sin su unidad, y la unidad: «masa_total_kg» → (masa, total), «kg»."""
    partes = clave.split("_")
    for n in (4, 3, 2, 1):
        if len(partes) > n and (cola := "_".join(partes[-n:])) in SUFIJOS:
            unidad, resto = SUFIJOS[cola], partes[:-n]
            if cola in _ADMITE and not any(re.fullmatch(_ADMITE[cola], w) for w in resto):
                continue
            if cola == "m3" and resto[0] in _POR_VOLUMEN and "volumen" not in resto:
                unidad = "1/m³"
            if cola == "C" and (resto[0] in ("T", "delta") or resto[0].startswith("temperatura")):
                unidad = "°C"
            return resto, unidad
    return partes, ""


def convertir_salto(valor: float, unidad_origen: str) -> float | None:
    """Un salto de temperatura en kelvin: «20 °C» de diferencia son 20 K, no 293 K. None si no es una temperatura."""
    info = parse_unidad(unidad_origen)
    if info is None or info[0] != _TEMP:
        return None
    return valor * 5.0 / 9.0 if "f" in unidad_origen.lower() else valor * info[1]


#: trozos que, delante de otra unidad, son casi siempre numerador («velocidad_m_s»): no se admite
#: ignorarlos. El resto son nombres de símbolo («particula_F_N», «f_MHz», «altura_H_m»)
_NUMERADORES = frozenset({"m", "km", "cm", "mm", "kg", "g", "J", "kJ", "mJ", "N", "V", "A", "C", "W", "mW",
                          "S", "Pa", "rad", "rev", "mol"})


def unidades_posibles_de_clave(clave: str) -> list[str]:
    """Unidades que puede declarar el sufijo de ``clave``, de la más a la menos probable."""
    declarada = unidad_esperada_de_clave(clave)  # la tabla de sufijos manda («_W_m_K», «_m3» de una densidad, «T_C»)
    otras = _unidades_del_sufijo(clave)
    return ([declarada] if declarada and parse_unidad(declarada) is not None else []) + [u for u in otras if u != declarada]


def _unidades_del_sufijo(clave: str) -> list[str]:
    partes = clave.split("_")
    if len(partes) < 2:
        return []
    # primero tal como está escrito (T tesla, H henrio, MHz); en minúsculas solo si así no existe
    for trozos in (partes, [p.lower() for p in partes]):
        previo, ultimo = trozos[-2], trozos[-1]
        compuesta = parse_unidad(previo + "/" + ultimo) is not None
        suelta = parse_unidad(ultimo) is not None
        salida = [previo + "/" + ultimo, previo + "*" + ultimo] if compuesta else []
        if suelta and not (compuesta and previo in _NUMERADORES):
            salida.append(ultimo)
        if salida:
            return salida
    return []


def unidad_esperada_de_clave(clave: str) -> str | None:
    """Unidad indicada por el sufijo de una clave de entrada (_nm, _rad_s...), o None."""
    unidad = partir_clave(clave)[1]
    return unidad or None


def unidad_base_de_dimension(dim: tuple[int, ...]) -> str:
    num: list[str] = []
    den: list[str] = []
    for simbolo, exp in zip(_BASES_MAGNITUD, dim):
        if exp > 0:
            num.append(simbolo if exp == 1 else f"{simbolo}^{exp}")
        elif exp < 0:
            den.append(simbolo if exp == -1 else f"{simbolo}^{-exp}")
    cabeza = "·".join(num) if num else "1"
    if den:
        return cabeza + "/" + "·".join(den)
    return cabeza


def a_si(valor: float, unidad: str) -> float | None:
    """Valor en unidades base SI (temperatura: kelvin), o None si no se reconoce."""
    info = parse_unidad(unidad)
    if info is None:
        return None
    if unidad.strip().lower() in ("°f", "fahrenheit"):
        return (valor - 32.0) * 5.0 / 9.0 + 273.15
    if unidad.strip().lower() in ("°c", "celsius"):
        return valor + 273.15
    return valor * info[1]