# SPDX-License-Identifier: MIT
"""UI-17: puente de Ajustes. El aspecto se guarda en este equipo; lo demás, en ``application/app_settings.py``."""

from __future__ import annotations

import platform

import PySide6
from PySide6.QtCore import Property, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QApplication, QFileDialog

from academic_core import __version__
from academic_core.application import components
from academic_core.application.app_settings import FILE_TYPES, HITS, SETTINGS, SIZES_MB, AppSettings, read_file
from academic_core.application.disk_space import Spare, said
from academic_core.application.forms import FormError
from academic_core.application.restore import Found
from academic_core.domain import reports as R

from . import qml_base, state_store, textos_digital, theme
from .qml_subjects import DataBridge

MODES = ("system", "light", "dark")
JSON_FILTER = "JSON (*.json)"
_LISTS = {"template": "\n", "partners": ",", "gaps": ",", "practice_gaps": ","}


class _Memory(dict):
    """Sin base de datos: los valores de fábrica."""

    def setting(self, key: str, default=None):
        return self.get(key, default)

    def set_setting(self, key: str, value: str) -> None:
        self[key] = value


def look() -> dict:
    mode, contrast, vision = theme.ajustes_guardados()
    return {"mode": mode if mode in MODES else "system", "contrast": contrast == "high", "vision": vision == "daltonismo",
            "density": theme.saved_density(), "motion": theme.saved_motion()}


def save_look(values: dict) -> None:
    """Lo que falte o no valga se queda como está."""
    if values.get("mode") in MODES:
        theme.save_mode(values["mode"])
    if isinstance(values.get("contrast"), bool):
        theme.save_contrast("high" if values["contrast"] else "normal")
    if isinstance(values.get("vision"), bool):
        theme.save_vision("daltonismo" if values["vision"] else "normal")
    if values.get("density") in theme.DENSITIES:
        theme.save_density(values["density"])
    if isinstance(values.get("motion"), bool):
        theme.save_motion(values["motion"])


