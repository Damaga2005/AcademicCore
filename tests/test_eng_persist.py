"""Engineering persistence: projects/circuits/calculations save/reopen/migrate."""
from academic_core.application import AcademicApp
from academic_core.config import Settings
from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.units import parse_quantity as Q
from academic_core.infrastructure import IntegrityError
import pytest


def _app(tmp_path):
    import os
    os.environ["ACORE_DATA_DIR"] = str(tmp_path / "data")
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    return core


def _divider():
    c = Circuit("divisor")
    c.add(Component("V1", "V", Q("5 V"), {"+": "IN", "-": "0"}))
    c.add(Component("R1", "R", Q("10 kohm"), {"1": "IN", "2": "OUT"}))
    c.add(Component("R2", "R", Q("10 kohm"), {"1": "OUT", "2": "0"}))
    return c


def test_project_circuit_roundtrip_and_reopen(tmp_path):
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    assert core.engineering.save_circuit("lab1", _divider()) == []
    assert core.engineering.netlist("lab1", "divisor").startswith("* divisor")
    core2 = _app(tmp_path)
    back = core2.engineering.repo.load_circuit("lab1", "divisor")
    assert back.to_netlist() == _divider().to_netlist()
    assert [p.name for p in core2.engineering.repo.list_projects()] == ["lab1"]


def test_calculation_persisted_and_reproducible(tmp_path):
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    r = core.engineering.calculate({"V": "5 V", "R": "1 kohm"}, "I = V / R",
                                    project="lab1", name="I")
    rows = core.engineering.repo.calculations_of("lab1")
    assert len(rows) == 1 and rows[0]["digest"] == r.digest
    assert rows[0]["value"] == "0.005" and rows[0]["unit"] == "A"
    assert core.engineering.repo.get_calculation(r.digest)["equation"] == "I = V / R"


def test_project_delete_guarded(tmp_path):
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    core.engineering.save_circuit("lab1", _divider())
    with pytest.raises(IntegrityError):
        core.engineering.repo.delete_project("lab1")
    core.engineering.repo.delete_circuit("lab1", "divisor")
    core.engineering.repo.delete_project("lab1")
    assert core.engineering.repo.list_projects() == []


def test_duplicate_project_rejected(tmp_path):
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    with pytest.raises(ValueError):
        core.engineering.create_project("lab1")


def test_migration_010_present(tmp_path):
    import sqlite3
    core = _app(tmp_path)
    vers = [r[0] for r in sqlite3.connect(core.db.path).execute(
        "SELECT version FROM schema_version ORDER BY version")]
    assert 10 in vers


def test_block_library_persists_and_survives_other_saves(tmp_path):
    from academic_core.domain.engineering.circuits.bloques import (
        agrupa, biblioteca_a_json,
    )
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    padre, hoja = agrupa(_divider(), {"R2"}, "etapa")
    core.engineering.save_circuit("lab1", padre,
                                  bloques=biblioteca_a_json({"etapa": hoja}))
    lib = core.engineering.load_bloques("lab1", "divisor")
    assert set(lib) == {"etapa"}
    assert lib["etapa"].circuito.to_storage() == hoja.circuito.to_storage()
    # A save that does not mention the library does not wipe it.
    core.engineering.save_circuit("lab1", padre)
    assert set(core.engineering.load_bloques("lab1", "divisor")) == {"etapa"}
    core2 = _app(tmp_path)
    assert set(core2.engineering.load_bloques("lab1", "divisor")) == {"etapa"}


def _sin_r2():
    c = Circuit("divisor")
    c.add(Component("V1", "V", Q("5 V"), {"+": "IN", "-": "0"}))
    c.add(Component("R1", "R", Q("10 kohm"), {"1": "IN", "2": "OUT"}))
    return c


def test_circuit_versions_snapshot_compare_restore(tmp_path):
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    core.engineering.save_circuit("lab1", _divider())
    v1 = core.engineering.snapshot_circuit("lab1", "divisor", "completo")
    assert v1 == 1

    core.engineering.save_circuit("lab1", _sin_r2())   # se quita R2
    filas = core.engineering.list_versions("lab1", "divisor")
    assert [f["version"] for f in filas] == [1]
    assert filas[0]["label"] == "completo" and filas[0]["componentes"] == 3
    assert core.engineering.compare_version("lab1", "divisor", 1) == ("componente quitado: R2",)

    core.engineering.restore_version("lab1", "divisor", 1)
    assert core.engineering.repo.load_circuit("lab1", "divisor").to_netlist() == \
        _divider().to_netlist()
    # Los números siguen creciendo tras restaurar (una versión es una foto, no un contador).
    assert core.engineering.snapshot_circuit("lab1", "divisor") == 2


