# SPDX-License-Identifier: MIT
"""ML-29: ``verifica_demostracion`` — certificados comprobados por el kernel.

Operación registrada: ``verifica_demostracion``.

* Con ``{"certificado": {...}}`` re-deriva cada paso en :mod:`pruebas` y, si
  todos pasan, devuelve un sello ``VERIFIED`` con el detalle del kernel.
  Un certificado rechazado se convierte en sello ``DISCREPANT`` (no se cae).
  El kernel cubre diecisiete reglas (``induccion_suma`` e ``induccion_producto``, 2026-12-07, más): ``identidad``, ``sustitucion``,
  ``transitividad``, ``hipotesis``, ``teorema``, ``pertenencia_finita``,
  ``cuantificador_finito``, ``desigualdad_cadena`` (racionales, ≤16 términos),
  ``congruencia`` (enteros, 1 o 2 enunciados), ``por_casos`` (partición finita
  declarada, ≤64 valores), ``induccion_polinomica`` (grado ≤8, 1..4 bases en 0..8),
  ``absurdo`` (2..8 cadenas racionales, ≤16 términos por cadena),
  ``recurrencia_lineal`` (1..8 condiciones iniciales, forma cerrada c·b^n·n^k
  con grado ≤8), ``raiz_exacta`` (raíz cuadrada, ≤1 variable, grado ≤8; signo
  decidible exactamente, más el caso acotado ``sqrt(S²)=|S|`` en el que la
  no negatividad de ``|S|`` es una REGLA SEMÁNTICA DECLARADA del kernel, no un
  cómputo) y ``division_polinomica`` (A = B·Q + R con B ≠ 0 y deg(R) < deg(B),
  deg(0) = -1; una variable, coeficientes racionales, grado ≤8; identidad
  re-derivada por ruta exacta, sin ejecutar el algoritmo de división ni afirmar
  unicidad); las cotas y esa declaración se anotan en la traza.
* Con ``{"traza": "id"}`` devuelve la clasificación honesta de una de las 6
  trazas axiomáticas citadas de ``teoremas_calculo.py``. NO se afirma que esté
  verificada: el sello es ``NUMERIC_ONLY`` y el veredicto ``NO VERIFICADO``.

Spec: MATH_LAB ML-29 (`docs/labs/MATH_LAB.md`).
Incluye: Operaciones registradas en el contrato: verifica_demostracion.
"""

from __future__ import annotations

from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import pruebas_base
from academic_core.domain.circuits.mathlab import pruebas_induccion
from academic_core.domain.circuits.mathlab import pruebas_verifica
from academic_core.domain.circuits.mathlab import demostraciones_axiomaticas
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculadoras_base import (
    _finalizar,
    con_discrepancia,
)
from academic_core.domain.circuits.mathlab.trace import Trace

#: topes que el kernel aplica a los dos enunciados finitos; se muestran en la
#: traza para que el límite del dominio sea visible, no sólo el veredicto.
_TOPES_REGLA = {
    "pertenencia_finita": pruebas_base.LIMITE_PERT,
    "cuantificador_finito": pruebas_base.LIMITE_PARATODO,
}

