# SPDX-License-Identifier: MIT
"""Las calculadoras de «Alta frecuencia» que dan funciones, pares o listas de piezas: aquí salen como texto y tablas."""

from __future__ import annotations

from dataclasses import replace

from academic_core.application.circuit_tool_adapters import _call
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, magnitud
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud as escrita
from academic_core.domain.circuits.circuits.lectura_respuesta import numero


def rebotes(z0: str, rg: str, vg: str, t_ida: str, carga: str = "R", rl: str | None = None, c: str | None = None, l: str | None = None, n: str = "8"):
    """La carga, con su propio campo: R (o abierto), C o L. La tabla dice desde cuándo vale cada escalón."""
    value = {"R": rl, "C": c, "L": l}[carga]
    if value is None:
        raise EntradaInvalida(f"Falta {'R_L' if carga == 'R' else carga} para esta carga")
    found = _call("rebotes")(z0, rg, value if carga == "R" else "inf", vg, t_ida, n, carga, None if carga == "R" else value)
    v = {k: x for k, x in found.valor.items() if x is not None}
    one_way = v.pop("T")
    v.pop("ventana_validez", None)
    if carga == "R":
        steps = v.pop("tabla")
        rows = sorted([(t, "carga", x) for t, x in steps["V_L"]] + [(t, "generador", x) for t, x in steps["V_S"]], key=lambda r: r[0])
        return replace(found, valor=v | {"escalones": rows})
    wave, every = v.pop("VL_reactiva"), v.pop("VL_multi_rebote")
    return replace(found, valor=v | {"onda": [(one_way * (10 + k) / 10, wave(one_way * (10 + k) / 10)) for k in range(21)], "VL_multi_rebote": every})


def doble_stub(zl: str, z0: str = "50 ohm", d: str = "0.125", f: str | None = None, er: str = "1"):
    found = _call("doble-stub")(zl, z0, d, f, er)
    rows = [{k: {"corto": "en corto", "abierto": "abiertos"}[x] if k == "tipo" else x for k, x in r.items() if k != "g_tras_linea"} for r in found.valor["soluciones"]]
    return replace(found, valor=found.valor | {"soluciones": rows})


def guia_onda(a: str, f: str, b: str | None = None, er: str = "1", m: str = "1", n: str = "0", d: str | None = None, p: str = "1", modos_max: str = "6"):
    found = _call("guia-onda")(a, f, b, er, m, n, d, p, modos_max)
    v = dict(found.valor)
    low, high = v.pop("banda_monomodo")
    index = "".join(_mode(v["modo"]))
    v["modo"] = f"TE{index}" if "0" in _mode(v["modo"]) else f"TE{index} y TM{index}"
    return replace(found, valor=v | {"banda_monomodo": f"{escrita(low, 'Hz')} a {escrita(high, 'Hz')}"})


def _mode(text) -> tuple[str, ...]:
    """«(1,0)» → («1», «0»)."""
    return tuple(x.strip() for x in str(text).strip("()").split(","))


def onda_plana(kx: str | None = None, ky: str | None = None, kz: str | None = None, eps_r: str = "1", mu_r: str = "1", campo: str | None = None, componentes: str | None = None):
    """Los tres coeficientes del exponente, cada uno en su campo."""
    given = {axis: text for axis, text in zip("xyz", (kx, ky, kz), strict=True) if text is not None}
    if not given:
        raise EntradaInvalida("Falta algún coeficiente del exponente")
    if (campo is None) != (componentes is None):
        raise EntradaInvalida("Para decir si es TE o TM hacen falta el campo y sus componentes")
    found = _call("onda-plana")(given, eps_r, mu_r, campo, componentes)
    return replace(found, valor={k: x for k, x in found.valor.items() if x is not None})


def _circle(pair) -> str | None:
    centre, radius = pair
    if centre is None:
        return None
    sign = "−" if centre.i < 0 else "+"
    return f"centro {numero(centre.r)} {sign} j{numero(abs(centre.i))}, radio {numero(radius)}"


def _part(text: str) -> str:
    """«L = 3.2E-9 H» → «bobina de 3,2 nH»."""
    if text == "ninguno":
        return "nada"
    kind, _, value = text.partition(" = ")
    number, unit = value.split()
    return f"{'bobina' if kind == 'L' else 'condensador'} de {escrita(magnitud(number, '1').to_base(), unit)}"


def amplificador_rf(s11: str, s12: str, s21: str, s22: str, z0: str = "50 ohm", f: str | None = None):
    found = _call("amplificador-rf")(s11, s12, s21, s22, z0, f)
    v = dict(found.valor)
    v["circulo_carga"], v["circulo_fuente"] = _circle(v["circulo_carga"]), _circle(v["circulo_fuente"])
    rows = []
    for port, nets in v.pop("redes").items():
        for net in nets:
            series = f"serie: {_part(net['serie'])}" if "serie" in net else f"serie: X = {escrita(net['X_serie'], 'Ω')}"
            shunt = f"paralelo: {_part(net['paralelo'])}" if "paralelo" in net else f"paralelo: B = {escrita(net['B_paralelo'], 'S')}"
            rows.append((port, *((series, shunt) if net["topologia"] == "series-then-shunt" else (shunt, series))))
    return replace(found, valor=v | {"redes": rows})


def oscilador_rf(tabla: list, gamma_l: str, z0: str = "50 ohm", f0: str | None = None, q_l: str | None = None, ps: str | None = None, nf: str = "3 dB", fc: str = "0 Hz", t: str = "290", delta_f: list | None = None):
    if len(tabla) < 2:
        raise EntradaInvalida("Γ_in hace falta al menos a dos frecuencias")
    found = _call("oscilador-rf")(tabla, gamma_l, z0, None, f0, q_l, ps, nf, fc, t, *([delta_f] if delta_f else []))
    v = dict(found.valor)
    v["f_osc"] = " y ".join(escrita(x, "Hz", 5) for x in v["f_osc"]) or "no arranca en este tramo"
    v.pop("rango")                                                       # ya está en la tabla: las filas en las que |Γ_in·Γ_L| > 1
    v["filas"] = [{k: r[k] for k in ("f", "mod", "fase_grados", "Zin", "arranca_mod")} for r in v["filas"]]
    return replace(found, valor=v)


ADAPTERS = {"rebotes": rebotes, "doble-stub": doble_stub, "guia-onda": guia_onda, "onda-plana": onda_plana, "amplificador-rf": amplificador_rf, "oscilador-rf": oscilador_rf}

__all__ = ["ADAPTERS"]
