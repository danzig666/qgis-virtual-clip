# -*- coding: utf-8 -*-
"""Virtual Clip plugin: menu, toolbar and layer context menu integration."""

import os

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

from .compat import LAYER_TYPE_VECTOR, MSG_SUCCESS
from .i18n import tr


class VirtualClipPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.context_action = None
        self.last_mask_id = None
        self.menu_name = tr("Virtual Clip")

    def initGui(self):  # noqa: N802
        icon = QIcon(os.path.join(os.path.dirname(__file__), "icon.png"))
        self.action = QAction(icon, tr("Virtual clip…"), self.iface.mainWindow())
        self.action.setObjectName("virtualClipAction")
        self.action.setStatusTip(tr("Clip a layer with a polygon layer as a live virtual layer"))
        self.action.setToolTip(tr("Clip a layer with a polygon layer as a live virtual layer"))
        self.action.triggered.connect(self.run)
        self.iface.addVectorToolBarIcon(self.action)
        self.iface.addPluginToVectorMenu(self.menu_name, self.action)

        # right click on a vector layer in the layer tree
        self.context_action = QAction(icon, tr("Virtual clip…"), self.iface.mainWindow())
        self.context_action.triggered.connect(self.run)
        self.iface.addCustomActionForLayerType(self.context_action, "", LAYER_TYPE_VECTOR, True)

    def unload(self):
        if self.context_action is not None:
            self.iface.removeCustomActionForLayerType(self.context_action)
            self.context_action.deleteLater()
            self.context_action = None
        if self.action is not None:
            self.iface.removePluginVectorMenu(self.menu_name, self.action)
            self.iface.removeVectorToolBarIcon(self.action)
            self.action.deleteLater()
            self.action = None

    def run(self, *_args):
        from .dialog import VirtualClipDialog

        dialog = VirtualClipDialog(self.iface, self.iface.mainWindow(), self.last_mask_id)
        if dialog.exec() and dialog.created_layer is not None:
            self.last_mask_id = dialog.used_mask_id
            self.iface.setActiveLayer(dialog.created_layer)
            self.iface.messageBar().pushMessage(
                tr("Virtual Clip"), tr("Layer “{0}” created.", dialog.created_layer.name()), MSG_SUCCESS, 5
            )
