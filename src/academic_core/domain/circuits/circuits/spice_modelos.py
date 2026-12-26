# SPDX-License-Identifier: MIT
"""CI-5 (Anexo B.6, §7.4, §7.6.4): de una tarjeta `.MODEL` a los parámetros
de los motores del laboratorio.

Antes de esto un `D`, `Q`, `M` o `J` importado guardaba el `.MODEL` tal cual
en `parameters` y el motor DC lo rechazaba (`INVALID`: parámetros que no son
los suyos), o no recibía ningún parámetro: un `.MODEL` real nunca trae `VT`.

Qué se hace, dispositivo por dispositivo (convención y valores por defecto
de **ngspice**, que es el oráculo del laboratorio):

* **D** — `Is = IS·AREA`, `n = N`, `Vt = k·TNOM/q` con `TNOM = 27 °C`.
  `RS` entra como resistencia en serie (`RS/AREA`) con un nodo interno. Desde
  2026-12-10 la ruptura (`BV`, `IBV`, `NBV`) pasa a la variante ZENER del motor
  con el `xbv` de ngspice (ver `_ruptura`).
* **Q** (`NPN`/`PNP`) — Ebers-Moll del motor: `Is = IS·AREA`, `Bf = BF`,
  `Br = BR`, `Nf = NF`, `Nr = NR`, `Vt` como arriba. `RB`, `RC`, `RE` en
  serie (divididas por `AREA`). Desde 2026-12-10 entra también la parte de
  continua de Gummel-Poon: `VAF` (`VA`), `VAR` (`VB`), `IKF` (`IK`), `IKR`
  (`0` = infinito, como en ngspice), `ISE`/`NE` e `ISC`/`NC` (con los defectos
  de ngspice `NE = 1,5`, `NC = 2`; `ISE`, `ISC`, `IKF`, `IKR` escalan con
  `AREA`). Desde 2026-12-11, en la importación de netlists, `RBM` (y `IRB`) con
  `RB > 0` entran como `Rbm = RBM/AREA` e `Irb = IRB·AREA`: el motor de continua
  modula la `R` de base en serie como ngspice (`mna/bjt.py`). En la de `.lib`
  (sin resistencias en serie) se sigue avisando.
* **M** (`NMOS`/`PMOS`, `LEVEL=1`) — `Kp = KP·W/L` (Shichman-Hodges, con
  `W`/`L` de la instancia; ngspice usa `W = L = 100 µm` si faltan), `Vto`
  normalizado a la polaridad (`VTO` del NMOS, `−VTO` del PMOS: `|VTO|` en los
  de acumulación), `Lambda`, `Phi`, `Gamma` directos. Desde 2026-12-08 un MOS
  de vaciamiento (`VTO` con el signo contrario) entra con `Vto ≤ 0`. Desde
  2026-12-10 `LD` da `L − 2·LD` en `Kp`, y `RD`/`RS` (o `RSH·NRD`/`RSH·NRS`)
  entran en serie; `WD` no cambia la continua del nivel 1 (medido con ngspice).
* **J** (`NJF`/`PJF`) — `Idss = BETA·VTO²·AREA`, `Vp = |VTO|`, `Lambda`;
  `RD`, `RS` en serie. Desde 2026-12-10, `B ≠ 1` (con `PB`) da el JFET de
  Sydney de ngspice (`B`, `Pb` del motor).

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

#: constantes de ngspice 42 (CODATA 2014) y temperatura nominal de SPICE.
#: 2026-12-10: antes eran las exactas del SI 2019. Pero ngspice usa las de 2014: invirtiendo
#: I = IS·(e^{V/Vt} − 1) con V e I impresos con 15 cifras, sale Vt = 0,02586491700 V en el
#: diodo y en las uniones del JFET (tests/test_circuits_spice_jfet_puerta.py,
#: tests/test_circuits_spice_diodo_ikf.py). La diferencia relativa (3,4e-7) daba el residuo de
#: ~3e-7 V que antes se atribuía a GMIN. Esto solo afecta a la importación que imita a ngspice;
#: la física del laboratorio sigue con el SI 2019.
K_BOLTZMANN = Decimal("1.38064852e-23")
Q_ELECTRON = Decimal("1.6021766208e-19")
TNOM_K = Decimal("300.15")

with localcontext() as _ctx:
    _ctx.prec = 50
    VT_TNOM = K_BOLTZMANN * TNOM_K / Q_ELECTRON
    #: Vt de las uniones de puerta del JFET en ngspice 42: el mismo que VT_TNOM (medido)
    VT_JFET_TNOM = VT_TNOM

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
          "LEVEL": "1", "LD": "0", "RD": "0", "RS": "0", "RSH": "0"},
    "J": {"BETA": "1e-4", "VTO": "-2", "LAMBDA": "0", "RD": "0", "RS": "0",
          "IS": "1e-14"},
}

#: parámetros que, fuera de su valor por defecto, cambian el punto DC de ngspice
#: y el motor no modela (se avisa de que el DC diferirá)
CAMBIAN_DC = {
    "D": {},
    "Q": {"IRB": None, "RBM": None},
    "M": {},
    "J": {},
}

#: tensión de Early directa de ngspice (alias): 0 o ausente = infinito (sin Early)
EARLY = ("VAF", "VA")

#: parte de continua de Gummel-Poon que el motor modela (2026-12-10): parámetro del
#: motor → (claves de ngspice, alias incluidos; ¿escala con AREA?; unidad). Para
#: VAF/VAR/IKF/IKR, 0 o ausente = infinito (no se pasa al motor)
GUMMEL_POON = {"Vaf": (("VAF", "VA"), False, "V"), "Var": (("VAR", "VB"), False, "V"),
               "Ikf": (("IKF", "IK"), True, "A"), "Ikr": (("IKR",), True, "A"),
               "Ise": (("ISE",), True, "A"), "Isc": (("ISC",), True, "A"),
               "Xtf": (("XTF",), False, "1"), "Vtf": (("VTF",), False, "V"),
               "Itf": (("ITF",), True, "A"), "Ptf": (("PTF",), False, "1")}
GP_CLAVES = frozenset(k for claves, _a, _u in GUMMEL_POON.values() for k in claves) | {"NE", "NC"}

#: cargas de union (Gummel-Poon transitorio): entran en el motor como
#: parametros del Q (Cje/Cjc por AREA; Tf/Tr/Fc sin escalar)
CARGAS_Q = frozenset({"CJE", "VJE", "MJE", "CJC", "VJC", "MJC", "TF", "TR", "FC"})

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
          "XTB", "XTI", "KF", "AF", "FC", "TNOM", "VCEO", "ICRATING", "MFG", "TYPE", "SUBS",
          # 2026-12-11: térmicos de RB/RC/RE/RBM; a TNOM no cambian nada (con .temp, sí entran)
          "TRB1", "TRB", "TRB2", "TRC1", "TRC", "TRC2", "TRE1", "TRE", "TRE2", "TRM1", "TRM2"),
    "M": ("CGSO", "CGDO", "CGBO", "CBD", "CBS", "CJ", "MJ", "CJSW", "MJSW", "PB", "FC",
          "KF", "AF", "TNOM", "IS", "JS", "MFG", "TYPE",
          # WD: el nivel 1 de ngspice no lo usa en continua (medido con ngspice 42, 2026-12-10)
          "WD"),
    "J": ("CGS", "CGD", "PB", "FC", "M", "KF", "AF", "TNOM", "VTOTC", "BETATCE", "XTI", "EG",
          "TCV", "BEX",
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


def _capacidades_mos(ref: str, crudos: dict, entorno) -> dict:
    """Solapes (CGSO, CGDO, CGBO en F/m) y uniones de sustrato (CBD, CBS: el total en F, no por
    superficie) de una tarjeta MOS, con PB, MJ y FC si hay uniones."""
    from academic_core.domain.circuits.units import Quantity as _Qty
    from academic_core.domain.circuits.units import Unit as _Unit
    por_metro = _Unit("F/m", "F", "", (-1, -3, 4, 2, 0, 0, 0), Decimal(1))
    out: dict = {}
    for campo, clave in (("Cgso", "CGSO"), ("Cgdo", "CGDO"), ("Cgbo", "CGBO")):
        v = _num(crudos.get(clave, "0"), entorno, f"{ref}.{clave}")
        if v > 0:
            out[campo] = _Qty(v, por_metro)
    for campo, clave in (("Cjbd", "CBD"), ("Cjbs", "CBS")):
        v = _num(crudos.get(clave, "0"), entorno, f"{ref}.{clave}")
        if v > 0:
            out[campo] = _q(v, "F")
    if "Cjbd" in out or "Cjbs" in out:
        for campo, clave, unidad in (("Pb", "PB", "V"), ("Mj", "MJ", "1"), ("Fc", "FC", "1")):
            if clave in crudos:
                v = _num(crudos[clave], entorno, f"{ref}.{clave}")
                if v > 0:
                    out[campo] = _q(v, unidad)
    return out


def _params_mos2(ref, polaridad, signo, val, crudos, entorno, instancia, w, leff, avisos):
    """Parametros del motor para un MOS LEVEL=2 (ngspice MOS2, subconjunto DC
    de `mna.mosfet_nivel2`): Kp POR CUADRO (sin W/Le), W y Le explicitos.

    Defaults de ngspice (mos2temp.c): TOX 1e-7, UEXP 0, UCRIT 1e4 V/cm,
    VMAX 0, DELTA 0, XJ 0, NEFF 1; con NSUB: PHI/GAMMA/VTO derivados y
    Xd = sqrt(2*epsSi/(q*NSUB)). NSS > 0 se rehusa (fuera del subconjunto:
    estados superficiales). Diodos de sustrato: JS*Ad/JS*As si JS > 0 y hay
    superficies; si no, IS (defecto de ngspice 1e-14 A)."""
    from academic_core.domain.circuits.units import Quantity as _Qty
    from academic_core.domain.circuits.units import Unit as _Unit
    if _num(crudos.get("NSS", "0"), entorno, f"{ref}.NSS") > 0:
        raise EntradaInvalida(
            f"{ref}: NSS > 0 (estados superficiales rapidos) no esta en el "
            "subconjunto MOS2 del motor")
    for _k in ("IS", "JS"):
        if _k in crudos and _num(crudos[_k], entorno, f"{ref}.{_k}") < 0:
            raise EntradaInvalida(f"{ref}: {_k} < 0")
    tox = _num(crudos.get("TOX", "1e-7"), entorno, f"{ref}.TOX")
    if tox <= 0:
        raise EntradaInvalida(f"{ref}: TOX tiene que ser > 0")
    cox = Decimal("3.9") * Decimal("8.854214871e-12") / tox
    phi = val["PHI"]
    gamma = val["GAMMA"]
    vto = val["VTO"]
    xd = None
    if "NSUB" in crudos:
        nsub_cm = _num(crudos["NSUB"], entorno, f"{ref}.NSUB")  # cm^-3 (tarjeta)
        if nsub_cm * Decimal("1e6") <= Decimal("1.45e16"):
            raise EntradaInvalida(f"{ref}: NSUB < Ni (ngspice lo rechaza)")
        from academic_core.domain.circuits.math.trig import make_context
        ctx = make_context()
        phi = (2 * VT_TNOM * ctx.ln(nsub_cm * Decimal("1e6") / Decimal("1.45e16"))
               if "PHI" not in crudos else phi)
        if phi < Decimal("0.1"):
            phi = Decimal("0.1")
        if "GAMMA" not in crudos:
            gamma = (2 * Decimal("11.70") * Decimal("8.854214871e-12")
                     * Decimal("1.602176634e-19") * nsub_cm * Decimal("1e6")).sqrt(ctx) / cox
        if "VTO" not in crudos:
            egf = Decimal("1.16") - (Decimal("7.02e-4") * TNOM_K * TNOM_K) / (TNOM_K + 1108)
            tpg = _num(crudos.get("TPG", "1"), entorno, f"{ref}.TPG")
            fermis = signo * Decimal("0.5") * phi
            if tpg != 0:
                fermig = signo * tpg * Decimal("0.5") * egf
                wkfng = Decimal("3.25") + Decimal("0.5") * egf - fermig
            else:
                wkfng = Decimal("3.2")
            wkfngs = wkfng - (Decimal("3.25") + Decimal("0.5") * egf + fermis)
            vfb = wkfngs
            vto = vfb + signo * (gamma * phi.sqrt(ctx) + phi)
        xd = ((2 * Decimal("11.70") * Decimal("8.854214871e-12"))
              / (Decimal("1.602176634e-19") * nsub_cm * Decimal("1e6"))).sqrt(ctx)
    _kp = val["KP"] if "KP" in crudos else (
        _num(crudos.get("U0", crudos.get("UO", "600")), entorno, f"{ref}.U0")
        * Decimal("1e-4") * cox)
    params = {"polarity": polaridad, "Model": "L2",
              "Kp": _q(_kp, "A/V^2"), "Vto": _q(signo * vto, "V"),
              "Lambda": _q(val["LAMBDA"], "1/V"), "Phi": _q(phi, "V"),
              "Gamma": _q(gamma, "1"), "W": _q(w, "m"), "Le": _q(leff, "m"),
              "Tox": _q(tox, "m")}
    def _fld(campo, clave, unidad, escala=Decimal(1)):
        if clave in crudos:
            v = _num(crudos[clave], entorno, f"{ref}.{clave}") * escala
            if v < 0:
                raise EntradaInvalida(f"{ref}: {clave} = {crudos[clave]} < 0")
            if v > 0:
                params[campo] = _q(v, unidad)
    _fld("Uexp", "UEXP", "1")
    if "UCRIT" in crudos:
        _uc = _num(crudos["UCRIT"], entorno, f"{ref}.UCRIT")
        if _uc <= 0:
            raise EntradaInvalida(f"{ref}: UCRIT tiene que ser > 0")
        params["Ucrit"] = _Qty(_uc * 100, _Unit("V/m", "V", "", (1, 1, -3, -1, 0, 0, 0), Decimal(1)))
    if "VMAX" in crudos:
        _vm = _num(crudos["VMAX"], entorno, f"{ref}.VMAX")
        if _vm < 0:
            raise EntradaInvalida(f"{ref}: VMAX < 0")
        if _vm > 0:
            params["Vmax"] = _Qty(_vm, _Unit("m/s", "m", "", (0, 1, -1, 0, 0, 0, 0), Decimal(1)))
    _fld("Delta", "DELTA", "1")
    if "NFS" in crudos:
        _nfs = _num(crudos["NFS"], entorno, f"{ref}.NFS")
        if _nfs < 0:
            raise EntradaInvalida(f"{ref}: NFS < 0")
        if _nfs > 0:
            params["Nfs"] = _Qty(_nfs * Decimal("1e4"),
                                 _Unit("1/m^2", "m", "", (0, -2, 0, 0, 0, 0, 0), Decimal(1)))
    _fld("Xj", "XJ", "m")
    _fld("Neff", "NEFF", "1")
    params.update(_capacidades_mos(ref, crudos, entorno))
    for _campo, _clave in (("Ad", "AD"), ("As", "AS")):
        if _clave in instancia:
            _av = _num(instancia[_clave], entorno, f"{ref}.{_clave}")
            if _av > 0:
                params[_campo] = _Qty(_av, _Unit("m^2", "m", "", (0, 2, 0, 0, 0, 0, 0), Decimal(1)))
    if "U0" in crudos or "UO" in crudos:
        _u0k = "U0" if "U0" in crudos else "UO"
        _u0 = _num(crudos[_u0k], entorno, f"{ref}.{_u0k}")
        if _u0 <= 0:
            raise EntradaInvalida(f"{ref}: {_u0k} tiene que ser > 0")
        params["U0"] = _Qty(_u0, _Unit("cm2/Vs", "m", "", (-1, 0, 4, 1, 0, 0, 0), Decimal(1)))
    # diodos de sustrato (ngspice mos2load: JS por superficie si JS>0 y hay
    # Ad/As; en otro caso IS, con defecto 1e-14 como la tarjeta MOS2)
    _ad = _num(instancia["AD"], entorno, f"{ref}.AD") if "AD" in instancia else Decimal(0)
    _as = _num(instancia["AS"], entorno, f"{ref}.AS") if "AS" in instancia else Decimal(0)
    _js = _num(crudos.get("JS", "0"), entorno, f"{ref}.JS")
    _is = _num(crudos.get("IS", "1e-14"), entorno, f"{ref}.IS")
    if _js > 0 and _ad > 0 and _as > 0:
        _isbd, _isbs = _js * _ad, _js * _as
    else:
        _isbd = _isbs = _is
    if _isbd > 0 or _isbs > 0:
        params["Isbd"] = _q(_isbd, "A")
        params["Isbs"] = _q(_isbs, "A")
        params["Vt"] = _q(VT_TNOM, "V")
    if xd is not None:
        params["Xd"] = _q(xd, "m")
    return params


def aplica(letra: str, ref: str, modelo: dict, instancia: dict,
           entorno: dict | None = None, temp_c: Decimal | None = None,
           modula_base: bool = False) -> tuple[dict, dict, list]:
    """Parámetros del motor para un elemento con su `.MODEL`.

    `modelo` es `{"tipo": "NPN", "params": {"BF": "200", …}}`; `instancia`,
    los `CLAVE=valor` y el `AREA` de la línea del elemento (`{"AREA": "2",
    "W": "10u", "L": "1u"}`). Devuelve `(parametros, series, avisos)`:
    `series` es `{pin: resistencia en Ω}` para las resistencias parásitas
    que hay que poner entre el pin y el dispositivo.

    `temp_c` (°C, de `.temp`; 2026-12-10): la temperatura de simulación. Si
    difiere de `TNOM`, ver `_a_temperatura` (D, Q, M de nivel 1, J sin coeficientes).

    `modula_base` (2026-12-11; lo pasa la importación de netlists, que crea la R de base en
    serie): con `RB > 0` y `RBM` dado, el BJT recibe `Rbm = RBM/AREA` e `Irb = IRB·AREA`
    (si `IRB > 0`) y el motor de continua modula esa R (`mna/bjt.py`). Sin `RBM`, `IRB` no
    cambia nada en ngspice (rbb = RB) y con `RB = 0` tampoco (medido con ngspice 42). Sin
    `modula_base` (la importación de `.lib`, que no crea resistencias en serie) se avisa como
    antes.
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
        if prohibido in crudos and "KP" not in crudos \
                and not (letra == "M" and crudos.get("LEVEL", "1") == "2") \
                and not (letra == "M" and crudos.get("LEVEL", "1") == "1"
                         and "TOX" in crudos):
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
           if k in DEFECTOS[letra] or k in CAMBIAN_DC[letra]
           or (letra == "Q" and k in GP_CLAVES)
           or (letra == "Q" and k in CARGAS_Q)}
    area = _num(instancia.get("AREA", "1"), entorno, f"{ref}.AREA")
    if area <= 0:
        raise EntradaInvalida(f"{ref}: AREA tiene que ser > 0")
    avisos: list[str] = []
    _deriva_l1 = (letra == "M" and crudos.get("LEVEL", "1") == "1"
                  and "TOX" in crudos)
    for k, defecto in CAMBIAN_DC[letra].items():
        if modula_base and letra == "Q" and k in ("IRB", "RBM"):
            continue                      # entran en el motor (abajo)
        if _deriva_l1 and k in ("TOX", "U0", "UO", "NSUB", "NSS", "TPG"):
            continue                      # derivaciones mos1temp (abajo)
        if k in crudos and (defecto is None or val[k] != Decimal(defecto)):
            avisos.append(f"{ref}: {k} = {crudos[k]} cambia el punto de trabajo de "
                          "ngspice y el motor del laboratorio no lo modela")
    usados = set(DEFECTOS[letra]) | set(CAMBIAN_DC[letra])
    if _deriva_l1:
        usados |= {"TOX", "U0", "UO", "NSUB", "NSS", "TPG"}
    if temp_c is not None:   # coeficientes de las resistencias en serie (2026-12-11)
        usados |= {k for ks in TR_SERIE.get(letra, {}).values() for grupo in ks for k in grupo}
    if letra == "Q":
        usados |= GP_CLAVES | CARGAS_Q
    if letra == "D":
        usados |= set(RUPTURA) | {"IKF", "IK", "ISR", "NR", "CJO", "CJ0", "CJ", "TT", "FC",
                                  "CJSW", "VJSW", "MJSW", "PJ"}
        if ("ISR" in crudos and _num(crudos["ISR"], entorno, f"{ref}.ISR") != 0) or any(
                k in crudos and _num(crudos[k], entorno, f"{ref}.{k}") > 0
                for k in ("CJO", "CJ0", "CJ")):
            usados |= {"VJ", "PB", "M", "MJ"}  # entran en ISR y/o en la deplexion
    if letra == "J":  # B (y PB si B ≠ 1): JFET de Sydney, 2026-12-10
        usados |= {"B", "N"}
        if "N" in crudos:
            avisos.append(f"{ref}: N: ngspice 42 no tiene N en el JFET (lo ignora); el motor usa "
                          "emisión 1 en las uniones de puerta, como ngspice")
        if "B" in crudos and _num(crudos["B"], entorno, f"{ref}.B") != 1:
            usados |= {"PB"}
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
                      "Vt": _q(VT_TNOM, "V"),
                      # 2026-12-11: región inversa de ngspice (cola cúbica bajo −3·N·Vt)
                      "RevTail": _q(Decimal(1), "1")}
            if val["RS"]:
                series["A"] = val["RS"] / area
            # 2026-12-10: rodilla de alta inyección (IKF, alias IK; por AREA; 0 = sin rodilla)
            ikfs = [_num(crudos[k], entorno, f"{ref}.{k}") for k in ("IKF", "IK") if k in crudos]
            if len(ikfs) == 2 and ikfs[0] != ikfs[1]:
                raise EntradaInvalida(f"{ref}: IKF/IK (alias) con valores distintos")
            if ikfs and ikfs[0] < 0:
                raise EntradaInvalida(f"{ref}: IKF = {ikfs[0]} < 0")
            if ikfs and ikfs[0] > 0:
                params["Ikf"] = _q(ikfs[0] * area, "A")
            # 2026-12-10: recombinación (ISR por AREA, NR; con VJ/PB y M/MJ de su factor de
            # tensión). 0 = sin término, como ngspice
            isr = _num(crudos.get("ISR", "0"), entorno, f"{ref}.ISR")
            if isr < 0:
                raise EntradaInvalida(f"{ref}: ISR = {isr} < 0")
            if isr > 0:
                rec = {}
                for motor, claves, dflt in (("Nr", ("NR",), "2"), ("Vj", ("VJ", "PB"), "1"),
                                            ("M", ("M", "MJ"), "0.5")):
                    vals = [_num(crudos[k], entorno, f"{ref}.{k}") for k in claves if k in crudos]
                    if len(vals) == 2 and vals[0] != vals[1]:
                        raise EntradaInvalida(f"{ref}: {'/'.join(claves)} (alias) con valores distintos")
                    v = vals[0] if vals else Decimal(dflt)
                    if v <= 0:
                        raise EntradaInvalida(f"{ref}: {claves[0]} = {v} ≤ 0 con ISR")
                    rec[motor] = v
                params.update({"Isr": _q(isr * area, "A"), "Nr": _q(rec["Nr"], "1"),
                               "Vj": _q(rec["Vj"], "V"), "M": _q(rec["M"], "1")})
            # cargas de union (2026-12-14): deplexion CJO (alias CJ0/CJ, por
            # AREA; VJ/PB y M/MJ compartidos con ISR, defectos de ngspice) y
            # difusion TT; FC solo con CJO
            _cjos = [_num(crudos[k], entorno, f"{ref}.{k}")
                     for k in ("CJO", "CJ0", "CJ") if k in crudos]
            if len(set(_cjos)) > 1:
                raise EntradaInvalida(f"{ref}: CJO/CJ0/CJ (alias) con valores distintos")
            if _cjos and _cjos[0] < 0:
                avisos.append(f"{ref}: parte dinámica no importada: "
                              f"CJO = {_cjos[0]} < 0")
            if _cjos and _cjos[0] > 0:
                params["Cjo"] = _q(_cjos[0] * area, "F")
                if "Vj" not in params:
                    _vjs = [_num(crudos[k], entorno, f"{ref}.{k}")
                            for k in ("VJ", "PB") if k in crudos]
                    params["Vj"] = _q(_vjs[0] if _vjs else Decimal(1), "V")
                    _mjs = [_num(crudos[k], entorno, f"{ref}.{k}")
                            for k in ("M", "MJ") if k in crudos]
                    params["M"] = _q(_mjs[0] if _mjs else Decimal("0.5"), "1")
                if "FC" in crudos:
                    params["Fc"] = _q(_num(crudos["FC"], entorno, f"{ref}.FC"), "1")
            if "TT" in crudos and _num(crudos["TT"], entorno, f"{ref}.TT") > 0:
                params["Tt"] = _q(_num(crudos["TT"], entorno, f"{ref}.TT"), "s")
            # lateral (2026-12-15): CJSW x PJ (perimetro de instancia o de
            # tarjeta; sin PJ, ngspice lo multiplica por 0: sin termino)
            if "CJSW" in crudos:
                _cjsw = _num(crudos["CJSW"], entorno, f"{ref}.CJSW")
                if _cjsw < 0:
                    raise EntradaInvalida(f"{ref}: CJSW = {_cjsw} < 0")
                if _cjsw > 0:
                    _pj = (_num(instancia["PJ"], entorno, f"{ref}.PJ")
                           if "PJ" in instancia else
                           _num(crudos.get("PJ", "0"), entorno, f"{ref}.PJ"))
                    if _pj < 0:
                        raise EntradaInvalida(f"{ref}: PJ < 0")
                    if _pj > 0:
                        params["Cjsw"] = _q(_cjsw * _pj, "F")
                        params["Vjsw"] = _q(
                            _num(crudos.get("VJSW", "1"), entorno, f"{ref}.VJSW"), "V")
                        params["Mjsw"] = _q(
                            _num(crudos.get("MJSW", "0.33"), entorno, f"{ref}.MJSW"), "1")
                        if "FC" in crudos and "Fc" not in params:
                            params["Fc"] = _q(_num(crudos["FC"], entorno, f"{ref}.FC"), "1")
        elif letra == "Q":
            params = {"polarity": polaridad, "Is": _q(val["IS"] * area, "A"),
                      "Bf": _q(val["BF"], "1"), "Br": _q(val["BR"], "1"),
                      "Nf": _q(val["NF"], "1"), "Nr": _q(val["NR"], "1"),
                      "Vt": _q(VT_TNOM, "V")}
            for motor, (claves, escala, unidad) in GUMMEL_POON.items():
                vals = [val[k] for k in claves if k in val]
                if len(vals) > 1 and vals[0] != vals[1]:
                    raise EntradaInvalida(f"{ref}: {'/'.join(claves)} (alias) con valores distintos")
                if vals and vals[0] < 0:
                    raise EntradaInvalida(f"{ref}: {claves[0]} = {vals[0]} < 0")
                if vals and vals[0] > 0:
                    params[motor] = _q(vals[0] * area if escala else vals[0], unidad)
            for sat, motor_n, ideal, defecto in (("Ise", "Ne", "NE", "1.5"), ("Isc", "Nc", "NC", "2")):
                n = val.get(ideal, Decimal(defecto))
                if n <= 0:
                    raise EntradaInvalida(f"{ref}: {ideal} = {n} ≤ 0")
                if sat in params:
                    params[motor_n] = _q(n, "1")
            # cargas de union (2026-12-14): deplexion (CJE/CJC por AREA, con
            # VJE/MJE de ngspice por defecto) y difusion TF/TR constantes;
            # XTF, VTF, ITF y PTF entran como parámetros del motor (GUMMEL_POON)
            for _cjo, _motor_c, _vdef, _motor_v, _mdef, _motor_m in (
                    ("CJE", "Cje", "0.75", "Vje", "0.33", "Mje"),
                    ("CJC", "Cjc", "0.75", "Vjc", "0.33", "Mjc")):
                if _cjo in crudos and _num(crudos[_cjo], entorno, f"{ref}.{_cjo}") > 0:
                    # VJE/PE y MJE/ME (o VJC/PC y MJC/MC). Hasta 2026-12-26 la clave se componía mal
                    # («CE» en vez de «VJE») y los valores de la tarjeta se perdían sin aviso
                    _vk = _motor_v.upper() if _motor_v.upper() in crudos else "P" + _cjo[2]
                    _mk = _motor_m.upper() if _motor_m.upper() in crudos else "M" + _cjo[2]
                    params[_motor_c] = _q(_num(crudos[_cjo], entorno, f"{ref}") * area, "F")
                    params[_motor_v] = _q(_num(crudos.get(_vk, _vdef), entorno, f"{ref}"), "V")
                    params[_motor_m] = _q(_num(crudos.get(_mk, _mdef), entorno, f"{ref}"), "1")
            for _ck, _motor_k, _uni in (("TF", "Tf", "s"), ("TR", "Tr", "s")):
                if _ck in crudos and _num(crudos[_ck], entorno, f"{ref}.{_ck}") > 0:
                    params[_motor_k] = _q(_num(crudos[_ck], entorno, f"{ref}"), _uni)
            if "FC" in crudos and ("Cje" in params or "Cjc" in params):
                params["Fc"] = _q(_num(crudos["FC"], entorno, f"{ref}"), "1")
            for pin, k in (("B", "RB"), ("C", "RC"), ("E", "RE")):
                if val[k]:
                    series[pin] = val[k] / area
            if modula_base and ({"RBM", "IRB"} & set(crudos)) and not val["RB"]:
                avisos.append(f"{ref}: RBM/IRB sin RB: sin base interna, ngspice no los usa "
                              "(no cambian el punto de trabajo)")
            elif modula_base and "IRB" in crudos and "RBM" not in crudos:
                avisos.append(f"{ref}: IRB sin RBM: ngspice toma RBM = RB y la resistencia de "
                              "base queda constante (no cambia el punto de trabajo)")
            if modula_base and "RBM" in crudos and val["RB"]:
                # 2026-12-11: resistencia de base modulada (ngspice: rbpr = RBM/AREA,
                # xjrb = IRB·AREA; IRB = 0 es «sin IRB»)
                if val["RBM"] < 0:
                    raise EntradaInvalida(f"{ref}: RBM = {val['RBM']} < 0")
                params["Rbm"] = _q(val["RBM"] / area, "ohm")
                irb = val.get("IRB", Decimal(0)) if "IRB" in crudos else Decimal(0)
                if irb < 0:
                    raise EntradaInvalida(f"{ref}: IRB = {irb} < 0")
                if irb > 0:
                    params["Irb"] = _q(irb * area, "A")
        elif letra == "M":
            if val["LEVEL"] not in (1, 2):
                raise EntradaInvalida(f"{ref}: LEVEL={crudos.get('LEVEL')} fuera de B.6 "
                                      "(el motor es nivel 1 o 2)")
            w = _num(instancia.get("W", "100u"), entorno, f"{ref}.W")
            l_ = _num(instancia.get("L", "100u"), entorno, f"{ref}.L")
            if w <= 0 or l_ <= 0:
                raise EntradaInvalida(f"{ref}: W y L tienen que ser > 0")
            # umbral normalizado a la polaridad: VTO del NMOS, −VTO del PMOS; > 0 es de
            # acumulación (|VTO|, como antes) y ≤ 0 de vaciamiento (admitido desde 2026-12-08)
            signo = 1 if polaridad == "NMOS" else -1
            # 2026-12-10: L efectiva L − 2·LD (difusión lateral), como el nivel 1 de ngspice
            leff = l_ - 2 * val["LD"]
            if leff <= 0:
                raise EntradaInvalida(f"{ref}: L − 2·LD = {leff} ≤ 0")
            # RD/RS de la tarjeta; si no se dan, RSH·NRD y RSH·NRS (cuadrados de la instancia,
            # 1 por defecto), como ngspice
            for pin, k, nsq in (("D", "RD", "NRD"), ("S", "RS", "NRS")):
                if k in crudos:
                    rr = val[k]
                elif val["RSH"]:
                    rr = val["RSH"] * _num(instancia.get(nsq, "1"), entorno, f"{ref}.{nsq}")
                else:
                    rr = Decimal(0)
                if rr < 0:
                    raise EntradaInvalida(f"{ref}: resistencia serie {k} = {rr} < 0")
                if rr:
                    series[pin] = rr
            if val["LEVEL"] == 2:
                params = _params_mos2(ref, polaridad, signo, val, crudos, entorno,
                                      instancia, w, leff, avisos)
            else:
                # Nivel 1 (mos1temp.c): con TOX, KP se deriva de U0 (defecto
                # 600) si falta; PHI/GAMMA/VTO se derivan de NSUB si faltan
                _phi_l1, _gamma_l1, _vto_l1 = val["PHI"], val["GAMMA"], val["VTO"]
                _kp_l1 = val["KP"] * w / leff
                if "TOX" in crudos:
                    _tox_l1 = _num(crudos["TOX"], entorno, f"{ref}.TOX")
                    if _tox_l1 <= 0:
                        raise EntradaInvalida(f"{ref}: TOX tiene que ser > 0")
                    _cox_l1 = Decimal("3.9") * Decimal("8.854214871e-12") / _tox_l1
                    if "KP" not in crudos:
                        _u0_l1 = _num(crudos.get("U0", crudos.get("UO", "600")),
                                      entorno, f"{ref}.U0")
                        _kp_l1 = _u0_l1 * Decimal("1e-4") * _cox_l1 * w / leff
                    if "NSUB" in crudos:
                        _nsub1 = _num(crudos["NSUB"], entorno, f"{ref}.NSUB")
                        if _nsub1 * Decimal("1e6") <= Decimal("1.45e16"):
                            raise EntradaInvalida(f"{ref}: NSUB < Ni (ngspice lo rechaza)")
                        from academic_core.domain.circuits.math.trig import make_context as _mc1
                        _ctx1 = _mc1()
                        if "PHI" not in crudos:
                            _phi_l1 = max(Decimal("0.1"), 2 * VT_TNOM * _ctx1.ln(
                                _nsub1 * Decimal("1e6") / Decimal("1.45e16")))
                        if "GAMMA" not in crudos:
                            _gamma_l1 = (2 * Decimal("11.70") * Decimal("8.854214871e-12")
                                         * Decimal("1.602176634e-19")
                                         * _nsub1 * Decimal("1e6")).sqrt(_ctx1) / _cox_l1
                        if "VTO" not in crudos:
                            _egf1 = (Decimal("1.16") - (Decimal("7.02e-4") * TNOM_K * TNOM_K)
                                     / (TNOM_K + 1108))
                            _tpg1 = _num(crudos.get("TPG", "1"), entorno, f"{ref}.TPG")
                            _fermis1 = signo * Decimal("0.5") * _phi_l1
                            if _tpg1 != 0:
                                _fermig1 = signo * _tpg1 * Decimal("0.5") * _egf1
                                _wkfngs1 = (Decimal("3.25") + Decimal("0.5") * _egf1 - _fermig1
                                            - (Decimal("3.25") + Decimal("0.5") * _egf1 + _fermis1))
                            else:
                                _wkfngs1 = (Decimal("3.2")
                                            - (Decimal("3.25") + Decimal("0.5") * _egf1 + _fermis1))
                            _nss1 = _num(crudos.get("NSS", "0"), entorno, f"{ref}.NSS")
                            _vfb1 = _wkfngs1 - (_nss1 * Decimal("1e4")
                                                * Decimal("1.602176634e-19") / _cox_l1)
                            _vto_l1 = _vfb1 + signo * (_gamma_l1 * _phi_l1.sqrt(_ctx1) + _phi_l1)
                params = {"polarity": polaridad, "Kp": _q(_kp_l1, "A/V^2"),
                          "Vto": _q(signo * _vto_l1, "V"), "Lambda": _q(val["LAMBDA"], "1/V"),
                          "Phi": _q(_phi_l1, "V"), "Gamma": _q(_gamma_l1, "1")}
                if "TOX" in crudos:
                    _tox = _num(crudos["TOX"], entorno, f"{ref}.TOX")
                    if _tox <= 0:
                        raise EntradaInvalida(f"{ref}: TOX tiene que ser > 0")
                    params["Tox"] = _q(_tox, "m")
                params.update(_capacidades_mos(ref, crudos, entorno))
                if {"Tox", "Cgso", "Cgdo", "Cgbo"} & set(params):
                    params["W"] = _q(w, "m")
                    params["Le"] = _q(leff, "m")
                # diodos de sustrato L1 (como L2): JS x Ad/As o IS (defecto 1e-14)
                _ad1 = _num(instancia["AD"], entorno, f"{ref}.AD") if "AD" in instancia else Decimal(0)
                _as1 = _num(instancia["AS"], entorno, f"{ref}.AS") if "AS" in instancia else Decimal(0)
                _js1 = _num(crudos.get("JS", "0"), entorno, f"{ref}.JS")
                _is1 = _num(crudos.get("IS", "1e-14"), entorno, f"{ref}.IS")
                if _js1 < 0 or _is1 < 0:
                    raise EntradaInvalida(f"{ref}: IS/JS < 0")
                if _js1 > 0 and _ad1 > 0 and _as1 > 0:
                    _isbd1, _isbs1 = _js1 * _ad1, _js1 * _as1
                else:
                    _isbd1 = _isbs1 = _is1
                if _isbd1 > 0 or _isbs1 > 0:
                    params["Isbd"] = _q(_isbd1, "A")
                    params["Isbs"] = _q(_isbs1, "A")
                    params["Vt"] = _q(VT_TNOM, "V")
        else:  # J
            vto = val["VTO"]
            if vto >= 0:
                raise EntradaInvalida(f"{ref}: VTO = {vto} ≥ 0: un JFET de B.6 tiene "
                                      "VTO < 0 (estrangulamiento)")
            params = {"polarity": polaridad,
                      "Idss": _q(val["BETA"] * vto * vto * area, "A"),
                      "Vp": _q(-vto, "V"), "Lambda": _q(val["LAMBDA"], "1/V")}
            # 2026-12-10: B de la cola de dopado (modelo de Sydney de ngspice), con PB
            b_ = _num(crudos.get("B", "1"), entorno, f"{ref}.B")
            if b_ <= 0:
                raise EntradaInvalida(f"{ref}: B = {b_} ≤ 0")
            if b_ != 1:
                pb = _num(crudos.get("PB", "1"), entorno, f"{ref}.PB")
                if pb <= 0:
                    raise EntradaInvalida(f"{ref}: PB = {pb} ≤ 0")
                params.update({"B": _q(b_, "1"), "Pb": _q(pb, "V")})
            # capacidades de union (CGS/CGD x AREA, PB con defecto 1, FC)
            if _num(crudos.get("CGS", "0"), entorno, f"{ref}.CGS") > 0:
                params["Cgs"] = _q(_num(crudos["CGS"], entorno, f"{ref}.CGS") * area, "F")
            if _num(crudos.get("CGD", "0"), entorno, f"{ref}.CGD") > 0:
                params["Cgd"] = _q(_num(crudos["CGD"], entorno, f"{ref}.CGD") * area, "F")
            if "Cgs" in params or "Cgd" in params:
                if "Pb" not in params:
                    params["Pb"] = _q(_num(crudos.get("PB", "1"), entorno, f"{ref}.PB"), "V")
                if "FC" in crudos:
                    params["Fc"] = _q(_num(crudos["FC"], entorno, f"{ref}.FC"), "1")
            # 2026-12-10: uniones de puerta (IS·AREA; antes solo se avisaba de IS). ngspice 42
            # no tiene N en el JFET («unrecognized parameter (n) - ignored»): emisión 1
            if val["IS"] <= 0:
                raise EntradaInvalida(f"{ref}: IS del JFET tiene que ser > 0")
            params.update({"Is": _q(val["IS"] * area, "A"), "N": _q(Decimal(1), "1"),
                           "Vt": _q(VT_JFET_TNOM, "V")})
            for pin, k in (("D", "RD"), ("S", "RS")):
                if val[k]:
                    series[pin] = val[k] / area
    if temp_c is not None:
        params = _a_temperatura(letra, ref, params, crudos, entorno, Decimal(temp_c), avisos)
        params, series = _resistencias_a_temperatura(letra, ref, params, series, crudos, entorno,
                                                     Decimal(temp_c))
    if letra == "D" and "BV" in crudos:
        params = _ruptura(ref, params, crudos, entorno, area, avisos)
    return params, series, avisos


