# -*- coding: utf-8 -*-
"""SQL generation and virtual layer creation (no GUI code here)."""

from qgis.core import (
    QgsMapLayerStyle,
    QgsProject,
    QgsVectorLayer,
    QgsVirtualLayerDefinition,
    QgsWkbTypes,
)

from .compat import GEOM_LINE, GEOM_POINT, GEOM_POLYGON, WKB_NO_GEOMETRY
from .i18n import tr

MODE_CLIP = "clip"
MODE_ERASE = "erase"

# Aliases of the two embedded source layers inside the virtual layer.
SRC_ALIAS = "vc_input"
MASK_ALIAS = "vc_mask"
UID_FIELD = "src_fid"

# Column names the virtual layer engine reserves on every source table.
_RESERVED = {"geometry", "_search_frame_", "rowid"}

# geometry type -> (ST_CollectionExtract code, SpatiaLite cast function)
_GEOM_SQL = {
    GEOM_POINT: (1, "CastToMultiPoint"),
    GEOM_LINE: (2, "CastToMultiLinestring"),
    GEOM_POLYGON: (3, "CastToMultiPolygon"),
}


class ClipError(Exception):
    """Raised with a user presentable message."""


def is_clippable(layer):
    """True for valid vector layers with point, line or polygon geometry."""
    return (
        isinstance(layer, QgsVectorLayer)
        and layer.isValid()
        and layer.isSpatial()
        and layer.geometryType() in _GEOM_SQL
    )


def is_mask(layer):
    return is_clippable(layer) and layer.geometryType() == GEOM_POLYGON


def quote_ident(name):
    return '"' + name.replace('"', '""') + '"'


def result_wkb_type(source):
    """Multi, linear version of the source type. Z is kept, M is lost in GEOS."""
    wkb = QgsWkbTypes.multiType(QgsWkbTypes.linearType(QgsWkbTypes.flatType(source.wkbType())))
    if QgsWkbTypes.hasZ(source.wkbType()):
        wkb = QgsWkbTypes.addZ(wkb)
    return wkb


def crs_situation(source, mask):
    """Return (needs_transform, target_srid, possible)."""
    s_crs, m_crs = source.crs(), mask.crs()
    if s_crs == m_crs or not s_crs.isValid() or not m_crs.isValid():
        return False, 0, True
    srid = s_crs.postgisSrid()
    possible = srid > 0 and m_crs.postgisSrid() > 0
    return True, srid, possible


def split_fields(source):
    """Return (usable field names, skipped field names)."""
    used, skipped, seen = [], [], set()
    for field in source.fields():
        low = field.name().lower()
        if low in _RESERVED or low in seen or low == UID_FIELD:
            skipped.append(field.name())
        else:
            seen.add(low)
            used.append(field.name())
    return used, skipped


_FIX_FUNCTION = None


def fix_function():
    """Name of the best geometry repair function of the local SpatiaLite.

    ``GEOSMakeValid`` exists from SpatiaLite 5.1 and keeps every part of a self
    intersecting polygon. Older builds fall back to the classic zero buffer.
    (``ST_MakeValid`` needs RTTOPO, which the QGIS builds do not ship.)
    """
    global _FIX_FUNCTION
    if _FIX_FUNCTION is None:
        definition = QgsVirtualLayerDefinition()
        definition.setQuery("SELECT GEOSMakeValid(MakePoint(0, 0)) IS NULL AS n")
        definition.setGeometryWkbType(WKB_NO_GEOMETRY)
        probe = QgsVectorLayer(definition.toString(), "probe", "virtual")
        _FIX_FUNCTION = "GEOSMakeValid({0})" if probe.isValid() else "ST_Buffer({0}, 0)"
    return _FIX_FUNCTION


def _repaired(expr):
    """SQL that repairs *expr* only when it is invalid (cheap for valid data)."""
    return "CASE WHEN ST_IsValid({0}) = 1 THEN {0} ELSE {1} END".format(expr, fix_function().format(expr))


def format_number(value):
    return "{0:.10g}".format(float(value))


