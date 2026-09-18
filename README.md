<img src="virtual_clip/icon.png" width="96" align="right" alt="Virtual Clip icon">

# Virtual Clip – QGIS plugin

Clip any point, line or polygon layer with a polygon layer **virtually**.
The result is a live QGIS virtual layer (an SQL view). No data is copied, and the result follows every edit of the source layer and of the mask layer.

Works with QGIS 3.40+ (Qt5) and QGIS 4 (Qt6). Tested on 3.44.9 and 4.2.2.

## Install

1. Download `virtual_clip.zip` from the [latest release](https://github.com/danzig666/qgis-virtual-clip/releases/latest).
2. In QGIS open `Plugins > Manage and Install Plugins > Install from ZIP` and pick the file.

## Use

Start it from the vector toolbar icon, from `Vector > Virtual Clip`, or by right clicking a vector layer in the layer panel.

- **Searchable layer pickers.** Type to filter. Matching is case insensitive and also finds text inside the layer name.
- **Layer to clip.** Defaults to the active layer when it can be clipped.
- **Operation.** Clip keeps the parts inside the mask. Erase keeps the parts outside.
- **Mask buffer.** In layer units. A negative value ends the clipping before the mask edge.
- **Style copy.** The result gets the full style of the original layer and is placed right above it. The original can be hidden.
- **Automatic geometry repair.** One invalid mask polygon no longer empties the whole result.
- **Different CRSs.** The mask is transformed on the fly to the CRS of the clipped layer.
- **Selected mask polygons only.** The current selection is stored in the query.
- **SQL preview.** The generated query can be inspected and copied.
- The interface is available in English and Hungarian.

## How it works

All mask polygons are dissolved into one clip geometry, which is computed once per query. The `_search_frame_` filter lets the source provider use its spatial index, so only candidate features are intersected. The output is filtered to the geometry type of the source layer and is always a multi type. Z values are kept.

```sql
WITH m AS (
    SELECT ST_Buffer(
               ST_Union(CASE WHEN ST_IsValid(geometry) = 1 THEN geometry ELSE GEOSMakeValid(geometry) END),
               -0.5
           ) AS geometry
    FROM "vc_mask"
    WHERE geometry IS NOT NULL
)
SELECT s."name",
       CastToMultiLinestring(ST_CollectionExtract(ST_Intersection(s.geometry, m.geometry), 2)) AS geometry
FROM m
CROSS JOIN "vc_input" AS s
WHERE s._search_frame_ = ST_Envelope(m.geometry)
  AND ST_Intersects(s.geometry, m.geometry) <> 0
```

Clipping 31 150 polygons with a two polygon mask takes about 1.5 seconds on a desktop PC.

## Development

```
"C:\Program Files\QGIS 3.44.9\bin\python-qgis-ltr.bat" tests\test_virtual_clip.py
python build_zip.py
```

The icon was generated with the built-in image generator of the Codex CLI. The source images are in `assets/`.

## Magyarul

Tetszőleges pont-, vonal- vagy poligonréteget vág le virtuálisan egy poligon réteggel. Az eredmény élő virtuális réteg, amely nem másol adatot, és követi a forrás- és a maszkréteg változásait. A rétegválasztók gépelésre szűrnek, kis- és nagybetűtől függetlenül, a név belsejében is. Állítható a maszk buffer, másolódik az eredeti réteg stílusa, és a hibás maszk poligonok automatikusan javítódnak. Telepítés: töltsd le a zip fájlt a release oldalról, majd `Modulok > Telepítés ZIP-ből`.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
