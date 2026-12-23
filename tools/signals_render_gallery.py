# SPDX-License-Identifier: MIT
"""Render the SignalsLab plot gallery to PNG for manual visual inspection (SIG-GAP-01/02).

Renders, in the light and dark themes:

* the 22 plot widgets of ``tests/test_signals_widget_render_audit.py``
  (``normal``, ``empty`` and ``nonfinite`` variants; the same case table the
  automated audit uses), via ``QWidget.grab()``;
* the 17 SVG exporters of ``tests/test_signals_svg_renderer_contract.py``
  (``CONSUMER_CASES``), rasterised with Qt's ``QSvgRenderer``;

and writes one PNG per item plus contact sheets (6 tiles each) under
``--out``. The PNGs are evidence for a *human* inspection; this script makes
no pass/fail judgement and its output is not a certification.

Usage::

    QT_QPA_PLATFORM=offscreen PYTHONPATH=src python tools/signals_render_gallery.py --out /tmp/gallery
    # options: --variants normal,empty,nonfinite  --scale 1
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import sys
import uuid

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sheet(images, out_path, cols=2):
    from PySide6.QtGui import QColor, QImage, QPainter

    if not images:
        return
    tw = max(i.width() for _, i in images)
    th = max(i.height() for _, i in images) + 16
    rows = (len(images) + cols - 1) // cols
    sheet = QImage(tw * cols, th * rows, QImage.Format.Format_ARGB32)
    sheet.fill(QColor("#808080"))
    p = QPainter(sheet)
    for k, (label, img) in enumerate(images):
        x, y = (k % cols) * tw, (k // cols) * th
        p.setPen(QColor("#000000"))
        p.drawText(x + 4, y + 12, label)
        p.drawImage(x, y + 16, img)
    p.end()
    sheet.save(str(out_path))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, type=pathlib.Path)
    ap.add_argument("--variants", default="normal,empty,nonfinite")
    args = ap.parse_args(argv)
    variants = [v for v in args.variants.split(",") if v]

    from PySide6.QtCore import QByteArray, QSettings
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import QApplication

    from academic_core.ui import theme as T

    app = QApplication.instance() or QApplication([])
    T.ORG = f"AcademicCore-galeria-{uuid.uuid4().hex}"  # never touch the user's settings
    st = QSettings(T.ORG, T.APP)

    widgets = _load("test_signals_widget_render_audit")
    svgs = _load("test_signals_svg_renderer_contract")
    args.out.mkdir(parents=True, exist_ok=True)
    n_png = 0
    try:
        for mode in ("light", "dark"):
            st.setValue(T.APPEARANCE_KEY, mode)
            for variant in variants:
                tiles = []
                for name in widgets.CASE_NAMES:
                    factory, setters = widgets._cases()[name]
                    img, errors, _ = widgets.render(app, factory, setters[variant], mode, st)
                    label = f"{name}/{variant}/{mode}" + ("  [EXCEPCIÓN]" if errors else "")
                    img.save(str(args.out / f"widget_{name}_{variant}_{mode}.png"))
                    n_png += 1
                    tiles.append((label, img))
                for k in range(0, len(tiles), 6):
                    _sheet(tiles[k:k + 6], args.out / f"sheet_widgets_{variant}_{mode}_{k // 6 + 1}.png")
            tiles = []
            for name in sorted(svgs.CONSUMER_CASES):
                data = svgs.CONSUMER_CASES[name]()
                (args.out / f"svg_{name}_{mode}.svg").write_text(data, encoding="utf-8")
                r = QSvgRenderer(QByteArray(data.encode("utf-8")))
                img = QImage(r.defaultSize(), QImage.Format.Format_ARGB32)
                img.fill(QColor(0, 0, 0, 0))
                p = QPainter(img)
                r.render(p)
                p.end()
                img.save(str(args.out / f"svg_{name}_{mode}.png"))
                n_png += 1
                tiles.append((f"svg:{name}/{mode}" + ("" if r.isValid() else "  [INVÁLIDO]"), img))
            for k in range(0, len(tiles), 6):
                _sheet(tiles[k:k + 6], args.out / f"sheet_svg_{mode}_{k // 6 + 1}.png")
    finally:
        st.clear()
        st.sync()
    print(f"{n_png} PNG individuales + hojas de contacto en {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
