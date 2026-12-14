# SPDX-License-Identifier: MIT
"""Rotacional, divergencia y potenciales, en el bloque escindido de ``vectorial.py``.

Spec: MATH_LAB ML-7 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``vectorial_potencial.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: rotacional, divergencia, potencial, potencial_vectorial.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import (
    multiple_integrando,
    multiple_primitiva,
)
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.vectorial_base import (
    COORDS,
    _d,
    _error,
    _no,
    _suma,
    _txt,
    _vec,
)
from academic_core.errors import UnsupportedError


def rotacional(F, trace: Trace | None = None) -> list[mx.Expr]:
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    if len(F) == 2:
        r = [multiple_integrando._limpio(mx.Sub(_d(F[1], "x"), _d(F[0], "y")))]
        trace.regla("vect.rot2", f"∂Q/∂x − ∂P/∂y = {mx.text(r[0])}",
                    why="rotacional escalar en el plano (lo que integra Green)")
        return r
    P, Q, R = F
    r = [multiple_integrando._limpio(mx.Sub(_d(R, "y"), _d(Q, "z"))), multiple_integrando._limpio(mx.Sub(_d(P, "z"), _d(R, "x"))),
         multiple_integrando._limpio(mx.Sub(_d(Q, "x"), _d(P, "y")))]
    trace.regla("vect.rot", f"∇ × F = (R_y − Q_z, P_z − R_x, Q_x − P_y) = {_txt(r)}")
    return r


def divergencia(F, trace: Trace | None = None) -> mx.Expr:
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    d = multiple_integrando._limpio(_suma([_d(c, v) for c, v in zip(F, COORDS)]))
    trace.regla("vect.div", f"∇ · F = {mx.text(d)}")
    return d


def _es_cero(e: mx.Expr) -> bool:
    from academic_core.domain.circuits.mathlab import verify as V

    try:
        iguales, _, _ = V.check_equivalence(e, mx.Num(0))
        if iguales:
            return True
    except Exception:  # noqa: BLE001
        pass
    nombres = sorted(mx.variables(e))
    vistos = 0
    for k in range(12):
        env = {n: 0.37 + 0.211 * k - 0.13 * i for i, n in enumerate(nombres)}
        v = mx.valor_real(e, env)
        if v is None:
            continue
        if abs(v) > 1e-9:
            return False
        vistos += 1
    return vistos >= 4


# ---------------------------------------------------------------------------
# campos conservativos
# ---------------------------------------------------------------------------


def potencial(F, trace: Trace | None = None) -> mx.Expr:
    """φ con ∇φ = F: rotacional nulo comprobado y φ por integración sucesiva."""
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    n = len(F)
    rot = rotacional(F, trace)
    if not all(_es_cero(c) for c in rot):
        trace.regla("vect.no_conservativo", "∇ × F ≠ 0: F no es conservativo",
                    why="un gradiente tiene rotacional nulo (Schwarz)")
        raise _error("NOT_CONSERVATIVE", f"∇ × F = {_txt(rot)} ≠ 0: F no es un gradiente")
    from academic_core.domain.circuits.mathlab import estudio as ES

    singulares = sorted({mx.text(g) for c in F for g, _ in ES._fronteras_con_tipo(c)
                         if mx.variables(g) & set(COORDS)})
    if singulares:
        trace.hipotesis("vect.dominio", "dominio simplemente conexo",
                        "NO garantizado: F no está definida (o no es C¹) donde se anula "
                        + ", ".join(singulares) + "; rot F = 0 solo da potencial en cada "
                        "región simplemente conexa que evite ese conjunto")
        trace.aviso("vect.potencial_local", "rot F = 0 no basta para que F sea conservativo "
                    "en un dominio con agujeros: el potencial que se obtenga es LOCAL (vale "
                    "en regiones simplemente conexas sin " + ", ".join(singulares) + " = 0). "
                    "Ejemplo: (−y, x)/(x² + y²) tiene rot = 0 y circulación 2π alrededor "
                    "del origen")
    else:
        trace.hipotesis("vect.dominio", "dominio simplemente conexo",
                        "F es C¹ en todo el espacio (ℝ² o ℝ³, simplemente conexo): rot F = 0 "
                        "garantiza un potencial global")
    vs = COORDS[:n]
    import itertools
    ordenes = [list(range(n)), list(reversed(range(n)))]
    if n <= 3:
        for p in itertools.permutations(range(n)):
            lp = list(p)
            if lp not in ordenes:
                ordenes.append(lp)

    ultimo_error = None
    for orden in ordenes:
        vs_ord = [vs[i] for i in orden]
        F_ord = [F[i] for i in orden]
        try:
            phi_cand = multiple_primitiva.primitiva(F_ord[0], vs_ord[0], trace)
            valido = True
            for k in range(1, n):
                resto = multiple_integrando._limpio(mx.Sub(F_ord[k], _d(phi_cand, vs_ord[k])))
                if any(v in mx.variables(resto) for v in vs_ord[:k]):
                    valido = False
                    break
                trace.regla("vect.potencial_paso", f"∂φ/∂{vs_ord[k]} = F_{vs_ord[k]} ⇒ g′({vs_ord[k]}) = {mx.text(resto)}",
                            why="lo que falta de la componente solo puede depender de las variables "
                                "que quedan")
                if not _es_cero(resto):
                    phi_cand = multiple_integrando._limpio(mx.Add(phi_cand, multiple_primitiva.primitiva(resto, vs_ord[k], trace)))
            if not valido:
                continue
            if all(_es_cero(multiple_integrando._limpio(mx.Sub(_d(phi_cand, v), c))) for c, v in zip(F, vs)):
                phi = phi_cand
                trace.verificacion("vect.grad_phi", f"∇φ = F comprobado con φ = {mx.text(phi)}")
                return phi
        except UnsupportedError as exc:
            ultimo_error = exc
            continue

    if ultimo_error is not None:
        if singulares:
            raise _no(f"{ultimo_error}. Además, rot F = 0 pero F es singular donde "
                      + ", ".join(singulares) + " = 0: aunque se encontrara un potencial, "
                      "solo sería local; comprueba la circulación alrededor de la "
                      "singularidad (si no es 0, F no es conservativo en un dominio que la "
                      "rodee)") from ultimo_error
        raise ultimo_error
    raise _error("INTERNAL", "no se pudo encontrar un orden de integración válido")


def potencial_vectorial(F, trace: Trace | None = None) -> list[mx.Expr]:
    """G = (P, Q, R) con ∇ × G = F para un campo solenoidal F en ℝ³ (div F = 0).

    Usa el calibre canónico R = 0, integrando:
    P_z = F_y, -Q_z = F_x, y ajustando con una función de (x, y) para que Q_x - P_y = F_z.
    Verificado comprobando que ∇ × G = F componente a componente.
    """
    trace = trace if trace is not None else Trace()
    F = _vec(F)
    if len(F) != 3:
        raise _error("BAD_INPUT", "el potencial vectorial requiere un campo en ℝ³: F = [Fx, Fy, Fz]")

    div_F = divergencia(F, trace)
    if not _es_cero(div_F):
        trace.regla("vect.no_solenoidal", f"∇ · F = {mx.text(div_F)} ≠ 0: F no es solenoidal",
                    why="un rotacional siempre tiene divergencia nula: div(rot G) = 0")
        raise _error("NOT_SOLENOIDAL", f"∇ · F = {mx.text(div_F)} ≠ 0: F no es un rotacional (no admite potencial vectorial)")

    trace.hipotesis("vect.div_cero", "campo solenoidal", "∇ · F = 0 comprobado en ℝ³")
    trace.regla("vect.gauge", "Elección de calibre G_z = 0",
                why="el potencial vectorial tiene libertad de gradiente ∇ψ; fijar G_z = 0 determina una solución canónica")

    Fx, Fy, Fz = F[0], F[1], F[2]
    P0 = multiple_primitiva.primitiva(Fy, "z", trace)
    Q0 = mx.Neg(multiple_primitiva.primitiva(Fx, "z", trace))

    Q0_x = _d(Q0, "x")
    P0_y = _d(P0, "y")
    H = multiple_integrando._limpio(mx.Sub(Fz, mx.Sub(Q0_x, P0_y)))

    A = multiple_primitiva.primitiva(H, "x", trace) if not _es_cero(H) else mx.Num(0)

    P = multiple_integrando._limpio(P0)
    Q = multiple_integrando._limpio(mx.Add(Q0, A))
    R = mx.Num(0)
    G = [P, Q, R]

    rot_G = rotacional(G, trace)
    for c_rot, c_f, var_nombre in zip(rot_G, F, COORDS):
        dif = multiple_integrando._limpio(mx.Sub(c_rot, c_f))
        if not _es_cero(dif):
            raise _error("INTERNAL", f"(∇ × G)_{var_nombre} = {mx.text(c_rot)} ≠ F_{var_nombre} = {mx.text(c_f)}")

    trace.verificacion("vect.rot_G_F", f"∇ × G = F comprobado con G = {_txt(G)}")
    return G
