"""AE-A03: P.618-14 §8, estadística de lluvia en trayectos no GSO, desde lat/lon (regla 11).

Hoja «P.618-14 A_Rain (non-GSO)» de «Validation examples for Study Group 3», v8.3.0 (filas 23-114).
Del enunciado solo se transcriben: lat, lon, h_s (0, dato local), f, τ, altitud orbital, margen del
sistema en el cénit, elevación mínima operativa, la distribución temporal de la elevación por
intervalos de 1° (columnas K-L) y los valores oficiales (M-T). El motor
(``non_gso_rain.non_gso_rain_availability``) calcula el punto medio, el alcance oblicuo, el margen
ajustado, h_R (P.839-4), R0,01 (P.837-7 con mapas) y la p con A_p(θ) = margen (P.618-14 §2.2.1.1
invertida dentro del motor), y suma P(el)·p/100 (§8 e-f).

Tolerancias:
- normalizado M, alcance O y margen P: 1E-12 relativo (medido ≤ 2,9E-14).
- P(A > margen) Q, producto R y total S: 2E-4 relativo; disponibilidad T: 1E-4 absoluto (medido:
  Q y R ≤ 1,3E-4, S 3,4E-5, T 1,3E-5). Fijada tras medir, y justificada por
  ``test_hueco_q_es_residuo_de_la_inversion_de_la_hoja``: la Q de la hoja no cumple su propia
  condición A_p(Q) = margen (residuo ≤ 7,2E-4 dB con el motor directo), mientras que la p del motor
  la cumple a < 1E-30 dB; linealizando ese residuo se predice la diferencia Q_motor − Q_hoja fila
  a fila. La hoja no documenta su método de inversión.

Mapas: caché (``ACADEMIC_CORE_ITU_MAPS``); sin ellos los casos se saltan como NO VERIFICADO.
"""

from __future__ import annotations

import os
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.satcom.non_gso_rain import (
    non_gso_rain_availability,
    spherical_slant_range_km,
)
from academic_core.domain.circuits.satcom.propagation import slant_path_rain_attenuation

TOL = D("1E-12")
TOL_SHEET_INVERSION = D("2E-4")
TOL_AVAILABILITY_ABS = D("1E-4")

# Enunciado, fila 25 (columnas C-J)
LAT, LON, HS, F, TAU = 33.94, 18.43, 0, 29.6, 45
ORBIT_KM, ZENITH_MARGIN_DB, MIN_ELEVATION_DEG = 1100, 15, 5