def build_sql(source, mask, mode=MODE_CLIP, mask_fids=None, repair=True, add_uid=False, buffer=0.0):
    """Build the virtual layer query, following the pattern of the sample query.

    Differences to the sample: invalid mask polygons no longer turn the whole
    ``ST_Union`` into NULL (= empty result), the mask can be grown / shrunk by a
    buffer, differing CRSs are transformed and only one geometry column is returned.

    * every mask polygon is dissolved into a single clip geometry (computed once,
      CROSS JOIN keeps it as the outer loop),
    * ``_search_frame_`` makes the source provider use its spatial index,
    * the result is filtered to the geometry type of the source layer.
    """
    code, cast = _GEOM_SQL[source.geometryType()]
    needs_transform, srid, possible = crs_situation(source, mask)
    if needs_transform and not possible:
        raise ClipError(
            tr(
                "The CRSs differ ({0} / {1}) and cannot be transformed in SQL. Reproject one of the layers first.",
                source.crs().authid() or "?",
                mask.crs().authid() or "?",
            )
        )

    mask_geom = "geometry"
    if needs_transform:
        mask_geom = "ST_Transform({0}, {1})".format(mask_geom, srid)
    if repair:
        mask_geom = _repaired(mask_geom)
    mask_union = "ST_Union({0})".format(mask_geom)
    if buffer:
        # buffered after the dissolve, so neighbouring mask polygons stay seamless
        mask_union = "ST_Buffer({0}, {1})".format(mask_union, format_number(buffer))

    mask_where = "geometry IS NOT NULL"
    if mask_fids:
        mask_where += "\n        AND rowid IN ({0})".format(", ".join(str(int(f)) for f in sorted(mask_fids)))

    fields, _skipped = split_fields(source)
    columns = []
    if add_uid:
        columns.append("s.rowid AS {0}".format(quote_ident(UID_FIELD)))
    columns.extend("s." + quote_ident(name) for name in fields)

    overlay = "ST_Difference" if mode == MODE_ERASE else "ST_Intersection"
    overlay_expr = "{0}(s.geometry, m.geometry)".format(overlay)
    if repair and source.geometryType() == GEOM_POLYGON:
        # the repair is only evaluated when the overlay of the raw geometry failed
        overlay_expr = "COALESCE({op}(s.geometry, m.geometry), {op}({fix}, m.geometry))".format(
            op=overlay, fix=fix_function().format("s.geometry")
        )

    if mode == MODE_ERASE:
        # No spatial pre-filter here: features outside the mask are kept untouched.
        geom_expr = (
            "CASE\n"
            "                    WHEN m.geometry IS NULL OR ST_IsEmpty(m.geometry) = 1 THEN s.geometry\n"
            "                    WHEN ST_Intersects(s.geometry, m.geometry) = 0 THEN s.geometry\n"
            "                    ELSE " + overlay_expr + "\n"
            "                END"
        )
        where = "s.geometry IS NOT NULL"
    else:
        geom_expr = overlay_expr
        # "<> 0": ST_Intersects answers -1 for geometries GEOS cannot evaluate,
        # those still get their chance in the (repairing) overlay.
        where = (
            "m.geometry IS NOT NULL\n"
            "        AND ST_IsEmpty(m.geometry) = 0\n"
            "        AND s._search_frame_ = ST_Envelope(m.geometry)\n"
            "        AND ST_Intersects(s.geometry, m.geometry) <> 0"
        )

    columns.append(
        "{cast}(\n"
        "            ST_CollectionExtract(\n"
        "                {expr},\n"
        "                {code}\n"
        "            )\n"
        "        ) AS geometry".format(cast=cast, expr=geom_expr, code=code)
    )

    return (
        "WITH m AS (\n"
        "    -- all mask polygons dissolved into one clip geometry\n"
        "    SELECT {mask_union} AS geometry\n"
        "    FROM {mask}\n"
        "    WHERE {mask_where}\n"
        "),\n"
        "c AS (\n"
        "    SELECT\n"
        "        {columns}\n"
        "    FROM m\n"
        "    CROSS JOIN {src} AS s\n"
        "    WHERE {where}\n"
        ")\n"
        "SELECT *\n"
        "FROM c\n"
        "WHERE geometry IS NOT NULL\n"
        "    AND ST_IsEmpty(geometry) = 0"
    ).format(
        mask_union=mask_union,
        mask=quote_ident(MASK_ALIAS),
        mask_where=mask_where,
        columns=",\n        ".join(columns),
        src=quote_ident(SRC_ALIAS),
        where=where,
    )