#: coeficientes térmicos de las resistencias parásitas (2026-12-11): pin (o parámetro del
#: motor) → (lineal, cuadrático), con sus alias de ngspice
TR_SERIE = {"D": {"A": (("TRS1", "TRS"), ("TRS2",))},
            "Q": {"B": (("TRB1", "TRB"), ("TRB2",)), "C": (("TRC1", "TRC"), ("TRC2",)),
                  "E": (("TRE1", "TRE"), ("TRE2",)), "Rbm": (("TRM1",), ("TRM2",))}}


def _resistencias_a_temperatura(letra, ref, params, series, crudos, entorno, temp_c):
    """R(T) = R·(1 + TR1·ΔT + TR2·ΔT²), ΔT = T − TNOM, en las resistencias en serie (y `Rbm`).

    Medido con ngspice 42 (2026-12-11, `tests/test_circuits_spice_resistencias_temperatura.py`):
    RS del diodo con TRS1/TRS2; RB, RC, RE y RBM del BJT con TRB, TRC, TRE y TRM. Sin
    coeficientes (o a TNOM) no cambia nada. Un factor ≤ 0 falla cerrado.
    """
    tabla = TR_SERIE.get(letra)
    if not tabla:
        return params, series
    with localcontext() as ctx:
        ctx.prec = 50
        dt = temp_c - _num(crudos.get("TNOM", "27"), entorno, f"{ref}.TNOM")
        if dt == 0:
            return params, series
        series, params = dict(series), dict(params)
        for destino, (lineales, cuadraticos) in tabla.items():
            coef = []
            for claves in (lineales, cuadraticos):
                vals = [_num(crudos[k], entorno, f"{ref}.{k}") for k in claves if k in crudos]
                if len(vals) == 2 and vals[0] != vals[1]:
                    raise EntradaInvalida(f"{ref}: {'/'.join(claves)} (alias) con valores distintos")
                coef.append(vals[0] if vals else Decimal(0))
            if not any(coef):
                continue
            factor = 1 + coef[0] * dt + coef[1] * dt * dt
            if destino in series:
                r = series[destino] * factor
            elif destino in params:
                r = params[destino].to_base() * factor
            else:
                continue
            if r < 0 or (r == 0 and destino != "Rbm"):
                raise EntradaInvalida(f"{ref}: resistencia en serie de {destino} ≤ 0 a "
                                      f"{temp_c} °C (factor térmico {factor})")
            if destino in series:
                series[destino] = r
            else:
                params[destino] = _q(r, "ohm")
        return params, series


