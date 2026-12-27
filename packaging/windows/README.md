# SPDX-License-Identifier: MIT
# Windows product packaging

Builds `AcademicCore.exe` (PyInstaller onedir) + `AcademicCore-1.0.0-Setup.exe`
(NSIS) from the certified codebase. No code changes required to rebuild.

## Prerrequisitos

- Python 3.12+ con `pip install -r requirements-lock.txt` + `pyinstaller`.
- NSIS 3 (`winget install --exact --id NSIS.NSIS`).

## Build local

```powershell
python -m PyInstaller --noconfirm --clean packaging/windows/academicore.spec
& "C:\Program Files (x86)\NSIS\makensis.exe" packaging/windows/installer.nsi
```

Artefactos (ignorados por git, ver `.gitignore`):

```text
dist/AcademicCore/AcademicCore.exe   # onedir, ~180 MB con Qt
dist/AcademicCore-1.0.0-Setup.exe    # instalador, ~72 MB
```

**Importante:** `tests/test_d4_pipeline.py::test_no_unwanted_artifacts_in_worktree`
exige que `dist/` y `build/` no existan en el árbol. Tras extraer los
artefactos, eliminarlos:

```powershell
Remove-Item -Recurse -Force dist, build
```

## Decisiones

- **PyInstaller onedir** (no one-file): arranque más rápido, updates por
  ficheros, precedente en ADR-0001. Nuitka descartado: compila C (CI lento,
  frágil con plugins Qt).
- **NSIS 3 + MUI2**: instalador moderno sin estética antigua; registra
  desinstalación en HKLM y entrada en Start Menu.
- **Versión única**: `src/academic_core/__init__.py::__version__`
  → `pyproject.toml` → `version_info.txt` → `installer.nsi`
  (pineado por `tests/test_windows_runtime.py` y `test_product_installer.py`).
- **Datos de usuario**: `%LOCALAPPDATA%/AcademicCore` solo en bundle
  (`academic_core/runtime.py`); en dev todo sigue en `~/.academic-core`.
- **Updater automático**: fuera de alcance (limitación documentada).
  La app muestra su versión en About/Settings; el update es descargar el
  nuevo Setup y reinstalar.

## Validación (runs CI + smoke local)

- CI `release`: build exe + installer + smoke offscreen (DB verificada) +
  artifact `AcademicCore-Setup` — verde en runs `36416322476`,
  `36443350048`, `36449517250`.
- Smoke local: `.exe` vivo 20 s, `academic.db` + migraciones 001–021 en
  `%LOCALAPPDATA%/AcademicCore` aislado.
- SHA-256 del Setup reconstruido del árbol final (2026-12-27, con `PySide6.QtQuick3D` y `PySide6/qml/QtQuick3D` verificados en `dist/AcademicCore/_internal/`, 330,9 MB):
  `5352B2AF1F418317D24655531BD59AAFED619DDE3B6234D22B1512C6AD080FDC`.
  Smoke local aislado (`LOCALAPPDATA` temporal + `QT_QPA_PLATFORM=offscreen`):
  `AcademicCore.exe` vivo 12 s sin fallos y `AcademicCore\data\academic.db`
  creada (`1 048 576` bytes).
- SHA-256 histórico (build anterior):
  `359084474C65928F57CFFB963198E3BF039205E8757325D79EFCC31AE474C3F1`.
- UX 2026 (prompt 11): DPI 100/125/150/200 % medido con `QT_SCALE_FACTOR`
  (sin scroll horizontal; ver `docs/ux/INFORMATION-ARCHITECTURE-2026.md` §14.6),
  instancia única, icono como recurso, AppUserModelID.
- NOT VERIFIED (sin admin ni 2ª máquina): Start Menu, ejecución del
  uninstall, clean machine, monitor físico a 125/150/200 % y DPI mixto.

## Fase 2: QtWebEngine y KaTeX (añadido 2026-11-18, NO VERIFICADO en Windows)

`academicore.spec` incluye ahora `resources/katex` y `resources/latex`, y declara
`PySide6.QtWebEngineCore` y `PySide6.QtWebEngineWidgets` como `hiddenimports`
(la vista de pasos los importa de forma diferida). Nadie ha generado ni probado
todavía el `.exe` con estos cambios. Comprobación pendiente en Windows:

1. Construir con los comandos de arriba y anotar el tamaño de `dist/AcademicCore/`
   (antes: ~180 MB) y el del instalador (antes: ~72 MB).
2. Verificar que existen `dist/AcademicCore/_internal/PySide6/QtWebEngineProcess.exe`,
   `.../PySide6/resources/qtwebengine_*.pak` y
   `.../academic_core/resources/katex/katex.min.js`.
3. Abrir la vista de pasos LaTeX (cuando esté conectada a un panel) y confirmar que
   las fórmulas se tipografían sin red. Para probarla antes, desde el `.exe` no hay
   atajo: hace falta la tanda de MathLab.
4. Con `ACORE_NO_WEBENGINE=1`, confirmar que la vista cae a texto con su aviso.

Hasta tener ese resultado, el empaquetado con QtWebEngine cuenta como **no verificado**.
