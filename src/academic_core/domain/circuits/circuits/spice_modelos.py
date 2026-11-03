# SPDX-License-Identifier: MIT
"""CI-5 (Anexo B.6, §7.4, §7.6.4): de una tarjeta `.MODEL` a los parámetros
de los motores del laboratorio.

Antes de esto un `D`, `Q`, `M` o `J` importado guardaba el `.MODEL` tal cual
en `parameters` y el motor DC lo rechazaba (`INVALID`: parámetros que no son
los suyos), o no recibía ningún parámetro: un `.MODEL` real nunca trae `VT`.

Qué se hace, dispositivo por dispositivo (convención y valores por defecto
de **ngspice**, que es el oráculo del laboratorio):

* **D** — `Is = IS·AREA`, `n = N`, `Vt = k·TNOM/q` con `TNOM = 27 °C`.
  `RS` entra como resistencia en serie (`RS/AREA`) con un nudo interno.
* **Q** (`NPN`/`PNP`) — Ebers-Moll del motor: `Is = IS·AREA`, `Bf = BF`,
  `Br = BR`, `Nf = NF`, `Nr = NR`, `Vt` como arriba. `RB`, `RC`, `RE` en
  serie (divididas por `AREA`). Con `VAF`, `IKF`, `ISE`… fuera de sus
  valores por defecto el punto de trabajo de ngspice (Gummel-Poon) **no es**
  el del motor: se avisa.
* **M** (`NMOS`/`PMOS`, `LEVEL=1`) — `Kp = KP·W/L` (Shichman-Hodges, con
  `W`/`L` de la instancia; ngspice usa `W = L = 100 µm` si faltan), `Vto =
  |VTO|`, `Lambda`, `Phi`, `Gamma` directos. Un MOS de vaciamiento (`VTO`
  con el signo contrario) se rechaza: el motor exige `Vto > 0`.
* **J** (`NJF`/`PJF`) — `Idss = BETA·VTO²·AREA`, `Vp = |VTO|`, `Lambda`;
  `RD`, `RS` en serie.

Todo parámetro que no se usa queda nombrado en un aviso; los que cambian el
punto de trabajo DC se distinguen de los que solo afectan a la dinámica o
al ruido. La tarjeta original se conserva (en `metadata`, que los motores no
leen) para exportarla igual que llegó.
"""

from __future__ import annotations

from decimal import Decimal, localcontext

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.spice_expr import evalua
from academic_core.domain.circuits.mna.analysis import KP_DIM, LAMBDA_DIM, _unit1
from academic_core.domain.circuits.units import Quantity, parse_unit

#: constantes exactas del SI (2019) y temperatura nominal de SPICE
K_BOLTZMANN = Decimal("1.380649e-23")
Q_ELECTRON = Decimal("1.602176634e-19")
TNOM_K = Decimal("300.15")

with localcontext() as _ctx:
    _ctx.prec = 50
    VT_TNOM = K_BOLTZMANN * TNOM_K / Q_ELECTRON

#: tipo de `.MODEL` → (letra del elemento, polaridad del motor)
TIPOS = {"D": ("D", None), "NPN": ("Q", "NPN"), "PNP": ("Q", "PNP"),
         "NMOS": ("M", "NMOS"), "PMOS": ("M", "PMOS"),
         "NJF": ("J", "NCHAN"), "PJF": ("J", "PCHAN")}

#: valores por defecto de ngspice (manual de ngspice 42) para lo que se mapea
DEFECTOS = {
    "D": {"IS": "1e-14", "N": "1", "RS": "0"},
    "Q": {"IS": "1e-16", "BF": "100", "BR": "1", "NF": "1", "NR": "1",
          "RB": "0", "RC": "0", "RE": "0"},
    "M": {"KP": "2e-5", "VTO": "0", "LAMBDA": "0", "PHI": "0.6", "GAMMA": "0",
          "LEVEL": "1"},
    "J": {"BETA": "1e-4", "VTO": "-2", "LAMBDA": "0", "RD": "0", "RS": "0"},
}

#: parámetros que, fuera de su valor por defecto, cambian el punto DC de ngspice
#: y el motor no modela (se avisa de que el DC diferirá)
CAMBIAN_DC = {
    "D": {"BV": None, "IBV": None, "ISR": "0", "IKF": None, "NBV": None},
    "Q": {"VAF": None, "VA": None, "VAR": None, "VB": None, "IKF": None,
          "IK": None, "IKR": None, "ISE": "0", "ISC": "0", "NE": None,
          "NC": None, "IRB": None, "RBM": None},
    "M": {"LD": "0", "WD": "0", "RD": "0", "RS": "0", "RSH": "0"},
    "J": {"B": "1", "IS": None},
}