#: claves de la ruptura del diodo que se modelan (2026-12-10)
RUPTURA = ("BV", "IBV", "NBV")


def _ruptura(ref, params, crudos, entorno, area, avisos):
    """`BV`, `IBV`, `NBV` del diodo → variante ZENER del motor (2026-12-10).

    ngspice (`diotemp.c`) no rompe en `BV`: ajusta `xbv` para que por la ruptura pasen
    `IBV` (sin `AREA`, medido) en `−BV`, resolviendo ``csat·(exp((BV − xbv)/(NBV·Vt)) − 1 + xbv/Vt) = IBV``
    por punto fijo, y en `diode load` usa ``−csat·exp(−(xbv + V)/(NBV·Vt))`` por debajo de
    `−xbv`. La variante ZENER del motor tiene esa forma con ``Vz = xbv``, ``Iz = csat`` y
    ``nz = NBV``; difiere en del orden de `csat` (fA) cerca de la ruptura. Aquí el punto fijo
    se lleva a convergencia; ngspice para con `RELTOL·IBV` (con `RELTOL = 1e-3`, `xbv` puede
    diferir unos µV). Si `IBV < csat·BV/Vt`, ngspice sube `IBV` a ese valor y `xbv = BV`.
    """
    with localcontext() as ctx:
        ctx.prec = 50
        bv = _num(crudos["BV"], entorno, f"{ref}.BV")
        if bv <= 0:
            raise EntradaInvalida(f"{ref}: BV = {bv} ≤ 0")
        ibv = _num(crudos.get("IBV", "1e-3"), entorno, f"{ref}.IBV")
        if ibv <= 0:
            raise EntradaInvalida(f"{ref}: IBV = {ibv} ≤ 0")
        csat, vt = params["Is"].to_base(), params["Vt"].to_base()
        nbv = (_num(crudos["NBV"], entorno, f"{ref}.NBV") if "NBV" in crudos
               else params["n"].to_base())
        if nbv <= 0:
            raise EntradaInvalida(f"{ref}: NBV = {nbv} ≤ 0")
        # IBV NO escala con AREA en ngspice 42 (medido: con IBV·AREA la tensión de ruptura
        # difería 28 mV con AREA = 3; sin escalar coincide a 1e-8 V)
        cbv = ibv
        if cbv < csat * bv / vt:
            xbv = bv
            avisos.append(f"{ref}: IBV < IS·BV/Vt: como ngspice, la ruptura empieza en BV")
        else:
            xbv = bv - nbv * vt * (1 + cbv / csat).ln()
            for _ in range(500):
                nuevo = bv - nbv * vt * (cbv / csat + 1 - xbv / vt).ln()
                if abs(nuevo - xbv) <= abs(xbv) * Decimal("1e-40"):
                    xbv = nuevo
                    break
                xbv = nuevo
            else:
                raise EntradaInvalida(f"{ref}: el ajuste de la ruptura (xbv) no converge")
        out = dict(params)
        out.update({"kind": "ZENER", "Vz": _q(xbv, "V"), "nz": _q(nbv, "1"), "Iz": _q(csat, "A")})
        avisos.append(f"{ref}: ruptura BV = {bv} V con IBV = {cbv} A → zéner del motor con "
                      f"Vz = {xbv:.9g} V (el xbv de ngspice)")
        return out


