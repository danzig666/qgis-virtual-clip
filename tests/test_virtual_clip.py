# -*- coding: utf-8 -*-
"""Standalone test. Run with the python-qgis*.bat launcher of any QGIS install:

    "C:\\Program Files\\QGIS 3.44.9\\bin\\python-qgis-ltr.bat" tests\\test_virtual_clip.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from qgis.core import (  # noqa: E402
    Qgis,
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsGeometry,
    QgsProject,
    QgsVectorLayer,
    QgsWkbTypes,
)

app = QgsApplication([], True)
app.initQgis()

from virtual_clip import clip_core  # noqa: E402
from virtual_clip.dialog import VirtualClipDialog  # noqa: E402

FAILED = []


def check(title, condition, detail=""):
    print(("PASS  " if condition else "FAIL  ") + title + ("" if condition else "   -> " + str(detail)))
    if not condition:
        FAILED.append(title)


def memory_layer(definition, name, wkts, attributes=None):
    layer = QgsVectorLayer(definition, name, "memory")
    features = []
    for i, wkt in enumerate(wkts):
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromWkt(wkt))
        if attributes:
            feature.setAttributes(attributes[i])
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    layer.updateExtents()
    QgsProject.instance().addMapLayer(layer)
    return layer


def rows(layer):
    return sorted((f.attributes(), f.geometry().asWkt(1)) for f in layer.getFeatures())


print("QGIS", Qgis.QGIS_VERSION, "| repair function:", clip_core.fix_function())

lines = memory_layer(
    "LineStringZ?crs=EPSG:23700&field=nev:string&field=Magas \"ertek\":double",
    "Szintvonal ÁÉ",
    ["LineStringZ(0 0 10, 100 100 20)", "LineStringZ(500 500 1, 600 600 2)", "LineStringZ(0 50 5, 300 50 5)"],
    [["a", 1.5], ["b", 2.5], ["c", 3.5]],
)
mask = memory_layer(
    "Polygon?crs=EPSG:23700",
    "Maszk",
    ["Polygon((20 -10, 60 -10, 60 200, 20 200, 20 -10))", "Polygon((60 -10, 200 -10, 200 200, 60 200, 60 -10))"],
)
bad_mask = memory_layer(
    "Polygon?crs=EPSG:23700",
    "Hibas maszk",
    ["Polygon((20 -10, 60 200, 60 -10, 20 200, 20 -10))", "Polygon((60 -10, 200 -10, 200 200, 60 200, 60 -10))"],
)

# 1. plain clip, fields with odd names, Z kept, seamless across two mask polygons
layer = clip_core.create_clip_layer(lines, mask, "t1")
result = rows(layer)
check("clip: valid layer", layer.isValid())
check("clip: 2 features, one per source feature", len(result) == 2, result)
check("clip: geometry + Z", result[0][1] == "MultiLineString Z ((20 20 12, 100 100 20))", result[0][1])
check("clip: type and crs", layer.wkbType() == QgsWkbTypes.MultiLineStringZ and layer.crs().authid() == "EPSG:23700")
check("clip: fields kept", [f.name() for f in layer.fields()] == ["nev", 'Magas "ertek"'])

# 2. negative buffer
layer = clip_core.create_clip_layer(lines, mask, "t2", buffer=-5)
result = rows(layer)
check("buffer -5", result[1][1] == "MultiLineString Z ((25 50 5, 195 50 5))", result)

# 3. invalid mask polygon: the sample query returns nothing here
layer = clip_core.create_clip_layer(lines, bad_mask, "t3")
check("invalid mask with repair: features returned", len(rows(layer)) == 2, rows(layer))
layer = clip_core.create_clip_layer(lines, bad_mask, "t3b", repair=False)
check("invalid mask without repair: empty but valid layer", layer.isValid() and len(rows(layer)) == 0)

# 4. erase
layer = clip_core.create_clip_layer(lines, mask, "t4", mode=clip_core.MODE_ERASE)
result = rows(layer)
check("erase: all 3 features kept", len(result) == 3, result)
check("erase: outside part", result[0][1] == "MultiLineString Z ((0 0 10, 20 20 12))", result[0][1])

# 5. mask in another CRS
wgs = QgsCoordinateReferenceSystem("EPSG:4326")
transform = QgsCoordinateTransform(lines.crs(), wgs, QgsProject.instance())
geometry = QgsGeometry.fromWkt("Polygon((20 -10, 60 -10, 60 200, 20 200, 20 -10))")
geometry.transform(transform)
wgs_mask = memory_layer("Polygon?crs=EPSG:4326", "WGS maszk", [geometry.asWkt()])
layer = clip_core.create_clip_layer(lines, wgs_mask, "t5")
result = rows(layer)
check("crs mismatch: transformed on the fly", len(result) == 2 and result[0][1].startswith("MultiLineString Z ((20 20"), result)

# 6. selected mask polygons + uid
first_id = [f.id() for f in mask.getFeatures()][0]
layer = clip_core.create_clip_layer(lines, mask, "t6", mask_fids=[first_id], add_uid=True)
result = rows(layer)
check("selected mask polygon only", result[0][1] == "MultiLineString Z ((20 20 12, 60 60 16))", result)
check("uid field = source feature id", sorted(f.id() for f in layer.getFeatures()) == [1, 3])

# 7. points and (invalid) polygons as source
points = memory_layer("Point?crs=EPSG:23700&field=id:integer", "Pontok", ["Point(30 30)", "Point(900 900)"], [[1], [2]])
layer = clip_core.create_clip_layer(points, mask, "t7")
check("points", rows(layer) == [([1], "MultiPoint ((30 30))")], rows(layer))
polygons = memory_layer(
    "Polygon?crs=EPSG:23700&field=id:integer",
    "Foltok",
    ["Polygon((0 0, 40 0, 40 40, 0 40, 0 0))", "Polygon((100 0, 140 40, 140 0, 100 40, 100 0))"],
    [[1], [2]],
)
layer = clip_core.create_clip_layer(polygons, mask, "t8")
result = rows(layer)
check("polygons incl. a self intersecting one", len(result) == 2 and result[0][1].startswith("MultiPolygon"), result)

# 8. style copy + layer tree placement
lines.renderer().symbol().setWidth(3.3)
layer = clip_core.create_clip_layer(lines, mask, "t9 _clipped")
clip_core.add_above_source(layer, lines, hide_source=True)
root = QgsProject.instance().layerTreeRoot()
order = [node.layerId() for node in root.findLayers()]
check("style copied", abs(layer.renderer().symbol().width() - 3.3) < 1e-9 and layer.name() == "t9 _clipped")
check("inserted above the source", order.index(layer.id()) + 1 == order.index(lines.id()))
check("source hidden", not root.findLayer(lines.id()).itemVisibilityChecked())

# 9. errors
try:
    clip_core.create_clip_layer(mask, mask, "x")
    check("same layer rejected", False)
except clip_core.ClipError:
    check("same layer rejected", True)
real_sql = clip_core.build_sql
clip_core.build_sql = lambda *args: "SELECT no_such_column FROM vc_input"
try:
    clip_core.create_clip_layer(lines, mask, "x")
    check("engine error is reported", False)
except Exception as error:  # noqa: BLE001
    check("engine error is reported", isinstance(error, clip_core.ClipError) and "no_such_column" in str(error), repr(error))
clip_core.build_sql = real_sql
check("unique name", clip_core.unique_layer_name("Maszk") == "Maszk (2)")


# 10. dialog + lookup combo
class FakeIface:
    def activeLayer(self):
        return lines


dialog = VirtualClipDialog(FakeIface())
check("dialog: active layer is the default", dialog.source_combo.currentLayer() is lines)
check("dialog: mask defaults to a polygon layer", clip_core.is_mask(dialog.mask_combo.currentLayer()))
check("dialog: default name", dialog.name_edit.text() == "Szintvonal ÁÉ_clipped", dialog.name_edit.text())
check("dialog: only polygon layers offered as mask", dialog.mask_combo.count() == 4, dialog.mask_combo.count())
check("dialog: sql preview", "ST_Intersection" in dialog.sql_view.toPlainText() and dialog.ok_button.isEnabled())

combo = dialog.mask_combo
completer = combo.completer()
completer.setCompletionPrefix("S MASZ")  # inner substring, other case
found = [completer.completionModel().index(i, 0).data() for i in range(completer.completionModel().rowCount())]
check("lookup: case insensitive substring match", sorted(found) == ["Hibas maszk", "WGS maszk"], found)
combo.lineEdit().setText("wgs")
combo._resolve_text()
check("lookup: typed text resolves to the layer", combo.currentLayer() is wgs_mask)
check("dialog: crs note shown", "EPSG:4326" in dialog.status_label.text(), dialog.status_label.text())
combo.lineEdit().setText("nincs ilyen")
dialog._refresh()
check("lookup: unknown text disables Create", combo.currentLayer() is None and not dialog.ok_button.isEnabled())
combo.setLayer(mask)
dialog.mode_combo.setCurrentIndex(1)
check("dialog: erase suffix", dialog.name_edit.text().endswith("_erased"), dialog.name_edit.text())
dialog.buffer_spin.setValue(-2.5)
check("dialog: buffer in sql", "ST_Buffer(ST_Union(" in dialog.sql_view.toPlainText() and ", -2.5)" in dialog.sql_view.toPlainText())
count_before = len(QgsProject.instance().mapLayers())
dialog.accept()
check("dialog: accept creates the layer", dialog.created_layer is not None and len(QgsProject.instance().mapLayers()) == count_before + 1)

print()
print("FAILED: %s" % FAILED if FAILED else "ALL TESTS PASSED")
QgsProject.instance().clear()
sys.exit(1 if FAILED else 0)