#: parámetros que piden lo que el motor no sabe derivar: se rechaza el modelo
RECHAZA = {"M": ("U0", "UO", "TOX", "NSUB", "NSS", "TPG")}

#: parámetros de otro modelo de continua que solo tiene LTspice: el diodo por
#: tramos (Ron/Roff/Vfwd/Vrev, sin IS). Con ellos la tarjeta no describe un
#: diodo de Shockley y tomar el IS por defecto daría otro circuito (hallado con
#: las bibliotecas de LTspice 26: SMBJ24CA y SMCJ33A): se rechaza el modelo.
SOLO_LTSPICE = {"D": ("RON", "ROFF", "VFWD", "VREV", "EPSILON", "REVEPSILON", "ILIMIT",
                      "REVILIMIT")}

#: parámetros conocidos que **no** cambian el punto de trabajo de continua a la
#: temperatura nominal: capacidades y tiempos de tránsito, ruido, temperatura y
#: los datos de catálogo que escriben algunas bibliotecas (Vpk, Iave, Vceo,
#: Icrating, mfg, type). Cualquier otro parámetro no se sabe si la cambia: se
#: avisa como «desconocido» y la importación de `.lib` marca la pieza como
#: aproximada (falla cerrado).
SIN_EFECTO_DC = {
    "D": ("CJO", "CJ0", "CJ", "M", "MJ", "VJ", "PB", "TT", "FC", "EG", "XTI", "KF", "AF",
          "TNOM", "TT1", "TT2", "TM1", "TM2", "TRS", "TRS1", "TRS2", "TBV", "TBV1", "TBV2",
          "CJSW", "MJSW", "VPK", "IAVE", "IPK", "MFG", "TYPE", "DIOLEV"),
    "Q": ("CJE", "VJE", "PE", "MJE", "ME", "CJC", "VJC", "PC", "MJC", "MC", "XCJC", "CJS",
          "CCS", "VJS", "PS", "MJS", "MS", "TF", "XTF", "VTF", "ITF", "PTF", "TR", "EG",
          "XTB", "XTI", "KF", "AF", "FC", "TNOM", "VCEO", "ICRATING", "MFG", "TYPE"),
    "M": ("CGSO", "CGDO", "CGBO", "CBD", "CBS", "CJ", "MJ", "CJSW", "MJSW", "PB", "FC",
          "KF", "AF", "TNOM", "IS", "JS", "MFG", "TYPE"),
    "J": ("CGS", "CGD", "PB", "FC", "M", "KF", "AF", "TNOM", "VTOTC", "BETATCE", "XTI",
          "MFG", "TYPE"),
}


def _num(texto: str, entorno: dict, quien: str) -> Decimal:
    try:
        return evalua(texto, entorno)
    except EntradaInvalida as exc:
        raise EntradaInvalida(f"{quien}: {exc}") from None


def _q(v: Decimal, unidad: str) -> Quantity:
    if unidad == "A/V^2":
        return Quantity(v, _unit1(KP_DIM))
    if unidad == "1/V":
        return Quantity(v, _unit1(LAMBDA_DIM))
    return Quantity(v, parse_unit(unidad))


