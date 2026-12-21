"""CI-R: tras el renombrado no queda ninguna referencia a ``domain.engineering``."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATRON = re.compile(r"domain[./\\]engineering")
# Descripciones del propio renombrado (histórico), no rutas vivas.
# `f8q_intacto.py` lee la ruta antigua dentro del commit certificado 0cf3554 (objeto de git, no ruta viva),
# y `f8q_manifiesto.json` (DL-13) guarda esas mismas rutas del commit certificado con su SHA-256.
EXCEPCIONES = {"CHANGELOG.md", "docs/labs/CIRCUITS_LAB.md", "tests/test_circuits_ci_r_sin_referencias.py",
               "tests/f8q_intacto.py", "tests/f8q_manifiesto.json"}


def _ficheros():
    for base in ("src", "tests", "docs"):
        for p in (ROOT / base).rglob("*"):
            if p.is_file() and p.suffix in {".py", ".md", ".json", ".txt", ".toml"}:
                if p.relative_to(ROOT).as_posix() not in EXCEPCIONES:
                    yield p


def test_sin_referencias_a_domain_engineering():
    restos = [p.relative_to(ROOT).as_posix() for p in _ficheros()
              if PATRON.search(p.read_text(encoding="utf-8", errors="ignore"))]
    assert restos == []


def test_el_paquete_antiguo_no_existe_y_no_hay_shim():
    assert not (ROOT / "src/academic_core/domain/engineering").exists()
    assert (ROOT / "src/academic_core/domain/circuits/__init__.py").exists()
