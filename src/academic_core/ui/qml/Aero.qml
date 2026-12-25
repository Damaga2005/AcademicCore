// SPDX-License-Identifier: MIT
// UI-13: las subpantallas; las cuatro primeras quedan cargadas para no perder lo escrito.
import QtQuick
import QtQuick.Layouts

Item {
    Connections { target: nav; function onAsked(where, what) { if (where === "engineering/aerospace") tabs.currentIndex = parseInt(what) } }
    Connections { target: nav; function onEngineAsked(where, tool) { if (where === "engineering/aerospace") tabs.currentIndex = 4 } }
    SlideBar { id: tabs; objectName: "aeroTabs"; model: ["Órbitas", "Maniobras y lanzamiento", "Cobertura y visibilidad", "Balance de enlace", "Más cálculos"] }
    StackLayout {
        anchors { top: tabs.bottom; topMargin: 12; left: parent.left; right: parent.right; bottom: parent.bottom }
        currentIndex: tabs.currentIndex
        AeroOrbit { id: orbitScreen }
        AeroManeuver { active: tabs.currentIndex === 1 }
        AeroCoverage { active: tabs.currentIndex === 2; orbit: orbitScreen; onUseDistance: km => { linkScreen.setDistance(km); tabs.currentIndex = 3 } }
        AeroLink { id: linkScreen; active: tabs.currentIndex === 3 }
        PageFlick { id: rest; MoreTools { id: more; width: rest.width - 14; area: "engineering/aerospace"; fixed: tabs.currentIndex === 4 } }
    }
}
