# QuébecGISOO

**Project Designer and Developer:** Alireza Adli  
**Institution:** Next-Generation Cities Institute (NGCI), Concordia University

## Overview

quebecgisoo is a Python-based software project for automated geospatial data cleaning, integration, and building-level dataset generation across Québec.

The project is designed and developed by Alireza Adli, at the request of NGCI, to support urban building energy modelling (UBEM), carbon emissions assessment, and urban digital twin development.

## Research Foundation

quebecgisoo builds upon original research by Alireza Adli on geospatial data cleaning, workflow abstraction, and automation.

The project leverages the [citygisoo](https://pypi.org/project/citygisoo/) Python library and extends the geospatial processing methodology developed within the Sabu software framework.

For further information about Sabu:

- [Source Code](https://github.com/demianAdli/sabu)
- [Documentation](https://sabu.demianadli.com/)
- [Original Research Paper](https://www.sciencedirect.com/science/article/pii/S1364815226003555)

## Key Features

- Automated integration and cleaning of heterogeneous geospatial datasets.
- Generation of standardized building-level datasets.
- Forward Sortation Area (FSA)-based workflow execution.
- Process-based parallel computing.
- Command-line interface (CLI).
- REST API through the project source code.
- Extensible workflows for additional geographical areas.

## Requirements

- Python 3.10–3.12
- QGIS with a configured PyQGIS environment
- [citygisoo](https://pypi.org/project/citygisoo/) >= 0.3.2

quebecgisoo has been tested using QGIS 3.44.

QGIS and PyQGIS must be installed and configured separately. Python package dependencies, including citygisoo, are installed automatically through pip.

## Installation

Install quebecgisoo from PyPI using a Python environment with access to PyQGIS:

```bash
pip install quebecgisoo
```

## Configuration

The following environment variables can be used to configure the workflow:

| Environment Variable                | Description                                       |
| ----------------------------------- | ------------------------------------------------- |
| `QUEBEC_GISOO_NRCAN_FSA_DATA_DIR`   | Root directory containing city-specific datasets. |
| `QUEBEC_GISOO_QGIS_PATH`            | QGIS installation path required by the workflow.  |
| `QUEBEC_GISOO_NRCAN_FSA_OUTPUT_DIR` | Optional alternative output directory.            |

Refer to the documentation for dataset preparation, directory structure, and environment configuration.

## Quick Start

Execute the standardization workflow for an individual FSA using a QGIS-enabled Python environment:

```bash
python -B -m quebec_gisoo --component quebec_nrcan_fsa_gisoo --city trois_rivieres --mode standardize --fsa G8V
```

Additional execution options, batch processing, parallel computing, and REST API instructions are available in the documentation.

## Project Scope

The initial development focuses on three Québec cities:

- Gatineau
- Trois-Rivières
- Saint-Jérôme

The long-term objective is to establish a unified, reusable, and extensible Québec-wide geospatial data-processing pipeline.

## Documentation

The project documentation covers installation, datasets, preprocessing, workflow execution, and the Québec-wide expansion strategy.

**[quebecgisoo Documentation](https://quebecgisoo.readthedocs.io/)**

## Source Code

[quebecgisoo – NGCI Gitea](https://ngci.encs.concordia.ca/gitea/a_adli/quebec_gisoo)

## License

This project is released under the Apache License, Version 2.0.

See the [LICENSE](https://ngci.encs.concordia.ca/gitea/a_adli/quebec_gisoo/src/branch/main/LICENSE) file for the complete license terms.

## Contact

**Alireza Adli**  
Email: [alireza.adli4@gmail.com](mailto:alireza.adli4@gmail.com)  
Website: [demianadli.com](https://demianadli.com)
