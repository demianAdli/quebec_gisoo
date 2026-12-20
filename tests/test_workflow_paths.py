"""Configuration checks that do not require PyQGIS or municipal datasets."""

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from quebec_gisoo.logging_setup import configure_service_logging
from quebec_gisoo.quebec_nrcan_fsa_gisoo.workflow_config import get_city_config


class WorkflowPathTests(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        for name in (
                'QUEBEC_GISOO_QGIS_PATH', 'QGIS_PREFIX_PATH',
                'QUEBEC_GISOO_NRCAN_FSA_DATA_DIR',
                'QUEBEC_GISOO_NRCAN_FSA_OUTPUT_DIR',
                'LOG_DIR_BASE', 'LOG_FILE_NAME', 'LOG_SERVICE'):
            os.environ.pop(name, None)

    def test_qgis_prefix_is_resolved_for_each_run(self):
        os.environ['QGIS_PREFIX_PATH'] = 'default'
        os.environ['QUEBEC_GISOO_QGIS_PATH'] = 'custom'
        self.assertEqual(get_city_config('gatineau').qgis_path, 'custom')
        os.environ['QUEBEC_GISOO_QGIS_PATH'] = '  '
        self.assertEqual(get_city_config('gatineau').qgis_path, 'default')

    def test_missing_prefix_identifies_both_options(self):
        with self.assertRaisesRegex(
                ValueError, 'QUEBEC_GISOO_QGIS_PATH.*QGIS_PREFIX_PATH'):
            get_city_config('gatineau')

    def test_default_paths_and_source_filenames(self):
        os.environ['QGIS_PREFIX_PATH'] = 'default'
        for city, nrcan, usage in (
                ('gatineau', 'auto_height_gatineau', 'mahm_gatineau_2026'),
                ('trois_rivieres', 'auto_heigh_trois_rivieres', 'mamh_trois_rivieres_2026'),
                ('saint_jerome', 'auto_height_saint_jerome', 'mamh_saint_jerome_2026')):
            with self.subTest(city=city):
                config = get_city_config(city)
                root = Path.home() / 'quebec_gisoo' / 'data' / f'data_{city}'
                inputs = root / 'input_data'
                self.assertEqual(
                    {key: Path(path) for key, path in config.input_paths.items()},
                    {
                        'nrcan': inputs / 'auto_buildings' / f'{nrcan}.gpkg',
                        'usage': inputs / 'mamh_usage_predo_2026' / f'{usage}.gpkg',
                        'roll': inputs / 'role_2025_unit_eval_et_address' / f'roll_{city}.gpkg',
                        'fsa': inputs / 'fsa_boundaries' / f'{city}_fsa.gpkg',
                    })
                self.assertEqual(Path(config.get_fsa_output_paths_dir('j8t')),
                                 root / 'output_data' / 'J8T')

    def test_custom_roots_keep_city_and_fsa_separate(self):
        os.environ['QGIS_PREFIX_PATH'] = 'default'
        os.environ['QUEBEC_GISOO_NRCAN_FSA_DATA_DIR'] = 'input root'
        os.environ['QUEBEC_GISOO_NRCAN_FSA_OUTPUT_DIR'] = 'output root'
        config = get_city_config('gatineau')
        self.assertEqual(Path(config.input_data_dir),
                         Path('input root') / 'data_gatineau' / 'input_data')
        self.assertEqual(Path(config.get_fsa_output_paths_dir('j8t')),
                         Path('output root') / 'gatineau' / 'J8T')

    @patch('quebec_gisoo.logging_setup.configure_logging')
    def test_logging_defaults_and_overrides(self, configure_logging):
        configure_service_logging('test')
        configure_logging.assert_called_once_with()
        self.assertEqual(Path(os.environ['LOG_DIR_BASE']), Path.home() / '.quebec_gisoo')
        self.assertEqual(os.environ['LOG_FILE_NAME'], 'logs/quebec_gisoo.log')
        os.environ['LOG_DIR_BASE'] = 'custom root'
        os.environ['LOG_FILE_NAME'] = 'custom.log'
        configure_service_logging('test')
        self.assertEqual(os.environ['LOG_DIR_BASE'], 'custom root')
        self.assertEqual(os.environ['LOG_FILE_NAME'], 'custom.log')
