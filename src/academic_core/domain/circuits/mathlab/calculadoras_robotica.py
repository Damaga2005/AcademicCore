# SPDX-License-Identifier: MIT
"""Calculadoras de robotica, cinematica, pid y kalman, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_robotica.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: robotica, cinematica, pid, kalman.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _diccionario,
    _finalizar,
    _num_campo,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _robotica_control_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import (
        control_pid,
        filtro_kalman,
        robotica_cinematica,
    )

    e = _diccionario(peticion.entrada, "robotica_control") if isinstance(peticion.entrada, dict) \
        else {"comandos": peticion.entrada}
    calc = str(e.get("calculo", peticion.operacion))
    trace = Trace()

    if calc in ("cinematica", "robotica", "se2"):
        cmds = e.get("comandos", [])
        if not cmds and "v" in e:
            cmds = [e]
        p_ini = None
        if "x0" in e or "pose_inicial" in e:
            pi = e.get("pose_inicial", e)
            p_ini = robotica_cinematica.Pose2D(float(pi.get("x0", pi.get("x", 0.0))),
                              float(pi.get("y0", pi.get("y", 0.0))),
                              float(pi.get("th0", pi.get("theta", 0.0))))
        r_cin = robotica_cinematica.cinematica_diferencial(cmds, pose_inicial=p_ini, trace=trace)
        return _finalizar(peticion, trace, r_cin.resumen(), sello=r_cin.sello)
    elif calc in ("pid", "pid_discreto"):
        err = [float(x) for x in e.get("error", e.get("error_historial", [0.0]))]
        kp = _num_campo(e.get("kp", e.get("Kp", 1.0)), "kp")
        ki = _num_campo(e.get("ki", e.get("Ki", 0.0)), "ki")
        kd = _num_campo(e.get("kd", e.get("Kd", 0.0)), "kd")
        ts = _num_campo(e.get("ts", e.get("Ts", 0.01)), "ts")
        met = str(e.get("metodo", "tustin"))
        u_max = _num_campo(e["u_max"], "u_max") if "u_max" in e else None
        u_min = _num_campo(e["u_min"], "u_min") if "u_min" in e else None
        r_pid = control_pid.pid_discreto(err, kp=kp, ki=ki, kd=kd, ts=ts, metodo=met,
                                u_min=u_min, u_max=u_max, trace=trace)
        return _finalizar(peticion, trace, r_pid.resumen(), aproximado=r_pid.u, sello=r_pid.sello)
    elif calc in ("kalman", "kalman_1d"):
        meds = [float(x) for x in e.get("medidas", e.get("z", []))]
        a = _num_campo(e.get("a", 1.0), "a")
        b = _num_campo(e.get("b", 0.0), "b")
        u = _num_campo(e.get("u", 0.0), "u")
        h = _num_campo(e.get("h", 1.0), "h")
        q = _num_campo(e.get("q", 1e-4), "q")
        r = _num_campo(e.get("r", 1e-2), "r")
        x0 = _num_campo(e.get("x0", 0.0), "x0")
        p0 = _num_campo(e.get("p0", 1.0), "p0")
        r_kal = filtro_kalman.kalman_1d(meds, a=a, b=b, u=u, h=h, q=q, r=r, x0=x0, p0=p0, trace=trace)
        return _finalizar(peticion, trace, r_kal.resumen(), aproximado=r_kal.valor_final, sello=r_kal.sello)
    else:
        raise C.error("BAD_INPUT", f"cálculo de robótica y control desconocido «{calc}»")


C.registrar("robotica", _robotica_control_calc)
C.registrar("cinematica", _robotica_control_calc)
C.registrar("pid", _robotica_control_calc)
C.registrar("kalman", _robotica_control_calc)
