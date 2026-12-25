# SPDX-License-Identifier: MIT
"""Corrector sobre el texto del alumno: cada causa que afirma se comprueba con un error puesto a propósito."""

import copy

import pytest

from academic_core.domain.circuits.physics import correccion_escrita as C
from academic_core.domain.circuits.physics import correccion_lectura as L
from academic_core.domain.circuits.physics.muestras import MUESTRAS
from academic_core.errors import AcademicCoreError

OP = "ciclo_carnot"  # TH=600 K, TC=300 K, n=1, razón de expansión 2


def _corrige(texto, op=OP):
    return C.corregir_texto(op, copy.deepcopy(MUESTRAS[op]), texto)


@pytest.mark.parametrize("linea", [
    "η carnot = 1 - TC/TH = 1 - 300/600 = 0,5", "eta_carnot = 0.5", "QH = n·R·TH·ln(2) = 3458 J",
    "QH = n R T_H ln 2 = 3457,9 J", "Q_C = -1728,9", "QC = 1728.9", "T_H = 600",
])
def test_lo_que_esta_bien_no_se_marca_mal(linea):
    assert _corrige(linea).lineas[0].marca == C.BIEN


@pytest.mark.parametrize("linea, debe_decir", [
    ("QH = n R TH log10(2) = 1501,6 J", ["log10", "en lugar de ln"]),
    ("QH = R TC ln(2)", ["puesto TC donde va TH"]),
    ("QH = 8.314*300*ln 2", ["Al sustituir", "300 donde va TH = 600"]),
    ("QH = n R TH ln 2 = 3000", ["Error de cálculo", "planteamiento es correcto"]),
    ("eta = TH/TC = 2", ["dos errores", "Falta el término 1", "al revés"]),
    ("QC = 3457.9", ["es el de QH, no el de QC", "Sale -1728,9"]),
    ("QH = 3457,9 K", ["unidad no", "va en J"]),
    ("QH = 3457,9 kJ", ["correcto en J", "has escrito kJ"]),
    ("QH = 34,579 J", ["TH", "multiplicado por 0,01"]),
])
def test_la_causa_que_se_da_es_la_del_error_puesto(linea, debe_decir):
    corregida = _corrige(linea).lineas[0]
    assert corregida.marca == C.MAL
    for trozo in debe_decir:
        assert trozo in corregida.comentario


def test_con_la_formula_delante_no_se_inventa_otra():
    # 1 + TH/TH también da 2, pero nadie escribió eso
    comentario = _corrige("eta = TH/TC = 2").lineas[0].comentario
    assert "Signo cambiado" not in comentario


def test_un_numero_sin_explicacion_dice_que_no_la_sabe():
    corregida = _corrige("eta = 1 - 327/627 = 0,478").lineas[0]
    assert corregida.marca == C.MAL and "no sé decir qué error" in corregida.comentario


def test_el_error_arrastrado_no_cuenta_como_propio_y_se_senala_el_primero():
    r = _corrige("QH = n R TH log10(2) = 1501,6 J\nQC = -1728,9\nW = QH + QC = -227 J")
    assert [li.marca for li in r.lineas] == [C.MAL, C.BIEN, C.ARRASTRE]
    assert r.primer_error == 1 and r.veredicto == "parcial"
    i, j = r.lineas[0].tramo
    assert r.lineas[0].original[i:j] == "log10"


def test_la_prosa_no_se_evalua_y_se_dice_lo_que_falta():
    r = _corrige("porque el ciclo es reversible\nQH = 3457,9")
    assert r.lineas[0].marca == C.SIN_EVALUAR and r.veredicto == "parcial"
    assert r.faltan and "discrepancia" not in " ".join(r.faltan)


@pytest.mark.parametrize("malo", [
    "x = __import__('os').system('ls')", "x = 9**9**9**9", "x = " + "(" * 200, "= 3", "x =", "x" * 400 + " = 1",
])
def test_la_entrada_rara_no_rompe_ni_ejecuta_nada(malo):
    assert _corrige(malo).lineas[0].marca in (C.SIN_EVALUAR, C.MAL)


