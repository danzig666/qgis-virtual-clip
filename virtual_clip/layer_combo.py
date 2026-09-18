# -*- coding: utf-8 -*-
"""Searchable layer combo box: case insensitive, matches inner substrings too."""

from qgis.core import QgsIconUtils, QgsProject
from qgis.PyQt.QtCore import QModelIndex, Qt, pyqtSignal
from qgis.PyQt.QtWidgets import QComboBox, QCompleter

from .i18n import tr

ROLE_LAYER_ID = Qt.ItemDataRole.UserRole


class LayerLookupComboBox(QComboBox):
    """Editable combo box listing project layers accepted by a filter function."""

    layerChanged = pyqtSignal()

    def __init__(self, layer_filter, parent=None):
        super().__init__(parent)
        self._filter = layer_filter
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setMaxVisibleItems(20)
        self.setMinimumContentsLength(30)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.lineEdit().setPlaceholderText(tr("Type to search…"))
        self.lineEdit().setClearButtonEnabled(True)

        completer = QCompleter(self.model(), self)
        completer.setCompletionColumn(0)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        completer.setMaxVisibleItems(20)
        self.setCompleter(completer)
        # The QModelIndex overload identifies the exact row, which matters when
        # several layers share the same name.
        completer.activated[QModelIndex].connect(self._completion_chosen)

        self.lineEdit().editingFinished.connect(self._resolve_text)
        self.currentIndexChanged.connect(lambda _i: self.layerChanged.emit())
        self.reload()

    # ------------------------------------------------------------------ data
    def reload(self):
        """Fill the list in layer tree order."""
        project = QgsProject.instance()
        layers = [node.layer() for node in project.layerTreeRoot().findLayers() if node.layer() is not None]
        known = {layer.id() for layer in layers}
        layers.extend(layer for layer in project.mapLayers().values() if layer.id() not in known)

        current = self.currentLayerId()
        self.blockSignals(True)
        self.clear()
        for layer in layers:
            if self._filter(layer):
                self.addItem(QgsIconUtils.iconForLayer(layer), layer.name(), layer.id())
                crs = layer.crs().authid() or "?"
                self.setItemData(
                    self.count() - 1,
                    "{0}\n{1} · {2}".format(layer.name(), crs, layer.publicSource() or layer.providerType()),
                    Qt.ItemDataRole.ToolTipRole,
                )
        self.setCurrentIndex(-1)
        self.blockSignals(False)
        if current:
            self.setLayerId(current)

    def currentLayerId(self):
        index = self.currentIndex()
        if index < 0:
            return None
        # typed text that does not belong to the current item means "nothing chosen"
        if self.lineEdit().text().strip().lower() != self.itemText(index).strip().lower():
            return None
        return self.itemData(index, ROLE_LAYER_ID)

    def currentLayer(self):
        layer_id = self.currentLayerId()
        return QgsProject.instance().mapLayer(layer_id) if layer_id else None

    def setLayerId(self, layer_id):
        index = self.findData(layer_id, ROLE_LAYER_ID)
        self.setCurrentIndex(index)
        if index < 0:
            self.lineEdit().clear()
        self.layerChanged.emit()
        return index >= 0

    def setLayer(self, layer):
        return self.setLayerId(layer.id() if layer is not None else None)

    # --------------------------------------------------------------- behaviour
    def _completion_chosen(self, completion_index):
        model = self.completer().completionModel()
        source_index = model.mapToSource(completion_index)
        if source_index.isValid():
            self.setCurrentIndex(source_index.row())
            self.lineEdit().setText(self.itemText(source_index.row()))
            self.layerChanged.emit()

    def _resolve_text(self):
        """Turn typed text into a layer: exact name first, then first substring hit."""
        text = self.lineEdit().text().strip().lower()
        if not text:
            self.layerChanged.emit()
            return
        index = self.currentIndex()
        if index >= 0 and self.itemText(index).strip().lower() == text:
            return
        names = [self.itemText(i).strip().lower() for i in range(self.count())]
        target = -1
        if text in names:
            target = names.index(text)
        else:
            hits = [i for i, name in enumerate(names) if text in name]
            if hits:
                target = hits[0]
        if target >= 0:
            self.setCurrentIndex(target)
            self.lineEdit().setText(self.itemText(target))
        self.layerChanged.emit()

    def keyPressEvent(self, event):
        # Enter picks the layer instead of triggering the dialog's default button.
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            popup = self.completer().popup()
            if popup is not None and popup.isVisible() and popup.currentIndex().isValid():
                self._completion_chosen(popup.currentIndex())
                popup.hide()
            else:
                self._resolve_text()
            self.lineEdit().selectAll()
            event.accept()
            return
        super().keyPressEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        # typing right away replaces the current name
        self.lineEdit().selectAll()