#: las ocho reglas acotadas nuevas del kernel también dejan visible su cota (y
#: su limitación) en la traza, sin cambiar el texto de las dos reglas de arriba.
_NOTAS_REGLA = {
    "desigualdad_cadena": f"cadena de racionales, ≤{pruebas_base.LIMITE_CADENA} términos",
    "congruencia": f"enteros exactos, |a|,|b|,n ≤ {pruebas_base.LIMITE_CONG}, n ≥ 2; 1 o 2 enunciados",
    "por_casos": f"partición finita, ≤{pruebas_base.LIMITE_CASOS} casos; no prueba exhaustividad",
    "induccion_polinomica": (
        f"polinomio en una variable, grado ≤ {pruebas_base.LIMITE_GRADO}, "
        f"1..{pruebas_base.LIMITE_BASES} bases en 0..{pruebas_base.LIMITE_BASE_VALOR}; "
        "paso n→n+1 re-derivado; no es probador general"),
    "induccion_suma": (
        f"Σ_(k=base..n) t(k) = F(n), t y F polinomios de grado ≤ {pruebas_base.LIMITE_GRADO}, "
        f"una base en 0..{pruebas_base.LIMITE_BASE_VALOR}; base y paso F(n+1)=F(n)+t(n+1) "
        "re-derivados; no es probador general"),
    "induccion_producto": (
        f"Π_(k=inicio..n) t(k) R F(n), t cociente de polinomios de grado ≤ "
        f"{pruebas_induccion.LIMITE_GRADO_RACIONAL} y F = R(n)·b^(αn+β)·(n + c)! (b > 0, α, β enteros); "
        "signo del paso decidido en todos los enteros "
        "con la cota de Cauchy; no es probador general"),
    "absurdo": (
        f"contradicción de orden racional, 2..{pruebas_base.LIMITE_ABSURDO} cadenas, "
        f"≤{pruebas_base.LIMITE_CADENA} términos por cadena; no es refutación general"),
    "recurrencia_lineal": (
        f"recurrencia a(n+1)=r*a(n)+s, 1..{pruebas_base.LIMITE_INICIO} iniciales "
        f"(índices ≤{pruebas_base.LIMITE_INDICE_INICIO}), forma cerrada c·b^n·n^k con "
        f"grado ≤ {pruebas_base.LIMITE_GRADO}; no prueba unicidad"),
    "raiz_exacta": (
        f"raíz cuadrada sqrt(E)=R, ≤1 variable, grado ≤ {pruebas_base.LIMITE_GRADO}, "
        "signo de R decidible exactamente; caso acotado sqrt(S²)=|S|: la "
        "no negatividad de |S| es REGLA SEMÁNTICA DECLARADA del kernel, no un "
        "cómputo; raíces simbólicas se rechazan"),
    "division_polinomica": (
        f"A = B·Q + R, B ≠ 0, deg(R) < deg(B) (deg(0) = -1), una variable, "
        f"coeficientes racionales, grado ≤ {pruebas_base.LIMITE_GRADO}; identidad "
        "re-derivada por ruta exacta, sin ejecutar el algoritmo de división "
        "ni afirmar unicidad"),
}


def _raiz_usa_abs(antes) -> bool:
    """¿El «antes» de un paso raiz_exacta tiene como lado derecho un abs único?

    Sólo sirve para anotar la traza; el kernel ya re-derivó el paso antes de
    llegar aquí, así que un «antes» aceptado por esta ruta siempre encaja.
    Cualquier duda de parseo devuelve False (no se afirma nada en la traza).
    """
    if not isinstance(antes, str) or "=" not in antes:
        return False
    try:
        rhs = mvexpr_parser.parse(antes.split("=", 1)[1])
    except Exception:  # noqa: BLE001 - la traza nunca inventa una justificación
        return False
    return isinstance(rhs, expresiones_ast.Call) and rhs.name == "abs" and len(rhs.args) == 1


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
            demo = demostraciones_axiomaticas.demostracion_teorema(id_teorema)
        except Exception as exc:  # noqa: BLE001 - id desconocido se dice, no se inventa
            raise C.error("BAD_INPUT", f"traza desconocida «{id_teorema}»: {exc}") from None
        info = pruebas_verifica.clasifica_traza(demo)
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
    informe = pruebas_verifica.verifica(certificado)   # lanza DISCREPANT si cualquier paso falla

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
        if regla == "raiz_exacta" and _raiz_usa_abs(paso.get("antes")):
            traza.metodo(
                "pruebas.raiz_abs_semantica",
                "no negatividad de |S| declarada por semántica del nodo abs",
                why="el kernel declara que el nodo abs denota el valor absoluto "
                    "(≥ 0 por definición): no se calcula ni se decide el signo "
                    "de S; |S|² ≡ S² se re-derivió por ruta exacta",
            )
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
