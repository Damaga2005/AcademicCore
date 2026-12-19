# SPDX-License-Identifier: MIT
"""Render an HTML page with WebKit (WebKitGTK, the engine Safari uses) and
save a full-document PNG snapshot (SIG-GAP-02, 2026-12-19).

Usage: python3 tools/signals_webkit_snapshot.py <page.html> <out.png> <width> <height>

Needs the system ``gi`` bindings with WebKit2 4.1 (Ubuntu:
gir1.2-webkit2-4.1, python3-gi, python3-gi-cairo) and an X display (Xvfb).
This is WebKit, not Safari: Safari's own build, fonts and macOS
compositing are not exercised.
"""
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import GLib, Gtk, WebKit2  # noqa: E402


def main(page: str, out: str, width: int, height: int) -> int:
    result = {"code": 1}
    win = Gtk.OffscreenWindow()
    view = WebKit2.WebView()
    view.set_size_request(width, height)
    win.add(view)
    win.show_all()

    def done(v, res, _):
        try:
            surface = v.get_snapshot_finish(res)
            surface.write_to_png(out)
            result["code"] = 0
        finally:
            Gtk.main_quit()

    def loaded(v, event):
        if event == WebKit2.LoadEvent.FINISHED:
            # let the <img> SVGs decode and paint before the snapshot
            GLib.timeout_add(400, lambda: v.get_snapshot(WebKit2.SnapshotRegion.FULL_DOCUMENT,
                                                          WebKit2.SnapshotOptions.NONE, None, done, None) and False)

    view.connect("load-changed", loaded)
    GLib.timeout_add_seconds(60, lambda: (Gtk.main_quit(), False)[1])
    view.load_uri(GLib.filename_to_uri(page, None))
    Gtk.main()
    return result["code"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])))
