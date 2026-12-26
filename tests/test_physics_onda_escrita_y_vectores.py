# SPDX-License-Identifier: MIT
"""Una onda dada por su ecuación y una carga con su velocidad y su campo como vectores: del enunciado al resultado.

Los valores esperados son cuentas a mano escritas aquí, sin llamar al motor. No son problemas con solución oficial.
"""

from __future__ import annotations

import math

import pytest

from academic_core.application import physics_desk as P
from academic_core.application import physics_phrases as Q
from academic_core.application.physics_phrases_vectors import vectors
from academic_core.domain.circuits.physics.contrato import ValidationError
from academic_core.domain.circuits.physics.leer_onda import leer_onda

PI = math.pi
QE, MP, ME = 1.602176634e-19, 1.67262192369e-27, 9.1093837015e-31


@pytest.mark.parametrize(("texto", "A", "w", "k", "fase", "hacia"), [
    ("y(x,t) = 0,02·sen(4πt − 2πx)", 0.02, 4 * PI, 2 * PI, 0, "+x"),
    ("0,5 cos(10t + 2x) (SI)", 0.5, 10, 2, PI / 2, "-x"),
    ("y(x, t) = (6,5 mm) cos 2π(x/28 cm − t/0,036 s)", 6.5e-3, 2 * PI / 0.036, 2 * PI / 0.28, PI / 2, "+x"),
    ("y = 2·10^-3 sen(2π(50t - x/0,4) + π/3) m", 2e-3, 100 * PI, 5 * PI, PI / 3, "+x"),
    ("y(x,t) = −3 sen (x − 2t) cm", 0.03, 2, 1, 0, "+x"),
    ("y = 0,1 sen(100πt − 5πx + 30°)", 0.1, 100 * PI, 5 * PI, PI / 6, "+x"),
    ("y = 0,03 sen[2π(2t − 0,1x)]", 0.03, 4 * PI, 0.2 * PI, 0, "+x"),
    ("y = 2 sen(20 rad/s t − 4 cm⁻¹ x) mm", 2e-3, 20, 400, 0, "+x"),
    ("y = 0,4 sen(π(t/2 + x/4) − π/2)", 0.4, PI / 2, PI / 4, -PI / 2, "-x"),
])
def test_la_ecuacion_se_compara_con_la_general(texto, A, w, k, fase, hacia):
    o = leer_onda(texto)
    assert (o.amplitud, o.pulsacion, o.numero_onda, o.fase) == pytest.approx((A, w, k, fase), rel=1e-12, abs=1e-12)
    assert o.hacia == hacia
    for x, t in ((0.0, 0.0), (0.13, 0.4), (-1.7, 2.1)):      # la general y la escrita son la misma función
        lado = -1 if hacia == "+x" else 1
        assert o.altura(x, t) == pytest.approx(A * math.sin(w * t + lado * k * x + fase), abs=1e-9 * A)


@pytest.mark.parametrize("texto", ["y = 4 sen(3x)cos(2t)", "y = 5e^(-t)", "y = sen(x·t)", "y = 0,02 sen(t) + 3 sen(x)", "y = 2x + 3t", "y = 0,1 sen(2πx)", "y = 0,1 sen(3t", "y = x sen(2t − x)", "y = 0·sen(2t − x)",
                                   "y = sen(t/0 − x)", "y = sen(x²−t)", "", "y ="])
def test_lo_que_no_es_una_onda_que_viaja_se_rechaza(texto):
    with pytest.raises(ValidationError):
        leer_onda(texto)


def _go(texto: str) -> dict:
    r = Q.by_topic(texto)
    assert r is not None
    s = P.solve(r.op, r.entry, r.case)
    assert s.seal["id"] == "ok" and s.kpis[0].key == r.entry["pide"].split(",")[0]
    return {x.key: x.value if x.value is not None else x.text for x in s.rows}