def test_versions_are_pruned_to_the_newest(tmp_path):
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    core.engineering.save_circuit("lab1", _divider())
    for _ in range(5):
        core.engineering.snapshot_circuit("lab1", "divisor", keep=3)
    assert [f["version"] for f in core.engineering.list_versions("lab1", "divisor")] == [5, 4, 3]


def test_a_snapshot_keeps_the_block_library(tmp_path):
    from academic_core.domain.engineering.circuits.bloques import (
        agrupa, biblioteca_a_json,
    )
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    padre, hoja = agrupa(_divider(), {"R2"}, "etapa")
    core.engineering.save_circuit("lab1", padre, bloques=biblioteca_a_json({"etapa": hoja}))
    core.engineering.snapshot_circuit("lab1", "divisor", "con bloque")
    # vaciar la biblioteca y restaurar la foto la devuelve
    core.engineering.save_circuit("lab1", padre, bloques="[]")
    assert core.engineering.load_bloques("lab1", "divisor") == {}
    core.engineering.restore_version("lab1", "divisor", 1)
    assert set(core.engineering.load_bloques("lab1", "divisor")) == {"etapa"}


def test_salidas_bom_netlist_e_informe(tmp_path):
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    core.engineering.save_circuit("lab1", _divider())
    assert core.engineering.bom_csv("lab1", "divisor").splitlines()[1] == \
        "R,10,kΩ,2,R1; R2"
    net = core.engineering.netlist_jerarquico("lab1", "divisor")
    assert net.startswith("* divisor") and net.rstrip().endswith(".end")
    informe = core.engineering.informe_practica("lab1", "divisor", "md")
    assert informe.startswith("# divisor") and "## Componentes" in informe
    assert "<!DOCTYPE html>" in core.engineering.informe_practica("lab1", "divisor", "html")
    assert "\\documentclass" in core.engineering.informe_practica("lab1", "divisor", "tex")


def test_salidas_con_bloque_aplanan_y_declaran_el_subckt(tmp_path):
    from academic_core.domain.engineering.circuits.bloques import (
        agrupa, biblioteca_a_json,
    )
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    padre, hoja = agrupa(_divider(), {"R2"}, "etapa")
    core.engineering.save_circuit("lab1", padre, bloques=biblioteca_a_json({"etapa": hoja}))
    # la BOM por defecto aplana: aparece la pieza de dentro, no el bloque
    csv = core.engineering.bom_csv("lab1", "divisor")
    assert "X" not in csv and "R,10,kΩ,2,R1; R2" in csv
    # sin aplanar, el bloque es una línea `X`
    assert "X,etapa" in core.engineering.bom_csv("lab1", "divisor", aplanar=False)
    assert ".subckt etapa" in core.engineering.netlist_jerarquico("lab1", "divisor")


def test_la_biblioteca_del_proyecto_se_comparte_entre_circuitos(tmp_path):
    from academic_core.domain.engineering.circuits.bloques import (
        agrupa, biblioteca_a_json,
    )
    core = _app(tmp_path)
    core.engineering.create_project("lab1")
    padre, hoja = agrupa(_divider(), {"R2"}, "etapa")
    core.engineering.save_circuit("lab1", padre, bloques=biblioteca_a_json({"etapa": hoja}))
    # publicar el circuito deja la hoja en la biblioteca del proyecto
    assert core.engineering.compartir_bloques("lab1", "divisor") == ["etapa"]
    assert set(core.engineering.load_biblioteca("lab1")) == {"etapa"}
    # otro circuito del proyecto instancia la MISMA hoja pero no tiene copia local
    otro, _ = agrupa(_divider(), {"R2"}, "etapa")
    otro.name = "otro"
    core.engineering.save_circuit("lab1", otro, bloques="[]")
    # el proyecto la resuelve sin copiarla (fallback): el subckt sale y la BOM aplana
    assert ".subckt etapa" in core.engineering.netlist_jerarquico("lab1", "otro")
    assert "X,etapa" in core.engineering.bom_csv("lab1", "otro", aplanar=False)
    assert "X" not in core.engineering.bom_csv("lab1", "otro")
    assert set(core.engineering.load_bloques("lab1", "otro")) == set()
    # …y traer la copia a local la deja explícita en el circuito
    assert core.engineering.usar_bloques("lab1", "otro") == ["etapa"]
    assert set(core.engineering.load_bloques("lab1", "otro")) == {"etapa"}
    assert core.engineering.usar_bloques("lab1", "otro") == []       # ya la tiene