# (fila, intervalo, P(el en intervalo) %) — columnas K y L, filas 25-114
DISTRIBUTION = (
    (25, '0-1', 7.617651450367171),
    (26, '1-2', 8.23933433779913),
    (27, '2-3', 6.359354427115151),
    (28, '3-4', 5.79807522634415),
    (29, '4-5', 5.12820512820513),
    (30, '5-6', 4.67891029034491),
    (31, '6-7', 4.36128191554343),
    (32, '7-8', 3.85158339102225),
    (33, '8-9', 3.4925547365992),
    (34, '9-10', 3.3140584490505103),
    (35, '10-11', 3.16135249962672),
    (36, '11-12', 2.93331161515386),
    (37, '12-13', 2.67405084768769),
    (38, '13-14', 2.42293439752413),
    (39, '14-15', 2.22882816847878),
    (40, '15-16', 2.0672992086438398),
    (41, '16-17', 1.9424196766706),
    (42, '17-18', 1.8609765036445802),
    (43, '18-19', 1.7428839027568501),
    (44, '19-20', 1.6091813603724698),
    (45, '20-21', 1.52027256315239),
    (46, '21-22', 1.38046178279106),
    (47, '22-23', 1.29494645111374),
    (48, '23-24', 1.23114929891002),
    (49, '24-25', 1.13070271884459),
    (50, '25-26', 1.05265301136132),
    (51, '26-27', 1.00107233511151),
    (52, '27-28', 0.9542425106215471),
    (53, '28-29', 0.880264961789578),
    (54, '29-30', 0.829362978648315),
    (55, '30-31', 0.765565826444598),
    (56, '31-32', 0.726880319257238),
    (57, '32-33', 0.674620949898875),
    (58, '33-34', 0.620325501214861),
    (59, '34-35', 0.603358173501106),
    (60, '35-36', 0.570780904290698),
    (61, '36-37', 0.5510988041427429),
    (62, '37-38', 0.503590286544231),
    (63, '38-39', 0.480514720853525),
    (64, '39-40', 0.458796541379919),
    (65, '40-41', 0.43097012392936196),
    (66, '41-42', 0.41468148932415694),
    (67, '42-43', 0.394320696067652),
    (68, '43-44', 0.370566437268396),
    (69, '44-45', 0.34545479225204),
    (70, '45-46', 0.32441530588698403),
    (71, '46-47', 0.29048065045947496),
    (72, '47-48', 0.291838036676576),
    (73, '48-49', 0.26944116409442),
    (74, '49-50', 0.259260767466167),
    (75, '50-51', 0.24161474664386298),
    (76, '51-52', 0.224647418930108),
    (77, '52-53', 0.20971617054200398),
    (78, '53-54', 0.206322704999253),
    (79, '54-55', 0.187319297959849),
    (80, '55-56', 0.190712763502599),
    (81, '56-57', 0.175781515114496),
    (82, '57-58', 0.166958504703343),
    (83, '58-59', 0.17306674268029498),
    (84, '59-60', 0.149991176989589),
    (85, '60-61', 0.147276404555388),
    (86, '61-62', 0.142525552795537),
    (87, '62-63', 0.13641731481858502),
    (88, '63-64', 0.130987769950184),
    (89, '64-65', 0.109269590476578),
    (90, '65-66', 0.10791220425947799),
    (91, '66-67', 0.11877129399628099),
    (92, '67-68', 0.10384004560817701),
    (93, '68-69', 0.09162356965427369),
    (94, '69-70', 0.0977318076312253),
    (95, '70-71', 0.09162356965427369),
    (96, '71-72', 0.073298855723419),
    (97, '72-73', 0.0821218661345713),
    (98, '73-74', 0.0699053901806681),
    (99, '74-75', 0.055652834901114404),
    (100, '75-76', 0.059046300443865295),
    (101, '76-77', 0.048865903815612705),
    (102, '77-78', 0.044115052055761404),
    (103, '78-79', 0.0454724382728618),
    (104, '79-80', 0.0380068140788098),
    (105, '80-81', 0.035970734753159296),
    (106, '81-82', 0.0318985761018583),
    (107, '82-83', 0.027147724342007),
    (108, '83-84', 0.0217181794736056),
    (109, '84-85', 0.0176460208223046),
    (110, '85-86', 0.0135738621710035),
    (111, '86-87', 0.0128951690624533),
    (112, '87-88', 0.00475085175985123),
    (113, '88-89', 0.006108237976951579),
    (114, '89-90', 0.00135738621710035),
)
# (fila, normalizado M, punto medio N, alcance O, margen P, P(A>margen) Q, producto R) — filas 30-114
OFFICIAL = (
    (30, 6.998345328853204, 5.5, 3340.341841563012, 5.352035430958663, 1.62214649081473, 0.07589877908319925),
    (31, 6.523261833944113, 6.5, 3248.2668736647643, 5.594819640312117, 1.25424995568683, 0.05470137649308121),
    (32, 5.760894943609221, 7.5, 3159.35039701605, 5.83589779758764, 0.999053753728926, 0.038479388446007644),
    (33, 5.223888172654273, 8.5, 3073.5526670193694, 6.0750405152443605, 0.909919057613838, 0.031779421145910904),
    (34, 4.956907490686136, 9.5, 2990.8258340751404, 6.312031236603172, 0.835029509612297, 0.027673366015371372),
    (35, 4.728501964287532, 10.5, 2911.114773610635, 6.546667137753804, 0.769710877511546, 0.02433327406611002),
    (36, 4.3874163781989495, 11.5, 2834.3579442381774, 6.7787597955838645, 0.710920351124245, 0.020853509234020087),
    (37, 3.9996345511577616, 12.5, 2760.488255630953, 7.008135627276719, 0.656446458785405, 0.017553712095766946),
    (38, 3.6240343521911766, 13.5, 2689.4339292591862, 7.2346361125555685, 0.60460781595562, 0.014649250742908102),
    (39, 3.33370554974673, 14.5, 2621.11933712128, 7.4581178147673075, 0.554407612401712, 0.012356793033400012),
    (40, 3.0921032596006546, 15.5, 2555.4658058799987, 7.678452220520634, 0.504937087991581, 0.010438560424199203),
    (41, 2.9053182957902295, 16.5, 2492.3923762269856, 7.895525420019212, 0.455622024633978, 0.008850091857735356),
    (42, 2.78350201504431, 17.5, 2431.8165097192873, 8.109237651534935, 0.40651776278848, 0.007565200048635224),
    (43, 2.606868407962724, 18.5, 2373.654737651358, 8.319502733771442, 0.357638449330914, 0.006233222963457714),
    (44, 2.4068866804048428, 19.5, 2317.823248662785, 8.526247409329006, 0.309831079794596, 0.004985743984695393),
    (45, 2.2739039072572007, 20.5, 2264.238413678328, 8.729410621271919, 0.264008718982085, 0.004013652119014734),
    (46, 2.0647859586433777, 21.5, 2212.8172483997337, 8.928942743090893, 0.221448655883232, 0.003057014062972504),
    (47, 1.9368788638601635, 22.5, 2163.477814905517, 9.124804780308917, 0.18339338490944, 0.0023748461294621544),
    (48, 1.8414561106091858, 23.5, 2116.139564969434, 9.316967559745791, 0.150628290246914, 0.0018544591393350315),
    (49, 1.691216031022543, 24.5, 2070.7236284975834, 9.505410920156324, 0.123363187087653, 0.0013948709104534304),
    (50, 1.574475428641035, 25.5, 2027.1530510330324, 9.690122915690084, 0.106709521250721, 0.0011232809888549623),
    (51, 1.4973251175019564, 26.5, 1985.3529846162385, 9.87109904146045, 0.0989770060137732, 0.000990831425325539),
    (52, 1.42728075607305, 27.5, 1945.2508364515368, 10.048341488512419, 0.0920882164821087, 0.0008787449089454793),
    (53, 1.316630967728838, 28.5, 1906.7763798475723, 10.221858433673777, 0.0859140020691489, 0.0007562708574858907),
    (54, 1.2404957922626372, 29.5, 1869.8618318029326, 10.391663368182993, 0.0803793205755884, 0.0006666363273429779),
    (55, 1.1450730390116644, 30.5, 1834.4419014261257, 10.557774467611296, 0.0754038425249976, 0.0005772660501974812),
    (56, 1.0872103056573514, 31.5, 1800.4538131351283, 10.72021400443447, 0.0709192605723988, 0.0005154981476635249),
    (57, 1.009044858845386, 32.5, 1767.8373082977118, 10.879007803646594, 0.0668544397631427, 0.0004510140565796845),
    (58, 0.9278340050147713, 33.5, 1736.5346286662443, 11.03418474102973, 0.0631736658826301, 0.0003918823595222268),
    (59, 0.9024556131927035, 34.5, 1706.4904846439708, 11.185776283079235, 0.0598222908849515, 0.000360942681629962),
    (60, 0.8537291008943354, 35.5, 1677.6520111042753, 11.333816067115574, 0.0567753718724177, 0.00032406298098779237),
    (61, 0.8242901663807377, 36.5, 1649.968713178304, 11.478339519769326, 0.0540001748764766, 0.00029759431797925245),
    (62, 0.7532306692789505, 37.5, 1623.392404135452, 11.619383511786774, 0.0514586708838842, 0.0002591408681560052),
    (63, 0.7187160564009394, 38.5, 1597.8771372089445, 11.75698604695349, 0.0491273962257311, 0.00023606437083667695),
    (64, 0.6862317148686929, 39.5, 1573.379132968025, 11.89118598285329, 0.0469943097016553, 0.00021560826755656225),
    (65, 0.6446111522805033, 40.5, 1549.8567036096063, 12.022022781158572, 0.045031793190968, 0.00019407357492272877),
    (66, 0.6202478961313177, 41.5, 1527.27017533605, 12.149536285171713, 0.0432238351597828, 0.0001792412433836059),
    (67, 0.5897938259448379, 42.5, 1505.5818098017432, 12.273766522394201, 0.041563711517252, 0.00016389431656637892),
    (68, 0.5542640773939442, 43.5, 1484.7557254479002, 12.394753529983817, 0.0400306647656189, 0.00014834020823680907),
    (69, 0.5167040574972857, 44.5, 1464.757819401583, 12.512537201061448, 0.0386134857112086, 0.00013339213684492683),
    (70, 0.4852348516379218, 45.5, 1445.5556904897958, 12.62715714994181, 0.0373087806387453, 0.00012103539483188944),
    (71, 0.4344780679937873, 46.5, 1427.1185638108927, 12.738652594482982, 0.0360940439594234, 0.00010484621367046193),
    (72, 0.4365083393395537, 47.5, 1409.417217212089, 12.847062253872634, 0.034974251870623, 0.00010206817000154682),
    (73, 0.4030088621344249, 48.5, 1392.423909941852, 12.952424260292444, 0.033935528565872, 9.143628320947995e-05),
    (74, 0.38778182704118414, 49.5, 1376.1123136779304, 13.054776083023532, 0.0329655549628853, 8.546675079625755e-05),
    (75, 0.3613882995462352, 50.5, 1360.4574460744502, 13.154154463672644, 0.0320701164770139, 7.74861306743289e-05),
    (76, 0.3360099077241673, 51.5, 1345.4356069232258, 13.250595361312126, 0.0312324259343668, 7.016283873081269e-05),
    (77, 0.31367692292074806, 52.5, 1331.024316984578, 13.344133906432093, 0.0304585738644836, 6.387655471030267e-05),
    (78, 0.30860124455633453, 53.5, 1317.2022595098342, 13.434804362704007, 0.0297333321729404, 6.13466152256238e-05),
    (79, 0.2801774457156208, 54.5, 1303.9492244508058, 13.522640095647802, 0.0290579700834614, 5.443118556172285e-05),
    (80, 0.2852531240800329, 55.5, 1291.2460553297376, 13.607673547381838, 0.0284286549585915, 5.4217073498148485e-05),
    (81, 0.26292013927661523, 56.5, 1279.0745987259795, 13.689936216714612, 0.0278418429358931, 4.894081334851117e-05),
    (82, 0.24972337552913929, 57.5, 1267.41765632209, 13.769458643910895, 0.0272942442637987, 4.557006209291628e-05),
    (83, 0.258859596585084, 58.5, 1256.2589394417098, 13.84627039953264, 0.0267782259261793, 4.6344203358008766e-05),
    (84, 0.22434498370707284, 59.5, 1245.5830260039609, 13.920400076816208, 0.0262956601187731, 3.944117010932973e-05),
    (85, 0.22028444101554168, 60.5, 1235.3753198136897, 13.99187528710368, 0.0258394371421187, 3.805539398026192e-05),
    (86, 0.21317849130536326, 61.5, 1225.6220121033857, 14.060722657896719, 0.0254115149146394, 3.621790210581013e-05),
    (87, 0.2040422702494185, 62.5, 1216.310045240535, 14.126967833148072, 0.025009415492778, 3.4117173067070934e-05),
    (88, 0.19592118486635762, 63.5, 1207.4270785136166, 14.190635475446332, 0.0246266197927125, 3.225786008058473e-05),
    (89, 0.16343684333411126, 64.5, 1198.9614559101285, 14.25174926978816, 0.02426512493161, 2.6514402641400273e-05),
    (90, 0.16140657198834643, 65.5, 1190.9021758012063, 14.310331928665727, 0.0239227041810504, 2.581551740024579e-05),
    (91, 0.17764874275446962, 66.5, 1183.2388624493308, 14.36640519822674, 0.0235167365709651, 2.793113233103189e-05),
    (92, 0.15531575795105043, 67.5, 1175.9617392577877, 14.419989865292838, 0.0230125108995612, 2.3896201813691057e-05),
    (93, 0.13704331583916193, 68.5, 1169.0616036834372, 14.471105765045495, 0.0225443570164909, 2.0655944654112676e-05),
    (94, 0.14617953689510613, 69.5, 1162.529803737229, 14.519771789211553, 0.0221065804154462, 2.1605160645466006e-05),
    (95, 0.13704331583916193, 70.5, 1156.358216000368, 14.566005894598584, 0.021701199262581, 1.9883413422163632e-05),
    (96, 0.10963465267132963, 71.5, 1150.5392250872553, 14.609825111849101, 0.0213229790300568, 1.562949963517622e-05),
    (97, 0.1228314164188045, 72.5, 1145.0657044899438, 14.651245554297482, 0.0209740851621857, 1.7224310139841122e-05),
    (98, 0.10455897430691619, 73.5, 1139.93099874242, 14.690282426827268, 0.0206496796677877, 1.4435239142825081e-05),
    (99, 0.08324112517637987, 74.5, 1135.1289068465524, 14.72695003463925, 0.0203486545045065, 1.1324603095991181e-05),
    (100, 0.08831680354079328, 75.5, 1130.653666905169, 14.761261791851378, 0.0200733449390888, 1.18525675618678e-05),
    (101, 0.07308976844755315, 76.5, 1126.4999419112776, 14.793230229861202, 0.0198193937291229, 9.684925876510772e-06),
    (102, 0.06598381873737426, 77.5, 1122.66280664589, 14.822867005410593, 0.0195859718522875, 8.640361678263407e-06),
    (103, 0.06801409008313969, 78.5, 1119.1377356403827, 14.850182908299935, 0.0193755556169713, 8.810537567951281e-06),
    (104, 0.0568475976814301, 79.5, 1115.920592162721, 14.875187868705526, 0.0191841713766431, 7.2912923476809885e-06),
    (105, 0.05380219066278209, 80.5, 1113.007618190147, 14.897890964060272, 0.0190112169063636, 6.838474406735827e-06),
    (106, 0.047711376625486086, 81.5, 1110.3954253341224, 14.918300425463311, 0.0188592941445502, 6.015846294972651e-06),
    (107, 0.04060542691530722, 82.5, 1108.0809866865125, 14.936423643588626, 0.0187247384225057, 5.0833403707037165e-06),
    (108, 0.032484341532245775, 83.5, 1106.0616295591196, 14.952267174066629, 0.0184038573500922, 3.99698276935938e-06),
    (109, 0.02639352749494977, 84.5, 1104.3350290916376, 14.965836742316823, 0.0180474256849085, 3.1846524942489028e-06),
    (110, 0.02030271345765361, 85.5, 1102.8992027058512, 14.977137247814468, 0.0176955374337012, 2.401967861668931e-06),
    (111, 0.019287577784770887, 86.5, 1101.7525053873978, 14.986172767772526, 0.0173576452318922, 2.2382976979133635e-06),
    (112, 0.00710594971017877, 87.5, 1100.893625778222, 14.992946560230811, 0.0170590058049724, 8.104480774986548e-07),
    (113, 0.00913622105594413, 88.5, 1100.3215830668735, 14.997461066537076, 0.0168632803698547, 1.0300492957112856e-06),
    (114, 0.002030271345765361, 89.5, 1100.0357246654225, 14.999717913215894, 0.0169962594746705, 2.3070488353178973e-07),
)
OFFICIAL_EXCEEDANCE = 0.37942065574791406   # S25
OFFICIAL_AVAILABILITY = 99.62057934425209   # T25


