# SPDX-License-Identifier: MIT
"""L15 (2026-11-10, decimonovena tanda): tablas del REBT que el BOE publica como texto.

Hasta aquí `linea.py` pedía a quien llama **todos** los datos normativos («no se
escriben de memoria»). Siguen sin escribirse de memoria: los de este módulo salen
del **texto consolidado del Reglamento electrotécnico para baja tensión** (Real
Decreto 842/2002) en el BOE, extraídos por programa
(`tests/circuits_rebt_extrae.py`) a `rebt_datos.py`, con la URL, la fecha de
descarga y el SHA-256 del HTML (`FUENTE`).

Qué hay (solo lo que el BOE publica como tabla HTML o como frase):

* **ITC-BT-07** (redes subterráneas): intensidades admisibles en servicio
  permanente de cables de Cu y Al con aislamiento XLPE, EPR o PVC, enterrados
  (tablas 4 y 5) y al aire en galerías ventiladas (tablas 11 y 12); factores de
  corrección por temperatura del terreno (6) y del aire (13), resistividad
  térmica (7), agrupación (8) y profundidad (9); temperaturas máximas (2) y
  densidades de corriente de cortocircuito (16 y 17);
* **caídas de tensión máximas**: instalación interior (ITC-BT-19, 2.2.2), línea
  general de alimentación (ITC-BT-14) y derivación individual (ITC-BT-15), con la
  frase del reglamento de la que sale cada cifra (`CITAS`).

Qué **no** hay, y por qué:

* la **Tabla 1 de la ITC-BT-19** (intensidades admisibles al aire a 40 ºC de las
  instalaciones interiores): en el texto consolidado es una **imagen**, no se
  extrae por programa y no se transcribe a ojo. Esa tabla la sigue dando quien
  llama (`linea.seccion_por_intensidad`);
* la ITC-BT-06 (redes aéreas), la norma UNE 20460-5-523 a la que remite la
  ITC-BT-19, y los catálogos de fabricantes;
* interpolación: un factor solo se da para los valores tabulados. Entre dos
  columnas se rehúsa (el reglamento no dice cómo interpolar);
* garantía de vigencia: es el texto consolidado **tal como estaba el día de la
  descarga**. Una reforma posterior no se ve hasta volver a extraer (la prueba
  `external` compara con el BOE del día).

Anomalías de la fuente: en dos filas el BOE da para EPR más intensidad que para
XLPE (`ANOMALIAS`), contra el orden de todas las demás (XLPE ≥ EPR ≥ PVC). No se
sabe cuál de las dos cifras es la errata, así que por defecto **se rehúsan las
dos** (falla cerrado); con ``tal_cual=True`` se devuelve lo publicado.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.domain.circuits.circuits import rebt_datos as _D
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

__all__ = ["ANOMALIAS", "CITAS", "FUENTE", "caida_maxima", "densidad_cortocircuito",
           "factor_agrupacion", "factor_profundidad", "factor_resistividad",
           "factor_temperatura", "intensidad_admisible", "k_cortocircuito",
           "tabla_intensidades", "temperatura_maxima"]

FUENTE = {
    "norma": "Reglamento electrotécnico para baja tensión, Real Decreto 842/2002 "
             "(BOE-A-2002-18099), texto consolidado",
    "url": _D.URL,
    "descargado": _D.FECHA_DESCARGA,
    "sha256_html": _D.SHA256_HTML,
    "huella_datos": _D.HUELLA,
    "extractor": "tests/circuits_rebt_extrae.py",
}

_TABLAS_I = {("AL", "ENTERRADA"): ("itc07_t4", "ITC-BT-07, tabla 4"),
             ("CU", "ENTERRADA"): ("itc07_t5", "ITC-BT-07, tabla 5"),
             ("AL", "AIRE"): ("itc07_t11", "ITC-BT-07, tabla 11"),
             ("CU", "AIRE"): ("itc07_t12", "ITC-BT-07, tabla 12")}
_AISLAMIENTOS = ("XLPE", "EPR", "PVC")
_DISPOSICIONES = ("UNIPOLARES", "TRIPOLAR")


def _fr(x, nombre: str) -> Fraction:
    if isinstance(x, float):
        raise EntradaInvalida(f"{nombre} llegó como float ({x!r}); pásalo como texto o Fraction")
    try:
        return Fraction(str(x).replace(",", ".")) if not isinstance(x, Fraction) else x
    except (ValueError, ZeroDivisionError) as exc:
        raise EntradaInvalida(f"{nombre} = {x!r} no es un número") from exc


def _clave(valor: str, validos: tuple, nombre: str) -> str:
    v = str(valor).strip().upper()
    if v not in validos:
        raise EntradaInvalida(f"{nombre} {valor!r}: uno de {', '.join(validos)}")
    return v


def _material(m: str) -> str:
    v = str(m).strip().upper()
    v = {"COBRE": "CU", "ALUMINIO": "AL"}.get(v, v)
    return _clave(v, ("CU", "AL"), "material")


def _busca_anomalias() -> tuple:
    out = []
    for (mat, inst), (clave, nombre) in sorted(_TABLAS_I.items()):
        for sec, vals in _D.DATOS[clave].items():
            for g, disp in enumerate(_DISPOSICIONES):
                xlpe, epr, pvc = (None if v is None else Fraction(v) for v in vals[3 * g:3 * g + 3])
                if xlpe is None:
                    continue
                if not (xlpe >= epr >= pvc):
                    out.append((nombre, mat, inst, disp, Fraction(sec),
                                f"XLPE {xlpe}, EPR {epr}, PVC {pvc} A: no cumple "
                                f"XLPE ≥ EPR ≥ PVC como el resto de la tabla"))
    return tuple(sorted(out))


#: `(tabla, material, instalación, disposición, sección, motivo)` de las filas que
#: no siguen el orden XLPE ≥ EPR ≥ PVC de las demás (posible errata de la fuente)
ANOMALIAS = _busca_anomalias()


def _es_anomala(mat: str, inst: str, disp: str, sec: Fraction, aisl: str) -> str | None:
    for _t, m, i, d, s, motivo in ANOMALIAS:
        if (m, i, d, s) == (mat, inst, disp, sec) and aisl in ("XLPE", "EPR"):
            return motivo
    return None


def tabla_intensidades(material: str, aislamiento: str, disposicion: str,
                       instalacion: str = "enterrada", *, tal_cual: bool = False) -> dict:
    """`{S (mm²): I_z (A)}` de la ITC-BT-07 para `linea.seccion_por_intensidad`.

    `material`: "Cu" o "Al". `aislamiento`: "XLPE", "EPR" o "PVC". `disposicion`:
    "unipolares" (una terna de cables unipolares) o "tripolar" (un cable tripolar
    o tetrapolar). `instalacion`: "enterrada" (tablas 4 y 5: zanja a 0,70 m,
    terreno de 1 K·m/W a 25 ºC) o "aire" (tablas 11 y 12: galería ventilada, aire
    a 40 ºC). Son las condiciones de la tabla: para otras, los factores de
    corrección de este módulo.

    Las secciones sin valor en la tabla («–») no entran. Las filas anómalas
    (`ANOMALIAS`) tampoco, salvo ``tal_cual=True``."""
    mat = _material(material)
    inst = _clave(instalacion, ("ENTERRADA", "AIRE"), "instalación")
    aisl = _clave(aislamiento, _AISLAMIENTOS, "aislamiento")
    disp = _clave(disposicion, _DISPOSICIONES, "disposición")
    col = 3 * _DISPOSICIONES.index(disp) + _AISLAMIENTOS.index(aisl)
    out = {}
    for sec, vals in _D.DATOS[_TABLAS_I[(mat, inst)][0]].items():
        if vals[col] is None:
            continue
        s = Fraction(sec)
        if not tal_cual and _es_anomala(mat, inst, disp, s, aisl):
            continue
        out[s] = Fraction(vals[col])
    return dict(sorted(out.items()))


def intensidad_admisible(material: str, aislamiento: str, disposicion: str, seccion,
                         instalacion: str = "enterrada", *, tal_cual: bool = False) -> Fraction:
    """La intensidad admisible (A) de una sección **tabulada**, en las condiciones de
    la tabla. Rehúsa una sección que no está en la tabla (no interpola), una
    casilla sin valor y, salvo ``tal_cual``, una fila anómala."""
    mat = _material(material)
    inst = _clave(instalacion, ("ENTERRADA", "AIRE"), "instalación")
    aisl = _clave(aislamiento, _AISLAMIENTOS, "aislamiento")
    disp = _clave(disposicion, _DISPOSICIONES, "disposición")
    s = _fr(seccion, "sección")
    clave, nombre = _TABLAS_I[(mat, inst)]
    fila = next((v for k, v in _D.DATOS[clave].items() if Fraction(k) == s), None)
    if fila is None:
        raise EntradaInvalida(
            f"{nombre}: la sección {s} mm² no está tabulada "
            f"({', '.join(sorted(_D.DATOS[clave], key=Fraction))}); no se interpola")
    v = fila[3 * _DISPOSICIONES.index(disp) + _AISLAMIENTOS.index(aisl)]
    if v is None:
        raise EntradaInvalida(f"{nombre}: sin valor para {s} mm² {disp.lower()} {aisl} («–»)")
    motivo = _es_anomala(mat, inst, disp, s, aisl)
    if motivo and not tal_cual:
        raise EntradaInvalida(
            f"{nombre}, {s} mm² {disp.lower()}: {motivo}. Posible errata del texto "
            f"consolidado: no se sabe cuál de las dos cifras es la buena y no se da "
            f"ninguna (con tal_cual=True, lo publicado: {v} A)")
    return Fraction(v)


def _factor(clave: str, nombre: str, fila: str, columna, que: str) -> Fraction:
    t = _D.DATOS[clave]
    if fila not in t["filas"]:
        raise EntradaInvalida(f"{nombre}: fila {fila!r} (hay {', '.join(t['filas'])})")
    x = _fr(columna, que)
    for c, v in zip(t["columnas"], t["filas"][fila]):
        if Fraction(c) == x:
            return Fraction(v)
    raise EntradaInvalida(
        f"{nombre}: {que} = {x} no está tabulado ({', '.join(t['columnas'])}); el "
        f"reglamento no dice cómo interpolar y no se interpola")


def temperatura_maxima(aislamiento: str, seccion=None) -> tuple:
    """`(servicio permanente, cortocircuito t ≤ 5 s)` en ºC (ITC-BT-07, tabla 2). Con
    PVC el de cortocircuito depende de si S ≤ 300 mm²: hay que dar la sección."""
    aisl = _clave(aislamiento, _AISLAMIENTOS, "aislamiento")
    t = _D.DATOS["itc07_t2"]
    if aisl == "XLPE":
        fila = t["Polietileno reticulado (XLPE)"]
    elif aisl == "EPR":
        fila = t["Etileno Propileno (EPR)"]
    else:
        if seccion is None:
            raise EntradaInvalida("PVC: la temperatura de cortocircuito depende de la "
                                  "sección (≤ 300 mm² o mayor); da la sección")
        fila = t["PVC S ≤ 300 mm2" if _fr(seccion, "sección") <= 300 else "PVC S > 300 mm2"]
    return Fraction(fila[0]), Fraction(fila[1])


def factor_temperatura(aislamiento: str, temperatura_c, instalacion: str = "enterrada"
                       ) -> Fraction:
    """Factor por temperatura del terreno distinta de 25 ºC (tabla 6, enterrada) o
    del aire distinta de 40 ºC (tabla 13, aire), según la temperatura de servicio
    del aislamiento (tabla 2: 90 ºC XLPE y EPR, 70 ºC PVC)."""
    inst = _clave(instalacion, ("ENTERRADA", "AIRE"), "instalación")
    servicio = temperatura_maxima(aislamiento, 1)[0]
    clave, nombre = (("itc07_t6", "ITC-BT-07, tabla 6") if inst == "ENTERRADA"
                     else ("itc07_t13", "ITC-BT-07, tabla 13"))
    return _factor(clave, nombre, str(servicio), temperatura_c, "temperatura (ºC)")


def factor_resistividad(disposicion: str, resistividad_k_m_w) -> Fraction:
    """Factor por resistividad térmica del terreno distinta de 1 K·m/W (tabla 7)."""
    disp = _clave(disposicion, _DISPOSICIONES, "disposición")
    return _factor("itc07_t7", "ITC-BT-07, tabla 7",
                   "Unipolar" if disp == "UNIPOLARES" else "Tripolar",
                   resistividad_k_m_w, "resistividad (K·m/W)")


def factor_profundidad(profundidad_m) -> Fraction:
    """Factor por profundidad de instalación distinta de 0,70 m (tabla 9)."""
    return _factor("itc07_t9", "ITC-BT-07, tabla 9", "Factor de corrección", profundidad_m,
                   "profundidad (m)")


def factor_agrupacion(separacion_m, n_cables: int) -> Fraction:
    """Factor por agrupación de cables trifásicos o ternas en la zanja (tabla 8):
    `separacion_m` 0 (en contacto), 0,07, 0,10, 0,15, 0,20 o 0,25 m y 2 a 12 cables."""
    d = _fr(separacion_m, "separación")
    filas = {}
    for etiqueta in _D.DATOS["itc07_t8"]["filas"]:
        m = re.fullmatch(r"[Dd]\s*=\s*(\d+(?:,\d+)?)\s*(?:m|\(en contacto\))", etiqueta)
        if m is None:
            raise EntradaInvalida(f"ITC-BT-07, tabla 8: fila ilegible {etiqueta!r}")
        filas[Fraction(m.group(1).replace(",", "."))] = etiqueta
    if d not in filas:
        raise EntradaInvalida(
            f"ITC-BT-07, tabla 8: separación {d} m no tabulada "
            f"({', '.join(str(float(k)) for k in sorted(filas))}); no se interpola")
    if isinstance(n_cables, bool) or not isinstance(n_cables, int):
        raise EntradaInvalida("el número de cables o ternas es un entero")
    if n_cables == 1:
        return Fraction(1)
    return _factor("itc07_t8", "ITC-BT-07, tabla 8", filas[d], n_cables, "número de cables")


def densidad_cortocircuito(material: str, aislamiento: str, duracion_s, seccion=None
                           ) -> Fraction:
    """Densidad de corriente de cortocircuito admisible, A/mm² (tablas 16 y 17), para
    una duración **tabulada** (0,1 a 3 s). Con PVC, según la sección (≤ 300 mm²)."""
    mat = _material(material)
    aisl = _clave(aislamiento, _AISLAMIENTOS, "aislamiento")
    clave, nombre = (("itc07_t16", "ITC-BT-07, tabla 16") if mat == "AL"
                     else ("itc07_t17", "ITC-BT-07, tabla 17"))
    if aisl in ("XLPE", "EPR"):
        fila = "XLPE y EPR"
    else:
        if seccion is None:
            raise EntradaInvalida("PVC: la densidad de cortocircuito depende de la sección "
                                  "(≤ 300 mm² o mayor); da la sección")
        fila = "Sección ≤ 300 mm2" if _fr(seccion, "sección") <= 300 else "Sección > 300 mm2"
    return _factor(clave, nombre, fila, duracion_s, "duración (s)")


def k_cortocircuito(material: str, aislamiento: str, seccion=None) -> Fraction:
    """La `k` de `linea.seccion_por_cortocircuito` (S ≥ I·√t/k): la densidad
    admisible a 1 s (A·√s/mm²). Las tablas 16 y 17 siguen J = k/√t con el redondeo
    del reglamento a amperios enteros; `k` es la casilla de 1 s, no un ajuste."""
    return densidad_cortocircuito(material, aislamiento, 1, seccion)


def _pct(texto: str, patron: str, que: str) -> Fraction:
    m = re.search(patron, texto)
    if m is None:
        raise EntradaInvalida(f"la frase del reglamento ya no dice {que}: {texto!r}")
    return Fraction(m.group(1).replace(",", ".")) / 100


#: la frase del reglamento de la que sale cada cifra de `caida_maxima`
CITAS = {"ITC-BT-19 2.2.2": _D.DATOS["itc19_caida"],
         "ITC-BT-14": _D.DATOS["itc14_caida"],
         "ITC-BT-15": _D.DATOS["itc15_caida"],
         "ITC-BT-07 (condiciones de las tablas 4 y 5)": _D.DATOS["itc07_condiciones"]}

_CAIDAS = {
    "interior_vivienda": ("ITC-BT-19 2.2.2", r"menor del (\d+(?:,\d+)?) % de la tensión nominal "
                          r"para cualquier circuito interior de viviendas"),
    "interior_alumbrado": ("ITC-BT-19 2.2.2", r"del (\d+(?:,\d+)?) % para alumbrado"),
    "interior_otros_usos": ("ITC-BT-19 2.2.2", r"del (\d+(?:,\d+)?) % para los demás usos"),
    "lga_contadores_centralizados": (
        "ITC-BT-14", r"contadores totalmente centralizados: (\d+(?:,\d+)?) por 100"),
    "lga_centralizaciones_parciales": (
        "ITC-BT-14", r"centralizaciones parciales de contadores: (\d+(?:,\d+)?) por 100"),
    "di_contadores_en_varios_lugares": (
        "ITC-BT-15", r"contadores concentrados en más de un lugar: (\d+(?:,\d+)?)%"),
    "di_contadores_concentrados": (
        "ITC-BT-15", r"contadores totalmente concentrados: (\d+(?:,\d+)?)%"),
    "di_un_solo_usuario": (
        "ITC-BT-15", r"no existe línea general de alimentación: (\d+(?:,\d+)?)%"),
}


def caida_maxima(tramo: str) -> Fraction:
    """La caída de tensión máxima del reglamento, **por uno** (0,03 = 3 %), leída de
    la frase de `CITAS`. `tramo`: "interior_vivienda", "interior_alumbrado",
    "interior_otros_usos" (ITC-BT-19: desde el origen de la instalación interior,
    «salvo lo prescrito en las Instrucciones particulares», que aquí no están),
    "lga_contadores_centralizados", "lga_centralizaciones_parciales" (ITC-BT-14),
    "di_contadores_en_varios_lugares", "di_contadores_concentrados" o
    "di_un_solo_usuario" (ITC-BT-15)."""
    t = str(tramo).strip().lower()
    if t not in _CAIDAS:
        raise EntradaInvalida(f"tramo {tramo!r}: uno de {', '.join(sorted(_CAIDAS))}")
    cita, patron = _CAIDAS[t]
    return _pct(CITAS[cita], patron, t)


# al importar: las ocho cifras tienen que seguir leyéndose de sus frases
for _t in _CAIDAS:
    caida_maxima(_t)
