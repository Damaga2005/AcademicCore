// SPDX-License-Identifier: MIT
// Los campos de `rows`, dos por línea; los marcados `wide`, la línea entera. Avisa con `edited`.
import QtQuick

Flow {
    id: root
    property var rows: []
    signal edited(string name, string text)
    readonly property real half: Math.floor((width - spacing) / 2)
    spacing: 12
    Repeater {
        model: root.rows.length
        ToolInput {
            required property int index
            readonly property var row: root.rows[index] ?? ({"name": "", "symbol": "", "unit": "", "note": "", "kind": "text", "value": "", "options": [], "usual": "", "needed": true, "wide": false})
            width: row.wide ? root.width : root.half
            item: row
            onCommitted: text => root.edited(item.name, text)
        }
    }
}
