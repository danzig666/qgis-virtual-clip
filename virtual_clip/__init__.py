# -*- coding: utf-8 -*-
"""Virtual Clip - QGIS plugin entry point."""


def classFactory(iface):  # noqa: N802 (QGIS API name)
    from .plugin import VirtualClipPlugin

    return VirtualClipPlugin(iface)