def test_sin_nada_escrito_se_rechaza():
    with pytest.raises(AcademicCoreError):
        _corrige("   \n ")


@pytest.mark.parametrize("escrito, leido", [("η carnot", "etacarnot"), ("T_H", "TH"), ("Δ_tot", "deltatot")])
def test_formas_de_escribir_un_nombre(escrito, leido):
    assert L.normalizar_nombre(escrito) == leido


def test_la_coma_decimal_se_lee():
    leida = L.leer_linea("QH = 1,5·10^3 J")
    assert leida.valor == 1500.0 and leida.unidad == "J"


def test_el_nombre_de_una_derivada_se_lee():
    assert L.leer_linea("φ̇ = 0,5").nombre == "phidot"


@pytest.mark.parametrize("linea", ["QH = 3,4579 kJ", "QH = 3457900 mJ", "W = 1,7289 kJ", "eta = 50 %", "T_H = 600 K"])
def test_las_unidades_equivalentes_valen(linea):
    assert _corrige(linea).lineas[0].marca == C.BIEN


@pytest.mark.parametrize("escrito, esperado", [("J·kg⁻¹", "J/kg"), ("J/(kg K)", "J/kg/K"), ("kg*m/s^2", "N")])
def test_formas_de_escribir_una_unidad(escrito, esperado):
    from academic_core.domain.circuits.physics import correccion_unidades as U

    assert U.leer(escrito) == U.leer(esperado)


def test_una_resta_no_se_toma_por_unidad():
    assert L.leer_linea("eta = 1/2").valor is None and L.leer_linea("x = 3*R").valor is None


def test_un_paso_que_no_es_una_expresion_no_rompe_el_corrector():
    from academic_core.domain.circuits.physics import correccion_causas as K

    assert K.buscar("a = b", {}, [], 1.0, lambda x: False) == []


@pytest.mark.parametrize("escrito", [
    "Por tanto, eta = 0,5", "⇒ eta = 0.5", "b) eta = 0,5", "eta = 0,5   (usando la definición de rendimiento)",
    "eta: 0,5", "eta\n= 0,5", "eta = 5·10⁻¹", r"$\eta = 1 - \frac{T_C}{T_H} = 0{,}5$", "**eta = 0,5**",
    "QH = 3.457,9 J", "QH = 1 mol · 8,314 J/(mol·K) · 600 K · ln 2 = 3457,9 J",
])
def test_las_formas_corrientes_de_escribir_se_entienden(escrito):
    assert [li.marca for li in _corrige(escrito).lineas] == [C.BIEN]


@pytest.mark.parametrize("escrito", [
    "Por tanto, eta = 0,7", "eta: 0,7", "eta\n= 0,7", r"$\eta = 1 - \frac{T_H}{T_C}$", "QH = 3.457,9 kJ",
])
def test_entender_mas_formas_no_es_perdonar_mas(escrito):
    assert _corrige(escrito).lineas[0].marca == C.MAL


@pytest.mark.parametrize("escrito", ["98·sen(30) = 49", "98·sen 30 = 49", "98·sin(30°) = 49", "98·sen(π/6) = 49", "10·tg(45) = 10", "2·arctg(1) = 1,5708", "3·cos(2) = −1,2484"])
def test_seno_en_español_y_calculadora_en_grados_o_radianes(escrito):
    linea, = _corrige("mia = " + escrito).lineas
    assert linea.marca == C.CUENTA, linea


def test_dos_igualdades_en_un_renglon():
    assert [li.marca for li in _corrige("eta = 0,5; QC = -1728,9 J").lineas] == [C.BIEN, C.BIEN]


def test_el_texto_que_se_muestra_es_el_del_alumno():
    assert _corrige("Por tanto, eta = 0,5").lineas[0].original == "Por tanto, eta = 0,5"


