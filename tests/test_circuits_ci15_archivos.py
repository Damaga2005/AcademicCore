# SPDX-License-Identifier: MIT
"""CI-15 §18.2/§18.3/§19.1: `circuits/1`, `circuits-project/1`, versionado de formato,
determinismo, límites y nombres de fichero.

Oráculos independientes: el contenido importado se lee por SQL directo (no por el servicio
que lo escribió); la ida y vuelta entre **dos bases distintas** reproduce los mismos bytes;
el digest declarado se recalcula aparte; el S21 de un circuito real se contrasta con la
fórmula de la cascada ABCD escrita en NumPy; los contraejemplos (alterar un carácter,
truncar, campos de más, límites) deben rechazarse.

Límites: sin ficheros antiguos reales (solo existe el `schema` 1: la migración se prueba con
registros sintéticos); la configuración regional `es_ES` no está instalada en el entorno de
prueba (solo `C`/`C.utf8`): se comprueba que lo escrito no usa coma decimal, no que bajo
otra configuración regional salga igual.
"""

from __future__ import annotations

import copy
import json
import os
import sqlite3

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import formato as F
from academic_core.domain.circuits.circuits import proyecto_bundle as PB
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis
from academic_core.domain.circuits.units import parse_quantity as q


def _core(tmp_path, tag):
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / tag)
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    app = AcademicApp(Settings.load())
    app.settings.ensure_dirs()
    return app


@pytest.fixture()
def svc(tmp_path):
    s = _core(tmp_path, "a").engineering
    s.create_project("P", "subject:cce", "topic:cce:t02", "descripción ñ")
    return s


def _div(r2="2 kohm", nombre="div") -> Circuit:
    c = Circuit(nombre)
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0, "rot": 90}))
    c.add(Component("R2", "R", q(r2), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0, "mirror": "h"}))
    return c


def _sql(svc, consulta, *args):
    cx = sqlite3.connect(svc.repo.db.path)
    try:
        return cx.execute(consulta, args).fetchall()
    finally:
        cx.close()


def _proyecto_completo(svc):
    from academic_core.domain.circuits.circuits import bloques as B
    hoja = B.SubSheet("h", (("in", "l"), ("out", "r")), _div("1 kohm", "h"), "interno")
    svc.save_circuit("P", _div(), notes="mi nota", bloques=B.biblioteca_a_json({"h": hoja}))
    svc.snapshot_circuit("P", "div", "v1")
    svc.save_circuit("P", _div("9 kohm"))
    svc.snapshot_circuit("P", "div", "v2")
    svc.save_circuit("P", _div("3 kohm", "otro"))
    svc.repo.save_project_bloques("P", B.biblioteca_a_json({"h": hoja}))
    svc.guarda_resultado("P", "div", Analisis("OP"))
    cx = svc.repo.db.connect()
    cx.execute("INSERT INTO calculations VALUES ('dc1','P','div','n','e','{}','1','V','x','t')")
    cx.commit(); cx.close()


# --------------------------------------------------------------------------------------
# formato.py
# --------------------------------------------------------------------------------------
def test_json_canonico_no_depende_del_orden_y_es_ascii():
    a = {"b": 1, "a": [3, 2, {"y": 1, "x": "ñ"}]}
    b = {"a": [3, 2, {"x": "ñ", "y": 1}], "b": 1}
    assert F.json_canonico(a) == F.json_canonico(b) and F.json_canonico(a).isascii()
    assert F.digest_de(a) == F.digest_de(b) and F.digest_de(a) != F.digest_de({**a, "b": 2})
    with pytest.raises(ValueError):
        F.json_canonico({"x": float("nan")})


@pytest.mark.parametrize("texto,fragmento", [
    ("{'a':1}", "roto"), ("[1,2]", "objeto"), ("3", "objeto"), ("", "roto"),
    ('{"a": NaN}', "no finitos"), ('{"a": Infinity}', "no finitos"),
    ('{"a": -Infinity}', "no finitos"),
    ("[" * 100000, "anidado"), ('{"a":' * 80 + "1" + "}" * 80, "anidado"),
], ids=lambda v: v if len(v) < 40 else f"{v[:20]}…({len(v)})")  # ids largos rompen PYTEST_CURRENT_TEST en Windows
def test_lee_json_limitado_rechaza(texto, fragmento):
    with pytest.raises(EntradaInvalida, match=fragmento):
        F.lee_json_limitado(texto)