class SettingsBridge(DataBridge):
    changed = Signal()
    archiveReady = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self.store = AppSettings(self.core.personal if self.core is not None else _Memory())
        self._errors: dict[str, str] = {}
        self._parts: list[dict] = []
        self._spare: Spare | None = None
        self._archive: Found | None = None
        self._trouble = ("", "")                            # en qué fila de «Datos» y qué ha pasado
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._system_changed)

    def refresh(self) -> None:
        self.changed.emit()

    @Slot()
    def load(self) -> None:
        self._errors = {}
        self.changed.emit()
        if self.core is not None and not self._parts:
            self._trouble = ("", "")
            self.run(self._found, components.found, self.core)

    def _found(self, parts: list[dict]) -> None:
        self._parts = parts
        self.changed.emit()

    # -- aspecto -----------------------------------------------------------------------------------
    @Property("QVariantMap", notify=changed)
    def look(self) -> dict:
        now = look()
        return {**now, "modeIndex": MODES.index(now["mode"]), "swatches": list(qml_base.tokens().series)}

    def _apply(self) -> None:
        qml_base.apply_saved()
        qapp = QApplication.instance()
        if isinstance(qapp, QApplication) and qapp.styleSheet():  # la app de widgets, si está abierta
            theme.apply_saved_theme(qapp)
        self.changed.emit()

    @Slot()
    def _system_changed(self) -> None:
        if look()["mode"] == "system":
            self._apply()

    @Slot(int)
    def setMode(self, index: int) -> None:
        save_look({"mode": MODES[index]})
        self._apply()

    @Slot(str, bool)
    def setLook(self, name: str, on: bool) -> None:
        save_look({"density": "compact" if on else "normal"} if name == "density" else {name: on})
        self._apply()

    @Property("QVariantList", constant=True)
    def languages(self) -> list[dict]:
        """De «Lógica digital», la única página traducida."""
        return [{"id": k, "name": v} for k, v in textos_digital.NOMBRES_IDIOMA.items()
                if k in textos_digital.TEXTOS and not textos_digital.faltan(k)]

    @Property(str, notify=changed)
    def digitalLanguage(self) -> str:
        return textos_digital.idioma_guardado() or "es"

    @Slot(str)
    def setDigitalLanguage(self, code: str) -> None:
        textos_digital.guardar_idioma(code)
        self.changed.emit()

    # -- lo demás ------------------------------------------------------------------------------------
    @Property("QVariantMap", notify=changed)
    def values(self) -> dict:
        v = {name: self.store.get(name) for name in SETTINGS}
        design = self._designs().get(v["design"]) or R.DESIGNS["lliurament"]
        v["design"], v["lang"] = design.id, v["lang"] or design.lang
        v["count"] = len(v["template"])
        return {**v, **{k: "\n".join(v[k]) if sep == "\n" else ", ".join(map(str, v[k])) for k, sep in _LISTS.items()}}

    @Property("QVariantMap", notify=changed)
    def errors(self) -> dict:
        return dict(self._errors)

    def _set(self, name: str, value) -> None:
        self._errors.pop(name, None)
        try:
            self.store.set(name, value)
        except FormError as exc:
            text = str(exc).partition(": ")[2]  # el nombre ya está al lado
            self._errors[name] = text[:1].upper() + text[1:]
        except Exception as exc:  # frontera con la interfaz
            self._show(exc)
            self._errors[name] = f"{self.errorMessage} {self.errorAction}".strip()
        self.changed.emit()

    @Slot(str, str)
    def setText(self, name: str, text: str) -> None:
        self._set(name, text.split(_LISTS[name]) if name in _LISTS else text)

    @Slot(str, bool)
    def setFlag(self, name: str, on: bool) -> None:
        self._set(name, on)
        if name == "recents" and not on:
            state_store.clear_search_recents()

    @Slot(str, int)
    def setNumber(self, name: str, value: int) -> None:
        self._set(name, value)

    @Slot(str)
    def setDesign(self, design_id: str) -> None:
        """Con su idioma, que luego se puede cambiar."""
        self._set("design", design_id)
        self._set("lang", "")

    @Slot(str)
    def toggleType(self, kind: str) -> None:
        now = self.store.get("types")
        self._set("types", [k for k in FILE_TYPES if (k in now) != (k == kind)])

    def _designs(self) -> dict[str, R.Design]:
        return self.core.reports.designs() if self.core is not None else R.DESIGNS

    @Property("QVariantList", notify=changed)
    def designs(self) -> list[dict]:
        return [{"id": d.id, "name": d.name} for d in self._designs().values()]

    @Property("QVariantList", constant=True)
    def langs(self) -> list[dict]:
        return [{"id": k, "name": {"ca": "Català", "es": "Castellano"}[k]} for k in R.LANGS]

    @Property("QVariantList", notify=changed)
    def sizes(self) -> list[dict]:
        return [{"id": n, "name": f"{n} MB"} for n in sorted({*SIZES_MB, self.store.get("max_mb")})]

    @Property("QVariantList", constant=True)
    def hits(self) -> list[str]:
        return [str(n) for n in HITS]

    @Property("QVariantList", notify=changed)
    def types(self) -> list[dict]:
        now = self.store.get("types")
        return [{"id": k, "name": name, "on": k in now} for k, name in FILE_TYPES.items()]

    @Slot()
    def reset(self) -> None:
        def work() -> None:
            self.store.reset()
            state_store.clear_search_recents()
            save_look({"mode": "system", "contrast": False, "vision": False, "density": "normal", "motion": True})
            textos_digital.guardar_idioma("es")
        self._errors = {}
        if self._try(work, "Ajustes de fábrica"):
            self._apply()

    @Property(bool, notify=changed)
    def hasRecents(self) -> bool:
        return bool(state_store.search_recents())

    @Slot()
    def clearRecents(self) -> None:
        self._try(state_store.clear_search_recents, "Recientes borradas")

    # -- datos -------------------------------------------------------------------------------------------
    @Property(str, constant=True)
    def folder(self) -> str:
        return str(self.core.settings.storage.location) if self.core is not None else ""

    @Slot()
    def openFolder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.folder))

    @staticmethod
    def _write(path: str, data: bytes) -> None:
        from academic_core.application.circuits_archivos import escribe_fichero
        escribe_fichero(path, data, sobrescribir=True)  # el diálogo ya lo preguntó

    @Slot()
    def exportSettings(self) -> None:
        path, _filter = QFileDialog.getSaveFileName(None, "Exportar ajustes", "ajustes_academiccore.json", JSON_FILTER)
        if path:
            self._try(lambda: self._write(path, self.store.export(look()).encode()), "Ajustes exportados")

    @Slot()
    def importSettings(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Importar ajustes", "", JSON_FILTER)
        if not path:
            return
        bad: list[str] = []

        def work() -> None:
            values, wrong = self.store.load(read_file(path))
            save_look(values)
            bad.extend(wrong)
        self._errors = {}
        if self._try(work):
            self._apply()
            self.said.emit("Ajustes importados" + (f". No valían y se quedan como estaban: {', '.join(bad)}" if bad else ""))

    def _data_job(self, row: str, done, fn, *args) -> None:
        """Sin el tope de 60 s, y si falla se dice en su fila: el aviso de arriba queda fuera de la vista."""
        self.clearFormError()
        self._trouble = (row, "")
        self.run_long(done, fn, *args)
        self.changed.emit()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._trouble[0]:
            self._trouble = (self._trouble[0], str(exc) if isinstance(exc, FormError) else f"{self.errorMessage} {self.errorAction}".strip())
            self.clearError()
            self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def dataErrors(self) -> dict:
        row, text = self._trouble
        return {"backup": "", "spare": ""} | ({row: text} if row else {})

    @Slot()
    def backup(self) -> None:
        path, _filter = QFileDialog.getSaveFileName(None, "Copia de seguridad", f"academiccore_{self.today().isoformat()}.zip",
                                                    "Copia de AcademicCore (*.zip)")
        if path:
            self._data_job("backup", self._backed_up, self._backup, path)

    def _backup(self, path: str) -> str:
        done = self.core.backup.export_zip(path, self.core.blobs.root)
        return f"Copia guardada y comprobada: {done.blobs} archivo{'' if done.blobs == 1 else 's'}"

    def _backed_up(self, text: str) -> None:
        self.said.emit(text)

    # -- recuperar una copia
    @Property("QVariantMap", notify=changed)
    def restore(self) -> dict:
        if self.core is None:
            return {"pending": False, "text": "", "ask": "", "before": []}
        pending, f = self.core.restore.pending, self._archive
        count = lambda n, one, many: f"{n} {one if n == 1 else many}"  # noqa: E731
        return {"pending": pending, "before": [] if pending else self.core.restore.before(),
                "text": "Preparado: el cambio se hace al volver a abrir AcademicCore" if pending else "Todo en un archivo .zip, y se comprueba al terminar",
                "ask": f"Copia del {f.made[8:]}/{f.made[5:7]}/{f.made[:4]}: {count(f.subjects, 'asignatura', 'asignaturas')}, {count(f.projects, 'proyecto', 'proyectos')} y {count(f.files, 'archivo', 'archivos')}. "
                       "Sustituirá a todo lo de ahora al volver a abrir la app. Lo de ahora se guarda aparte y podrás volver." if f else ""}

    @Slot()
    def openBackup(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Recuperar una copia", "", "Copia de AcademicCore (*.zip)")
        if path:
            self._data_job("backup", self._opened, self.core.restore.prepare, path)

    def _opened(self, found: Found) -> None:
        self._archive = found
        self.changed.emit()
        self.archiveReady.emit()

    @Slot()
    def confirmRestore(self) -> None:
        self._try(self.core.restore.confirm)
        self._archive = None
        self.changed.emit()

    @Slot(str)
    def goBack(self, name: str) -> None:
        self._try(lambda: self.core.restore.back(name))
        self.changed.emit()

    @Slot()
    def cancelRestore(self) -> None:
        """También si se dice que no en el diálogo."""
        self._archive = None
        self._try(self.core.restore.cancel)
        self.changed.emit()

    @Slot()
    def closeApp(self) -> None:
        QApplication.closeAllWindows()

    # -- lo que ocupa y no usa nada
    @Property("QVariantMap", notify=changed)
    def spare(self) -> dict:
        s = self._spare
        if s is None:
            return {"text": "Al quitar un archivo, su contenido se queda en la carpeta por si lo usa otra cosa", "ask": "", "any": False}
        many = f"{len(s.items)} archivo{'' if len(s.items) == 1 else 's'}, {said(s.size)}"
        return {"any": bool(s.items), "text": f"Ya no usa nada: {many}" if s.items else f"No sobra nada. En uso: {s.kept} archivo{'' if s.kept == 1 else 's'}, {said(s.used)}",
                "ask": f"Son {many}, de archivos que quitaste. No se pueden recuperar."}

    @Slot()
    def lookForSpare(self) -> None:
        self._data_job("spare", self._spared, self.core.disk.spare)

    def _spared(self, found: Spare) -> None:
        self._spare = found
        self.changed.emit()

    @Slot()
    def freeSpare(self) -> None:
        if self._spare is not None and self._spare.items:
            self._data_job("spare", self._freed, self.core.disk.free, self._spare)

    def _freed(self, gone: Spare) -> None:
        left = len(self._spare.items) - len(gone.items) if self._spare else 0
        self._spare = None
        self.changed.emit()
        self.said.emit(f"Liberados {said(gone.size)}" + (f". {left} se quedan: se están usando" if left else ""))

    @Slot()
    def exportSubjects(self) -> None:
        path, _filter = QFileDialog.getSaveFileName(None, "Exportar asignaturas", "asignaturas.json", JSON_FILTER)
        if path:
            self._try(lambda: self.core.io.export_file(path), "Asignaturas exportadas")

    @Slot()
    def importSubjects(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Importar asignaturas", "", JSON_FILTER)
        if not path:
            return
        report: dict = {}
        if self._try(lambda: report.update(self.core.io.import_file(path))):
            count, wrong = sum(report["imported"].values()), report["errors"]
            if wrong:
                self._fail(f"{len(wrong)} no se han podido importar. " + " · ".join(map(str, wrong[:3])))
            self.said.emit(f"{count} elemento{'' if count == 1 else 's'} importado{'' if count == 1 else 's'}")

    # -- componentes y acerca de ---------------------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def components(self) -> list[dict]:
        return self._parts

    @Property(str, constant=True)
    def version(self) -> str:
        return __version__

    @Property(str, notify=changed)
    def diagnosis(self) -> str:
        now = look()
        rows = [("Versión", __version__), ("Python", platform.python_version()), ("PySide6", PySide6.__version__),
                ("Sistema", platform.platform()), ("Datos", self.folder or "—"),
                ("Tema", {"system": "el del sistema", "light": "claro", "dark": "oscuro"}[now["mode"]]
                 + (" · alto contraste" if now["contrast"] else "")),
                ("Series", "aptas para daltonismo" if now["vision"] else "estándar")]
        return "\n".join(f"{name:<9}{value}" for name, value in rows)
