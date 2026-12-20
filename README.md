# QuébecGISOO

**Project Designer and Developer:** [Alireza Adli](https://demianadli.com/)  
**Institution:** Next-Generation Cities Institute (NGCI), Concordia University

## Overview

QuébecGISOO combines building footprints from Natural Resources Canada (NRCan) with municipal property assessment rolls and land-use data. It produces a standardized building dataset for each Forward Sortation Area (FSA). The first three characters of a Canadian postal code identify its FSA.

The project is designed and developed by Alireza Adli, at the request of NGCI, to support urban building energy modelling (UBEM), carbon emissions assessment, and urban digital twin development.

## Research Foundation

QuébecGISOO builds upon original research by Alireza Adli on geospatial data cleaning, workflow abstraction, and automation.

The project leverages the [citygisoo](https://pypi.org/project/citygisoo/) Python library and extends the geospatial processing methodology developed within the Sabu software framework.

- [Sabu source code](https://github.com/demianAdli/sabu)
- [Sabu documentation](https://sabu.demianadli.com/)
- [Original research paper](https://www.sciencedirect.com/science/article/pii/S1364815226003555)

## Key Features

- Automated integration and cleaning of heterogeneous geospatial datasets.
- Generation of standardized building-level datasets.
- Forward Sortation Area (FSA)-based workflow execution.
- Process-based parallel computing.
- Command-line interface (CLI).
- REST API available from `app.py` in the source repository.
- Extensible workflows for additional geographical areas.

## Supported cities

The `quebec_nrcan_fsa_gisoo` component uses footprints from NRCan's Automatically Extracted Buildings dataset. Version 0.1.0 supports three cities as part of the longer-term goal of Québec-wide coverage.

| City | `--city` value |
| --- | --- |
| Gatineau | `gatineau` |
| Trois-Rivières | `trois_rivieres` |
| Saint-Jérôme | `saint_jerome` |

## Requirements

- Python 3.10–3.12 with access to PyQGIS and the QGIS Processing plugin. QuébecGISOO was tested with QGIS 3.44.
- [CityGISOO](https://pypi.org/project/citygisoo/0.3.2/) pinned to `citygisoo==0.3.2`. Pip installs this dependency automatically.

Install QGIS separately. In your QGIS-enabled shell, check that the Python interpreter can load both modules.

```bash
python -c "import qgis.core, processing"
```

If Python cannot find `processing`, add the QGIS Python plugins directory to `PYTHONPATH`. On OSGeo4W installations, this is typically `<QGIS prefix>/python/plugins`.

## Installation

Use the same Python interpreter to install the PyPI distribution `quebecgisoo`. The Python module and CLI use the name `quebec_gisoo`.

```bash
python -m pip install quebecgisoo
python -m quebec_gisoo --help
```

## Configuration

Set at least one QGIS prefix variable. If your QGIS shell already sets `QGIS_PREFIX_PATH`, you can use it directly.

| Environment variable | Purpose and default |
| --- | --- |
| `QUEBEC_GISOO_QGIS_PATH` | QGIS installation prefix. Takes precedence over `QGIS_PREFIX_PATH`. |
| `QGIS_PREFIX_PATH` | Fallback when the project-specific prefix is unset or blank. |
| `QUEBEC_GISOO_NRCAN_FSA_DATA_DIR` | Parent directory of the `data_<city>` folders. Defaults to `~/quebec_gisoo/data`. |
| `QUEBEC_GISOO_NRCAN_FSA_OUTPUT_DIR` | Optional output root. When set, results go to `<output root>/<city>/<FSA>/`. |
| `LOG_DIR_BASE` | Base directory for logs. Defaults to `~/.quebec_gisoo`. |
| `LOG_FILE_NAME` | Main log file relative to the base directory. Defaults to `logs/quebec_gisoo.log`. |

### Input datasets

Supply four prepared GeoPackages per city. The package does not include the datasets. Replace `<city>` with the identifier from the table above.

```text
<data root>/data_<city>/input_data/
    auto_buildings/auto_height_<city>.gpkg
    role_2025_unit_eval_et_address/roll_<city>.gpkg
    mamh_usage_predo_2026/mamh_<city>_2026.gpkg
    fsa_boundaries/<city>_fsa.gpkg
```

The boundary layer must contain the FSA code in the `g_fsa` field. Two filenames differ from the pattern above. Keep their original spelling.

- Gatineau uses `mamh_usage_predo_2026/mahm_gatineau_2026.gpkg`.
- Trois-Rivières uses `auto_buildings/auto_heigh_trois_rivieres.gpkg`.

## Quick Start

After preparing the Trois-Rivières inputs, run the standardization workflow for FSA `G8V`.

```bash
python -B -m quebec_gisoo --component quebec_nrcan_fsa_gisoo --city trois_rivieres --mode standardize --fsa G8V
```

By default, the workflow writes results to `<data root>/data_<city>/output_data/<FSA>/`. For this example, the `trois_rivieres_G8V_gisoo_standardized/` subdirectory contains the standardized GeoPackage and GeoJSON files.

To process all FSAs for the same city with two workers, replace `--fsa G8V` with `--all-fsas --max-workers 2`. Workers write separate logs under `<LOG_DIR_BASE>/logs/fsa/<component>/<city>/<FSA>.log`.

## Documentation and source code

- [Project overview on Read the Docs](https://quebecgisoo.readthedocs.io/)
- [Changelog](https://github.com/demianAdli/quebec_gisoo/blob/main/CHANGELOG.md)
- [GitHub](https://github.com/demianAdli/quebec_gisoo)
- [NGCI Gitea](https://ngci.encs.concordia.ca/gitea/a_adli/quebec_gisoo)

## License

This project is released under the Apache License, Version 2.0.

See the [LICENSE](https://ngci.encs.concordia.ca/gitea/a_adli/quebec_gisoo/src/branch/main/LICENSE) file for the complete license terms.

## Contact

**Alireza Adli**  
Email: [alireza.adli4@gmail.com](mailto:alireza.adli4@gmail.com)  
Website: [demianadli.com](https://demianadli.com/)