@pytest.mark.parametrize(("texto", "sale"), [
    ("La ecuación de una onda es y(x,t) = 0,02·sen(4πt − 2πx) en unidades del SI. Calcula la longitud de onda, la frecuencia y la velocidad de propagación.", {"longitud_onda_m": 1, "frecuencia_hz": 2, "velocidad_propagacion_m_s": 2}),
    ("Una onda viene dada por y(x,t) = 0,5 cos(10t + 2x) (SI). Determine el periodo y el sentido de propagación.", {"periodo_s": PI / 5, "sentido_de_la_onda": "hacia −x"}),
    ("Una onda es y = 4 sen(2πt − 0,5πx) donde x e y están en cm y t en s. Halla la velocidad de propagación y la velocidad máxima de un punto.", {"velocidad_propagacion_m_s": 0.04, "velocidad_transversal_maxima_m_s": 0.08 * PI}),
    ("Dada la onda y(x,t) = 3 cos(0,2x − 50t), con x en m, y en cm y t en s, calcula la velocidad máxima de vibración.", {"velocidad_transversal_maxima_m_s": 1.5}),
    ("Una onda armónica es y(x,t) = 0,1 sen(20πt − 5πx) m. ¿Cuál es la diferencia de fase entre dos puntos separados 10 cm?", {"desfase_entre_dos_puntos_rad": PI / 2}),
    ("Una onda armónica es y(x,t) = 0,1 sen(20πt − 5πx) m. Calcula la distancia entre dos puntos cuya diferencia de fase es π/3 rad.", {"separacion_de_ese_desfase_m": 1 / 15}),
    ("Una onda armónica es y(x,t) = 0,1 sen(20πt − 5πx) m. Calcula la elongación y la velocidad de un punto situado en x = 0,2 m en t = 0,5 s.", {"elongacion_y_m": 0, "velocidad_transversal_m_s": -2 * PI}),
])
def test_enunciados_con_la_ecuacion_escrita(texto, sale):
    got = _go(texto)
    for k, x in sale.items():
        assert got[k] == (x if isinstance(x, str) else pytest.approx(x, rel=1e-9, abs=1e-12))


@pytest.mark.parametrize("texto", [
    "Una onda es y(x,t) = 0,1 sen(20πt − 5πx) m. Calcula la energía que transporta.", "Una onda es y(x,t) = 0,1 sen(20πt − 5πx) m. Calcula la elongación en x = 0,2 m.",
    "Una onda estacionaria es y(x,t) = 0,1 sen(5πx) cos(20πt). Calcula la longitud de onda.", "Una onda es y(x,t) = 3 sen(2t − 5x) en unidades de cm y s. Calcula la velocidad de propagación.",
    "Se suman y₁ = 0,1 sen(2t − x) e y = 0,1 sen(2t + x). Calcula la amplitud."])
def test_si_no_se_entiende_todo_no_se_propone_la_onda(texto):
    r = Q.by_topic(texto)
    assert r is None or r.op != "ecuacion_de_onda"


@pytest.mark.parametrize(("texto", "clave", "vector"), [
    ("v = 2·10⁵ i m/s", "v", [2e5, 0, 0]), ("un campo B = −0,2 i T", "B", [-0.2, 0, 0]), ("v = 10⁶ (i + 2 j) m/s", "v", [1e6, 2e6, 0]), ("B = (0,1 j − 0,2 k) T", "B", [0, 0.1, -0.2]),
    ("E = 3 j kV/m", "E", [0, 3000, 0]), ("v = 4·10^3 (sen 30° i − cos 60° k) m s⁻¹", "v", [2000, 0, -2000]), ("B = 5 k mT", "B", [0, 0, 5e-3])])
def test_un_vector_se_lee_y_su_unidad_dice_cual_es(texto, clave, vector):
    found, _rest = vectors(texto)
    assert list(found) == [clave] and found[clave][1] == pytest.approx(vector, rel=1e-12, abs=1e-12)


@pytest.mark.parametrize(("texto", "sale"), [
    ("Un protón entra con v = 2·10⁵ i m/s en un campo B = 0,1 k T. ¿Qué fuerza actúa sobre él?", {"F_x_N": 0, "F_y_N": -QE * 2e4, "F_z_N": 0}),
    ("Un electrón se mueve con velocidad v = 3·10⁶ j m/s en un campo magnético B = −0,2 i T. Calcula la fuerza.", {"F_x_N": 0, "F_y_N": 0, "F_z_N": -QE * 6e5}),
    ("Un electrón se mueve a 2·10⁵ m/s en el sentido positivo del eje X y entra en un campo magnético de 0,1 T en el sentido negativo del eje Z. ¿Cuál es la fuerza sobre el electrón?", {"F_x_N": 0, "F_y_N": -QE * 2e4, "F_z_N": 0}),
    ("Un protón con velocidad v = 10⁶ (i + 2 j) m/s entra en un campo B = 0,5 k T. Calcula el radio de la trayectoria y el periodo.", {"radio_del_giro_m": MP * math.sqrt(5) * 1e6 / (QE * 0.5), "periodo_s": 2 * PI * MP / (QE * 0.5)}),
    ("Un protón se mueve con v = 2·10⁵ i m/s en un campo magnético B = 0,1 k T. ¿Qué campo eléctrico hay que poner para que el protón no se desvíe?", {"campo_electrico_para_ir_recta_y_V_m": 2e4, "campo_electrico_para_ir_recta_modulo_V_m": 2e4}),
    ("Un protón se mueve con v = 2·10⁵ i m/s donde hay un campo magnético B = 0,1 k T y un campo eléctrico E = 3·10⁴ j N/C. Calcula la aceleración.", {"aceleracion_y_m_s2": QE * 1e4 / MP}),
    ("Una carga de 2 µC se mueve con v = (3 i − 4 j) m/s en un campo B = 5 k mT. ¿Qué fuerza recibe?", {"F_x_N": -4e-8, "F_y_N": -3e-8, "F_z_N": 0}),
])
def test_una_carga_con_vectores(texto, sale):
    got = _go(texto)
    for k, x in sale.items():
        assert got[k] == pytest.approx(x, rel=1e-6, abs=1e-30)


