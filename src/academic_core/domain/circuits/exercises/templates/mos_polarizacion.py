# SPDX-License-Identifier: MIT
"""Plantilla ``mos-polarizacion``: punto Q de un NMOS con divisor y R_S (§15.3).

Modelo de la clave (nivel 1, λ = 0): I_D = K·(V_GS − V_t)² en saturación, con la
**raíz espuria** de la cuadrática (V_GS < V_t) que hay que descartar; en tríodo,
I_D = K·(2(V_GS − V_t)V_DS − V_DS²). La clave resuelve cada región con una
**bisección propia en Decimal** sobre I_D (no usa la forma cerrada) y comprueba
la región que sale. Segundo camino: el Newton de producción del laboratorio
(`rangos_generador._mos_newton`, que no supone región), al 1 %.
Trampa ``triodo``: parámetros que dejan el transistor en tríodo. El nivel sube K y
la proximidad al borde sat/tríodo.
"""

from __future__ import annotations

from decimal import Decimal, localcontext
from fractions import Fraction

from academic_core.domain.circuits.circuits.rangos_generador import _mos_newton
from academic_core.domain.circuits.exercises.templates import Plantilla, e12, registra, texto

VDDS = [9, 12, 15]
VTS = ["1", "1.5", "2", "3"]
KS = {1: ["0.5"], 2: ["0.5", "1"], 3: ["0.5", "1", "2"], 4: ["0.25", "1", "2", "4"],
      5: ["0.1", "0.5", "1", "4", "8"]}       # mA/V²


def resuelve(vdd, rg1, rg2, rd, rs, k, vt):
    """(ID, VGS, VDS, región) por bisección en Decimal. Unidades SI (k en A/V²)."""
    with localcontext() as ctx:
        ctx.prec = 50
        vg = vdd * rg2 / (rg1 + rg2)

        def f(i):                                 # residuo de la ecuación de ID, por región
            vgs = vg - i * rs
            vds = vdd - i * (rd + rs)
            x = vgs - vt
            if x <= 0:
                return -i
            if vds >= x:
                return k * x * x - i
            return k * (2 * x * vds - vds * vds) - i
        lo, hi = Decimal(0), vg / rs if rs else vdd / (rd + rs)
        hi = min(hi, vdd / (rd + rs))
        if f(lo) < 0:
            raise ValueError("cortado")
        for _ in range(200):
            mid = (lo + hi) / 2
            if f(mid) > 0:
                lo = mid
            else:
                hi = mid
        i = (lo + hi) / 2
        vgs, vds = vg - i * rs, vdd - i * (rd + rs)
        x = vgs - vt
        region = "saturacion" if vds >= x else "triodo"
        return i, vgs, vds, region


