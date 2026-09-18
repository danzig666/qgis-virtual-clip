# -*- coding: utf-8 -*-
"""Enum helpers that work on QGIS 3.22+ (Qt5) and QGIS 4 (Qt6)."""

from qgis.core import Qgis, QgsWkbTypes

try:  # QGIS >= 3.30
    GEOM_POINT = Qgis.GeometryType.Point
    GEOM_LINE = Qgis.GeometryType.Line
    GEOM_POLYGON = Qgis.GeometryType.Polygon
except AttributeError:  # pragma: no cover - older QGIS
    GEOM_POINT = QgsWkbTypes.PointGeometry
    GEOM_LINE = QgsWkbTypes.LineGeometry
    GEOM_POLYGON = QgsWkbTypes.PolygonGeometry

try:  # QGIS >= 3.30
    WKB_NO_GEOMETRY = Qgis.WkbType.NoGeometry
except AttributeError:  # pragma: no cover
    WKB_NO_GEOMETRY = QgsWkbTypes.NoGeometry

try:  # QGIS >= 3.30
    LAYER_TYPE_VECTOR = Qgis.LayerType.Vector
except AttributeError:  # pragma: no cover
    from qgis.core import QgsMapLayerType

    LAYER_TYPE_VECTOR = QgsMapLayerType.VectorLayer

try:
    MSG_SUCCESS = Qgis.MessageLevel.Success
    MSG_WARNING = Qgis.MessageLevel.Warning
    MSG_CRITICAL = Qgis.MessageLevel.Critical
except AttributeError:  # pragma: no cover
    MSG_SUCCESS = Qgis.Success
    MSG_WARNING = Qgis.Warning
    MSG_CRITICAL = Qgis.Critical
