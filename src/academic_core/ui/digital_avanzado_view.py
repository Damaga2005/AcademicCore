# SPDX-License-Identifier: MIT
"""Vista Qt dedicada para las fases avanzadas de Diseño Digital:
DL-14 (Partes A, B y C) y DL-15…DL-22.

Consume únicamente ``application.digital_avanzado`` y ``ui.textos_digital`` (ES/EN).
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_avanzado as ADV
from academic_core.ui import textos_digital as TX


def _scroll(w: QWidget) -> QScrollArea:
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setWidget(w)
    return sc


def _salida_readonly() -> QPlainTextEdit:
    out = QPlainTextEdit()
    out.setReadOnly(True)
    out.setMinimumHeight(140)
    out.setAccessibleName(TX.t("adv.out"))
    return out


class DigitalAvanzadoView(QWidget):
    """Panel multipestaña con herramientas interactivas para DL-14 A/B/C y DL-15…DL-22."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        self.hojas = QTabWidget()
        self.hojas.addTab(_scroll(self._tab_dl14_ab()), TX.t("adv.tab.dl14_ab"))
        self.hojas.addTab(_scroll(self._tab_dl14_c()), TX.t("adv.tab.dl14_c"))
        self.hojas.addTab(_scroll(self._tab_dl15()), TX.t("adv.tab.dl15"))
        self.hojas.addTab(_scroll(self._tab_dl16()), TX.t("adv.tab.dl16"))
        self.hojas.addTab(_scroll(self._tab_dl17()), TX.t("adv.tab.dl17"))
        self.hojas.addTab(_scroll(self._tab_dl18()), TX.t("adv.tab.dl18"))
        self.hojas.addTab(_scroll(self._tab_dl19()), TX.t("adv.tab.dl19"))
        self.hojas.addTab(_scroll(self._tab_dl20()), TX.t("adv.tab.dl20"))
        self.hojas.addTab(_scroll(self._tab_dl21()), TX.t("adv.tab.dl21"))
        self.hojas.addTab(_scroll(self._tab_dl22()), TX.t("adv.tab.dl22"))
        root.addWidget(self.hojas, 1)

    def _tab_dl14_ab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        self.dl14_ent = QLineEdit("X")
        self.dl14_d1 = QLineEdit("(Q1 + Q0) * X'")
        self.dl14_d0 = QLineEdit("Q1' * Q0' * X'")
        self.dl14_z = QLineEdit("Q1 * X'")
        self.dl14_sec = QLineEdit("0001000")
        form.addRow(TX.t("adv.dl14.entrada"), self.dl14_ent)
        form.addRow("D1 =", self.dl14_d1)
        form.addRow("D0 =", self.dl14_d0)
        form.addRow(TX.t("adv.dl14.salida_z"), self.dl14_z)
        form.addRow(TX.t("adv.dl14.secuencia"), self.dl14_sec)
        lay.addLayout(form)
        self.btn_dl14_ab = QPushButton(TX.t("adv.dl14.btn_ab"))
        self.out_dl14_ab = _salida_readonly()
        self.btn_dl14_ab.clicked.connect(self._run_dl14_ab)
        lay.addWidget(self.btn_dl14_ab)
        lay.addWidget(self.out_dl14_ab)
        return w

    def _run_dl14_ab(self) -> None:
        try:
            txt = ADV.analizar_circuito_secuencial_texto(
                self.dl14_ent.text(),
                [("Q1", "D", {"D": self.dl14_d1.text()}), ("Q0", "D", {"D": self.dl14_d0.text()})],
                {"Z": self.dl14_z.text()},
                self.dl14_sec.text(),
            )
            self.out_dl14_ab.setPlainText(txt)
        except Exception as exc:
            self.out_dl14_ab.setPlainText(TX.t("adv.err", exc=exc))

    def _tab_dl14_c(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        self.msi_expr = QLineEdit("A'B'C' + A'BC' + ABC' + ABC")
        self.msi_vars = QLineEdit("A,B,C")
        self.msi_ctrl = QLineEdit("A,B")
        self.msi_exp_tipo = QComboBox()
        self.msi_exp_tipo.addItems(["MUX", "DEC"])
        self.msi_exp_obj = QSpinBox()
        self.msi_exp_obj.setRange(2, 64)
        self.msi_exp_obj.setValue(16)
        self.msi_exp_blk = QSpinBox()
        self.msi_exp_blk.setRange(1, 32)
        self.msi_exp_blk.setValue(4)
        form.addRow(TX.t("adv.dl14.expr"), self.msi_expr)
        form.addRow(TX.t("adv.dl14.vars"), self.msi_vars)
        form.addRow(TX.t("adv.dl14.ctrl"), self.msi_ctrl)
        form.addRow(TX.t("adv.dl14.exp_tipo"), self.msi_exp_tipo)
        form.addRow(TX.t("adv.dl14.exp_obj"), self.msi_exp_obj)
        form.addRow(TX.t("adv.dl14.exp_blk"), self.msi_exp_blk)
        lay.addLayout(form)
        self.btn_dl14_c = QPushButton(TX.t("adv.dl14.btn_c"))
        self.out_dl14_c = _salida_readonly()
        self.btn_dl14_c.clicked.connect(self._run_dl14_c)
        lay.addWidget(self.btn_dl14_c)
        lay.addWidget(self.out_dl14_c)
        return w

    def _run_dl14_c(self) -> None:
        try:
            comp = ADV.comparar_msi_desde_expresion(self.msi_expr.text(), self.msi_vars.text(), self.msi_ctrl.text())
            exp = ADV.expandir_modulo_texto(self.msi_exp_tipo.currentText(), self.msi_exp_obj.value(), self.msi_exp_blk.value())
            self.out_dl14_c.setPlainText(comp + TX.t("adv.sep.exp") + exp)
        except Exception as exc:
            self.out_dl14_c.setPlainText(TX.t("adv.err", exc=exc))

    def _tab_dl15(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        fams = list(ADV.FAMILIAS_LOGICAS.keys())
        self.cmos_em = QComboBox()
        self.cmos_em.addItems(fams)
        self.cmos_em.setCurrentText("CMOS_5V")
        self.cmos_rec = QComboBox()
        self.cmos_rec.addItems(fams)
        self.cmos_rec.setCurrentText("TTL_5V")
        self.cmos_expr = QLineEdit("(A*B + C*D)'")
        self.cmos_fo = QSpinBox()
        self.cmos_fo.setRange(0, 50)
        self.cmos_fo.setValue(4)
        self.tim_per = QLineEdit("10")
        self.tim_log = QLineEdit("6")
        form.addRow(TX.t("adv.dl15.emisor"), self.cmos_em)
        form.addRow(TX.t("adv.dl15.receptor"), self.cmos_rec)
        form.addRow(TX.t("adv.dl15.puerta"), self.cmos_expr)
        form.addRow(TX.t("adv.dl15.fanout"), self.cmos_fo)
        form.addRow(TX.t("adv.dl15.periodo"), self.tim_per)
        form.addRow(TX.t("adv.dl15.tlog"), self.tim_log)
        lay.addLayout(form)
        self.btn_dl15 = QPushButton(TX.t("adv.dl15.btn"))
        self.out_dl15 = _salida_readonly()
        self.btn_dl15.clicked.connect(self._run_dl15)
        lay.addWidget(self.btn_dl15)
        lay.addWidget(self.out_dl15)
        return w

    def _run_dl15(self) -> None:
        try:
            c = ADV.informe_cmos(self.cmos_em.currentText(), self.cmos_rec.currentText(), self.cmos_expr.text(), self.cmos_fo.value())
            t = ADV.informe_temporizacion(self.tim_per.text(), "1", "2", "1", self.tim_log.text(), "1", "0.5", "0.5")
            self.out_dl15.setPlainText(c + TX.t("adv.sep.tim") + t)
        except Exception as exc:
            self.out_dl15.setPlainText(TX.t("adv.err", exc=exc))

    def _tab_dl16(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        self.asm_a = QSpinBox()
        self.asm_a.setRange(0, 15)
        self.asm_a.setValue(11)
        self.asm_b = QSpinBox()
        self.asm_b.setRange(0, 15)
        self.asm_b.setValue(13)
        form.addRow(TX.t("adv.dl16.a"), self.asm_a)
        form.addRow(TX.t("adv.dl16.b"), self.asm_b)
        lay.addLayout(form)
        self.btn_dl16 = QPushButton(TX.t("adv.dl16.btn"))
        self.out_dl16 = _salida_readonly()
        self.btn_dl16.clicked.connect(self._run_dl16)
        lay.addWidget(self.btn_dl16)
        lay.addWidget(self.out_dl16)
        return w

    def _run_dl16(self) -> None:
        try:
            self.out_dl16.setPlainText(ADV.ejecutar_multiplicador_asm(self.asm_a.value(), self.asm_b.value(), 4))
        except Exception as exc:
            self.out_dl16.setPlainText(TX.t("adv.err", exc=exc))

    def _tab_dl17(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        self.mem_expr = QLineEdit("A*B + C*D + E")
        self.mem_vars = QLineEdit("A,B,C,D,E")
        self.mem_k = QSpinBox()
        self.mem_k.setRange(2, 6)
        self.mem_k.setValue(4)
        form.addRow(TX.t("adv.dl17.expr"), self.mem_expr)
        form.addRow(TX.t("adv.dl14.vars"), self.mem_vars)
        form.addRow(TX.t("adv.dl17.k"), self.mem_k)
        lay.addLayout(form)
        self.btn_dl17 = QPushButton(TX.t("adv.dl17.btn"))
        self.out_dl17 = _salida_readonly()
        self.btn_dl17.clicked.connect(self._run_dl17)
        lay.addWidget(self.btn_dl17)
        lay.addWidget(self.out_dl17)
        return w

    def _run_dl17(self) -> None:
        try:
            self.out_dl17.setPlainText(
                ADV.informe_memoria_y_pld(16384, 16, 4096, 8, self.mem_expr.text(), self.mem_vars.text(), self.mem_k.value())
            )
        except Exception as exc:
            self.out_dl17.setPlainText(TX.t("adv.err", exc=exc))

    def _tab_dl18(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        self.ej_tema = QSpinBox()
        self.ej_tema.setRange(1, 4)
        self.ej_tema.setValue(2)
        self.ej_sem = QSpinBox()
        self.ej_sem.setRange(0, 99999)
        self.ej_sem.setValue(42)
        form.addRow(TX.t("adv.dl18.tema"), self.ej_tema)
        form.addRow(TX.t("adv.dl18.semilla"), self.ej_sem)
        lay.addLayout(form)
        self.btn_dl18 = QPushButton(TX.t("adv.dl18.btn"))
        self.out_dl18 = _salida_readonly()
        self.btn_dl18.clicked.connect(self._run_dl18)
        lay.addWidget(self.btn_dl18)
        lay.addWidget(self.out_dl18)
        return w

    def _run_dl18(self) -> None:
        try:
            ej = ADV.generar_ejercicio_grafica(self.ej_tema.value(), self.ej_sem.value())
            evs = ", ".join(f"({e.instante}: {e.senal}={e.valor})" for e in ej.grafica_esperada)
            self.out_dl18.setPlainText(
                TX.t("adv.dl18.fmt", tema=ej.tema, comp=", ".join(ej.competencias), enun=ej.enunciado,
                     entr=ej.entregable, sol="\n  ".join(ej.solucion_pasos), evs=evs, ver=ej.verificacion)
            )
        except Exception as exc:
            self.out_dl18.setPlainText(TX.t("adv.err", exc=exc))

    def _tab_dl19(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        self.pipe_etapas = QLineEdit("5, 5, 5, 5")
        self.pipe_treg = QLineEdit("1")
        self.pipe_n = QSpinBox()
        self.pipe_n.setRange(1, 100)
        self.pipe_n.setValue(4)
        self.pipe_burb = QSpinBox()
        self.pipe_burb.setRange(0, 10)
        self.pipe_burb.setValue(1)
        form.addRow(TX.t("adv.dl19.etapas"), self.pipe_etapas)
        form.addRow(TX.t("adv.dl19.treg"), self.pipe_treg)
        form.addRow(TX.t("adv.dl19.instr"), self.pipe_n)
        form.addRow(TX.t("adv.dl19.burb"), self.pipe_burb)
        lay.addLayout(form)
        self.btn_dl19 = QPushButton(TX.t("adv.dl19.btn"))
        self.out_dl19 = _salida_readonly()
        self.btn_dl19.clicked.connect(self._run_dl19)
        lay.addWidget(self.btn_dl19)
        lay.addWidget(self.out_dl19)
        return w

    def _run_dl19(self) -> None:
        try:
            self.out_dl19.setPlainText(
                ADV.informe_pipeline_y_test(self.pipe_etapas.text(), self.pipe_treg.text(), self.pipe_n.value(), self.pipe_burb.value())
            )
        except Exception as exc:
            self.out_dl19.setPlainText(TX.t("adv.err", exc=exc))

    def _tab_dl20(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        self.dsp_ang = QLineEdit("0.7853981634")
        self.dsp_it = QSpinBox()
        self.dsp_it.setRange(1, 16)
        self.dsp_it.setValue(12)
        self.dsp_uart = QSpinBox()
        self.dsp_uart.setRange(0, 255)
        self.dsp_uart.setValue(0xA5)
        self.dsp_vin = QLineEdit("2.6")
        form.addRow(TX.t("adv.dl20.ang"), self.dsp_ang)
        form.addRow(TX.t("adv.dl20.it"), self.dsp_it)
        form.addRow(TX.t("adv.dl20.uart"), self.dsp_uart)
        form.addRow(TX.t("adv.dl20.vin"), self.dsp_vin)
        lay.addLayout(form)
        self.btn_dl20 = QPushButton(TX.t("adv.dl20.btn"))
        self.out_dl20 = _salida_readonly()
        self.btn_dl20.clicked.connect(self._run_dl20)
        lay.addWidget(self.btn_dl20)
        lay.addWidget(self.out_dl20)
        return w

    def _run_dl20(self) -> None:
        try:
            self.out_dl20.setPlainText(
                ADV.informe_dsp_y_protocolos(self.dsp_ang.text(), self.dsp_it.value(), self.dsp_uart.value(), self.dsp_vin.text(), "5.0")
            )
        except Exception as exc:
            self.out_dl20.setPlainText(TX.t("adv.err", exc=exc))

    def _tab_dl21(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(QLabel(TX.t("adv.dl21.prog")))
        self.cpu_code = QPlainTextEdit("LDI R0, 0\nLDI R1, 5\nLDI R2, 1\nLOOP:\nADD R0, R1\nSUB R1, R2\nJZ FIN\nJMP LOOP\nFIN:\nST R0, 40\nHALT")
        self.cpu_code.setMaximumHeight(150)
        self.cpu_code.setAccessibleName(TX.t("adv.dl21.prog"))
        lay.addWidget(self.cpu_code)
        row = QHBoxLayout()
        self.cache_dirs = QLineEdit("0, 4, 64, 0")
        self.cache_dirs.setAccessibleName(TX.t("adv.dl21.cache"))
        row.addWidget(QLabel(TX.t("adv.dl21.cache")))
        row.addWidget(self.cache_dirs)
        lay.addLayout(row)
        self.btn_dl21 = QPushButton(TX.t("adv.dl21.btn"))
        self.out_dl21 = _salida_readonly()
        self.btn_dl21.clicked.connect(self._run_dl21)
        lay.addWidget(self.btn_dl21)
        lay.addWidget(self.out_dl21)
        return w

    def _run_dl21(self) -> None:
        try:
            cpu_txt = ADV.ejecutar_cpu_y_verificar(self.cpu_code.toPlainText())
            cache_txt = ADV.simular_cache_texto(self.cache_dirs.text(), 64, 16, 1)
            self.out_dl21.setPlainText(cpu_txt + TX.t("adv.sep.cache") + cache_txt)
        except Exception as exc:
            self.out_dl21.setPlainText(TX.t("adv.err", exc=exc))

    def _tab_dl22(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        self.cod_d4 = QLineEdit("1011")
        self.cod_err = QSpinBox()
        self.cod_err.setRange(0, 8)
        self.cod_err.setValue(3)
        self.cod_crc = QLineEdit("11010011101100")
        form.addRow(TX.t("adv.dl22.d4"), self.cod_d4)
        form.addRow(TX.t("adv.dl22.err"), self.cod_err)
        form.addRow(TX.t("adv.dl22.crc"), self.cod_crc)
        lay.addLayout(form)
        self.btn_dl22 = QPushButton(TX.t("adv.dl22.btn"))
        self.out_dl22 = _salida_readonly()
        self.btn_dl22.clicked.connect(self._run_dl22)
        lay.addWidget(self.btn_dl22)
        lay.addWidget(self.out_dl22)
        return w

    def _run_dl22(self) -> None:
        try:
            self.out_dl22.setPlainText(ADV.informe_codigos_hw(self.cod_d4.text(), self.cod_err.value(), self.cod_crc.text()))
        except Exception as exc:
            self.out_dl22.setPlainText(TX.t("adv.err", exc=exc))
