# -*- coding: utf-8 -*-
"""Tiny dictionary based translation (English source, Hungarian translation)."""

from qgis.core import QgsApplication

_HU = {
    "Virtual Clip": "Virtuális vágás",
    "Virtual clip…": "Virtuális vágás…",
    "Clip a layer with a polygon layer as a live virtual layer":
        "Réteg levágása poligon réteggel, élő virtuális rétegként",
    "Layer to clip": "Vágandó réteg",
    "Clip (mask) polygon layer": "Vágó (maszk) poligon réteg",
    "Type to search…": "Gépelj a kereséshez…",
    "Operation": "Művelet",
    "Clip – keep the parts inside the mask": "Vágás – a maszkon belüli részek maradnak",
    "Erase – keep the parts outside the mask": "Törlés – a maszkon kívüli részek maradnak",
    "Result layer name": "Eredmény réteg neve",
    "Options": "Beállítások",
    "Hide the original layer": "Eredeti réteg elrejtése",
    "Copy the style of the original layer (symbology, labels, …)":
        "Az eredeti réteg stílusának másolása (szimbólumok, címkék, …)",
    "Use only the currently selected mask polygons (fixed list)":
        "Csak a most kijelölt maszk poligonok használata (rögzített lista)",
    "Repair invalid geometries automatically (recommended)":
        "Hibás geometriák automatikus javítása (ajánlott)",
    "Mask buffer": "Maszk buffer",
    "Negative: the mask shrinks (clipping ends before the mask edge). Positive: the mask grows.":
        "Negatív: a maszk összehúzódik (a vágás a maszk széle előtt véget ér). Pozitív: a maszk megnő.",
    "The layer CRS is geographic: the buffer is measured in degrees!":
        "A réteg vetülete földrajzi: a buffer fokban értendő!",
    "Add the source feature id as unique key (src_fid field, faster lookups)":
        "Forrás elemazonosító hozzáadása egyedi kulcsként (src_fid mező, gyorsabb keresés)",
    "SQL preview": "SQL előnézet",
    "Copy SQL": "SQL másolása",
    "Create": "Létrehozás",
    "Close": "Bezárás",
    "Choose the layer to clip.": "Válaszd ki a vágandó réteget.",
    "Choose the polygon mask layer.": "Válaszd ki a vágó poligon réteget.",
    "The layer to clip and the mask layer must be different.":
        "A vágandó és a vágó réteg nem lehet ugyanaz.",
    "Give the result layer a name.": "Adj nevet az eredmény rétegnek.",
    "The CRSs differ ({0} / {1}): the mask will be transformed on the fly.":
        "A vetületek eltérnek ({0} / {1}): a maszk röptében át lesz transzformálva.",
    "The CRSs differ ({0} / {1}) and cannot be transformed in SQL. Reproject one of the layers first.":
        "A vetületek eltérnek ({0} / {1}), és SQL-ben nem transzformálhatók. Előbb vetítsd át az egyik réteget.",
    "Skipped field(s) with a reserved name: {0}": "Foglalt nevű mező(k) kihagyva: {0}",
    "{0} selected mask polygon(s) will be used.": "{0} kijelölt maszk poligon lesz felhasználva.",
    "Ready: {0} feature(s) will be clipped with {1} mask polygon(s).":
        "Kész: {0} elem lesz vágva {1} maszk poligonnal.",
    "The virtual layer could not be created: {0}": "A virtuális réteg létrehozása nem sikerült: {0}",
    "The mask cannot be transformed to {0} inside the virtual layer engine.":
        "A maszk nem transzformálható ide a virtuális réteg motorjában: {0}.",
    "Layer “{0}” created.": "A(z) „{0}” réteg elkészült.",
    "No clippable layer in the project. Add a point, line or polygon layer and a polygon mask layer.":
        "Nincs vágható réteg a projektben. Adj hozzá egy pont-, vonal- vagy poligonréteget és egy poligon maszkréteget.",
    "_clipped": "_clipped",
    "_erased": "_erased",
}


def _lang():
    try:
        return (QgsApplication.locale() or "en")[:2].lower()
    except Exception:  # pragma: no cover
        return "en"


def tr(text, *args):
    """Translate *text* and format it with *args*."""
    if _lang() == "hu":
        text = _HU.get(text, text)
    return text.format(*args) if args else text