def _d(x):
    return D(repr(x))


def _rel(got, official):
    return abs(got - _d(official)) / abs(_d(official))


def _distribution():
    out = []
    for _, label, pct in DISTRIBUTION:
        lo, hi = label.split("-")       # transcripción de la etiqueta «a-b» de la columna K
        out.append((D(lo), D(hi), _d(pct)))
    return tuple(out)


@pytest.fixture(scope="module")
def maps():
    from academic_core.infrastructure.itu_maps import ItuMapsUnavailable, load_p837, load_p1510
    download = os.environ.get("ACADEMIC_CORE_ITU_MAPS_DOWNLOAD") == "1"
    try:
        mt, _ = load_p837(download=download)
        _, monthly = load_p1510(download=download)
    except ItuMapsUnavailable as exc:
        pytest.skip(f"NO VERIFICADO: mapas de P.837-7/P.1510-1 no disponibles ({exc})")
    return mt, monthly


def _run(maps, **over):
    mt, monthly = maps
    kw = dict(latitude_deg=_d(LAT), longitude_deg=_d(LON), frequency_ghz=_d(F), tilt_deg=_d(TAU),
              orbital_altitude_km=_d(ORBIT_KM), zenith_margin_db=_d(ZENITH_MARGIN_DB),
              minimum_elevation_deg=_d(MIN_ELEVATION_DEG), elevation_distribution=_distribution(),
              mt_grids=mt, temperature_monthly_grids=monthly, station_height_km=_d(HS))
    kw.update(over)
    return non_gso_rain_availability(**kw)