#: valores por defecto de ngspice para el escalado con la temperatura
DEFECTOS_T = {"D": {"EG": "1.11", "XTI": "3", "TNOM": "27"},
              "Q": {"EG": "1.11", "XTI": "3", "XTB": "0", "TNOM": "27"}}


def _a_temperatura(letra, ref, params, crudos, entorno, temp_c, avisos):
    """Escalado con la temperatura de ngspice (`TLEV = 0`) para D y Q (2026-12-10).

    Con T = temp_c + 273,15 K y Tn = TNOM + 273,15 K, Vt = k·T/q y:

    * D: ``Is(T) = Is·exp((T/Tn − 1)·EG/(N·Vt) + (XTI/N)·ln(T/Tn))``; ISR igual con NR;
    * Q: ``f = (T/Tn − 1)·EG/Vt + XTI·ln(T/Tn)``, ``b = (T/Tn)^XTB``:
      ``Is·e^f``, ``Bf·b``, ``Br·b``, ``Ise·e^(f/NE)/b``, ``Isc·e^(f/NC)/b``.

    Lo demás (VAF, IKF, RS…) no cambia, como en ngspice con sus coeficientes
    térmicos por defecto. M (nivel 1): `_mos_a_temperatura`. J (medido con ngspice 42): VTO + VTOTC·ΔT (o VTO − TCV·ΔT), β·1,01^(BETATCE·ΔT)
    (o β·(T/Tn)^BEX); en Sydney, F con PB y VTO sin escalar; uniones de puerta como
    el diodo con N = 1 y `VT_JFET_TNOM·T/Tn`.
    """
    with localcontext() as ctx:
        ctx.prec = 50
        tk = temp_c + Decimal("273.15")
        tnom_c = _num(crudos.get("TNOM", "27"), entorno, f"{ref}.TNOM")
        tn = tnom_c + Decimal("273.15")
        if tk <= 0:
            raise EntradaInvalida(f"{ref}: temperatura {temp_c} °C por debajo del cero absoluto")
        if tk == tn:
            return params
        if letra == "M":
            return _mos_a_temperatura(ref, params, tk, tn, temp_c, tnom_c, avisos)
        if letra == "J":
            # canal (2026-12-11, medido con ngspice 42): VTO(T) = VTO + VTOTC·ΔT si se da VTOTC,
            # si no VTO − TCV·ΔT; β(T) = β·1,01^(BETATCE·ΔT) si se da BETATCE, si no β·(T/Tn)^BEX
            dt = tk - tn
            coef = {k: _num(crudos[k], entorno, f"{ref}.{k}")
                    for k in ("VTOTC", "TCV", "BETATCE", "BEX") if k in crudos}
            vp0 = params["Vp"].to_base()
            beta_area = params["Idss"].to_base() / (vp0 * vp0)
            vto = -vp0 + (coef["VTOTC"] * dt if "VTOTC" in coef else -coef.get("TCV", 0) * dt)
            if "BETATCE" in coef:
                beta_area *= Decimal("1.01") ** (coef["BETATCE"] * dt)
            else:
                beta_area *= (tk / tn) ** coef.get("BEX", Decimal(0))
            if vto >= 0:
                raise EntradaInvalida(f"{ref}: VTO({temp_c} °C) = {vto} ≥ 0: fuera del JFET de B.6")
            # uniones de puerta como el diodo con N = 1 y el Vt del JFET
            eg = _num(crudos.get("EG", "1.11"), entorno, f"{ref}.EG")
            # XTI sin dar no aplica el término (equivale a 0), aunque `showmod` muestre 3:
            # medido con ngspice 42 a −40, 85 y 150 °C (tests/test_circuits_spice_jfet_puerta.py)
            xti = _num(crudos.get("XTI", "0"), entorno, f"{ref}.XTI")
            vt_j = VT_JFET_TNOM * tk / TNOM_K
            ratio = tk / tn
            nuevo = dict(params)
            nuevo["Is"] = _q(params["Is"].to_base()
                             * ((ratio - 1) * eg / vt_j + xti * ratio.ln()).exp(), "A")
            nuevo["Vt"] = _q(vt_j, "V")
            nuevo["Vp"] = _q(-vto, "V")
            nuevo["Idss"] = _q(beta_area * vto * vto, "A")
            if "B" in params:
                # Sydney: ngspice usa en F = (1 − B)/(PB − VTO) el PB y el VTO sin escalar (medido
                # 2026-12-11: escalar PB como VJ difiere ~1e-2 V; esto coincide ≤ 2e-8 V). El
                # motor calcula F con Pb + Vp(T), así que se le da Pb' = PB + Vp(TNOM) − Vp(T)
                pb_eq = params["Pb"].to_base() + vp0 + vto
                if pb_eq <= 0:
                    raise EntradaInvalida(f"{ref}: PB + Vp(TNOM) − Vp({temp_c} °C) = {pb_eq} ≤ 0: "
                                          "el motor no puede representar ese F de Sydney")
                nuevo["Pb"] = _q(pb_eq, "V")
            avisos.append(f"{ref}: escalado a {temp_c} °C: Vp = {-vto:.6g} V, "
                          f"Idss = {beta_area * vto * vto:.6g} A; IS y Vt de las uniones de puerta")
            return nuevo
        d = DEFECTOS_T[letra]
        v = {k: _num(crudos.get(k, dflt), entorno, f"{ref}.{k}") for k, dflt in d.items()}
        vt = K_BOLTZMANN * tk / Q_ELECTRON
        ratio = tk / tn
        lnr = ratio.ln()
        out = dict(params)
        out["Vt"] = _q(vt, "V")
        if letra == "D":
            n = params["n"].to_base()
            out["Is"] = _q(params["Is"].to_base() * ((ratio - 1) * v["EG"] / (n * vt)
                                                    + v["XTI"] / n * lnr).exp(), "A")
            if "Isr" in params:  # 2026-12-10: como Is con NR; VJ(T) como PHI(T) del MOS
                nr = params["Nr"].to_base()
                out["Isr"] = _q(params["Isr"].to_base() * ((ratio - 1) * v["EG"] / (nr * vt)
                                                          + v["XTI"] / nr * lnr).exp(), "A")
                ref_t = Decimal("300.15")
                vjo = (params["Vj"].to_base() - _pbfact(tn)) / (tn / ref_t)
                tvj = (tk / ref_t) * vjo + _pbfact(tk)
                if tvj <= 0:
                    raise EntradaInvalida(f"{ref}: VJ({temp_c} °C) = {tvj} ≤ 0")
                out["Vj"] = _q(tvj, "V")
        else:
            f = (ratio - 1) * v["EG"] / vt + v["XTI"] * lnr
            b = (v["XTB"] * lnr).exp()
            out["Is"] = _q(params["Is"].to_base() * f.exp(), "A")
            out["Bf"] = _q(params["Bf"].to_base() * b, "1")
            out["Br"] = _q(params["Br"].to_base() * b, "1")
            for sat, ideal in (("Ise", "Ne"), ("Isc", "Nc")):
                if sat in params:
                    out[sat] = _q(params[sat].to_base() * (f / params[ideal].to_base()).exp() / b, "A")
        avisos.append(f"{ref}: escalado a {temp_c} °C (TNOM = {tnom_c} °C): Vt = {vt:.6g} V, "
                      f"Is = {out['Is'].to_base():.6g} A")
        return out