def test_lee_json_limitado_tamano_bytes_y_codificacion():
    with pytest.raises(EntradaInvalida, match="supera"):
        F.lee_json_limitado('{"a":"' + "x" * 100 + '"}', max_bytes=50)
    with pytest.raises(EntradaInvalida, match="supera"):
        F.lee_json_limitado(b'{"a":"' + b"x" * 100 + b'"}', max_bytes=50)
    with pytest.raises(EntradaInvalida, match="UTF-8"):
        F.lee_json_limitado(b'{"a":"\xff\xfe"}')
    with pytest.raises(EntradaInvalida, match="texto"):
        F.lee_json_limitado(123)
    assert F.lee_json_limitado(b'\xef\xbb\xbf{"a":1}\r\n') == {"a": 1}
    assert F.lee_json_limitado('\ufeff{"a":"x\\ny"}') == {"a": "x\ny"}


@pytest.mark.parametrize("schema", [0, -1, True, False, "1", None, 1.0, [1], 99999])
def test_migra_rechaza_schemas_que_no_son_validos_o_son_mayores(schema):
    with pytest.raises(EntradaInvalida) as e:
        F.migra({"format": "x/1", "schema": schema}, "x/1", 1)
    assert "/" not in str(e.value).replace("x/1", "")                 # sin rutas
    if schema == 99999:
        assert "actualiza" in str(e.value)


def test_migra_formato_distinto_y_sin_schema():
    with pytest.raises(EntradaInvalida, match="se esperaba"):
        F.migra({"format": "otro/1", "schema": 1}, "x/1", 1)
    with pytest.raises(EntradaInvalida):
        F.migra({"format": "x/1"}, "x/1", 1)


def test_migra_aplica_pasos_en_orden_sin_mutar_el_original():
    def m1(d):
        d["a"] = d.get("a", 0) + 1
        return d

    def m2(d):
        d["a"] = d["a"] * 10
        return d
    original = {"format": "x/1", "schema": 1, "a": 1, "l": [1]}
    copia = copy.deepcopy(original)
    r = F.migra(original, "x/1", 3, {1: m1, 2: m2})
    assert r.doc["a"] == 20 and r.doc["schema"] == 3 and r.pasos == ((1, 2), (2, 3))
    assert r.migrado and r.schema_original == 1
    assert original == copia                                            # la copia previa: intacto
    r2 = F.migra({"format": "x/1", "schema": 2, "a": 5}, "x/1", 3, {1: m1, 2: m2})
    assert r2.doc["a"] == 50 and r2.pasos == ((2, 3),)
    r3 = F.migra({"format": "x/1", "schema": 3}, "x/1", 3, {})
    assert not r3.migrado


def test_migra_falla_si_falta_un_paso_o_devuelve_basura():
    with pytest.raises(EntradaInvalida, match="no hay migración"):
        F.migra({"format": "x/1", "schema": 1}, "x/1", 3, {1: lambda d: d})
    with pytest.raises(EntradaInvalida, match="objeto"):
        F.migra({"format": "x/1", "schema": 1}, "x/1", 2, {1: lambda d: None})


@pytest.mark.parametrize("hostil,esperado_sin", [
    ("../../etc/passwd", "/"), ("C:\\Windows\\system32", "\\"), ("a/b\\c", "/"),
    ("con", ""), ("NUL.txt", ""), ("  ..  ", ""), ("a\x00b\nc", "\x00"), ("x" * 500, ""),
    ("", ""), ("   ", ""), ("tar<>:\"|?*", ""),
])
def test_nombre_fichero_seguro(hostil, esperado_sin):
    n = F.nombre_fichero_seguro(hostil, "cir")
    assert n.endswith(".cir") and len(n) <= 110
    assert "/" not in n and "\\" not in n and ".." not in n.replace(".cir", "") \
        and all(ch.isprintable() for ch in n) and not n.startswith((".", " "))
    assert n.split(".")[0].upper() not in ("CON", "NUL", "PRN", "AUX")
    if esperado_sin:
        assert esperado_sin not in n


def test_nombre_fichero_seguro_conserva_lo_inocente_y_filtra_la_extension():
    assert F.nombre_fichero_seguro("filtro RC ñ", "svg") == "filtro RC ñ.svg"
    assert F.nombre_fichero_seguro("a", "s/v g!") == "a.svg"
    assert F.nombre_fichero_seguro("", "") == "circuito"


