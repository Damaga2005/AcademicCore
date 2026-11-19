# SPDX-License-Identifier: MIT
"""ML-29: ``verifica_demostracion`` — certificados comprobados por el kernel.

Operación registrada: ``verifica_demostracion``.

* Con ``{"certificado": {...}}`` re-deriva cada paso en :mod:`pruebas` y, si
  todos pasan, devuelve un sello ``VERIFIED`` con el detalle del kernel.
  Un certificado rechazado se convierte en sello ``DISCREPANT`` (no se cae).
  El kernel cubre doce reglas: ``identidad``, ``sustitucion``,
  ``transitividad``, ``hipotesis``, ``teorema``, ``pertenencia_finita``,
  ``cuantificador_finito``, ``desigualdad_cadena`` (racionales, ≤16 términos),
  ``congruencia`` (enteros, 1 o 2 enunciados), ``por_casos`` (partición finita
  declarada, ≤64 valores), ``induccion_polinomica`` (grado ≤8, 1..4 bases en 0..8)
  y ``absurdo`` (2..8 cadenas racionales, ≤16 términos por cadena); las cotas se
  anotan en la traza.
* Con ``{"traza": "id"}`` devuelve la clasificación honesta de una de las 6
  trazas axiomáticas citadas de ``teoremas_calculo.py``. NO se afirma que esté
  verificada: el sello es ``NUMERIC_ONLY`` y el veredicto ``NO VERIFICADO``.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contract as C
from academic_core.domain.circuits.mathlab import pruebas as PR
from academic_core.domain.circuits.mathlab import teoremas_calculo as TC
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculators import _finalizar, con_discrepancia
from academic_core.domain.circuits.mathlab.trace import Trace

#: topes que el kernel aplica a los dos enunciados finitos; se muestran en la
#: traza para que el límite del dominio sea visible, no sólo el veredicto.
_TOPES_REGLA = {
    "pertenencia_finita": PR.LIMITE_PERT,
    "cuantificador_finito": PR.LIMITE_PARATODO,
}

#: las cinco reglas acotadas nuevas del kernel también dejan visible su cota (y
#: su limitación) en la traza, sin cambiar el texto de las dos reglas de arriba.
_NOTAS_REGLA = {
    "desigualdad_cadena": f"cadena de racionales, ≤{PR.LIMITE_CADENA} términos",
    "congruencia": f"enteros exactos, |a|,|b|,n ≤ {PR.LIMITE_CONG}, n ≥ 2; 1 o 2 enunciados",
    "por_casos": f"partición finita, ≤{PR.LIMITE_CASOS} casos; no prueba exhaustividad",
    "induccion_polinomica": (
        f"polinomio en una variable, grado ≤ {PR.LIMITE_GRADO}, "
        f"1..{PR.LIMITE_BASES} bases en 0..{PR.LIMITE_BASE_VALOR}; "
        "paso n→n+1 re-derivado; no es probador general"),
    "absurdo": (
        f"contradicción de orden racional, 2..{PR.LIMITE_ABSURDO} cadenas, "
        f"≤{PR.LIMITE_CADENA} términos por cadena; no es refutación general"),
}


@con_discrepancia
def _verifica_demostracion(peticion: C.Peticion) -> C.Resultado:
    e = peticion.entrada
    if not isinstance(e, dict):
        raise C.error("BAD_INPUT", "verifica_demostracion espera {'certificado': {...}} "
                                   "o {'traza': 'id'}")

    # --- rama A: traza citada (nunca verificada mecánicamente) ---
    if "traza" in e and "certificado" not in e:
        id_teorema = str(e["traza"])
        try:
            demo = TC.demostracion_teorema(id_teorema)
        except Exception as exc:  # noqa: BLE001 - id desconocido se dice, no se inventa
            raise C.error("BAD_INPUT", f"traza desconocida «{id_teorema}»: {exc}") from None
        info = PR.clasifica_traza(demo)
        traza = Trace()
        traza.metodo("pruebas.traza_citada",
                     "traza axiomática citada de un manual: el motor no comprueba sus pasos",
                     why="son 6 demostraciones escritas a mano; clasificarlas no es "
                         "verificarlas, así que el sello se degrada a NO VERIFICADO")
        traza.regla("pruebas.traza_citada_pasos",
                    f"traza «{demo.nombre}»: {info['num_pasos']} pasos citados",
                    after=info["veredicto"],
                    why="los pasos son texto de un manual: se enumeran, no se comprueban")
        traza.aviso("pruebas.no_verificado", info["motivo"], after=info["veredicto"])
        exacto = dict(info)
        exacto["veredicto"] = info["veredicto"]
        return _finalizar(
            peticion, traza, exacto,
            sello=V.Seal(V.NUMERIC_ONLY,
                         "traza citada de manual, no verificada mecánicamente",
                         f"«{demo.nombre}»: {info['motivo']}"),
        )

    # --- rama B: certificado, re-derivado por el kernel ---
    if "certificado" not in e:
        raise C.error("BAD_INPUT", "falta «certificado» (o «traza»)")
    certificado = e["certificado"]
    informe = PR.verifica(certificado)   # lanza DISCREPANT si cualquier paso falla

    traza = Trace()
    traza.metodo("pruebas.kernel",
                 "re-derivación exacta de cada paso del certificado",
                 why="el kernel no confía en el «despues» declarado: vuelve a "
                     "calcularlo con las reglas del motor y compara por ruta exacta")
    for i, paso in enumerate(certificado.get("pasos", ()), start=1):
        regla = str(paso.get("regla", "?"))
        etiqueta = f"paso {i}: {regla}"
        if regla in _TOPES_REGLA:
            etiqueta += f" (lista finita de racionales, ≤{_TOPES_REGLA[regla]} valores)"
        elif regla in _NOTAS_REGLA:
            etiqueta += f" ({_NOTAS_REGLA[regla]})"
        traza.regla(f"pruebas.paso.{i}.{regla}",
                    etiqueta,
                    before=str(paso.get("antes", "")),
                    after=str(paso.get("despues", "")),
                    why=str(paso.get("justificacion", "")) or "sin justificación declarada")
    traza.verificacion("pruebas.veredicto", informe["detalle"],
                       after=str(informe["pasos_verificados"]))
    exacto = dict(informe)
    exacto["tesis"] = certificado.get("tesis")
    exacto["veredicto"] = informe["verdict"]
    return _finalizar(
        peticion, traza, exacto,
        sello=V.Seal(V.VERIFIED, "certificado verificado por el kernel",
                     informe["detalle"]),
    )


C.registrar("verifica_demostracion", _verifica_demostracion)