def _eg_si(t):
    """Anchura de la banda prohibida del silicio (eV) a T (K), la de ngspice."""
    return Decimal("1.16") - Decimal("7.02e-4") * t * t / (t + 1108)


def _pbfact(t):
    """El término `pbfact` de ngspice (potenciales de contacto con Eg(T)) a t kelvin."""
    ref_t = Decimal("300.15")
    kb, q = K_BOLTZMANN, Q_ELECTRON
    arg = -_eg_si(t) / (2 * kb * t) + Decimal("1.1150877") / (kb * 2 * ref_t)
    return -2 * (kb * t / q) * (Decimal("1.5") * (t / ref_t).ln() + q * arg)


def _mos_a_temperatura(ref, params, tk, tn, temp_c, tnom_c, avisos):
    """MOS de nivel 1 a otra temperatura (`mos1temp.c` de ngspice): KP·(T/Tn)^−1,5,
    PHI(T) y VTO(T) con la banda prohibida Eg(T) y el potencial de contacto."""
    ref_t = Decimal("300.15")
    pbfact = _pbfact
    pol = params["polarity"]
    tipo = 1 if pol == "NMOS" else -1
    kp, vto_m = params["Kp"].to_base(), params["Vto"].to_base()
    phi, gamma = params["Phi"].to_base(), params["Gamma"].to_base()
    vto = tipo * vto_m  # VTO con el signo de la tarjeta
    ratio = tk / tn
    out = dict(params)
    out["Kp"] = _q(kp / (ratio * ratio.sqrt()), "A/V^2")
    phio = (phi - pbfact(tn)) / (tn / ref_t)
    tphi = (tk / ref_t) * phio + pbfact(tk)
    if tphi <= 0:
        raise EntradaInvalida(f"{ref}: PHI({temp_c} °C) = {tphi} ≤ 0")
    tvbi = vto - tipo * gamma * phi.sqrt() + (_eg_si(tn) - _eg_si(tk)) / 2 + tipo * (tphi - phi) / 2
    tvto = tvbi + tipo * gamma * tphi.sqrt()
    out["Vto"] = _q(tipo * tvto, "V")
    out["Phi"] = _q(tphi, "V")
    avisos.append(f"{ref}: escalado a {temp_c} °C (TNOM = {tnom_c} °C): Kp, Vto = {tipo * tvto:.6g} V, "
                  f"Phi = {tphi:.6g} V; sin las uniones de sustrato (IS/JS): por encima de TNOM su "
                  "fuga crece y ngspice la cuenta (a 150 °C, nA con IS = 1e-14)")
    return out