# --------------------------------------------------------------------------------------
# circuits/1
# --------------------------------------------------------------------------------------
def test_circuits1_ida_y_vuelta_conserva_circuito_posiciones_y_notas(svc):
    svc.save_circuit("P", _div(), notes="mi nota")
    texto = svc.exportar_circuits1("P", "div")
    assert json.loads(texto)["format"] == "circuits/1" and texto.endswith("\n")
    nombre, avisos = svc.importar_circuits1("P", texto)
    assert nombre == "div (2)" and avisos == []
    a, b = svc.repo.load_circuit("P", "div"), svc.repo.load_circuit("P", "div (2)")
    def sin_rot0(md):                                # el esquema escribe `rot: 0` explícito
        return {k: v for k, v in md.items() if not (k == "rot" and v == 0)}
    assert [(c.ref, c.type, str(c.value), c.pins, sin_rot0(c.metadata)) for c in a.components] == \
        [(c.ref, c.type, str(c.value), c.pins, sin_rot0(c.metadata)) for c in b.components]
    assert {c.ref: c.metadata for c in b.components}["R1"]["rot"] == 90      # la rotación viaja
    assert svc.repo.get_circuit_row("P", "div (2)")["notes"] == "mi nota"
    # y es determinista: exportar la copia da el mismo documento (salvo el título)
    t2 = json.loads(svc.exportar_circuits1("P", "div (2)")); t1 = json.loads(texto)
    t1["meta"]["titulo"] = t2["meta"]["titulo"] = ""
    t1.pop("id", None); t2.pop("id", None)
    assert t1 == t2


def test_circuits1_conserva_la_jerarquia_de_bloques(svc):
    from academic_core.domain.circuits.circuits import bloques as B
    hoja = B.SubSheet("h", (("in", "l"), ("out", "r")), _div("1 kohm", "h"), "interno")
    svc.save_circuit("P", _div(), bloques=B.biblioteca_a_json({"h": hoja}))
    nombre, _ = svc.importar_circuits1("P", svc.exportar_circuits1("P", "div"), nombre="copia")
    cargada = svc.load_bloques("P", "copia")
    assert list(cargada) == ["h"] and cargada["h"].notas == "interno"
    assert cargada["h"].circuito.to_netlist().split("\n")[1:] == \
        hoja.circuito.to_netlist().split("\n")[1:]


def test_circuits1_acepta_crlf_y_rechaza_lo_malo(svc):
    svc.save_circuit("P", _div())
    texto = svc.exportar_circuits1("P", "div")
    assert svc.importar_circuits1("P", texto.replace("\n", "\r\n"), nombre="crlf")[0] == "crlf"
    doc = json.loads(texto)
    malos = {"schema futuro": {**doc, "schema": 2}, "formato": {**doc, "format": "otro/1"},
             "sin componentes válidos": {**doc, "componentes": [{"id": "R1"}]},
             "schema bool": {**doc, "schema": True}}
    antes = svc.repo.circuits_of("P")
    for que, d in malos.items():
        with pytest.raises(EntradaInvalida):
            svc.importar_circuits1("P", json.dumps(d))
        assert svc.repo.circuits_of("P") == antes, que                 # no queda nada a medias
    with pytest.raises(EntradaInvalida, match="supera"):
        svc.importar_circuits1("P", " " * (F.MAX_CIRCUIT_FILE_BYTES + 1))
    with pytest.raises(ValueError, match="unknown project"):
        svc.importar_circuits1("NOPE", texto)
    with pytest.raises(ValueError, match="vacío"):
        svc.importar_circuits1("P", texto, nombre="  ") if False else \
            svc.importar_circuits1("P", json.dumps({**doc, "meta": {"titulo": "\n"}}))


def test_circuits1_migra_con_un_registro_sintetico(svc):
    svc.save_circuit("P", _div())
    doc = json.loads(svc.exportar_circuits1("P", "div"))
    antiguo = copy.deepcopy(doc); antiguo["schema"] = 1
    from academic_core.domain.circuits.circuits import schematic as SC

    def sube(d):
        d["notas"] = d.get("notas", "") + "[migrado]"
        return d
    orig = SC.SCHEMA
    SC.SCHEMA = 2
    try:
        nombre, avisos = svc.importar_circuits1("P", json.dumps(antiguo), nombre="m",
                                                migraciones={1: sube})
    finally:
        SC.SCHEMA = orig
    assert avisos == ["migrado del schema 1 al 2"]
    assert "[migrado]" in svc.repo.get_circuit_row("P", "m")["notes"]


