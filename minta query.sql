WITH vagomaszk AS (
    -- A vágóréteg összes poligonja közös vágóterületet alkot.
    SELECT
        ST_Union(geometry) AS geometry
    FROM
        "_sszevont_651e66f7_508a_4d89_a641_c0952cb1a1b9"
    WHERE
        geometry IS NOT NULL
),

vagas AS (
    SELECT
        CastToMultiLinestring(
            ST_CollectionExtract(
                ST_Intersection(
                    vagnivalo.geometry,
                    vagomaszk.geometry
                ),
                2
            )
        ) AS geom_vagott,
        vagnivalo.*
    FROM
        vagomaszk
    CROSS JOIN
        "shp_szintvonal20180510143242933" AS vagnivalo
    WHERE
        vagomaszk.geometry IS NOT NULL
        AND vagnivalo._search_frame_ =
            ST_Envelope(vagomaszk.geometry)
        AND ST_Intersects(
            vagnivalo.geometry,
            vagomaszk.geometry
        ) = 1
)

SELECT
    *
FROM
    vagas
WHERE
    geom_vagott IS NOT NULL
    AND ST_IsEmpty(geom_vagott) = 0;
