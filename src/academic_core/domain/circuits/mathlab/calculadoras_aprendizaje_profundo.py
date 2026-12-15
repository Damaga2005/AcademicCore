# SPDX-License-Identifier: MIT
"""Calculadoras de ml_avanzado, autograd, vae, gan y atencion, registradas en el contrato (§5.9).

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``calculadoras_aprendizaje_profundo.py``; el código se mueve sin cambios.

Incluye: Operaciones registradas en el contrato: ml_avanzado, autograd, vae, gan, atencion.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _diccionario,
    _finalizar,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def _ml_avanzado_calc(peticion: C.Peticion) -> C.Resultado:
    from academic_core.domain.circuits.mathlab import (
        grafo_computacion,
        modelos_generativos,
        redes_neuronales,
    )

    e = _diccionario(peticion.entrada, "ml_avanzado") if isinstance(peticion.entrada, dict) \
        else {"op": peticion.entrada}
    calc = str(e.get("calculo", peticion.operacion))
    trace = Trace()

    if calc in ("autograd", "grafo_computacion"):
        nodos = e.get("nodos", [])
        valores = e.get("valores", {})
        salida = str(e.get("salida", "out"))
        r_dag = grafo_computacion.grafo_computacion(nodos, valores, salida_id=salida, trace=trace)
        return _finalizar(peticion, trace, r_dag.resumen(), sello=r_dag.sello)
    elif calc in ("vae", "vae_perdida"):
        mu = [float(x) for x in e.get("mu", [0.0])]
        logvar = [float(x) for x in e.get("logvar", [0.0])]
        x = [float(v) for v in e.get("x", [0.0])]
        x_rec = [float(v) for v in e.get("x_recuperado", e.get("x_rec", [0.0]))]
        r_vae = modelos_generativos.vae_perdida(mu, logvar, x, x_rec, trace=trace)
        return _finalizar(peticion, trace, r_vae.resumen(), sello=r_vae.sello)
    elif calc in ("gan", "gan_perdida"):
        d_real = [float(p) for p in e.get("d_real", [0.9])]
        d_fake = [float(p) for p in e.get("d_fake", [0.1])]
        r_gan = modelos_generativos.gan_perdida(d_real, d_fake, trace=trace)
        return _finalizar(peticion, trace, r_gan.resumen(), sello=r_gan.sello)
    elif calc in ("atencion", "multi_head_attention", "attention"):
        q = [[float(x) for x in fila] for fila in e.get("q", [[1.0]])]
        k = [[float(x) for x in fila] for fila in e.get("k", [[1.0]])]
        v = [[float(x) for x in fila] for fila in e.get("v", [[1.0]])]
        mascara = e.get("mascara", None)
        if mascara is not None:
            mascara = [[float(x) for x in fila] for fila in mascara]
        r_att = redes_neuronales.multi_head_attention(q, k, v, mascara=mascara, trace=trace)
        return _finalizar(peticion, trace, r_att.resumen(), sello=r_att.sello)
    else:
        raise C.error("BAD_INPUT", f"cálculo de ML avanzado desconocido «{calc}»")


C.registrar("ml_avanzado", _ml_avanzado_calc)
C.registrar("autograd", _ml_avanzado_calc)
C.registrar("vae", _ml_avanzado_calc)
C.registrar("gan", _ml_avanzado_calc)
C.registrar("atencion", _ml_avanzado_calc)