@pytest.fixture(scope="module")
def result(maps):
    return _run(maps)


def test_hoja_non_gso_fila_a_fila(result):
    assert len(result.increments) == len(OFFICIAL) == 85
    for inc, (row, m, n, o, p, q, r) in zip(result.increments, OFFICIAL):
        assert inc.elevation_deg == _d(n), row
        assert _rel(inc.normalized_percent, m) <= TOL, row
        assert _rel(inc.slant_range_km, o) <= TOL, row
        assert _rel(inc.level_db, p) <= TOL, row
        assert _rel(inc.exceedance_percent, q) <= TOL_SHEET_INVERSION, row
        assert _rel(inc.contribution_percent, r) <= TOL_SHEET_INVERSION, row


def test_hoja_non_gso_totales(result):
    assert _rel(result.exceedance_percent, OFFICIAL_EXCEEDANCE) <= TOL_SHEET_INVERSION
    assert abs(result.availability_percent - _d(OFFICIAL_AVAILABILITY)) <= TOL_AVAILABILITY_ABS
    assert result.station_height_km == 0


def test_hueco_q_es_residuo_de_la_inversion_de_la_hoja(result):
    """Diagnóstico de la tolerancia: el motor directo evaluado en la Q de la hoja no da el margen."""
    def att(th, p):
        return slant_path_rain_attenuation(
            latitude_deg=_d(LAT), station_height_km=result.station_height_km, frequency_ghz=_d(F),
            elevation_deg=th, tilt_deg=_d(TAU), percentage=p, rain_height_km=result.rain_height_km,
            r001_mm_h=result.r001_mm_h).attenuation_db
    worst_sheet = D(0)
    for inc, (row, *_, q, _r) in zip(result.increments, OFFICIAL):
        qs = _d(q)
        res_sheet = att(inc.elevation_deg, qs) - inc.level_db
        assert abs(att(inc.elevation_deg, inc.exceedance_percent) - inc.level_db) <= D("1E-30"), row
        h = qs * D("1E-8")
        slope = (att(inc.elevation_deg, qs + h) - att(inc.elevation_deg, qs)) / h
        predicted = -res_sheet / slope
        actual = inc.exceedance_percent - qs
        assert abs(predicted - actual) <= D("1E-3") * abs(actual), row
        worst_sheet = max(worst_sheet, abs(res_sheet))
    assert D("1E-5") < worst_sheet <= D("1E-3")