def aplica(letra: str, ref: str, modelo: dict, instancia: dict,
           entorno: dict | None = None) -> tuple[dict, dict, list]:
    """Parámetros del motor para un elemento con su `.MODEL`.

    `modelo` es `{"tipo": "NPN", "params": {"BF": "200", …}}`; `instancia`,
    los `CLAVE=valor` y el `AREA` de la línea del elemento (`{"AREA": "2",
    "W": "10u", "L": "1u"}`). Devuelve `(parametros, series, avisos)`:
    `series` es `{pin: resistencia en Ω}` para las resistencias parásitas
    que hay que poner entre el pin y el dispositivo.
    """
    entorno = entorno or {}
    tipo = modelo["tipo"].upper()
    if tipo not in TIPOS:
        raise EntradaInvalida(f"{ref}: modelo de tipo {tipo} fuera de B.6")
    esperada, polaridad = TIPOS[tipo]
    if esperada != letra:
        raise EntradaInvalida(f"{ref}: un {letra} no puede usar un modelo {tipo}")
    crudos = {k.upper(): v for k, v in modelo["params"].items()}
    for prohibido in RECHAZA.get(letra, ()):
        if prohibido in crudos and "KP" not in crudos:
            raise EntradaInvalida(
                f"{ref}: KP derivado de {prohibido} (U0·Cox) no implementado: "
                "da KP explícito")
    propios = [k for k in SOLO_LTSPICE.get(letra, ()) if k in crudos]
    if propios:
        raise EntradaInvalida(
            f"{ref}: {', '.join(propios)}: diodo por tramos de LTspice (otro modelo de "
            "continua, sin IS); el motor no lo simula")
    p = dict(DEFECTOS[letra])
    p.update(crudos)
    val = {k: _num(v, entorno, f"{ref}.{k}") for k, v in p.items()
           if k in DEFECTOS[letra] or k in CAMBIAN_DC[letra]}
    area = _num(instancia.get("AREA", "1"), entorno, f"{ref}.AREA")
    if area <= 0:
        raise EntradaInvalida(f"{ref}: AREA tiene que ser > 0")
    avisos: list[str] = []
    for k, defecto in CAMBIAN_DC[letra].items():
        if k in crudos and (defecto is None or val[k] != Decimal(defecto)):
            avisos.append(f"{ref}: {k} = {crudos[k]} cambia el punto de trabajo de "
                          "ngspice y el motor del laboratorio no lo modela")
    usados = set(DEFECTOS[letra]) | set(CAMBIAN_DC[letra])
    resto = sorted(k for k in crudos if k not in usados)
    desconocidos = [k for k in resto if k not in SIN_EFECTO_DC.get(letra, ())]
    resto = [k for k in resto if k not in desconocidos]
    if desconocidos:
        avisos.append(f"{ref}: {', '.join(desconocidos)}: parámetros desconocidos para el "
                      "motor; no se sabe si cambian el punto de trabajo (se guardan)")
    if resto:
        avisos.append(f"{ref}: {', '.join(resto)} guardados (dinámica, ruido o "
                      "temperatura): no entran en el punto de trabajo")
    series: dict[str, Decimal] = {}
    with localcontext() as ctx:
        ctx.prec = 50
        if letra == "D":
            params = {"Is": _q(val["IS"] * area, "A"), "n": _q(val["N"], "1"),
                      "Vt": _q(VT_TNOM, "V")}
            if val["RS"]:
                series["A"] = val["RS"] / area
        elif letra == "Q":
            params = {"polarity": polaridad, "Is": _q(val["IS"] * area, "A"),
                      "Bf": _q(val["BF"], "1"), "Br": _q(val["BR"], "1"),
                      "Nf": _q(val["NF"], "1"), "Nr": _q(val["NR"], "1"),
                      "Vt": _q(VT_TNOM, "V")}
            for pin, k in (("B", "RB"), ("C", "RC"), ("E", "RE")):
                if val[k]:
                    series[pin] = val[k] / area
        elif letra == "M":
            if val["LEVEL"] != 1:
                raise EntradaInvalida(f"{ref}: LEVEL={crudos.get('LEVEL')} fuera de B.6 "
                                      "(el motor es nivel 1, Shichman-Hodges)")
            w = _num(instancia.get("W", "100u"), entorno, f"{ref}.W")
            l_ = _num(instancia.get("L", "100u"), entorno, f"{ref}.L")
            if w <= 0 or l_ <= 0:
                raise EntradaInvalida(f"{ref}: W y L tienen que ser > 0")
            vto = val["VTO"]
            signo = 1 if polaridad == "NMOS" else -1
            if vto * signo <= 0:
                raise EntradaInvalida(
                    f"{ref}: VTO = {crudos.get('VTO', DEFECTOS['M']['VTO'])} es de un MOS "
                    "de vaciamiento (o nulo): el motor exige umbral de acumulación > 0")
            params = {"polarity": polaridad, "Kp": _q(val["KP"] * w / l_, "A/V^2"),
                      "Vto": _q(abs(vto), "V"), "Lambda": _q(val["LAMBDA"], "1/V"),
                      "Phi": _q(val["PHI"], "V"), "Gamma": _q(val["GAMMA"], "1")}
        else:  # J
            vto = val["VTO"]
            if vto >= 0:
                raise EntradaInvalida(f"{ref}: VTO = {vto} ≥ 0: un JFET de B.6 tiene "
                                      "VTO < 0 (estrangulamiento)")
            params = {"polarity": polaridad,
                      "Idss": _q(val["BETA"] * vto * vto * area, "A"),
                      "Vp": _q(-vto, "V"), "Lambda": _q(val["LAMBDA"], "1/V")}
            for pin, k in (("D", "RD"), ("S", "RS")):
                if val[k]:
                    series[pin] = val[k] / area
    return params, series, avisos


__all__ = ["CAMBIAN_DC", "DEFECTOS", "SIN_EFECTO_DC", "SOLO_LTSPICE", "TIPOS", "VT_TNOM",
           "aplica"]
