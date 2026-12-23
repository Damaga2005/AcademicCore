# SPDX-License-Identifier: MIT
"""Las calculadoras básicas que piden los datos en una frase o dan números sueltos: aquí van campo a campo."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction

from academic_core.application.circuit_tool_adapters import _call
from academic_core.domain.circuits.circuits._complejos import Z
from academic_core.domain.circuits.circuits.calculadoras import _base, _mag
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.lectura_respuesta import numero

_UNIT = {"R": "ohm", "L": "H", "C": "F"}
_POINTS = 24                                      # los de una curva


def _without(found, *names: str, **more):
    return replace(found, valor={k: v for k, v in found.valor.items() if k not in names} | more)


def ohm(v: str | None = None, i: str | None = None, r: str | None = None, p: str | None = None):
    given = {k: x for k, x in (("V", v), ("I", i), ("R", r), ("P", p)) if x is not None}
    if len(given) != 2:
        raise EntradaInvalida("Escribe dos de los cuatro: V, I, R y P")
    return _call("ohm-potencia")(given)


def serie_paralelo(elemento: str, conexion: str, valores: list):
    found = _call("serie-paralelo")(",".join(valores), conexion, elemento, _UNIT[elemento])
    return replace(found, valor={f"{elemento}eq": found.valor["Req"]})


def delta_y(sentido: str, r1: str, r2: str, r3: str):
    found = _call("delta-y")(",".join((r1, r2, r3)), sentido)
    return replace(found, valor=dict(zip(("Ra", "Rb", "Rc") if sentido == "delta" else ("Rab", "Rbc", "Rca"), found.valor["eq"], strict=True)))


def divisor_diseno(vin: str, vout: str, serie: str = "E12", r_total: str | None = None):
    found = _call("divisor-diseno")(vin, vout, serie, r_total)
    return replace(found, valor={"candidatos": [{"R1": c["R1"], "R2": c["R2"], "Vout": c["Vout"], "error_rel": c["error_rel"]} for c in found.valor["candidatos"]]})


def millman(ramas: str):
    """«12 V : 4; 0.5 A; 10 ohm»: fuente con su resistencia, corriente que entra al nodo y resistencia a masa."""
    out = []
    for branch in (b.strip() for b in ramas.replace(",", ".").split(";") if b.strip()):
        source, colon, r = (x.strip() for x in branch.partition(":"))
        if colon:
            out.append(f"V={source},R={r}")
        elif source.endswith("A"):
            out.append(f"I={source}")
        elif source.lower().endswith(("ohm", "ω")):
            out.append(f"R={source}")
        else:
            raise EntradaInvalida(f"«{branch}»: escribe «12 V : 4», «0.5 A» o «10 ohm»")
    return _call("millman")(";".join(out))


def elemento_superfluo(caso: str, fuente: str, r: str, rl: str, rs: str):
    return _without(_call("elemento-superfluo")(caso, fuente, r, rl, rs), "caso")


def th_norton(vth: str | None = None, rth: str | None = None, in_: str | None = None, rn: str | None = None, rl: str | None = None):
    if vth is not None and rth is None or in_ is not None and rn is None:
        raise EntradaInvalida("Falta la resistencia de esa fuente")
    if in_ is not None and rth is not None or vth is not None and rn is not None:
        raise EntradaInvalida("Escribe V_th con R_th o I_N con R_N, no los dos")
    return _call("th-norton")(vth, rth, in_, rn, rl)


def fuente(tipo: str, valor: str, r: str):
    return _without(_call("fuente-equivalente")(tipo, valor, r), "Voc", "Isc")


def impedancia(elementos: str, conexion: str, f: str):
    found = _call("impedancia")(elementos, conexion, f)
    return replace(found, valor={"Z": Z(found.valor["Z_re"], found.valor["Z_im"])} | {k: v for k, v in found.valor.items() if k not in ("Z_re", "Z_im")})


def fasores(op: str, a_mag: str, a_fase: str, b_mag: str, b_fase: str):
    found = _call("fasores")(op, a_mag, a_fase, b_mag, b_fase)
    return _without(found, "rect_re", "rect_im", rect=Z(found.valor["rect_re"], found.valor["rect_im"]))


def valor_eficaz(forma: str, vp: str, duty: str | None = None):
    return _without(_call("valor-eficaz")(forma, vp, duty), "Ff_forma", "Fc_forma")


def rc_tau(r: str, c: str | None = None, l: str | None = None, objetivo: str | None = None, inicial: str | None = None, t: str | None = None, hasta: str | None = None):
    if t is not None and objetivo is None:
        raise EntradaInvalida("Para saber cuánto vale en t hace falta el valor final")
    found = _call("rc-tau")(r=r, c=c, l=l, t=t, objetivo=objetivo, inicial=inicial, hasta=hasta)
    if l is None or "valor_t" not in found.valor:
        return found
    return _without(found, "valor_t", corriente_t=found.valor["valor_t"])


def rlc(conexion: str, r: str, l: str, c: str):
    found = _call("rlc")(r, l, c, conexion)
    s1, s2 = found.valor["s1"], found.valor["s2"]
    roots = f"{numero(s1[0])} ± j·{numero(s1[1])}" if isinstance(s1, tuple) else f"{numero(s1)}, doble" if s1 == s2 else f"{numero(s1)}; {numero(s2)}"
    return _without(found, "s1", "s2", "Q_ancho_banda", raices=roots)


def rlc_step(serie: str, r: str, l: str, c: str):
    return _call("rlc-2")(r, l, c, serie == "True")


def zir_zsr(r: str, l: str, c: str, v0: str, vc0: str, il0: str, t: str):
    """El valor en t y la curva hasta ahí."""
    run = _call("zir-zsr")
    found = run(r, l, c, v0, vc0, il0, t)
    end = _base(_mag(t, "s", "t"))
    curve = [(end * k / _POINTS, run(r, l, c, v0, vc0, il0, f"{Decimal(end) * k / _POINTS:f} s").valor["total"]) for k in range(_POINTS)] if end > 0 else []
    return _without(found, "discriminante", "rk4", curva=[*curve, (end, found.valor["total"])] if curve else [])


_KINDS = {"escalón": "escalon", "exponencial": "exp"}


def excitacion(num: list, den: list, excitacion: list, tiempos: list):
    rows = [(_KINDS.get(x[0].lower(), x[0].lower()), *x[1:]) for x in excitacion]
    times = [Fraction(str(_base(_mag(x, "s", "t")))) for x in tiempos]
    if len(times) == 1 and times[0] > 0:
        times = [times[0] * k / _POINTS for k in range(_POINTS + 1)]
    return _without(_call("excitacion-general")(num, den, rows, times), "descomposicion", "desviacion_convolucion")


def fourier_filtro(forma: str, amplitud: str, periodo: str, num: list, den: list, potencia_min: str = "0.99", max_armonicos: int = 400):
    if not 3 <= max_armonicos <= 2000:
        raise EntradaInvalida("Los armónicos van de 3 a 2000")
    found = _call("fourier-filtro")(forma, Fraction(str(_base(_mag(amplitud, "V", "A")))), Fraction(str(_base(_mag(periodo, "s", "T")))), num, den, potencia_min, max_armonicos)
    v = found.valor
    with con_precision():
        half_turn = Decimal("3.14159265358979323846264338328")
        rows = [(str(a["n"]), a["f"], a["c_in"], a["H_mod"], a["H_fase"] * 180 / half_turn, a["c_out"], a["potencia_acumulada"]) for a in v["armonicos"][:10]]
    return _without(found, "armonicos", "salida", "entrada", "parseval_ok", armonicos=rows, muestras=[(t, x, y) for (t, x), (_t, y) in zip(v["entrada"], v["salida"], strict=True)])


ADAPTERS = {"ohm-potencia": ohm, "serie-paralelo": serie_paralelo, "delta-y": delta_y, "divisor-diseno": divisor_diseno, "millman": millman, "elemento-superfluo": elemento_superfluo, "th-norton": th_norton, "fuente-equivalente": fuente,
            "impedancia": impedancia, "fasores": fasores, "valor-eficaz": valor_eficaz, "rc-tau": rc_tau, "rlc": rlc, "rlc-2": rlc_step, "zir-zsr": zir_zsr, "excitacion-general": excitacion, "fourier-filtro": fourier_filtro}

__all__ = ["ADAPTERS"]