# ---- oráculos y dominio sin hoja ------------------------------------------------------------

def test_alcance_esferico_cenit_horizonte_y_ley_del_coseno():
    assert spherical_slant_range_km(elevation_deg=90, orbital_altitude_km=1100) == 1100
    re, h = D("6378.137"), D(1100)
    r0 = spherical_slant_range_km(elevation_deg=0, orbital_altitude_km=h)
    assert abs(r0 * r0 - ((re + h) ** 2 - re * re)) <= D("1E-20")   # 28 cifras sobre ~1E7
    # ley del coseno en el triángulo centro–estación–satélite: (Re+h)² = Re² + R² + 2·Re·R·sin θ
    from decimal import localcontext

    from academic_core.domain.circuits.math import decimal_pi, decimal_sin
    for th in (D(5), D("37.25"), D(80)):
        r = spherical_slant_range_km(elevation_deg=th, orbital_altitude_km=h)
        with localcontext() as c:               # aritmética del test a 60 cifras (el motor da 50)
            c.prec = 60
            s = decimal_sin(th * decimal_pi() / 180)
            assert abs(re * re + r * r + 2 * re * r * s - (re + h) ** 2) <= D("1E-35")   # sobre ~5,6E7


def test_contribucion_usa_porcentaje_visible_sin_renormalizar(result):
    from academic_core.domain.circuits.math import make_context
    ctx = make_context()
    for inc in result.increments:
        assert inc.contribution_percent == ctx.divide(ctx.multiply(inc.visible_percent, inc.exceedance_percent), 100)
    total = D(0)
    for i in result.increments:
        total = ctx.add(total, i.normalized_percent)
    assert abs(ctx.subtract(total, 100)) <= D("1E-45")