#: la parte dinámica que el AC de pequeña señal sí simula (`ac/capacidades.py`),
#: con los defectos de ngspice; las claves de la izquierda son alias de ngspice
DINAMICA = {
    "D": {"CJO": "0", "VJ": "1", "M": "0.5", "TT": "0", "FC": "0.5",
          "CJSW": "0", "VJSW": "1", "MJSW": "0.33"},
    "Q": {"CJE": "0", "VJE": "0.75", "MJE": "0.33", "TF": "0", "CJC": "0", "VJC": "0.75",
          "MJC": "0.33", "TR": "0", "XCJC": "1", "CJS": "0", "VJS": "0.75", "MJS": "0",
          "FC": "0.5", "PTF": "0"},
    "M": {"CGSO": "0", "CGDO": "0", "CGBO": "0", "CBD": "0", "CBS": "0", "PB": "0.8",
          "MJ": "0.5", "FC": "0.5"},
    "J": {"CGS": "0", "CGD": "0", "PB": "1", "M": "0.5", "FC": "0.5"},
}
ALIAS_DINAMICA = {"D": {"CJ0": "CJO", "CJ": "CJO", "MJ": "M", "PB": "VJ"},
                  "Q": {"PE": "VJE", "ME": "MJE", "PC": "VJC", "MC": "MJC", "CCS": "CJS",
                        "PS": "VJS", "MS": "MJS"}}