@pytest.mark.parametrize("texto", [
    "Un protón se mueve con v = 2·10⁵ i m/s en un campo eléctrico de 300 N/C y un campo magnético B = 0,1 k T. Calcula la fuerza total.",       # no se dice hacia dónde
    "Un protón se mueve con v = 2·10⁵ i m/s en un campo magnético B = 0,1 k T. ¿Qué trabajo hace la fuerza?",
    "Una partícula se mueve con v = 2·10⁵ i m/s en un campo magnético B = 0,1 k T. ¿Qué fuerza actúa?",                                        # sin la carga
    "Un electrón se mueve a 2·10⁵ m/s en la dirección del eje X en un campo de 0,1 T en el sentido positivo del eje Z. ¿Qué fuerza, como vector, actúa?"])
def test_si_falta_algo_no_se_propone_la_carga(texto):
    r = Q.by_topic(texto)
    assert r is None or r.op != "forca_lorentz_particula_i_fil"


def test_la_helice_avanza_lo_que_dice_la_velocidad_a_lo_largo_del_campo():
    s = P.solve("forca_lorentz_particula_i_fil", {"mode": "particula_con_masa", "q": -QE, "m_kg": ME, "v_vec": [3e5, 0.0, 4e5], "B_vec": [0.0, 0.0, 0.01], "E_vec": [0.0, 0.0, 0.0]}, "particula_con_masa")
    got = {r.key: r.value for r in s.rows}
    T = 2 * PI * ME / (QE * 0.01)
    assert got["paso_de_la_helice_m"] == pytest.approx(4e5 * T) and got["radio_del_giro_m"] == pytest.approx(ME * 3e5 / (QE * 0.01))


@pytest.mark.parametrize("malo", [{"m_kg": 0.0}, {"q": 0.0}])
def test_sin_masa_o_sin_carga_se_rechaza(malo):
    entry = {"mode": "particula_con_masa", "q": QE, "m_kg": MP, "v_vec": [1e5, 0.0, 0.0], "B_vec": [0.0, 0.0, 0.1], "E_vec": [0.0, 0.0, 0.0]}
    with pytest.raises(ValidationError):
        P.solve("forca_lorentz_particula_i_fil", entry | malo, "particula_con_masa")


@pytest.mark.parametrize(("texto", "clave", "sale"), [
    ("Un objeto está a 18 cm de una pantalla. ¿Dónde hay que poner una lente convergente de 3 cm de focal para que se forme la imagen en la pantalla?", "distancia_objeto_m", (18 - math.sqrt(108)) / 200),
    ("La actividad de una muestra se reduce a la quinta parte en 30 días. ¿Cuál es el periodo de semidesintegración?", "semivida_s", 30 * 86400 * math.log(2) / math.log(5)),
    ("La gravedad en la superficie de la Luna es 1/6 de la terrestre y su radio es 1740 km. ¿Cuál es la velocidad de escape?", "velocidad_escape_m_s", math.sqrt(2 * 9.8 / 6 * 1.74e6)),
])
def test_otros_enunciados_nuevos(texto, clave, sale):
    r = Q.by_topic(texto)
    rows = P.solve(r.op, r.entry, r.case).rows
    assert next(x.value for x in rows if x.key.replace(f"_en_{r.case}", "") == clave) == pytest.approx(sale, rel=1e-5)          # «1/6 de la terrestre» entra con seis cifras