def test_tiempo_bajo_el_limite_no_cambia_el_total(maps, result):
    dist = list(_distribution())
    dist[0] = (dist[0][0], dist[0][1], dist[0][2] * 3)        # «0-1» está bajo 5°
    other = _run(maps, elevation_distribution=tuple(dist))
    assert other.exceedance_percent == result.exceedance_percent


def test_mas_margen_menos_excedencia(maps, result):
    more = _run(maps, zenith_margin_db=D(16))
    assert more.exceedance_percent < result.exceedance_percent
    assert all(a.exceedance_percent < b.exceedance_percent for a, b in zip(more.increments, result.increments))


def test_nivel_fuera_del_dominio_es_unsupported(maps):
    with pytest.raises(ControlError) as exc:       # margen bajísimo → p > 5 %
        _run(maps, zenith_margin_db=D(1))
    assert exc.value.status is ControlStatus.UNSUPPORTED
    with pytest.raises(ControlError) as exc:       # margen enorme → p < 0,001 %
        _run(maps, zenith_margin_db=D(200))
    assert exc.value.status is ControlStatus.UNSUPPORTED


def test_lluvia_bajo_la_estacion_da_excedencia_nula(maps):
    res = _run(maps, station_height_km=D(9))       # h_s > h_R: A = 0 para todo p
    assert res.exceedance_percent == 0 and res.availability_percent == 100