def test_en_la_sustitucion_se_culpa_al_dato_cambiado_y_no_al_uno():
    comentario = _corrige("QH = n R TH ln 2 = 1*8.314*300*0.693 = 1729 J").lineas[0].comentario
    assert "300 donde va TH" in comentario and "es TC" in comentario


def test_un_vector_se_corrige_componente_a_componente():
    r = _corrige("fuerza_resultante = (8, 5, 0) N", "leyes_newton")
    assert [li.marca for li in r.lineas] == [C.BIEN] * 3
    mal = _corrige("fuerza_resultante = (8, -5, 0) N", "leyes_newton")
    assert [li.marca for li in mal.lineas] == [C.BIEN, C.MAL, C.BIEN] and "signo" in mal.lineas[1].comentario


@pytest.mark.parametrize("op", ["leyes_newton", "navier_stokes_canal_2d", "propiedades_saturacion_agua",
                                "simulacion_calor_2d_explicita", "verificacion_contorno_interfaz"])
def test_los_resultados_que_no_son_un_numero_suelto_tambien_tienen_plantilla(op):
    plantilla = C.plantilla_texto(op, copy.deepcopy(MUESTRAS[op])).splitlines()
    assert plantilla
    nombre = plantilla[0][:-3]
    valor = C.valor_de_plantilla(op, copy.deepcopy(MUESTRAS[op]), nombre)
    assert _corrige(f"{nombre} = {valor:.12g}", op).lineas[0].marca == C.BIEN


@pytest.mark.parametrize("linea", ["eta = 1 - 26.85/326.85", "eta = 0.91785"])
def test_usar_grados_celsius_en_vez_de_kelvin_se_explica(linea):
    li = _corrige(linea).lineas[0]
    assert li.marca == C.MAL and "kelvin" in li.comentario


# --- frases, otro método e hipótesis ---


@pytest.mark.parametrize("texto, marcas", [
    ("Como el gas es ideal, QH = n R TH ln 2 = 3458 J, que es el calor absorbido.", [C.BIEN]),
    ("El rendimiento eta vale 0,5. La QC es de -1728,9 J", [C.BIEN, C.BIEN]),
    ("eta no es 0,3 ni nada parecido", [C.SIN_EVALUAR]),
    ("Cojo el gas y lo comprimo mucho.", [C.SIN_EVALUAR]),
])
def test_solo_se_evalua_lo_que_la_frase_afirma(texto, marcas):
    assert [li.marca for li in _corrige(texto).lineas] == marcas


def test_un_paso_de_otro_metodo_se_comprueba_y_se_recuerda():
    r = _corrige("Primero calculo x = n*R*TH = 4988,4\nQH = x*ln(2) = 3457,7 J")
    assert [li.marca for li in r.lineas] == [C.CUENTA, C.BIEN]


def test_una_cuenta_de_numeros_mal_hecha_se_marca():
    assert _corrige("x = 2*3 = 7").lineas[0].marca == C.MAL


@pytest.mark.parametrize("op, texto, marca", [
    ("rodadura_plano_inclinado", "No hay rozamiento en el plano.", C.MAL),
    ("rodadura_plano_inclinado", "Hay rozamiento", C.BIEN),
    ("calculadora_sistemes_particules_colisions_general", "Se conserva la energía cinética", C.MAL),
    ("colision_dos_cuerpos_1d", "Choque inelástico", C.MAL),
    ("colision_dos_cuerpos_1d", "La colisión es elástica", C.BIEN),
    ("proceso_termodinamico", "El proceso es adiabático", C.MAL),
    ("proceso_termodinamico", "Temperatura constante", C.BIEN),
    ("ciclo_carnot", "Sin rozamiento", C.SIN_EVALUAR),
])
def test_la_hipotesis_se_juzga_con_los_datos(op, texto, marca):
    assert _corrige(texto, op).lineas[0].marca == marca


def test_una_hipotesis_falsa_no_tapa_la_cuenta_de_la_misma_linea():
    r = _corrige("Proceso adiabático: n = 1", "proceso_termodinamico")
    assert r.lineas[0].marca == C.MAL and len(r.lineas) >= 1
