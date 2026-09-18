-- Javított, kézzel is beilleszthető változat (Réteg > Réteg létrehozása > Új virtuális réteg).
-- A plugin ugyanezt a mintát generálja, a réteg geometriatípusához igazítva.
--
-- Eltérések a "minta query.sql"-hez képest:
--   * a hibás (pl. önmetsző) maszk poligon nem nullázza ki az ST_Union-t (ettől lett üres az eredmény),
--   * állítható maszk buffer (negatív = a vágás a maszk széle előtt véget ér),
--   * egyetlen geometria oszlop van (a minta a vagnivalo.* miatt kettőt adott vissza),
--   * a típus a vágandó réteghez igazodik:
--       pont:    ST_CollectionExtract(..., 1) + CastToMultiPoint
--       vonal:   ST_CollectionExtract(..., 2) + CastToMultiLinestring
--       poligon: ST_CollectionExtract(..., 3) + CastToMultiPolygon
--   * eltérő vetületnél a maszkot kell transzformálni: ST_Transform(geometry, 23700).
-- A GEOSMakeValid a QGIS 3.40+ SpatiaLite 5.1-ében érhető el.

WITH m AS (
    -- a maszk összes poligonja egy közös vágóterület, utána -0.5 egység buffer
    SELECT ST_Buffer(
               ST_Union(CASE WHEN ST_IsValid(geometry) = 1 THEN geometry ELSE GEOSMakeValid(geometry) END),
               -0.5
           ) AS geometry
    FROM "_sszevont_651e66f7_508a_4d89_a641_c0952cb1a1b9"
    WHERE geometry IS NOT NULL
),
c AS (
    SELECT
        s.*,                       -- a plugin itt név szerint sorolja fel a mezőket
        CastToMultiLinestring(
            ST_CollectionExtract(ST_Intersection(s.geometry, m.geometry), 2)
        ) AS geom_vagott
    FROM m
    CROSS JOIN "shp_szintvonal20180510143242933" AS s
    WHERE m.geometry IS NOT NULL
        AND ST_IsEmpty(m.geometry) = 0
        AND s._search_frame_ = ST_Envelope(m.geometry)
        AND ST_Intersects(s.geometry, m.geometry) <> 0
)
SELECT *
FROM c
WHERE geom_vagott IS NOT NULL
    AND ST_IsEmpty(geom_vagott) = 0
-- Kézi használatnál a virtuális réteg párbeszédablakban a geometria oszlopnak a geom_vagott-at add meg.
