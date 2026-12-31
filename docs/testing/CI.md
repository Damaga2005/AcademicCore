# CI / Pipeline D4

> **La rama `ui/qml-base` no tiene CI propia.** Los flujos saltan con cambios en `main`, con una PR hacia `main` o a mano; hasta 2026-12-23 no se han ejecutado para esa rama. Ver [`ESTADO_APP_QML.md`](../ux/ESTADO_APP_QML.md), § 1 y § 4.

> **Pipeline canónico:** `.github/workflows/ci.yml` (único workflow; no fragmentar).

## Qué ejecuta

```text
checkout -> setup Python (cache pip lock + oracles) -> pip install -r requirements-lock.txt -r requirements-test-oracles.txt
  -> pip install -e . --no-deps -> python -m compileall -q src
  -> python tools/pytest_shard.py --mode all (6 shards) -> pytest -m "not external and not slow and not perf" "@shard.txt" -n 2 --dist worksteal -q --tb=short
  -> (en Linux py 3.13, shard 1) pytest -m "perf and not external and not slow" -n 0 -q --tb=short
  -> (job slow, aparte, 4 shards balanceados por peso) pytest -m "slow and not external" @shard_slow.txt -n auto --dist worksteal -q
  -> (job package, solo si test está verde) pip install build
  -> python -m build -> verifica sdist+wheel -> sube dist/
  -> (job release, windows-2025 py 3.12, solo si test está verde) PyInstaller + Inno Setup + smoke test -> sube Setup.exe
```

- Matriz `test`: `windows-2025 × ubuntu-24.04` × Python `3.12, 3.13` × `shard: [1, 2, 3, 4, 5, 6]`
  (imágenes pineadas, no etiquetas flotantes: `ubuntu-latest` migraría a
  Ubuntu 26 y rompería la reproducibilidad). `SignalsLab certification gate`
  corre en `shard == 1` de cada combinación OS/Python.
- Paso `Qt system libs (ubuntu only)`: `libegl1 libgl1 libxkbcommon0
  libdbus-1-3 libfontconfig1` vía `apt-get install -y --no-install-recommends` — PySide6 necesita esas librerías
  del sistema en Linux (sin ellas, `pytest-qt` falla en colección con
  `INTERNALERROR`, exit 3). Solo Linux; Windows trae sus DLLs.
  El rango soportado es `>=3.11,<3.15` (`pyproject.toml`, badge README
  3.11–3.14); CI muestrea 3.12/3.13 y el resto sigue siendo instalable.
  D5 podrá ampliar la matriz.
- `fail-fast: false` en `test` (`timeout-minutes: 80`; `fail-fast: true` y `120` min en `slow`),
  `concurrency` con cancelación en PRs (nunca en `main`), `permissions: contents: read`,
  sin secretos.
- Última corrida completa verificada en verde: run `53019551916` (2026-12-31, PR #346 commit `17aae41a`, fusionado a `main` en `cc15be9f`): **30/30 checks en verde** (`24` shards `test` + `4` shards `slow` + `package` + `release`; `external` excluido según `STRATEGY.md`).
- Exclusión del gate: `-m "not external"` (runtimes vivos como Stirling/Java
  nunca bloquean el gate; ver `docs/testing/STRATEGY.md`). Sin `|| true`,
  sin `continue-on-error`, sin `--deselect`, sin `exit 0`.
- **Job `slow` aparte (desde el 2026-12-01, decisión del usuario; particionado en 4 shards desde 2026-12-30).** Las
  pruebas `slow` (decoradas o listadas en `tests/lentos_medidos.txt`) suman
  ~2 h en serie y una sola llegaba a ~1 h: con ellas el job `test` no cabía
  en 60 min. Salen del job `test` y las ejecuta el job `slow` (ubuntu,
  Python 3.13, 4 shards balanceados con `tools/pytest_shard.py --mode slow`, `timeout-minutes: 120`) con su propio resultado; no se
  descartan. `tests/test_d4_pipeline.py::test_slow_tests_are_split_not_dropped`
  exige que existan los dos `-m` y `tests/test_pytest_shard.py` verifica que la unión de shards es completa y disjunta. Un job `test` verde **no** dice nada de las
  `slow`: hay que mirar también el job `slow`.

## Cuándo se ejecuta

`push` a `main` y `pull_request` hacia `main`. `main` es la única línea
canónica. Este repo no configura branch protection desde aquí; la
comprobación exigible antes de consolidar es el job `test` en verde.

## Reproducir localmente

```powershell
pip install -r requirements-lock.txt
pip install -e . --no-deps
python -m compileall -q src
$env:QT_QPA_PLATFORM='offscreen'; $env:PYTHONPATH='src'
python -m pytest -m "not external" -q
python -m build  # en venv limpio con `pip install build`
```

Bucle rápido (estrategia del proyecto): `pytest -m "not migration"`.

Sin GitHub Actions (por ejemplo en una sesión en la nube, Linux):
`tools/ci_local.sh gate 3.13 3.12` reproduce el job `test` de ubuntu y
`tools/ci_local.sh slow 3.13` el job `slow` (crea los venvs en `.ci-venvs/`,
reparte con `pytest-xdist` salvo `CI_PROCESOS=1`, ejecuta las `perf` después y en serie
porque miden tiempos, y deja log y JUnit). No
reproduce los jobs de Windows ni el `release`: un resultado local de Linux no
es evidencia para Windows.

Comprobación ligera antes de subir (también en Windows): `python tools/pruebas_afectadas.py`
ejecuta `compileall` y solo los tests que nombran directamente lo cambiado respecto a
`origin/main`, sin `slow` ni `external`; avisa del código que ningún test nombra. Para que
se ejecute en cada `git push` a `main`: `git config core.hooksPath tools/hooks` (saltarlo:
`git push --no-verify`). No ve las dependencias indirectas: no sustituye a la CI.

## Qué significa un fallo

- `AssertionError` / `ImportError` / fallo de test o de build → fallo de
  código: CI rojo, corregir antes de consolidar.
- `tests/conftest.py` contiene la ÚNICA tabla de excepciones ambientales
  (§14: explícitas, mínimas, auditadas; fijada por
  `test_env_exceptions_are_explicit_and_minimal`):
  1. `test_html_corpus` en linux → `xfail(strict=True)`: el golden
     `html_cp1252` pinea la recuperación HTML de lxml y el wheel
     manylinux difiere del wheel Windows con el mismo lock (win py3.12
     y py3.14 reproducen el golden; ubuntu da otro digest). Preexistente
     (CHANGELOG F4.1). Si algún día coinciden, XPASS vuelve rojo.
  2. `test_document_symlink_escape_refused` → `skip` solo si el SO niega
     crear symlinks (`WinError 1314` sin modo desarrollador). Se prueba
     la capacidad real; donde existe, el test corre.

## Artefactos

`dist/*.tar.gz` + `dist/*.whl` como artefacto `academic-core-dist` del job
`package`. Los tests usan `tmp_path`; no contaminan el árbol (ver
`test_no_unwanted_artifacts_in_worktree`).

## Fuera de D4 (corresponde a D5+)

Consolidación de la suite global, cobertura, ampliación de matriz,
lint/type-check dedicados, branch protection, publicación de artefactos.