def _genera(rng, nivel, trampas):
    quiere = "triodo" if "triodo" in trampas else "saturacion"
    for _ in range(3000):
        vdd = Decimal(rng.choice(VDDS))
        vt = Decimal(rng.choice(VTS))
        k = Decimal(rng.choice(KS[nivel])) / 1000
        rg1, rg2 = e12(rng, 5, 5), e12(rng, 5, 5)
        rd, rs = e12(rng, 2, 3), e12(rng, 2, 3)
        rg1, rg2, rd, rs = (Decimal(int(x)) for x in (rg1, rg2, rd, rs))
        try:
            i, vgs, vds, region = resuelve(vdd, rg1, rg2, rd, rs, k, vt)
        except ValueError:
            continue
        if region != quiere or vgs - vt < Decimal("0.3") or i < Decimal("1e-5"):
            continue
        borde = abs(vds - (vgs - vt))
        if borde < (Decimal("0.3") if nivel >= 4 else Decimal("1")):
            continue
        q = _mos_newton({"VDD": vdd, "RG1": rg1, "RG2": rg2, "RD": rd, "RS": rs, "K": k, "Vt": vt})
        if q is None or abs(q[0] - i) > Decimal("0.005") * i:
            continue
        break
    else:                                                       # pragma: no cover
        raise ValueError("sin parámetros válidos")
    datos = {"VDD": texto(Fraction(vdd), "V"), "RG1": texto(Fraction(rg1), "ohm"),
             "RG2": texto(Fraction(rg2), "ohm"), "RD": texto(Fraction(rd), "ohm"),
             "RS": texto(Fraction(rs), "ohm"), "Vt": texto(Fraction(vt), "V"),
             "K": format((k * 1000).normalize(), "f")}   # mA/V², sin unidad (el sistema no tiene A/V²)
    f = lambda x, u: f"{x:.10g} {u}"                             # noqa: E731
    objetivos = [
        {"id": "vg", "magnitud": "VG", "unidad": "V", "puntos": 1, "formula": "VG = VDD*RG2/(RG1+RG2)"},
        {"id": "region", "tipo": "region-de-trabajo", "puntos": 3,
         "dispositivos": {"M1": {"clase": "mos", "estado": "saturacion" if region == "saturacion" else "ohmica"}},
         "pista": "Compara VDS con VGS − Vt."},
        {"id": "id", "magnitud": "ID", "unidad": "mA", "puntos": 3, "esperado": f(i * 1000, "mA"),
         "tipo_magnitud": "dc", "pista": "Resuelve la cuadrática y descarta la raíz con VGS < Vt."},
        {"id": "vgs", "magnitud": "VGS", "unidad": "V", "puntos": 2, "esperado": f(vgs, "V"),
         "tipo_magnitud": "dc"},
        {"id": "vds", "magnitud": "VDS", "unidad": "V", "puntos": 2, "esperado": f(vds, "V"),
         "tipo_magnitud": "dc"},
    ]
    if region == "saturacion":
        objetivos[2]["pista"] += " ID = K·(VGS − Vt)²."
        objetivos.append({"id": "esp", "tipo": "verdadero-falso-justificado", "puntos": 1,
                          "afirmacion": "La raíz de la cuadrática con VGS < Vt es solución válida.",
                          "verdadera": False,
                          "razones": {"a": "con VGS < Vt el transistor estaría cortado: no cumple el modelo",
                                      "b": "toda raíz de una cuadrática es válida",
                                      "c": "tiene menor corriente, luego es la buena",
                                      "d": "solo importa que ID > 0"},
                          "validas": ["a"]})
    return {"enunciado": "Un NMOS (λ = 0) se polariza con divisor de puerta y R_S. Halla el punto de "
                         "trabajo y la región de funcionamiento.",
            "datos": datos, "objetivos": objetivos, "solucion": {"region": region},
            "dificultad": nivel, "bloque": "CI-DE-MOS"}


def _verifica(ej, crudo):
    d = {k: Decimal(q.to_base()) for k, q in ej.datos.items() if k != "K"}
    k = Decimal(str(crudo["datos"]["K"].split()[0])) / 1000
    q = _mos_newton({"VDD": d["VDD"], "RG1": d["RG1"], "RG2": d["RG2"], "RD": d["RD"],
                     "RS": d["RS"], "K": k, "Vt": d["Vt"]})
    assert q is not None, "el Newton del laboratorio no converge"
    i_n, vgs_n, vds_n = q
    ref = {o: Decimal(ej.objetivo(o).referencia) for o in ("id", "vgs", "vds")}
    assert abs(ref["id"] - i_n) <= Decimal("0.01") * i_n, f"ID: clave {ref['id']}, Newton {i_n}"
    assert abs(ref["vgs"] - vgs_n) <= Decimal("0.01") * vgs_n, f"VGS: clave {ref['vgs']}, Newton {vgs_n}"
    assert abs(ref["vds"] - vds_n) <= Decimal("0.01") * vds_n, f"VDS: clave {ref['vds']}, Newton {vds_n}"
    sat = vds_n >= vgs_n - d["Vt"]
    assert (crudo["solucion"]["region"] == "saturacion") == sat, "la región del Newton es otra"


registra(Plantilla("mos-polarizacion", 1, ("triodo",), _genera, _verifica,
                   "K (0,5 mA/V² en el nivel 1; de 0,1 a 8 en el 5) y margen al borde sat/tríodo"))