def test_circuits1_la_serializacion_es_determinista(svc):
    svc.save_circuit("P", _div())
    assert svc.exportar_circuits1("P", "div") == svc.exportar_circuits1("P", "div")
    t = svc.exportar_circuits1("P", "div")
    assert "\r" not in t and "," not in "".join(
        c["valor"] for c in json.loads(t)["componentes"] if c.get("valor"))   # nunca coma decimal


# --------------------------------------------------------------------------------------
# circuits-project/1
# --------------------------------------------------------------------------------------
def test_proyecto_ida_y_vuelta_entre_dos_bases_reproduce_los_bytes(svc, tmp_path):
    _proyecto_completo(svc)
    texto = svc.exportar_proyecto("P")
    assert svc.exportar_proyecto("P") == texto                          # determinista
    otra = _core(tmp_path, "b").engineering
    r = otra.importar_proyecto(texto)
    assert r["proyecto"] == "P" and r["circuitos"] == 2 and r["versiones"] == 2
    assert r["calculos"] == 1 and r["resultados"] == 1 and r["calculos_omitidos"] == 0
    assert otra.exportar_proyecto("P") == texto                         # byte a byte
    # lectura por SQL directo en la base nueva (otro camino que el servicio)
    assert _sql(otra, "SELECT name FROM circuits ORDER BY name") == [("div",), ("otro",)]
    assert _sql(otra, "SELECT label FROM circuit_versions ORDER BY version") == [("v1",), ("v2",)]
    assert _sql(otra, "SELECT description FROM engineering_projects") == [("descripción ñ",)]
    # y el resultado guardado se reproduce en la base nueva
    d = otra.resultados("P")[0].digest
    assert otra.verifica_resultado(d).coincide


def test_proyecto_importado_con_otro_nombre_y_sin_pisar(svc, tmp_path):
    _proyecto_completo(svc)
    texto = svc.exportar_proyecto("P")
    with pytest.raises(ValueError, match="project exists"):
        svc.importar_proyecto(texto)
    r = svc.importar_proyecto(texto, nombre="Copia")
    assert r["proyecto"] == "Copia" and r["calculos_omitidos"] == 1 and r["resultados_omitidos"] == 1
    assert svc.repo.circuits_of("Copia") == ["div", "otro"]
    # lo omitido sigue siendo del original (clave global por digest)
    assert _sql(svc, "SELECT project FROM calculations WHERE digest='dc1'") == [("P",)]
    assert svc.repo.results_of("Copia") == []
    with pytest.raises(ValueError, match="vacío"):
        svc.importar_proyecto(texto, nombre=" ")


