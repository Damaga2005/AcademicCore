# SPDX-License-Identifier: MIT
"""Vista Qt dedicada para DL-23 (§22.13 y §22.14): Placa Terasic DE2 virtual interactiva
(SW[17..0], KEY[3..0], LEDR/LEDG, displays 7 segmentos HEX0..HEX7) y Prácticas 0–3 (sin HDL).
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from academic_core.application import digital_avanzado as ADV
from academic_core.ui import textos_digital as TX

DE2 = ADV.DE2


def _hex_patron_texto(patron_activo_bajo: int) -> str:
    """Representación textual compacta de los segmentos encendidos (activo bajo)."""
    if patron_activo_bajo == DE2.HEX_APAGADO:
        return "—"
    segs = "".join("abcdefg"[i] for i in range(7) if not ((patron_activo_bajo >> i) & 1))
    return f"0x{patron_activo_bajo:02X} ({segs})"


class DigitalDE2View(QWidget):
    """Placa DE2 virtual con Práctica 0, Práctica 1 (Nucli_P1), Práctica 2 (calc) y Práctica 3 (jocDE2)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._calc = DE2.CalculadoraDE2()
        self._juego = DE2.JuegoDE2(semilla=0x5A)

        root = QVBoxLayout(self)
        self.lbl_estado_placa = QLabel(TX.t("de2.cabecera"))
        root.addWidget(self.lbl_estado_placa)

        barra = QHBoxLayout()
        self.lbl_ledr = QLabel(TX.t("de2.ledr", bits="0" * 18))
        self.lbl_ledg = QLabel(TX.t("de2.ledg", bits="0" * 9))
        self.lbl_hex = QLabel(TX.t("de2.hex", h6="—", h4="—", h1="—", h0="—"))
        barra.addWidget(self.lbl_ledr)
        barra.addWidget(self.lbl_ledg)
        barra.addWidget(self.lbl_hex, 1)
        root.addLayout(barra)

        self.hojas = QTabWidget()
        self.hojas.addTab(self._tab_p0(), TX.t("de2.tab.p0"))
        self.hojas.addTab(self._tab_p1(), TX.t("de2.tab.p1"))
        self.hojas.addTab(self._tab_p2(), TX.t("de2.tab.p2"))
        self.hojas.addTab(self._tab_p3(), TX.t("de2.tab.p3"))
        self.hojas.addTab(self._tab_quartus(), TX.t("de2.tab.quartus"))
        root.addWidget(self.hojas, 1)

    def _actualizar_placa(self, st: DE2.EstadoPlacaDE2) -> None:
        self.lbl_ledr.setText(TX.t("de2.ledr", bits=f"{st.ledr:018b}"))
        self.lbl_ledg.setText(TX.t("de2.ledg", bits=f"{st.ledg:09b}"))
        self.lbl_hex.setText(
            TX.t("de2.hex", h6=_hex_patron_texto(st.hex_displays[6]), h4=_hex_patron_texto(st.hex_displays[4]),
                 h1=_hex_patron_texto(st.hex_displays[1]), h0=_hex_patron_texto(st.hex_displays[0]))
        )

    def _tab_p0(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        box = QGroupBox(TX.t("de2.p0.sw"))
        grid = QGridLayout(box)
        self.sw_checks: list[QCheckBox] = []
        for idx in range(18):
            cb = QCheckBox(TX.t("de2.sw", idx=idx))
            cb.stateChanged.connect(self._run_p0)
            self.sw_checks.append(cb)
            grid.addWidget(cb, idx // 6, idx % 6)
        lay.addWidget(box)
        self.out_p0 = QPlainTextEdit()
        self.out_p0.setReadOnly(True)
        self.out_p0.setAccessibleName(TX.t("de2.p0.out"))
        lay.addWidget(self.out_p0)
        self._run_p0()
        return w

    def _run_p0(self) -> None:
        sw = 0
        for idx, cb in enumerate(self.sw_checks):
            if cb.isChecked():
                sw |= (1 << idx)
        st = DE2.practica0_mux4_bcd(sw)
        self._actualizar_placa(st)
        a = (sw >> 14) & 0xF
        b = (sw >> 10) & 0xF
        sel = sw & 1
        self.out_p0.setPlainText(
            TX.t("de2.p0.fmt", a=a, b=b, sel=sel, res=(b if sel else a), hex0=f"{st.hex_displays[0]:07b}")
        )

    def _tab_p1(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        form = QFormLayout()
        self.p1_fitxa = QComboBox()
        self.p1_fitxa.addItems([TX.t("de2.p1.alfil"), TX.t("de2.p1.torre")])
        self.p1_xi = QSpinBox()
        self.p1_yi = QSpinBox()
        self.p1_xf = QSpinBox()
        self.p1_yf = QSpinBox()
        for sp, val in ((self.p1_xi, 2), (self.p1_yi, 3), (self.p1_xf, 4), (self.p1_yf, 6)):
            sp.setRange(0, 7)
            sp.setValue(val)
        form.addRow(TX.t("de2.p1.pieza"), self.p1_fitxa)
        form.addRow(TX.t("de2.p1.xi"), self.p1_xi)
        form.addRow(TX.t("de2.p1.yi"), self.p1_yi)
        form.addRow(TX.t("de2.p1.xf"), self.p1_xf)
        form.addRow(TX.t("de2.p1.yf"), self.p1_yf)
        lay.addLayout(form)
        row = QHBoxLayout()
        self.btn_p1_eval = QPushButton(TX.t("de2.p1.eval"))
        self.btn_p1_all = QPushButton(TX.t("de2.p1.all"))
        self.btn_p1_eval.clicked.connect(self._run_p1_eval)
        self.btn_p1_all.clicked.connect(self._run_p1_all)
        row.addWidget(self.btn_p1_eval)
        row.addWidget(self.btn_p1_all)
        lay.addLayout(row)
        self.out_p1 = QPlainTextEdit()
        self.out_p1.setReadOnly(True)
        self.out_p1.setAccessibleName(TX.t("de2.p1.out"))
        lay.addWidget(self.out_p1)
        return w

    def _run_p1_eval(self) -> None:
        fitxa = self.p1_fitxa.currentIndex()
        xi, yi, xf, yf = self.p1_xi.value(), self.p1_yi.value(), self.p1_xf.value(), self.p1_yf.value()
        mok = DE2.nucli_p1_bloques(xi, yi, xf, yf, fitxa)
        self.out_p1.setPlainText(
            TX.t("de2.p1.eval_fmt", fitxa=fitxa, xi=xi, yi=yi, xf=xf, yf=yf,
                 dx=DE2.delta_abs(xi, xf), dy=DE2.delta_abs(yi, yf), mok=mok)
        )

    def _run_p1_all(self) -> None:
        ok, total, contra = DE2.verificar_nucli_p1_exhaustivo()
        est = TX.t("de2.p1.ok") if ok else TX.t("de2.p1.fail")
        self.out_p1.setPlainText(
            TX.t("de2.p1.all_fmt", est=est, total=total, contra=contra)
        )

    def _tab_p2(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        grid = QGridLayout()
        teclas = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
        self.calc_btns: dict[str, QPushButton] = {}
        for i, t in enumerate(teclas):
            btn = QPushButton(t)
            btn.clicked.connect(lambda _checked=False, k=t: self._run_p2_key(k))
            self.calc_btns[t] = btn
            grid.addWidget(btn, i // 3, i % 3)
        lay.addLayout(grid)
        self.out_p2 = QPlainTextEdit()
        self.out_p2.setReadOnly(True)
        self.out_p2.setAccessibleName(TX.t("de2.p2.out"))
        lay.addWidget(self.out_p2)
        return w

    def _run_p2_key(self, tecla: str) -> None:
        st = self._calc.pulsar(tecla)
        self._actualizar_placa(st)
        self.out_p2.setPlainText(
            TX.t("de2.p2.fmt", tecla=tecla, est=self._calc.estado, a=self._calc.reg_a, b=self._calc.reg_b, res=self._calc.resultado)
        )

    def _tab_p3(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        row = QHBoxLayout()
        self.p3_num = QSpinBox()
        self.p3_num.setRange(0, 99)
        self.p3_num.setValue(50)
        self.p3_num.setAccessibleName(TX.t("de2.p3.intento"))
        self.btn_p3_try = QPushButton(TX.t("de2.p3.probar"))
        self.btn_p3_rst = QPushButton(TX.t("de2.p3.reiniciar"))
        self.btn_p3_try.clicked.connect(self._run_p3_try)
        self.btn_p3_rst.clicked.connect(self._run_p3_rst)
        row.addWidget(QLabel(TX.t("de2.p3.intento")))
        row.addWidget(self.p3_num)
        row.addWidget(self.btn_p3_try)
        row.addWidget(self.btn_p3_rst)
        lay.addLayout(row)
        self.out_p3 = QPlainTextEdit()
        self.out_p3.setReadOnly(True)
        self.out_p3.setAccessibleName(TX.t("de2.p3.out"))
        lay.addWidget(self.out_p3)
        return w

    def _run_p3_try(self) -> None:
        st = self._juego.probar(self.p3_num.value())
        self._actualizar_placa(st)
        self.out_p3.setPlainText(
            TX.t("de2.p3.try_fmt", n=self.p3_num.value(), ind=self._juego.indicacion, ledg=f"{st.ledg:08b}")
        )

    def _run_p3_rst(self) -> None:
        st = self._juego.reiniciar()
        self._actualizar_placa(st)
        self.out_p3.setPlainText(TX.t("de2.p3.reset"))

    def _tab_quartus(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.btn_quartus = QPushButton(TX.t("de2.quartus.btn"))
        self.out_quartus = QPlainTextEdit()
        self.out_quartus.setReadOnly(True)
        self.out_quartus.setAccessibleName(TX.t("de2.quartus.out"))
        self.btn_quartus.clicked.connect(self._run_quartus)
        lay.addWidget(self.btn_quartus)
        lay.addWidget(self.out_quartus)
        return w

    def _run_quartus(self) -> None:
        cron = DE2.cronograma_quartus(800, 20, {"A": 800, "B": 400, "C": 200})
        combos = sorted({(v["A"], v["B"], v["C"]) for _t, v in cron})
        lineas = [TX.t("de2.quartus.hdr", n=len(cron), c=len(combos))]
        for t, v in cron[:12]:
            lineas.append(f"  t={t:3d} ns: A={v['A']} B={v['B']} C={v['C']}")
        self.out_quartus.setPlainText("\n".join(lineas))
