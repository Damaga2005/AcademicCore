# SPDX-License-Identifier: MIT
"""ML-29 (HUECO #6): kernel de certificados y clasificación honesta de trazas.

Los tests positivos ejercitan las 15 reglas con re-derivación real (las siete
originales y las ocho acotadas: ``desigualdad_cadena``, ``congruencia``,
``por_casos``, ``induccion_polinomica``, ``absurdo``, ``recurrencia_lineal``,
``raiz_exacta`` y ``division_polinomica``); los negativos comprueban que un certificado manipulado se
rechaza con ``DISCREPANT`` (dominio) o con un sello ``discrepa`` (calculadora).
Todos pasan por la calculadora: exigen ``C.validar_forma(r) == []`` y el sello
``VERIFIED`` si se acepta o ``DISCREPANT`` si se rechaza.
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.mathlab import calculadoras_demostracion  # noqa: F401
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab import pruebas as PR
from academic_core.domain.circuits.mathlab import demostraciones_axiomaticas
from academic_core.domain.circuits.mathlab import teoremas_lineales_base
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.errors import ValidationError


# ---------------------------------------------------------------------------
# ayudas
# ---------------------------------------------------------------------------


def calc(d):
    return C.calcular(C.Peticion("verifica_demostracion", d))


def teorema(sello: str = "verificado", tesis: str = "p = q"):
    """ResultadoTeorema comprobado (o con el sello que se quiera probar)."""
    return teoremas_lineales_base.ResultadoTeorema(
        teorema="T-de-prueba",
        hipotesis=(teoremas_lineales_base.HipotesisTeorema("h", True, "se cumple"),),
        tesis=tesis,
        pasos=(),
        datos={},
        sello=sello,
    )


def identidad_cert():
    return {
        "tesis": "(x+1)^2 = x^2+2*x+1",
        "hipotesis": [],
        "pasos": [{"regla": "identidad", "antes": "(x+1)^2",
                   "despues": "x^2+2*x+1", "justificacion": "binomio del cuadrado"}],
    }


# ---------------------------------------------------------------------------
# reglas: casos positivos (dominio)
# ---------------------------------------------------------------------------


def test_identidad_valida():
    informe = PR.verifica(identidad_cert())
    assert informe["verdict"] == "probada"
    assert informe["pasos_verificados"] == 1


def test_sustitucion_valida():
    cert = {
        "tesis": "c = b",
        "hipotesis": ["a = b"],
        "pasos": [
            {"regla": "hipotesis", "despues": "a = b", "justificacion": "dada"},
            {"regla": "sustitucion", "antes": "a = b", "var": "a", "valor": "c",
             "despues": "c = b", "justificacion": "sustituye a por c"},
        ],
    }
    informe = PR.verifica(cert)
    assert informe["verdict"] == "probada"
    assert informe["pasos_verificados"] == 2


def test_hipotesis_valida():
    cert = {
        "tesis": "a = b",
        "hipotesis": ["a = b"],
        "pasos": [{"regla": "hipotesis", "despues": "a = b",
                   "justificacion": "es una hipótesis"}],
    }
    assert PR.verifica(cert)["verdict"] == "probada"


def test_transitividad_valida():
    cert = {
        "tesis": "a = c",
        "hipotesis": ["a = b", "b = c"],
        "pasos": [
            {"regla": "hipotesis", "despues": "a = b"},
            {"regla": "hipotesis", "despues": "b = c"},
            {"regla": "transitividad", "antes": [0, 1], "despues": "a = c",
             "justificacion": "A=B y B=C ⇒ A=C"},
        ],
    }
    informe = PR.verifica(cert)
    assert informe["verdict"] == "probada"
    assert informe["pasos_verificados"] == 3


def test_teorema_valida_con_sello_verificado():
    cert = {
        "tesis": "p = q",
        "hipotesis": [],
        "teoremas": {"t": teorema()},
        "pasos": [{"regla": "teorema", "referencia": "t", "despues": "p = q"}],
    }
    assert PR.verifica(cert)["verdict"] == "probada"


# ---------------------------------------------------------------------------
# manipulaciones: rechazo con DISCREPANT en el dominio
# ---------------------------------------------------------------------------


def test_despues_errado_se_rechaza():
    cert = identidad_cert()
    cert["pasos"][0]["despues"] = "x^2+2*x+2"   # se manipula el resultado declarado
    with pytest.raises(ValidationError, match="DISCREPANT.*paso 1"):
        PR.verifica(cert)


def test_hipotesis_faltante_se_rechaza():
    cert = {
        "tesis": "a = b", "hipotesis": [],
        "pasos": [{"regla": "hipotesis", "despues": "a = b"}],
    }
    with pytest.raises(ValidationError, match="DISCREPANT.*paso 1"):
        PR.verifica(cert)


def test_sustitucion_errada_se_rechaza():
    cert = {
        "tesis": "c = b", "hipotesis": [],
        "pasos": [{"regla": "sustitucion", "antes": "a = b", "var": "a",
                   "valor": "c", "despues": "c = d"}],
    }
    with pytest.raises(ValidationError, match="DISCREPANT.*paso 1"):
        PR.verifica(cert)


def test_paso_saltado_se_rechaza():
    # Se eliminó el paso que daba b = c: la transitividad ya no encadena.
    cert = {
        "tesis": "a = c", "hipotesis": ["a = b", "b = c"],
        "pasos": [
            {"regla": "hipotesis", "despues": "a = b"},
            {"regla": "transitividad", "antes": [0, 0], "despues": "a = c"},
        ],
    }
    with pytest.raises(ValidationError, match="DISCREPANT.*paso 2"):
        PR.verifica(cert)


def test_tesis_nunca_alcanzada_se_rechaza():
    cert = {
        "tesis": "a = c", "hipotesis": ["a = b"],
        "pasos": [{"regla": "hipotesis", "despues": "a = b"}],
    }
    with pytest.raises(ValidationError, match="DISCREPANT.*no alcanza la tesis"):
        PR.verifica(cert)


def test_pasos_vacios_se_rechazan():
    with pytest.raises(ValidationError, match="DISCREPANT.*no tiene pasos"):
        PR.verifica({"tesis": "a = b", "hipotesis": [], "pasos": []})


def test_tesis_falsa_se_rechaza():
    cert = {
        "tesis": "x+1 = x+2", "hipotesis": [],
        "pasos": [{"regla": "identidad", "antes": "x+1", "despues": "x+2"}],
    }
    with pytest.raises(ValidationError, match="DISCREPANT.*paso 1"):
        PR.verifica(cert)


def test_tautologia_se_rechaza():
    # El último paso se limita a repetir la tesis con una regla vacía de contenido.
    cert = {
        "tesis": "x+1 = x+1", "hipotesis": [],
        "pasos": [{"regla": "identidad", "antes": "x+1", "despues": "x+1"}],
    }
    with pytest.raises(ValidationError, match="DISCREPANT.*tautología"):
        PR.verifica(cert)


def test_regla_desconocida_se_rechaza():
    cert = {
        "tesis": "x+1 = x+1", "hipotesis": [],
        "pasos": [{"regla": "", "antes": "x+1", "despues": "x+1"}],
    }
    with pytest.raises(ValidationError, match="DISCREPANT.*regla desconocida"):
        PR.verifica(cert)


@pytest.mark.parametrize("sello", ["invalido", "no_aplicable", "solo_numerico"])
def test_teorema_con_sello_no_probatorio_se_rechaza(sello):
    cert = {
        "tesis": "p = q", "hipotesis": [], "teoremas": {"t": teorema(sello)},
        "pasos": [{"regla": "teorema", "referencia": "t", "despues": "p = q"}],
    }
    with pytest.raises(ValidationError, match="DISCREPANT.*sello del teorema"):
        PR.verifica(cert)


# ---------------------------------------------------------------------------
# clasificación de trazas citadas: NUNCA verificadas mecánicamente
# ---------------------------------------------------------------------------


def test_clasifica_traza_real_no_verificada():
    demostracion = demostraciones_axiomaticas.demostracion_teorema("schwarz")
    info = PR.clasifica_traza(demostracion)
    assert info["tipo"] == "traza_citada"
    assert info["verificada_mecanicamente"] is False
    assert info["veredicto"] == "NO VERIFICADO"
    assert info["id_teorema"] == "schwarz"
    assert info["num_pasos"] == len(demostracion.pasos)


# ---------------------------------------------------------------------------
# calculadora: forma del contrato y sellos
# ---------------------------------------------------------------------------


def test_calc_certificado_verificado():
    r = calc({"certificado": identidad_cert()})
    assert r.ok
    assert r.sello.verdict == V.VERIFIED
    assert r.exacto["veredicto"] == "probada"
    assert C.validar_forma(r) == []


def test_calc_certificado_rechazado_devuelve_discrepa():
    cert = identidad_cert()
    cert["pasos"][0]["despues"] = "x^2+2*x+2"
    r = calc({"certificado": cert})
    assert not r.ok
    assert r.sello.verdict == V.DISCREPANT
    assert C.validar_forma(r) == []


def test_calc_traza_citada_no_se_afirma_verificada():
    r = calc({"traza": "schwarz"})
    assert r.sello.verdict == V.NUMERIC_ONLY
    assert r.exacto["veredicto"] == "NO VERIFICADO"
    assert r.exacto["verificada_mecanicamente"] is False
    assert C.validar_forma(r) == []


def test_calc_traza_desconocida_es_error_de_entrada():
    with pytest.raises(ValidationError, match="BAD_INPUT.*traza desconocida"):
        calc({"traza": "no_existe"})


# ---------------------------------------------------------------------------
# reglas finitas nuevas: pertenencia y cuantificación sobre listas explícitas
# ---------------------------------------------------------------------------


def cert_pert(x="2", valores="1, 2, 3", respuesta="verdadero", tesis=None):
    return {
        "tesis": respuesta if tesis is None else tesis,
        "hipotesis": [],
        "pasos": [{
            "regla": "pertenencia_finita",
            "antes": f"Pert({x}, [{valores}])",
            "despues": respuesta,
            "justificacion": "pertenencia re-derivada de una lista finita",
        }],
    }


def cert_para(valores="0, 1, 2", respuesta="verdadero", tesis=None,
              izq="(x+1)^2", der="x^2+2*x+1", var="x"):
    enunciado = f"ParaTodo({var}, [{valores}], {izq}, {der})"
    return {
        "tesis": enunciado if tesis is None else tesis,
        "hipotesis": [],
        "pasos": [{
            "regla": "cuantificador_finito",
            "antes": enunciado,
            "despues": respuesta,
            "justificacion": "todas las instancias se re-derivan una a una",
        }],
    }


def assert_rechazado(d, fragmento):
    r = calc(d)
    assert not r.ok
    assert r.sello.verdict == V.DISCREPANT
    assert fragmento in r.sello.detail
    assert C.validar_forma(r) == []
    return r


def test_pertenencia_finita_verdadero_calculo():
    r = calc({"certificado": cert_pert()})
    assert r.sello.verdict == V.VERIFIED
    assert r.exacto["veredicto"] == "probada"
    assert C.validar_forma(r) == []


def test_pertenencia_finita_falso_calculo():
    r = calc({"certificado": cert_pert(x="5", respuesta="falso")})
    assert r.sello.verdict == V.VERIFIED
    assert r.exacto["veredicto"] == "probada"
    assert C.validar_forma(r) == []


def test_pertenencia_finita_acepta_bool_python():
    r = calc({"certificado": cert_pert(x="2", respuesta=True)})
    assert r.sello.verdict == V.VERIFIED
    assert C.validar_forma(r) == []


def test_cuantificador_finito_calculo():
    # ∀x ∈ {0,1,2}: (x+1)^2 = x^2+2x+1
    r = calc({"certificado": cert_para()})
    assert r.sello.verdict == V.VERIFIED
    assert r.exacto["veredicto"] == "probada"
    assert r.exacto["pasos_verificados"] == 1
    assert C.validar_forma(r) == []


def test_cuantificador_finito_tesis_puede_ser_el_enunciado():
    enunciado = "ParaTodo(x, [0, 1, 2], (x+1)^2, x^2+2*x+1)"
    r = calc({"certificado": cert_para(tesis=enunciado)})
    assert r.sello.verdict == V.VERIFIED
    assert r.exacto["tesis"] == enunciado
    assert C.validar_forma(r) == []


def test_cuantificador_instancia_errada_rechazada():
    # Falla ya en x = 0: (0+1)^2 = 1 frente a 0^2+2·0+2 = 2.
    r = assert_rechazado({"certificado": cert_para(der="x^2+2*x+2")}, "instancia 1")
    assert "(x = 0)" in r.sello.detail


def test_pertenencia_valor_no_racional_rechazada():
    assert_rechazado({"certificado": cert_pert(valores="1, pi, 3")}, "no es un racional exacto")


def test_pertenencia_lista_sobre_tope_rechazada():
    valores = ", ".join(["1"] * (PR.LIMITE_PERT + 1))
    assert_rechazado({"certificado": cert_pert(valores=valores)}, "supera el tope de 64")


def test_cuantificador_lista_sobre_tope_rechazada():
    valores = ", ".join(["1"] * (PR.LIMITE_PARATODO + 1))
    assert_rechazado({"certificado": cert_para(valores=valores)}, "supera el tope de 500")


def test_cuantificador_lista_vacia_rechazada():
    assert_rechazado({"certificado": cert_para(valores="")}, "lista vacía")


def test_pertenencia_falsa_declarada_verdadero_rechazada():
    assert_rechazado(
        {"certificado": cert_pert(x="5", respuesta="verdadero")},
        "pertenencia re-derivada False, declarada True",
    )


def test_teorema_demostracion_no_es_verificado():
    r = C.calcular(C.Peticion("teorema", {"calculo": "demostracion", "teorema": "schwarz"}))
    assert r.sello.verdict == V.NUMERIC_ONLY
    assert "no verificada" in f"{r.sello.method} {r.sello.detail}"
    assert C.validar_forma(r) == []


# ---------------------------------------------------------------------------
# tres reglas acotadas nuevas: cadenas racionales, congruencias y por_casos
# ---------------------------------------------------------------------------


def assert_verificado(d):
    r = calc({"certificado": d})
    assert r.sello.verdict == V.VERIFIED
    assert r.exacto["veredicto"] == "probada"
    assert C.validar_forma(r) == []
    return r


def cert_cadena(antes, despues, tesis):
    return {
        "tesis": tesis,
        "hipotesis": [],
        "pasos": [{
            "regla": "desigualdad_cadena",
            "antes": antes,
            "despues": despues,
            "justificacion": "cada eslabón se re-deriva con Fraction",
        }],
    }


def cert_cong(antes, despues, tesis):
    return {
        "tesis": tesis,
        "hipotesis": [],
        "pasos": [{
            "regla": "congruencia",
            "antes": antes,
            "despues": despues,
            "justificacion": "divisibilidad exacta de (a-b) entre n",
        }],
    }


def cert_casos(valores, referencias, dominio=None, despues="a = 0", tesis="a = 0",
               num_hipotesis=2, conclusiones_previas=None):
    previas = conclusiones_previas or ["a = 0"] * num_hipotesis
    pasos = [{"regla": "hipotesis", "despues": c} for c in previas]
    pasos.append({
        "regla": "por_casos",
        "antes": {
            "var": "x",
            "valores": valores,
            "referencias": referencias,
            "dominio": valores if dominio is None else dominio,
        },
        "despues": despues,
        "justificacion": "partición finita declarada, no exhaustividad sobre ℝ",
    })
    return {"tesis": tesis, "hipotesis": list(previas), "pasos": pasos}


# --- positivos: aceptados con sello VERIFIED -------------------------------


def test_cadena_estricta_racional_verificada():
    r = assert_verificado(cert_cadena("1/2 < 2/3 <= 3/4", "1/2 < 3/4", "1/2 < 3/4"))
    assert r.exacto["pasos_verificados"] == 1


def test_cadena_no_estricta_racional_verificada():
    assert_verificado(cert_cadena("1/2 <= 2/3 <= 3/4", "1/2 <= 3/4", "1/2 <= 3/4"))


def test_cadena_descendente_verificada():
    assert_verificado(cert_cadena("3/4 > 2/3 >= 1/2", "3/4 > 1/2", "3/4 > 1/2"))


def test_cadena_todas_igualdades_verificada():
    assert_verificado(cert_cadena("1/2 = 2/4 = 3/6", "1/2 = 3/6", "1/2 = 2/4 = 3/6"))


def test_congruencia_verdadera_como_booleano_verificada():
    r = assert_verificado(cert_cong("2 ≡ 5 (mod 3)", "verdadero", "verdadero"))
    assert r.exacto["pasos_verificados"] == 1


def test_congruencia_falsa_como_booleano_verificada():
    assert_verificado(cert_cong("2 ≡ 6 (mod 3)", "falso", "falso"))


def test_congruencia_transitividad_verificada():
    assert_verificado(cert_cong(
        ["2 ≡ 5 (mod 3)", "5 ≡ 8 (mod 3)"], "2 ≡ 8 (mod 3)", "2 ≡ 8 (mod 3)"))


def test_congruencia_enunciado_acepta_signo_igual():
    assert_verificado(cert_cong("2 ≡ 5 (mod 3)", "2 = 5 (mod 3)", "2 = 5 (mod 3)"))


def test_congruencia_tesis_puede_ser_el_enunciado_rederivado():
    # Conclusión booleana «verdadero» que conserva su CongStmt para la tesis.
    assert_verificado(cert_cong("2 ≡ 5 (mod 3)", "verdadero", "2 ≡ 5 (mod 3)"))


def test_por_casos_dos_casos_verificado():
    r = assert_verificado(cert_casos(["0", "1"], [0, 1]))
    assert r.exacto["pasos_verificados"] == 3


def test_por_casos_tres_casos_verificado():
    assert_verificado(cert_casos(
        ["0", "1", "2"], [0, 1, 2], num_hipotesis=3))


def test_por_casos_sobre_conclusiones_booleanas_verificado():
    # Reutiliza dos conclusiones lógicas ya verificadas, con enunciados distintos.
    cert = {
        "tesis": "verdadero",
        "hipotesis": [],
        "pasos": [
            {"regla": "pertenencia_finita", "antes": "Pert(2, [1, 2, 3])",
             "despues": "verdadero"},
            {"regla": "pertenencia_finita", "antes": "Pert(3, [1, 2, 3])",
             "despues": "verdadero"},
            {"regla": "por_casos",
             "antes": {"var": "x", "valores": ["0", "1"], "referencias": [0, 1],
                       "dominio": ["0", "1"]},
             "despues": "verdadero"},
        ],
    }
    assert_verificado(cert)


# --- negativos: manipulaciones rechazadas con DISCREPANT -------------------


def test_cadena_relacion_concluyente_errada():
    # 1/2 < 3/4 es cierto, pero la cadena concluye «<», no «<=».
    assert_rechazado(
        {"certificado": cert_cadena("1/2 < 2/3 <= 3/4", "1/2 <= 3/4", "1/2 <= 3/4")},
        "no coincide con la re-derivada")


def test_cadena_eslabon_falso():
    assert_rechazado(
        {"certificado": cert_cadena("1/2 < 1/3 <= 3/4", "1/2 < 3/4", "1/2 < 3/4")},
        "no se cumple")


def test_cadena_termino_no_racional():
    # π no es racional exacto: se rechaza en el «antes» del paso.
    assert_rechazado(
        {"certificado": cert_cadena("1/2 < pi", "1/2 < 3/4", "1/2 < 3/4")},
        "no es un racional exacto")


def test_cadena_demasiados_terminos():
    larga = " < ".join(str(i) for i in range(1, PR.LIMITE_CADENA + 2))
    assert_rechazado(
        {"certificado": cert_cadena(larga, "1 < 17", "1 < 17")},
        "supera el tope de 16")


def test_cadena_direccion_no_monotona():
    assert_rechazado(
        {"certificado": cert_cadena("1/2 < 2/3 > 1/3", "1/2 > 1/3", "1/2 > 1/3")},
        "dirección no monótona")


def test_cadena_tesis_que_nunca_alcanza():
    assert_rechazado(
        {"certificado": cert_cadena("1/2 < 2/3", "1/2 < 2/3", "3/4 < 1")},
        "no alcanza la tesis")


def test_congruencia_modulo_menor_que_dos():
    assert_rechazado(
        {"certificado": cert_cong("2 ≡ 5 (mod 1)", "verdadero", "verdadero")},
        "módulo n debe ser ≥ 2")


def test_congruencia_modulos_distintos():
    assert_rechazado(
        {"certificado": cert_cong(
            ["2 ≡ 5 (mod 3)", "5 ≡ 8 (mod 4)"], "2 ≡ 8 (mod 3)", "2 ≡ 8 (mod 3)")},
        "los módulos no coinciden")


def test_congruencia_falsa_declarada_verdadero():
    # 2 − 6 = −4 no es múltiplo de 3.
    assert_rechazado(
        {"certificado": cert_cong("2 ≡ 6 (mod 3)", "verdadero", "verdadero")},
        "congruencia re-derivada False, declarada True")


def test_congruencia_no_entera_rechazada():
    assert_rechazado(
        {"certificado": cert_cong("1/2 ≡ 1 (mod 3)", "verdadero", "verdadero")},
        "debe ser un entero exacto")


def test_por_casos_conclusion_previa_distinta():
    cert = cert_casos(["0", "1"], [0, 1], conclusiones_previas=["a = 0", "b = 0"])
    assert_rechazado({"certificado": cert}, "caso 2")


def test_por_casos_referencia_fuera_de_rango():
    # El paso 2 (k=2) sólo puede referirse al índice 0.
    assert_rechazado(
        {"certificado": cert_casos(["0", "1"], [0, 5], num_hipotesis=1)},
        "fuera de rango")


def test_por_casos_valores_duplicados():
    assert_rechazado(
        {"certificado": cert_casos(["0", "0"], [0, 1])},
        "valores duplicados")


def test_por_casos_particion_vacia():
    assert_rechazado(
        {"certificado": cert_casos([], [], num_hipotesis=0)},
        "entre 1 y 64")


def test_por_casos_dominio_distinto_de_valores():
    assert_rechazado(
        {"certificado": cert_casos(["0", "1"], [0, 1], dominio=["0", "2"])},
        "no es exactamente «valores»")


# ---------------------------------------------------------------------------
# dos reglas acotadas nuevas: inducción polinómica y absurdo racional
# ---------------------------------------------------------------------------


def cert_ind(var="n", base=(0, 1), L="n*(n+1)/2", R="(n^2+n)/2",
             despues="verdadero", tesis=None):
    return {
        "tesis": f"{L} = {R}" if tesis is None else tesis,
        "hipotesis": [],
        "pasos": [{
            "regla": "induccion_polinomica",
            "antes": {"var": var, "base": list(base), "L": L, "R": R},
            "despues": despues,
            "justificacion": "bases y paso n→n+1 re-derivados por el kernel",
        }],
    }


def cert_abs(antes, despues="falso", tesis="falso", hipotesis=None):
    return {
        "tesis": tesis,
        "hipotesis": hipotesis or [],
        "pasos": [{
            "regla": "absurdo",
            "antes": antes,
            "despues": despues,
            "justificacion": "contradicción de orden racional exacto",
        }],
    }


# --- positivos: VERIFIED ----------------------------------------------------


def test_induccion_sumatorio_con_base_0_y_1():
    r = assert_verificado(cert_ind(base=(0, 1)))
    assert r.exacto["pasos_verificados"] == 1


def test_induccion_binomio_cuadrado_base_0():
    r = assert_verificado(cert_ind(
        base=(0,), L="(n+1)^2", R="n^2+2*n+1",
        despues="(n+1)^2 = n^2+2*n+1"))
    assert r.exacto["pasos_verificados"] == 1


def test_induccion_despues_bool_python_y_tesis_booleana():
    assert_verificado(cert_ind(
        base=(0,), L="(n+1)^2", R="n^2+2*n+1", despues=True, tesis="verdadero"))


def test_absurdo_desigualdad_y_no_estricta():
    r = assert_verificado(cert_abs(["0 < 1", "1 <= 0"]))
    assert r.exacto["pasos_verificados"] == 1


def test_absurdo_ciclo_estricto():
    assert_verificado(cert_abs(["1/3 < 1/2", "1/2 < 1/3"]))


def test_absurdo_igualdad_y_desigualdad_estricta():
    assert_verificado(cert_abs(["0 = 1", "0 < 1"]))


def test_absurdo_tesis_puede_ser_hipotesis_igualdad():
    # ex falso acotado: la contradicción permite cerrar una igualdad declarada.
    assert_verificado(cert_abs(
        ["0 < 1", "1 <= 0"], tesis="a = b", hipotesis=["a = b"]))


def test_absurdo_acepta_bool_false():
    assert_verificado(cert_abs(
        ["0 < 1", "1 <= 0"], despues=False, tesis="falso"))


# --- negativos: DISCREPANT --------------------------------------------------


def test_induccion_identidad_falsa_se_rechaza():
    assert_rechazado(
        {"certificado": cert_ind(base=(0,), L="n^2", R="n^2+1")},
        "base n=0")


def test_induccion_grado_mayor_que_8_se_rechaza():
    assert_rechazado(
        {"certificado": cert_ind(base=(0,), L="n^9", R="n^9")},
        "grado ≤ 8")


def test_induccion_llamada_sqrt_se_rechaza():
    assert_rechazado(
        {"certificado": cert_ind(base=(0,), L="sqrt(n)", R="sqrt(n)")},
        "no aritméticos")


def test_induccion_llamada_ln_se_rechaza():
    assert_rechazado(
        {"certificado": cert_ind(base=(0,), L="ln(n)", R="ln(n)")},
        "no aritméticos")


def test_induccion_base_fuera_de_rango_se_rechaza():
    assert_rechazado(
        {"certificado": cert_ind(base=(9,), L="n", R="n")},
        "fuera de 0..8")


def test_induccion_variable_extra_se_rechaza():
    assert_rechazado(
        {"certificado": cert_ind(base=(0,), L="n*m", R="n*m")},
        "variables distintas")


def test_induccion_bases_duplicadas_se_rechazan():
    assert_rechazado(
        {"certificado": cert_ind(base=(0, 0), L="n", R="n")},
        "bases duplicadas")


def test_induccion_constante_libre_se_rechaza():
    assert_rechazado(
        {"certificado": cert_ind(base=(0,), L="pi*n", R="pi*n")},
        "constantes libres")


def test_induccion_despues_falso_se_rechaza():
    assert_rechazado(
        {"certificado": cert_ind(base=(0,), despues="falso")},
        "no coincide")


def test_absurdo_conjunto_consistente_se_rechaza():
    assert_rechazado(
        {"certificado": cert_abs(["0 < 1", "1 < 2"])},
        "es consistente")


def test_absurdo_termino_simbolico_se_rechaza():
    assert_rechazado(
        {"certificado": cert_abs(["x < 1", "1 < x"])},
        "no es un racional exacto")


def test_absurdo_demasiadas_cadenas_se_rechazan():
    assert_rechazado(
        {"certificado": cert_abs(["0 < 1"] * 9)},
        "entre 2 y 8")


def test_absurdo_una_sola_cadena_se_rechaza():
    assert_rechazado(
        {"certificado": cert_abs(["0 < 1"])},
        "entre 2 y 8")


def test_absurdo_despues_errado_se_rechaza():
    assert_rechazado(
        {"certificado": cert_abs(["0 < 1", "1 <= 0"], despues="verdadero")},
        "absurdo debe ser")


def test_absurdo_tesis_no_alcanzada_se_rechaza():
    assert_rechazado(
        {"certificado": cert_abs(["0 < 1", "1 <= 0"], tesis="1 < 2")},
        "no alcanza la tesis")


def test_absurdo_igualdad_no_hipotesis_se_rechaza():
    # ex falso acotado: sólo permite cerrar igualdades declaradas como hipótesis.
    assert_rechazado(
        {"certificado": cert_abs(["0 < 1", "1 <= 0"], tesis="c = d",
                                 hipotesis=["a = b"])},
        "no es una hipótesis declarada")


def test_induccion_campos_extra_se_rechazan():
    cert = cert_ind(base=(0,))
    cert["pasos"][0]["antes"]["anidada"] = {"regla": "induccion_polinomica"}
    assert_rechazado({"certificado": cert}, "exactamente var, base, L y R")


# ---------------------------------------------------------------------------
# dos reglas acotadas más: recurrencia lineal y raíz cuadrada exacta
# ---------------------------------------------------------------------------


def cert_rec(inicio=None, recurrencia="a(n+1) = 2*a(n) + 0",
             cerrada="a(n) = 2^n", despues="verdadero", tesis=None,
             campos=None):
    antes = {"var": "n",
             "inicio": {"0": "1"} if inicio is None else inicio,
             "recurrencia": recurrencia,
             "cerrada": cerrada}
    return {
        "tesis": cerrada if tesis is None else tesis,
        "hipotesis": [],
        "pasos": [{
            "regla": "recurrencia_lineal",
            "antes": antes if campos is None else campos,
            "despues": despues,
            "justificacion": "condición inicial y paso n→n+1 re-derivados por el kernel",
        }],
    }


def cert_raiz(antes, despues="verdadero", tesis=None):
    return {
        "tesis": antes if tesis is None else tesis,
        "hipotesis": [],
        "pasos": [{
            "regla": "raiz_exacta",
            "antes": antes,
            "despues": despues,
            "justificacion": "R² se re-compara con E y el signo se decide por ruta exacta",
        }],
    }


# --- recurrencia_lineal: positivos (VERIFIED) --------------------------------


def assert_verificado_req(req):
    """Igual que ``assert_verificado`` pero con la petición ya envuelta."""
    return assert_verificado(req["certificado"])


def test_recurrencia_geometrica_verificada():
    r = assert_verificado_req({"certificado": cert_rec()})
    assert r.exacto["pasos_verificados"] == 1
    assert r.exacto["tesis"] == "a(n) = 2^n"


def test_recurrencia_afin_verificada():
    assert_verificado_req({"certificado": cert_rec(
        inicio={"0": "0"}, recurrencia="a(n+1) = 3*a(n) + 2",
        cerrada="a(n) = 3^n - 1")})


def test_recurrencia_constante_verificada():
    assert_verificado_req({"certificado": cert_rec(
        inicio={"0": "5"}, recurrencia="a(n+1) = 1*a(n) + 0",
        cerrada="a(n) = 5")})


def test_recurrencia_condicion_inicial_en_uno_verificada():
    assert_verificado_req({"certificado": cert_rec(inicio={"1": "2"})})


def test_recurrencia_polinomica_con_tesis_booleana():
    assert_verificado_req({"certificado": cert_rec(
        inicio={"0": "0"}, recurrencia="a(n+1) = 1*a(n) + 1",
        cerrada="a(n) = n", despues=True, tesis="verdadero")})


def test_recurrencia_despues_puede_ser_la_igualdad_cerrada():
    assert_verificado_req({"certificado": cert_rec(despues="a(n) = 2^n")})


# --- recurrencia_lineal: negativos (DISCREPANT) ------------------------------


def test_recurrencia_paso_n_mas_uno_errado_rechazado():
    # La inicial coincide (1), pero F(n+1) ≠ 2·F(n) para F = 2^n + n.
    assert_rechazado({"certificado": cert_rec(
        cerrada="a(n) = 2^n + n")}, "paso n→n+1")


def test_recurrencia_condicion_inicial_errada_rechazada():
    assert_rechazado({"certificado": cert_rec(inicio={"0": "2"})},
                     "condición inicial")


def test_recurrencia_coeficiente_no_racional_rechazado():
    assert_rechazado({"certificado": cert_rec(
        recurrencia="a(n+1) = pi*a(n) + 0")}, "no es un racional exacto")


def test_recurrencia_grado_mayor_que_8_rechazado():
    assert_rechazado({"certificado": cert_rec(
        inicio={"0": "0"}, cerrada="a(n) = n^9")}, "grado ≤ 8")


def test_recurrencia_campo_faltante_rechazado():
    campos = {"var": "n", "inicio": {"0": "1"},
              "recurrencia": "a(n+1) = 2*a(n) + 0"}
    assert_rechazado({"certificado": cert_rec(campos=campos)}, "exactamente")


def test_recurrencia_despues_falso_rechazado():
    assert_rechazado({"certificado": cert_rec(despues="falso")}, "no coincide")


def test_recurrencia_variable_extra_rechazada():
    assert_rechazado({"certificado": cert_rec(cerrada="a(n) = 2^m")},
                     "variables distintas")


# --- raiz_exacta: positivos (VERIFIED) ---------------------------------------


def test_raiz_racional_cuadrada_verificada():
    r = assert_verificado_req({"certificado": cert_raiz("sqrt(4) = 2")})
    assert r.exacto["pasos_verificados"] == 1
    assert r.exacto["tesis"] == "sqrt(4) = 2"


def test_raiz_irracional_raiz_principal_positiva_verificada():
    # sqrt(2) no es racional, pero es una raíz principal cerrada y no negativa.
    assert_verificado_req({"certificado": cert_raiz(
        "sqrt(2) = sqrt(2)", despues="verdadero", tesis="verdadero")})


def test_raiz_racional_negativa_da_falso():
    assert_verificado_req({"certificado": cert_raiz(
        "sqrt(4) = -2", despues="falso", tesis="falso")})


def test_raiz_cuadrado_errado_da_falso():
    assert_verificado_req({"certificado": cert_raiz(
        "sqrt(4) = 3", despues="falso", tesis="falso")})


def test_raiz_exponente_fraccionario_verificada():
    assert_verificado_req({"certificado": cert_raiz("9^(1/2) = 3")})


def test_raiz_racional_no_entera_verificada():
    assert_verificado_req({"certificado": cert_raiz("sqrt(4/9) = 2/3")})


# --- raiz_exacta: negativos (DISCREPANT) -------------------------------------


def test_raiz_signo_simbolico_indecidible_rechazado():
    # R² = E es cierto, pero el signo de x no se decide: fail closed.
    assert_rechazado({"certificado": cert_raiz("sqrt(x^2) = x")},
                     "signo de R no es decidible")


def test_raiz_metodo_no_exacto_rechazado(monkeypatch):
    # Ni siquiera un comparador fraudulento con método numérico abre la puerta.
    monkeypatch.setattr(PR.V, "check_equivalence",
                        lambda a, b: (True, "comparación numérica", "puntos"))
    assert_rechazado({"certificado": cert_raiz(
        "sqrt(2) = 3", despues="falso", tesis="falso")}, "método no es exacto")


def test_raiz_raices_anidadas_rechazadas():
    assert_rechazado({"certificado": cert_raiz("sqrt(sqrt(16)) = 2")},
                     "raíces no cerradas")


def test_raiz_tesis_no_alcanzada_rechazada():
    assert_rechazado({"certificado": cert_raiz(
        "sqrt(4) = 2", despues="verdadero", tesis="sqrt(9) = 3")},
        "no alcanza la tesis")


def test_raiz_grado_mayor_que_8_rechazado():
    assert_rechazado({"certificado": cert_raiz("sqrt(x^9) = x")}, "grado ≤ 8")


def test_raiz_abs_no_soportada_rechazada():
    # La excepción acotada es SÓLO el nodo abs desnudo como lado derecho: con
    # un envoltorio aritmético el nodo abs sigue sin aceptarse (fail closed).
    assert_rechazado({"certificado": cert_raiz("sqrt(x^2) = abs(x) + 1")}, "funciones")


def test_raiz_constante_libre_rechazada():
    assert_rechazado({"certificado": cert_raiz("sqrt(pi) = 2")}, "constantes libres")


def test_raiz_varias_raices_cerradas_rechazada():
    # Dos átomos de raíz en R superan la cota documentada (1), aunque el
    # producto tenga un valor exacto: el kernel no decide el signo ahí.
    assert_rechazado({"certificado": cert_raiz("sqrt(8) = sqrt(2)*sqrt(4)")},
                     "más de 1 raíz en R")


# ---------------------------------------------------------------------------
# raiz_exacta: caso acotado sqrt(S²) = |S| (identidad clásica)
# ---------------------------------------------------------------------------


def test_raiz_abs_identidad_clasica_verificada():
    # sqrt(x²) = |x|: |S|² ≡ S² se re-deriva por ruta exacta y |S| ≥ 0 se
    # declara por semántica del nodo abs (no se decide el signo de x).
    r = assert_verificado_req({"certificado": cert_raiz(
        "sqrt(x^2) = |x|", despues="verdadero", tesis="sqrt(x^2) = |x|")})
    assert r.exacto["pasos_verificados"] == 1
    assert r.exacto["tesis"] == "sqrt(x^2) = |x|"


def test_raiz_abs_binomial_verificada():
    assert_verificado_req({"certificado": cert_raiz(
        "sqrt((x+1)^2) = |x+1|", despues="verdadero", tesis="sqrt((x+1)^2) = |x+1|")})


def test_raiz_abs_instancia_numerica_verificada():
    assert_verificado_req({"certificado": cert_raiz(
        "sqrt(4) = |-2|", despues="verdadero", tesis="sqrt(4) = |-2|")})


def test_raiz_abs_despues_puede_ser_la_igualdad_rederivada():
    assert_verificado_req({"certificado": cert_raiz(
        "sqrt(x^2) = |x|", despues="sqrt(x^2) = |x|", tesis="verdadero")})


def test_raiz_abs_tesis_booleana_verificada():
    r = assert_verificado_req({"certificado": cert_raiz(
        "sqrt(x^2) = |x|", despues="verdadero", tesis="verdadero")})
    assert r.exacto["veredicto"] == "probada"


def test_raiz_abs_grado_dentro_de_la_cota_verificada():
    # S = x^4 (grado 4), E = x^8 (grado 8): ambos dentro de LIMITE_GRADO.
    assert_verificado_req({"certificado": cert_raiz(
        "sqrt(x^8) = |x^4|", despues="verdadero", tesis="sqrt(x^8) = |x^4|")})


def test_raiz_abs_no_acepta_signo_simbolico_sin_abs():
    # Regresión: la excepción no abre la puerta a sqrt(x²)=x; el signo de x
    # sigue siendo indecidible y el kernel falla cerrado.
    assert_rechazado({"certificado": cert_raiz("sqrt(x^2) = x")},
                     "signo de R no es decidible")


def test_raiz_abs_negada_rechazada():
    # -|x| tiene envoltorio Neg: no activa el caso abs y el nodo abs se rechaza.
    assert_rechazado({"certificado": cert_raiz("sqrt(x^2) = -|x|")}, "funciones")


def test_raiz_abs_anidada_rechazada():
    assert_rechazado({"certificado": cert_raiz("sqrt(x^2) = abs(abs(x))")}, "funciones")


def test_raiz_abs_de_raiz_rechazada():
    assert_rechazado({"certificado": cert_raiz("sqrt(x^2) = abs(sqrt(x))")}, "funciones")


def test_raiz_abs_grado_mayor_que_8_rechazada():
    assert_rechazado({"certificado": cert_raiz("sqrt(x^18) = abs(x^9)")}, "grado ≤ 8")


def test_raiz_abs_variable_extra_rechazada():
    assert_rechazado({"certificado": cert_raiz("sqrt(x^2) = abs(x*y)")},
                     "a lo sumo una variable")


def test_raiz_abs_radicando_no_es_cuadrado_de_S_rechazado():
    # |x|² ≡ x², no ≡ x²+1: el cuadrado no coincide por ruta exacta.
    assert_rechazado({"certificado": cert_raiz("sqrt(x^2+1) = |x|")},
                     "|S|² no coincide con E por ruta exacta")


def test_raiz_abs_constante_libre_en_S_rechazada():
    assert_rechazado({"certificado": cert_raiz("sqrt(pi^2) = |pi|")},
                     "constantes libres")


# ---------------------------------------------------------------------------
# division_polinomica: división euclídea acotada por identidad exacta
# ---------------------------------------------------------------------------


def cert_div(A="x^2-1", B="x-1", Q="x+1", R="0", var="x",
             despues="verdadero", tesis=None, campos=None):
    antes = {"var": var, "A": A, "B": B, "Q": Q, "R": R}
    return {
        "tesis": (f"({A}) = ({B})*({Q}) + ({R})" if tesis is None else tesis),
        "hipotesis": [],
        "pasos": [{
            "regla": "division_polinomica",
            "antes": antes if campos is None else campos,
            "despues": despues,
            "justificacion": "A = B·Q + R y deg(R) < deg(B) re-derivados por el kernel",
        }],
    }


# --- positivos: VERIFIED ----------------------------------------------------


def test_division_coeficientes_racionales_verificada():
    # (x²+1)(x+1/2) + 1/2 = x³ + (1/2)x² + x + 1; deg(R)=0 < deg(B)=2.
    r = assert_verificado(cert_div(
        A="x^3 + (1/2)*x^2 + x + 1", B="x^2 + 1", Q="x + 1/2", R="1/2"))
    assert r.exacto["pasos_verificados"] == 1


def test_division_divisor_constante_verificada():
    # B = 2 (grado 0) exige resto nulo: deg(0) = -1 < 0.
    assert_verificado(cert_div(
        A="2*x + 4", B="2", Q="x + 2", R="0"))


def test_division_resto_cero_verificada():
    assert_verificado(cert_div(
        A="x^2-1", B="x-1", Q="x+1", R="0"))


def test_division_despues_puede_ser_la_identidad_rederivada():
    assert_verificado(cert_div(
        despues="x^2-1 = (x-1)*(x+1) + 0", tesis="verdadero"))


# --- negativos: DISCREPANT --------------------------------------------------


def test_division_cociente_errado_rechazada():
    # (x-1)(x+2) ≠ x²−1: la identidad no se re-deriva por ruta exacta.
    assert_rechazado({"certificado": cert_div(Q="x+2")}, "no son iguales")


def test_division_grado_del_resto_violado_rechazada():
    # deg(R)=1 no es menor que deg(B)=1.
    assert_rechazado({"certificado": cert_div(R="x")}, "grado menor que el divisor")


def test_division_coeficiente_no_racional_rechazada():
    assert_rechazado({"certificado": cert_div(
        A="pi*x^2 + 1", B="x", Q="pi*x", R="1")}, "constantes libres")


def test_division_grado_mayor_que_8_rechazada():
    assert_rechazado({"certificado": cert_div(
        A="x^9", B="x", Q="x^8", R="0")}, "grado ≤ 8")


def test_division_campo_faltante_rechazada():
    campos = {"var": "x", "A": "x^2-1", "B": "x-1", "Q": "x+1"}
    assert_rechazado({"certificado": cert_div(campos=campos)},
                     "exactamente var, A, B, Q y R")


def test_division_tesis_no_alcanzada_rechazada():
    assert_rechazado({"certificado": cert_div(
        tesis="x^2-1 = (x-1)*(x+2)")}, "no alcanza la tesis")


def test_division_divisor_cero_rechazada():
    assert_rechazado({"certificado": cert_div(B="0")},
                     "no puede ser el polinomio cero")


def test_division_metodo_no_exacto_rechazado(monkeypatch):
    monkeypatch.setattr(PR.V, "check_equivalence",
                        lambda a, b: (True, "comparación numérica", "puntos"))
    assert_rechazado({"certificado": cert_div()}, "método no es exacto")
