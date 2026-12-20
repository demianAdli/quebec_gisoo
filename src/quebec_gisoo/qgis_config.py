"""
QuebecGISOO project
Shared QGIS configuration for application workers and workflows.
Project Designer and Developer: Alireza Adli
alireza.adli@mail.concordia.ca
alireza.adli4@gmail.com
www.demianadli.com
"""

import os


def get_qgis_prefix_path():
    """Resolve the QGIS prefix for this run, preferring the project override."""
    for variable in ('QUEBEC_GISOO_QGIS_PATH', 'QGIS_PREFIX_PATH'):
        prefix = os.getenv(variable, '').strip()
        if prefix:
            return prefix
    raise ValueError(
        'Set QUEBEC_GISOO_QGIS_PATH or QGIS_PREFIX_PATH to the QGIS '
        'installation prefix directory before running the workflow.')