def test_cada_caracter_alterado_se_detecta_por_la_huella(svc):
    _proyecto_completo(svc)
    texto = svc.exportar_proyecto("P")
    cuerpo = json.loads(texto)
    for k in ("project", "circuits", "calculations", "results"):
        d = copy.deepcopy(cuerpo)
        if k == "project":
            d[k]["description"] += "x"
        else:
            d[k][0][list(d[k][0])[0]] += "x"
        with pytest.raises(EntradaInvalida, match="huella"):
            PB.lee(json.dumps(d))
    for corte in (len(texto) // 2, len(texto) - 10, 10):
        with pytest.raises(EntradaInvalida):
            PB.lee(texto[:corte])                                      # truncado
    d = copy.deepcopy(cuerpo); d["digest"] = "sha256:" + "0" * 64
    with pytest.raises(EntradaInvalida, match="huella"):
        PB.lee(json.dumps(d))
    d = copy.deepcopy(cuerpo); del d["digest"]
    with pytest.raises(EntradaInvalida, match="huella"):
        PB.lee(json.dumps(d))


def _firmado(doc):
    doc = {k: v for k, v in doc.items() if k != "digest"}
    doc["digest"] = F.digest_de(doc)
    return json.dumps(doc)


def test_un_fichero_firmado_pero_incoherente_se_rechaza_igual(svc):
    """La huella no basta: el contenido se valida aunque esté bien firmado."""
    _proyecto_completo(svc)
    base = json.loads(svc.exportar_proyecto("P"))

    def mal(mutar, fragmento):
        d = copy.deepcopy(base); mutar(d)
        with pytest.raises(EntradaInvalida, match=fragmento):
            PB.lee(_firmado(d))
    mal(lambda d: d.update(extra=1), "desconocido")
    mal(lambda d: d["project"].update(name=""), "vacío")
    mal(lambda d: d["project"].update(name="a\nb"), "control")
    mal(lambda d: d["project"].update(extra="x"), "desconocido")
    mal(lambda d: d["circuits"].append(copy.deepcopy(d["circuits"][0])), "repetido")
    mal(lambda d: d["circuits"][0].update(netlist="*basura\nQ1 a b\n"), "ilegible|netlist|Q1")
    mal(lambda d: d["circuits"][0].update(bloques='[{"x":1}]'), "ilegible|netlist")
    mal(lambda d: d["circuits"][0].update(name=123), "texto")
    mal(lambda d: d["circuits"][0].pop("notes"), "distintos|texto")
    mal(lambda d: d["circuits"][0].update(versions="no"), "lista")
    mal(lambda d: d["circuits"][0]["versions"][0].update(netlist="Z9 a\n"), "ilegible|netlist")
    mal(lambda d: d["circuits"][0]["versions"][0].update(otro="x"), "desconocido")
    mal(lambda d: d.update(block_library="no es json"), "biblioteca")
    mal(lambda d: d.update(component_library="{no}"), "biblioteca|JSON")
    mal(lambda d: d.update(block_library=5), "texto")
    mal(lambda d: d["calculations"][0].update(circuit="fantasma"), "circuito que no está")
    mal(lambda d: d["results"][0].update(circuit="fantasma"), "circuito que no está")
    mal(lambda d: d["results"][0].update(payload_sha="0" * 64), "huella")
    mal(lambda d: d["results"][0].update(analisis="{no"), "huella|JSON")
    mal(lambda d: d.update(format="otro/1"), "se esperaba")
    mal(lambda d: d.update(schema=2), "más nueva")


def test_limites_de_cantidad(svc, monkeypatch):
    _proyecto_completo(svc)
    texto = svc.exportar_proyecto("P")
    monkeypatch.setattr(PB, "MAX_CIRCUITOS", 1)
    with pytest.raises(EntradaInvalida, match="circuitos"):
        PB.lee(texto)
    monkeypatch.setattr(PB, "MAX_CIRCUITOS", 2000)
    monkeypatch.setattr(PB, "MAX_VERSIONES_POR_CIRCUITO", 1)
    with pytest.raises(EntradaInvalida, match="versiones"):
        PB.lee(texto)
    monkeypatch.setattr(PB, "MAX_VERSIONES_POR_CIRCUITO", 200)
    monkeypatch.setattr(PB, "MAX_VERSIONES_TOTAL", 1)
    with pytest.raises(EntradaInvalida, match="versiones"):
        PB.lee(texto)
    monkeypatch.setattr(PB, "MAX_VERSIONES_TOTAL", 20000)
    monkeypatch.setattr(PB, "MAX_CALCULOS", 0)
    with pytest.raises(EntradaInvalida, match="cálculos"):
        PB.lee(texto)
    monkeypatch.setattr(PB, "MAX_CALCULOS", 50000)
    monkeypatch.setattr(PB, "MAX_RESULTADOS", 0)
    with pytest.raises(EntradaInvalida, match="resultados"):
        PB.lee(texto)
    monkeypatch.setattr(PB, "MAX_RESULTADOS", 20000)
    monkeypatch.setattr(PB, "MAX_TEXTO", 20)
    with pytest.raises(EntradaInvalida, match="largo"):
        PB.lee(texto)
    monkeypatch.setattr(PB, "MAX_TEXTO", 8 * 1024 * 1024)
    assert PB.lee(texto)["project"]["name"] == "P"


def test_la_importacion_es_atomica_si_algo_falla_dentro(svc, monkeypatch):
    _proyecto_completo(svc)
    texto = svc.exportar_proyecto("P")
    doc = PB.lee(texto)
    doc["circuits"].append({**doc["circuits"][0]})                      # nombre repetido a la fuerza
    with pytest.raises(sqlite3.IntegrityError):
        svc.repo.write_project_bundle("Z", doc["project"], doc["circuits"], doc["block_library"],
                                      doc["component_library"], doc["calculations"],
                                      doc["results"])
    assert svc.repo.get_project("Z") is None
    for tabla in ("circuits", "circuit_versions", "project_bloques"):
        assert _sql(svc, f"SELECT COUNT(*) FROM {tabla} WHERE project='Z'")[0][0] == 0, tabla


def test_el_proyecto_sin_nada_tambien_viaja_y_las_migraciones_sinteticas_se_aplican(svc, tmp_path):
    texto = svc.exportar_proyecto("P")
    assert PB.lee(texto)["circuits"] == []
    otra = _core(tmp_path, "c").engineering
    assert otra.importar_proyecto(texto)["circuitos"] == 0
    # migración sintética: un fichero «schema 0.5» no existe; uno de schema 1 pasa a 2
    d = json.loads(texto)
    orig = PB.SCHEMA_PROYECTO
    PB.SCHEMA_PROYECTO = 2
    try:
        mig = PB.lee(json.dumps(d), {1: lambda x: x})
    finally:
        PB.SCHEMA_PROYECTO = orig
    assert mig["schema"] == 2


def test_exportar_o_importar_algo_que_no_existe_falla(svc):
    with pytest.raises(ValueError, match="unknown project"):
        svc.exportar_proyecto("NOPE")
    with pytest.raises(ValueError, match="unknown circuit"):
        svc.exportar_circuits1("P", "NOPE")


# --------------------------------------------------------------------------------------
# Touchstone desde el servicio y contraste con una fórmula independiente
# --------------------------------------------------------------------------------------
def _pi(svc):
    c = Circuit("pi")
    c.add(Component("R1", "R", q("100 ohm"), {"1": "1", "2": "2"}))
    c.add(Component("C1", "C", q("1 nF"), {"1": "1", "2": "0"}))
    c.add(Component("C2", "C", q("1 nF"), {"1": "2", "2": "0"}))
    svc.save_circuit("P", c)


def test_touchstone_del_circuito_coincide_con_la_cascada_abcd_en_numpy(svc):
    np = pytest.importorskip("numpy")
    _pi(svc)
    txt = svc.touchstone_de_circuito("P", "pi", ("1", "0"), ("2", "0"), "1 MHz", 3, 4,
                                     unidad="MHz", formato="MA")
    red = svc.importar_touchstone(txt.encode(), "pi.s2p")
    assert red.puertos == 2 and len(red.frecuencias) >= 4
    for f, m in zip(red.frecuencias, red.matrices):
        w = 2 * np.pi * float(f)
        yc = 1j * w * 1e-9
        # cascada: C a masa · R serie · C a masa (matrices ABCD)
        shunt = np.array([[1, 0], [yc, 1]], dtype=complex)
        serie = np.array([[1, 100], [0, 1]], dtype=complex)
        A, B, C, D = (shunt @ serie @ shunt).ravel()
        z0 = 50.0
        den = A + B / z0 + C * z0 + D
        s21 = 2 / den
        s11 = (A + B / z0 - C * z0 - D) / den
        assert abs(complex(float(m[1][0].re), float(m[1][0].im)) - s21) < 1e-9
        assert abs(complex(float(m[0][0].re), float(m[0][0].im)) - s11) < 1e-9
    vista = svc.vista_de_touchstone(red)
    assert vista.estado == "UNVERIFIED" and vista.reciproca and len(vista.puntos) == len(red.frecuencias)


def test_touchstone_importar_falla_cerrado_en_bytes_malos_y_vista_de_otra_red(svc):
    from academic_core.domain.circuits.circuits import touchstone as T
    with pytest.raises(EntradaInvalida, match="supera"):
        svc.importar_touchstone(b" " * (F.MAX_CIRCUIT_FILE_BYTES + 1), "x.s2p")
    with pytest.raises(EntradaInvalida):
        svc.importar_touchstone(b"# Hz S RI R 50\n1 2\n", "x.s1p")
    r1 = svc.importar_touchstone(b"# Hz S RI R 50\n1 0.5 0\n", "x.s1p")
    with pytest.raises(EntradaInvalida, match="2 puertas"):
        svc.vista_de_touchstone(r1)
    # latin-1 (comentarios de otras herramientas) se acepta
    r = svc.importar_touchstone("! año\n# Hz S RI R 50\n1 0.5 0\n".encode("latin-1"), "x.s1p")
    assert r.puertos == 1
    assert isinstance(r, T.RedTouchstone)


def test_touchstone_no_escribe_ficheros_con_huecos(svc, monkeypatch):
    _pi(svc)
    from academic_core.domain.circuits.circuits import parametros_s as PS
    real = PS.parametros_s

    def con_hueco(*a, **k):
        r = real(*a, **k)
        from dataclasses import replace
        return replace(r, puntos_fallidos=((r.puntos[0].frecuencia, "singular"),))
    monkeypatch.setattr(PS, "parametros_s", con_hueco)
    with pytest.raises(EntradaInvalida, match="huecos"):
        svc.touchstone_de_circuito("P", "pi", ("1", "0"), ("2", "0"), "1 MHz", 3, 3)


# --------------------------------------------------------------------------------------
# Regresión: `SchematicDoc.from_json` con campos que faltan o de otro tipo (antes: KeyError)
# --------------------------------------------------------------------------------------
@pytest.mark.parametrize("mutar", [
    lambda d: d["componentes"].__setitem__(0, {"id": "R1"}),                # falta «nodos»
    lambda d: d["componentes"].__setitem__(0, {"nodos": ["a", "b"]}),       # falta «id»
    lambda d: d["componentes"].__setitem__(0, "R1"),                        # no es un objeto
    lambda d: d["componentes"].__setitem__(0, {"id": "R1", "nodos": 5}),    # nodos no iterable
    lambda d: d.update(componentes=5),
    lambda d: d.update(meta=[1]),
    lambda d: d.update(bloques=5),
    lambda d: d.update(params=[1, 2]),
])
def test_esquema_mal_formado_se_rechaza_con_entrada_invalida(mutar):
    from academic_core.domain.circuits.circuits.schematic import SchematicDoc
    base = SchematicDoc.from_circuit(_div(), "d")
    doc = json.loads(base.to_json())
    mutar(doc)
    with pytest.raises(EntradaInvalida) as e:
        SchematicDoc.from_json(json.dumps(doc))
    assert "Traceback" not in str(e.value) and "/home" not in str(e.value)


def test_cada_campo_de_texto_tiene_su_tope(svc, monkeypatch):
    svc.save_circuit("P", _div())
    texto = svc.exportar_proyecto("P")
    monkeypatch.setattr(PB, "MAX_TEXTO", 50)
    with pytest.raises(EntradaInvalida, match="largo"):
        PB.lee(texto)                                    # la netlist del circuito supera 50
    monkeypatch.setattr(PB, "MAX_TEXTO", 8 * 1024 * 1024)
    svc.snapshot_circuit("P", "div", "v")
    d = json.loads(svc.exportar_proyecto("P"))
    d["circuits"][0]["versions"][0]["label"] = "x" * 100
    monkeypatch.setattr(PB, "MAX_TEXTO", 60)
    with pytest.raises(EntradaInvalida, match="largo"):
        PB.lee(_firmado(d))


def test_construye_ordena_circuitos_y_resultados_aunque_lleguen_desordenados(svc):
    svc.save_circuit("P", _div()); svc.save_circuit("P", _div("3 kohm", "otro"))
    p = svc.repo.get_project("P")
    filas = [{**svc.repo.get_circuit_row("P", n), "versions": []} for n in ("otro", "div")]
    a = PB.construye({"name": "P"}, filas, "[]", "", [], [])
    b = PB.construye({"name": "P"}, list(reversed(filas)), "[]", "", [], [])
    assert a == b and [c["name"] for c in json.loads(a)["circuits"]] == ["div", "otro"]
    assert p is not None


def test_el_repositorio_tambien_se_niega_a_pisar_un_proyecto(svc):
    _proyecto_completo(svc)
    doc = PB.lee(svc.exportar_proyecto("P"))
    with pytest.raises(Exception, match="project exists"):
        svc.repo.write_project_bundle("P", doc["project"], doc["circuits"], doc["block_library"],
                                      doc["component_library"], doc["calculations"],
                                      doc["results"])
    assert len(svc.repo.circuits_of("P")) == 2            # no se tocó el existente