@pytest.mark.parametrize("dist,status", [
    ((), ControlStatus.INVALID),
    (((D(4), D(6), D(1)),), ControlStatus.UNSUPPORTED),       # cruza la elevación mínima
    (((D(6), D(5), D(1)),), ControlStatus.INVALID),           # θ_inf ≥ θ_sup
    (((D(5), D(6), D(-1)),), ControlStatus.INVALID),          # % negativo
    (((D(5), D(6)),), ControlStatus.INVALID),                 # tupla incompleta
    (((D(0), D(5), D(100)),), ControlStatus.INVALID),         # nada en el margen operativo
])
def test_distribucion_invalida(maps, dist, status):
    with pytest.raises(ControlError) as exc:
        _run(maps, elevation_distribution=dist)
    assert exc.value.status is status


def test_alcance_entradas_invalidas():
    for kw in (dict(elevation_deg=-1, orbital_altitude_km=1100), dict(elevation_deg=91, orbital_altitude_km=1100),
               dict(elevation_deg=10, orbital_altitude_km=0), dict(elevation_deg=1.5, orbital_altitude_km=1100)):
        with pytest.raises(ControlError) as exc:
            spherical_slant_range_km(**kw)
        assert exc.value.status is ControlStatus.INVALID


def test_inversion_falla_cerrado_si_a_p_no_es_continua():
    """La comprobación del residuo final (fail-closed): con A(p) escalón la bisección converge al salto."""
    from academic_core.domain.circuits.satcom.non_gso_rain import _exceedance_for_level
    with pytest.raises(ControlError) as exc:
        _exceedance_for_level(D(5), lambda p: D(10) if p < 1 else D(0))
    assert exc.value.status is ControlStatus.INCONSISTENT
    from academic_core.domain.circuits.math import make_context
    ctx = make_context()                                     # la función de prueba, a 50 cifras como el motor
    p = _exceedance_for_level(D(5), lambda p: ctx.divide(D(10), p))           # A = 10/p → p = 2
    assert abs(p - 2) <= D("1E-40")