#: dinámica que cambia lo de arriba y el AC no modela: con ella (≠ 0) la parte
#: dinámica de la pieza no se importa (falla cerrado; la continua sí)
DINAMICA_NO = {
    "D": {},
    "Q": {},
    "M": {},
    "J": {},
}


def dinamica(letra: str, ref: str, modelo: dict, instancia: dict,
             entorno: dict | None = None) -> tuple[dict | None, list]:
    """La parte dinámica de una tarjeta para el AC (`metadata["dinamica"]`), o None.

    Los valores salen ya escalados por AREA (D, Q, J) o por W y L (solapes del
    MOS), como texto decimal (los metadatos se guardan en JSON). None si la
    tarjeta no trae nada dinámico, o si trae algo que el AC no modela (el
    aviso dice qué).
    """
    entorno = entorno or {}
    crudos = {k.upper(): v for k, v in modelo["params"].items()}
    for alias, k in ALIAS_DINAMICA.get(letra, {}).items():
        if alias in crudos and k not in crudos:
            crudos[k] = crudos[alias]
    if not any(k in crudos for k in DINAMICA[letra]):
        return None, []
    for k, motivo in DINAMICA_NO[letra].items():
        if k in crudos and _num(crudos[k], entorno, f"{ref}.{k}") != 0:
            return None, [f"{ref}: parte dinámica no importada: {motivo} no se modela en AC"]
    v = {k: _num(crudos.get(k, d), entorno, f"{ref}.{k}") for k, d in DINAMICA[letra].items()}
    with localcontext() as ctx:
        ctx.prec = 50
        if letra == "M":
            w = _num(instancia.get("W", "100u"), entorno, f"{ref}.W")
            ld = _num(crudos.get("LD", "0"), entorno, f"{ref}.LD")
            l_ = _num(instancia.get("L", "100u"), entorno, f"{ref}.L") - 2 * ld
            if any(k in instancia for k in ("AD", "AS", "PD", "PS")) and any(
                    _num(crudos.get(k, "0"), entorno, ref) for k in ("CJ", "CJSW")):
                return None, [f"{ref}: parte dinámica no importada: CJ/CJSW con AD/AS/PD/PS "
                              "no se modelan en AC"]
            out = {"CGS": v["CGSO"] * w, "CGD": v["CGDO"] * w, "CGB": v["CGBO"] * l_,
                   "CBD": v["CBD"], "CBS": v["CBS"], "PB": v["PB"], "MJ": v["MJ"],
                   "FC": v["FC"]}
        else:
            area = _num(instancia.get("AREA", "1"), entorno, f"{ref}.AREA")
            escala = {"D": ("CJO",), "Q": ("CJE", "CJC", "CJS"), "J": ("CGS", "CGD")}[letra]
            out = {k: (x * area if k in escala else x) for k, x in v.items()}
            if letra == "D":
                out["CJ0"] = out.pop("CJO")
                # lateral: total = CJSW x perimetro (PJ de instancia o de
                # tarjeta; sin PJ, ngspice lo multiplica por 0)
                _pj = (_num(instancia["PJ"], entorno, f"{ref}.PJ")
                       if "PJ" in instancia else
                       _num(crudos.get("PJ", "0"), entorno, f"{ref}.PJ"))
                if _pj < 0:
                    raise EntradaInvalida(f"{ref}: PJ < 0")
                out["CJSW"] = out["CJSW"] * _pj
            if letra == "Q" and out["XCJC"] != 1 and _num(crudos.get("RB", "0"), entorno, ref):
                return None, [f"{ref}: parte dinámica no importada: XCJC < 1 con RB "
                              "(CJC repartida a ambos lados de RB) no se modela en AC"]
    for k in ("VJ", "VJE", "VJC", "VJS", "PB"):
        if k in out and out[k] <= 0:
            raise EntradaInvalida(f"{ref}: {k} tiene que ser > 0")
    if any(out[k] < 0 for k in out if k.startswith(("C", "T"))) or not (0 <= out["FC"] < 1):
        raise EntradaInvalida(f"{ref}: capacidades y tiempos ≥ 0 y 0 ≤ FC < 1")
    usados = sorted(k for k in crudos if k in DINAMICA[letra])
    avisos = []
    _trans = [k for k in usados if letra == "Q" and k in CARGAS_Q]
    if letra in ("M", "J"):         # sus capacidades son parámetros del motor (mna/mosfet.py, mna/jfet.py)
        _trans += [k for k in usados if k != "M"]
    if letra == "D":
        _trans += [k for k in usados
                   if k in {"CJO", "CJ0", "CJ", "TT", "CJSW", "VJSW", "MJSW"}
                   and (out.get("CJSW", 0) > 0 if k in {"CJSW", "VJSW", "MJSW"}
                        else True)]
    _solo_ac = [k for k in usados if k not in _trans]
    if _solo_ac:
        avisos.append(f"{ref}: {', '.join(_solo_ac)} entran en el AC de pequeña señal "
                      "(no en el transitorio)")
    if letra == "D" and _num(crudos.get("CJSW", "0"), entorno, ref) > 0 \
            and out.get("CJSW", 0) == 0:
        avisos.append(f"{ref}: CJSW sin PJ (perimetro 0): ngspice lo multiplica "
                      "por 0; sin capacidad lateral")
    if _trans:
        _que = {"D": "cargas del diodo", "Q": "cargas GP"}.get(letra, "capacidades del transistor")
        avisos.append(f"{ref}: {', '.join(_trans)} entran en el AC de pequeña señal y "
                      f"en el transitorio ({_que})")
    texto = {k: str(x) for k, x in out.items()}
    if letra == "Q":
        # SUBS de ngspice: 1 vertical (CJS al colector), −1 lateral (a la base); por
        # defecto vertical el NPN y lateral el PNP (medido con ngspice 47)
        lateral = modelo["tipo"].upper() == "PNP"
        subs = crudos.get("SUBS")
        if subs is not None and out["CJS"] and (_num(subs, entorno, f"{ref}.SUBS") < 0) != lateral:
            # solo el defecto está contrastado con ngspice (NPN vertical, PNP lateral)
            return None, [f"{ref}: parte dinámica no importada: SUBS = {subs} (sustrato "
                          "al revés del defecto) no está contrastado"]
        texto["SUBS"] = "lateral" if lateral else "vertical"
        if lateral and out["CJS"]:
            avisos.append(f"{ref}: CJS va a la base (PNP lateral, como ngspice); LTspice "
                          "26 la pone en el colector")
    if letra == "J" and out["M"] != Decimal("0.5"):
        avisos.append(f"{ref}: M = {out['M']}: ngspice 47 lo ignora en el JFET (usa 0,5); "
                      "el motor, como LTspice 26, lo usa")
    return texto, avisos


__all__ = ["ALIAS_DINAMICA", "CAMBIAN_DC", "DEFECTOS", "DINAMICA", "DINAMICA_NO",
           "SIN_EFECTO_DC", "SOLO_LTSPICE", "TIPOS", "VT_JFET_TNOM", "VT_TNOM", "aplica",
           "dinamica"]
