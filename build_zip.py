# -*- coding: utf-8 -*-
"""Build dist/virtual_clip.zip, installable with 'Install from ZIP' in QGIS."""

import os
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
PLUGIN = "virtual_clip"
TARGET = os.path.join(ROOT, "dist", PLUGIN + ".zip")

os.makedirs(os.path.dirname(TARGET), exist_ok=True)
with zipfile.ZipFile(TARGET, "w", zipfile.ZIP_DEFLATED) as archive:
    for folder, dirs, files in os.walk(os.path.join(ROOT, PLUGIN)):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            if name.endswith((".pyc", ".pyo")):
                continue
            path = os.path.join(folder, name)
            archive.write(path, os.path.relpath(path, ROOT).replace(os.sep, "/"))
print(TARGET)