# ---- §8, diversidad de trayecto entre satélites (sin caso oficial) -----------------------------

from academic_core.domain.circuits.satcom.non_gso_rain import (  # noqa: E402
    elevation_distribution_from_samples,
    highest_elevation_samples,
    non_gso_constellation_rain_availability,
)


def test_histograma_de_muestras_a_mano():
    dist = elevation_distribution_from_samples(
        elevation_samples=(D("0.5"), D("44.9"), D(45), D(90), None, D(-3), D("89.99"), D(10)), increment_deg=45)
    # 8 muestras: [0,45) ← 0,5, 44,9 y 10; [45,90] ← 45, 90 y 89,99; None y −3 no visibles (no suman)
    assert dist == ((D(0), D(45), D("37.5")), (D(45), D(90), D("37.5")))


def test_mayor_elevacion_por_instante():
    a = (D(10), None, D(30), D(-1))
    b = (D(20), D(5), None, None)
    assert highest_elevation_samples(satellite_samples=(a, b)) == (D(20), D(5), D(30), None)


@pytest.mark.parametrize("kw,status", [
    (dict(elevation_samples=(), increment_deg=1), ControlStatus.INVALID),
    (dict(elevation_samples=(D(1),), increment_deg=7), ControlStatus.INVALID),     # 7 no divide 90
    (dict(elevation_samples=(D(1),), increment_deg=0), ControlStatus.INVALID),
    (dict(elevation_samples=(D(91),), increment_deg=1), ControlStatus.INVALID),
])
def test_histograma_entradas_invalidas(kw, status):
    with pytest.raises(ControlError) as exc:
        elevation_distribution_from_samples(**kw)
    assert exc.value.status is status


def test_series_de_distinta_longitud_o_vacias():
    for sats in ((), ((D(1),), (D(1), D(2)))):
        with pytest.raises(ControlError) as exc:
            highest_elevation_samples(satellite_samples=sats)
        assert exc.value.status is ControlStatus.INVALID


def _link(maps):
    mt, monthly = maps
    return dict(latitude_deg=_d(LAT), longitude_deg=_d(LON), frequency_ghz=_d(F), tilt_deg=_d(TAU),
                orbital_altitude_km=_d(ORBIT_KM), zenith_margin_db=_d(ZENITH_MARGIN_DB),
                minimum_elevation_deg=_d(MIN_ELEVATION_DEG), mt_grids=mt, temperature_monthly_grids=monthly,
                station_height_km=_d(HS))


_A = tuple(D(x) for x in (2, 7, 15, 33, 61, 88, 40, 12, 6, 1)) + (None,) * 10
_B = (None,) * 10 + tuple(D(x) for x in (3, 9, 25, 50, 75, 47, 20, 8, 5, 4))


def test_constelacion_con_un_satelite_es_el_caso_simple(maps):
    single = non_gso_rain_availability(elevation_distribution=elevation_distribution_from_samples(
        elevation_samples=_A), **_link(maps))
    assert non_gso_constellation_rain_availability(satellite_samples=(_A,), **_link(maps)) == single
    # duplicar el satélite, o añadir uno siempre por debajo, no cambia nada
    lower = tuple(None if v is None else v / 2 for v in _A)
    assert non_gso_constellation_rain_availability(satellite_samples=(_A, _A, lower), **_link(maps)) == single


def test_constelacion_complementaria_suma_tiempos(maps):
    """A visible en la primera mitad y B en la segunda: el excedido es la suma de los dos casos simples."""
    both = non_gso_constellation_rain_availability(satellite_samples=(_A, _B), **_link(maps))
    only_a = non_gso_constellation_rain_availability(satellite_samples=(_A,), **_link(maps))
    only_b = non_gso_constellation_rain_availability(satellite_samples=(_B,), **_link(maps))
    from academic_core.domain.circuits.math import make_context
    ctx = make_context()
    total = ctx.add(only_a.exceedance_percent, only_b.exceedance_percent)
    assert abs(ctx.subtract(both.exceedance_percent, total)) <= D("1E-45")
    assert both.exceedance_percent > max(only_a.exceedance_percent, only_b.exceedance_percent)