def _transform_works(mask, srid):
    """Probe whether SpatiaLite inside the virtual layer can transform the mask."""
    definition = QgsVirtualLayerDefinition()
    definition.addSource(MASK_ALIAS, mask.id())
    definition.setQuery(
        "SELECT count(*) AS n FROM (SELECT ST_Transform(geometry, {0}) AS g FROM {1} "
        "WHERE geometry IS NOT NULL LIMIT 1) WHERE g IS NULL".format(int(srid), quote_ident(MASK_ALIAS))
    )
    definition.setGeometryWkbType(WKB_NO_GEOMETRY)
    probe = QgsVectorLayer(definition.toString(), "probe", "virtual")
    if not probe.isValid():
        return False
    for feature in probe.getFeatures():
        return int(feature[0] or 0) == 0
    return True


def unique_layer_name(name, project=None):
    project = project or QgsProject.instance()
    existing = {layer.name() for layer in project.mapLayers().values()}
    if name not in existing:
        return name
    i = 2
    while "{0} ({1})".format(name, i) in existing:
        i += 1
    return "{0} ({1})".format(name, i)


def create_clip_layer(
    source,
    mask,
    name,
    mode=MODE_CLIP,
    mask_fids=None,
    repair=True,
    add_uid=False,
    copy_style=True,
    buffer=0.0,
):
    """Create (but do not add to the project) the clipped virtual layer."""
    if not is_clippable(source):
        raise ClipError(tr("Choose the layer to clip."))
    if not is_mask(mask):
        raise ClipError(tr("Choose the polygon mask layer."))
    if source.id() == mask.id():
        raise ClipError(tr("The layer to clip and the mask layer must be different."))

    sql = build_sql(source, mask, mode, mask_fids, repair, add_uid, buffer)

    needs_transform, srid, _possible = crs_situation(source, mask)
    if needs_transform and not _transform_works(mask, srid):
        raise ClipError(
            tr("The mask cannot be transformed to {0} inside the virtual layer engine.", source.crs().authid())
        )

    definition = QgsVirtualLayerDefinition()
    definition.addSource(SRC_ALIAS, source.id())
    definition.addSource(MASK_ALIAS, mask.id())
    definition.setQuery(sql)
    definition.setGeometryField("geometry")
    # Declaring type + srid avoids a full query run for auto detection and keeps
    # the layer valid even when the result is (currently) empty.
    definition.setGeometryWkbType(result_wkb_type(source))
    definition.setGeometrySrid(max(source.crs().postgisSrid(), 0))
    if add_uid:
        definition.setUid(UID_FIELD)

    layer = QgsVectorLayer(definition.toString(), name, "virtual")
    if not layer.isValid():
        message = layer.dataProvider().error().message(False) if layer.dataProvider() else ""
        raise ClipError(tr("The virtual layer could not be created: {0}", message or "?"))

    if layer.crs() != source.crs():
        layer.setCrs(source.crs())

    if copy_style:
        style = QgsMapLayerStyle()
        style.readFromLayer(source)
        if style.isValid():
            style.writeToLayer(layer)
        layer.setName(name)  # the style must not rename the layer
    return layer


def add_above_source(layer, source, hide_source=False, project=None):
    """Insert *layer* right above *source* in the layer tree."""
    project = project or QgsProject.instance()
    project.addMapLayer(layer, False)
    root = project.layerTreeRoot()
    node = root.findLayer(source.id())
    if node is not None and node.parent() is not None:
        parent = node.parent()
        parent.insertLayer(parent.children().index(node), layer)
        if hide_source:
            node.setItemVisibilityChecked(False)
    else:
        root.insertLayer(0, layer)
