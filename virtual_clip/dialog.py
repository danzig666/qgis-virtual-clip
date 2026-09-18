# -*- coding: utf-8 -*-
"""The Virtual Clip dialog."""

from qgis.core import QgsApplication, QgsSettings, QgsUnitTypes
from qgis.gui import QgsCollapsibleGroupBox, QgsDoubleSpinBox, QgsMessageBar
from qgis.PyQt.QtGui import QFontDatabase
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from .clip_core import (
    MODE_CLIP,
    MODE_ERASE,
    ClipError,
    add_above_source,
    build_sql,
    create_clip_layer,
    crs_situation,
    is_clippable,
    is_mask,
    split_fields,
    unique_layer_name,
)
from .compat import MSG_CRITICAL
from .i18n import tr

SETTINGS = "virtual_clip/"


class VirtualClipDialog(QDialog):
    def __init__(self, iface, parent=None, last_mask_id=None):
        super().__init__(parent)
        self.iface = iface
        self.created_layer = None
        self._name_edited = False
        self.setWindowTitle(tr("Virtual Clip"))
        self.setMinimumWidth(560)

        settings = QgsSettings()
        layout = QVBoxLayout(self)
        self.message_bar = QgsMessageBar(self)
        self.message_bar.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        layout.addWidget(self.message_bar)

        form = QFormLayout()
        layout.addLayout(form)

        from .layer_combo import LayerLookupComboBox

        self.source_combo = LayerLookupComboBox(is_clippable, self)
        self.mask_combo = LayerLookupComboBox(is_mask, self)
        form.addRow(tr("Layer to clip"), self.source_combo)
        form.addRow(tr("Clip (mask) polygon layer"), self.mask_combo)

        self.mode_combo = QComboBox(self)
        self.mode_combo.addItem(tr("Clip – keep the parts inside the mask"), MODE_CLIP)
        self.mode_combo.addItem(tr("Erase – keep the parts outside the mask"), MODE_ERASE)
        form.addRow(tr("Operation"), self.mode_combo)

        self.buffer_spin = QgsDoubleSpinBox(self)
        self.buffer_spin.setDecimals(3)
        self.buffer_spin.setRange(-10000000.0, 10000000.0)
        self.buffer_spin.setSingleStep(1.0)
        self.buffer_spin.setShowClearButton(True)
        self.buffer_spin.setClearValue(0.0)
        self.buffer_spin.setValue(float(settings.value(SETTINGS + "buffer", 0.0) or 0.0))
        self.buffer_spin.setToolTip(
            tr("Negative: the mask shrinks (clipping ends before the mask edge). Positive: the mask grows.")
        )
        form.addRow(tr("Mask buffer"), self.buffer_spin)

        self.name_edit = QLineEdit(self)
        form.addRow(tr("Result layer name"), self.name_edit)

        self.hide_check = QCheckBox(tr("Hide the original layer"), self)
        self.style_check = QCheckBox(tr("Copy the style of the original layer (symbology, labels, …)"), self)
        self.repair_check = QCheckBox(tr("Repair invalid geometries automatically (recommended)"), self)
        self.selected_check = QCheckBox(tr("Use only the currently selected mask polygons (fixed list)"), self)
        self.uid_check = QCheckBox(
            tr("Add the source feature id as unique key (src_fid field, faster lookups)"), self
        )
        self.hide_check.setChecked(settings.value(SETTINGS + "hide_source", True, type=bool))
        self.style_check.setChecked(settings.value(SETTINGS + "copy_style", True, type=bool))
        self.repair_check.setChecked(settings.value(SETTINGS + "repair", True, type=bool))
        self.uid_check.setChecked(settings.value(SETTINGS + "add_uid", False, type=bool))
        for check in (self.style_check, self.hide_check, self.repair_check, self.selected_check, self.uid_check):
            layout.addWidget(check)

        self.status_label = QLabel(self)
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.sql_group = QgsCollapsibleGroupBox(tr("SQL preview"), self)
        self.sql_group.setCollapsed(True)
        sql_layout = QVBoxLayout(self.sql_group)
        self.sql_view = QPlainTextEdit(self.sql_group)
        self.sql_view.setReadOnly(True)
        self.sql_view.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self.sql_view.setMinimumHeight(220)
        sql_layout.addWidget(self.sql_view)
        copy_row = QHBoxLayout()
        copy_row.addStretch(1)
        copy_button = QPushButton(tr("Copy SQL"), self.sql_group)
        copy_button.setAutoDefault(False)
        copy_button.clicked.connect(lambda: QgsApplication.clipboard().setText(self.sql_view.toPlainText()))
        copy_row.addWidget(copy_button)
        sql_layout.addLayout(copy_row)
        layout.addWidget(self.sql_group)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Close, self
        )
        self.ok_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.ok_button.setText(tr("Create"))
        self.buttons.button(QDialogButtonBox.StandardButton.Close).setText(tr("Close"))
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        # defaults: active layer (if clippable) and the last used / first other mask
        active = iface.activeLayer() if iface is not None else None
        if is_clippable(active):
            self.source_combo.setLayer(active)
        elif self.source_combo.count():
            self.source_combo.setCurrentIndex(0)
        self._choose_default_mask(last_mask_id)

        self.source_combo.layerChanged.connect(self._refresh)
        self.mask_combo.layerChanged.connect(self._refresh)
        self.mode_combo.currentIndexChanged.connect(self._refresh)
        self.buffer_spin.valueChanged.connect(self._refresh)
        for check in (self.repair_check, self.selected_check, self.uid_check):
            check.toggled.connect(self._refresh)
        self.name_edit.textEdited.connect(self._on_name_edited)
        self._refresh()

        if not self.source_combo.count() or not self.mask_combo.count():
            self.status_label.setText(
                tr("No clippable layer in the project. Add a point, line or polygon layer and a polygon mask layer.")
            )

    # ---------------------------------------------------------------- helpers
    def _choose_default_mask(self, last_mask_id):
        source_id = self.source_combo.currentLayerId()
        if last_mask_id and last_mask_id != source_id and self.mask_combo.setLayerId(last_mask_id):
            return
        for i in range(self.mask_combo.count()):
            if self.mask_combo.itemData(i) != source_id:
                self.mask_combo.setCurrentIndex(i)
                return
        self.mask_combo.setCurrentIndex(-1)

    def _on_name_edited(self, _text):
        self._name_edited = bool(self.name_edit.text().strip())
        self._refresh()

    def mode(self):
        return self.mode_combo.currentData()

    def _mask_fids(self, mask):
        if mask is not None and self.selected_check.isChecked() and self.selected_check.isEnabled():
            return list(mask.selectedFeatureIds())
        return None

    def _refresh(self, *_args):
        source = self.source_combo.currentLayer()
        mask = self.mask_combo.currentLayer()

        if source is not None and not self._name_edited:
            suffix = tr("_erased") if self.mode() == MODE_ERASE else tr("_clipped")
            self.name_edit.setText(unique_layer_name(source.name() + suffix))

        if source is not None:
            self.buffer_spin.setSuffix(" " + QgsUnitTypes.toAbbreviatedString(source.crs().mapUnits()))

        selected = mask.selectedFeatureCount() if mask is not None else 0
        self.selected_check.setEnabled(selected > 0)

        problem, notes, sql = None, [], ""
        if source is None:
            problem = tr("Choose the layer to clip.")
        elif mask is None:
            problem = tr("Choose the polygon mask layer.")
        elif source.id() == mask.id():
            problem = tr("The layer to clip and the mask layer must be different.")
        elif not self.name_edit.text().strip():
            problem = tr("Give the result layer a name.")
        else:
            try:
                sql = build_sql(
                    source,
                    mask,
                    self.mode(),
                    self._mask_fids(mask),
                    self.repair_check.isChecked(),
                    self.uid_check.isChecked(),
                    self.buffer_spin.value(),
                )
            except ClipError as error:
                problem = str(error)

        if problem is None:
            needs_transform, _srid, _ok = crs_situation(source, mask)
            if needs_transform:
                notes.append(
                    tr(
                        "The CRSs differ ({0} / {1}): the mask will be transformed on the fly.",
                        source.crs().authid(),
                        mask.crs().authid(),
                    )
                )
            if self.buffer_spin.value() and source.crs().isGeographic():
                notes.append(tr("The layer CRS is geographic: the buffer is measured in degrees!"))
            _used, skipped = split_fields(source)
            if skipped:
                notes.append(tr("Skipped field(s) with a reserved name: {0}", ", ".join(skipped)))
            fids = self._mask_fids(mask)
            if fids:
                notes.append(tr("{0} selected mask polygon(s) will be used.", len(fids)))
            mask_count = len(fids) if fids else mask.featureCount()
            notes.insert(
                0,
                tr(
                    "Ready: {0} feature(s) will be clipped with {1} mask polygon(s).",
                    source.featureCount(),
                    mask_count,
                ),
            )

        self.sql_view.setPlainText(sql)
        self.ok_button.setEnabled(problem is None)
        if problem is not None:
            self.status_label.setText("<span style='color:#c0392b'>⚠ {0}</span>".format(problem))
        else:
            self.status_label.setText("<br>".join(notes))

    # ------------------------------------------------------------------ accept
    def accept(self):
        source = self.source_combo.currentLayer()
        mask = self.mask_combo.currentLayer()
        if source is None or mask is None:
            self._refresh()
            return
        QgsApplication.setOverrideCursor(_wait_cursor())
        try:
            layer = create_clip_layer(
                source,
                mask,
                unique_layer_name(self.name_edit.text().strip()),
                mode=self.mode(),
                mask_fids=self._mask_fids(mask),
                repair=self.repair_check.isChecked(),
                add_uid=self.uid_check.isChecked(),
                copy_style=self.style_check.isChecked(),
                buffer=self.buffer_spin.value(),
            )
            add_above_source(layer, source, hide_source=self.hide_check.isChecked())
        except ClipError as error:
            self.message_bar.pushMessage(tr("Virtual Clip"), str(error), MSG_CRITICAL, 0)
            return
        finally:
            QgsApplication.restoreOverrideCursor()

        settings = QgsSettings()
        settings.setValue(SETTINGS + "hide_source", self.hide_check.isChecked())
        settings.setValue(SETTINGS + "copy_style", self.style_check.isChecked())
        settings.setValue(SETTINGS + "repair", self.repair_check.isChecked())
        settings.setValue(SETTINGS + "add_uid", self.uid_check.isChecked())
        settings.setValue(SETTINGS + "buffer", self.buffer_spin.value())
        self.created_layer = layer
        self.used_mask_id = mask.id()
        super().accept()


def _wait_cursor():
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtGui import QCursor

    return QCursor(Qt.CursorShape.WaitCursor)
