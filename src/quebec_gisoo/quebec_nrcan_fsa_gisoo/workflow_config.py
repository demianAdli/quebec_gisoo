"""
quebec_gisoo package
Municipalities: Gatineau, Trois-Rivieres and Saint-Jerome
workflow_config module

Project Designer and Developer: Alireza Adli
alireza.adli@mail.concordia.ca
alireza.adli4@gmail.com
www.demianadli.com
"""

import os
import re
from dataclasses import dataclass

try:
  from ..cities import normalize_city_name
except ImportError:
  from quebec_gisoo.cities import normalize_city_name


_FSA_PATTERN = re.compile(r'^[A-Z][0-9][A-Z]$')
_DEFAULT_DATA_ROOT = os.path.join(
  os.path.expanduser('~'), 'quebec_gisoo', 'data')
qgis_path=(
  os.getenv('QUEBEC_GISOO_QGIS_PATH')
  or os.getenv('QGIS_PREFIX_PATH'))
STANDARDIZED_DEDUPLICATION_WORK = 'standardized_deduplication_work'

_INPUT_PATH_TEMPLATES = {
  'roll': ('role_2025_unit_eval_et_address', 'roll_{city_name}.gpkg'),
  'nrcan': ('auto_buildings', 'auto_height_{city_name}.gpkg'),
  'usage': ('mamh_usage_predo_2026', 'mamh_{city_name}_2026.gpkg'),
  'fsa': ('fsa_boundaries', '{city_name}_fsa.gpkg'),
}
# Preserve the existing source filenames without renaming external data.
_INPUT_FILENAME_OVERRIDES = {
  'gatineau': {'usage': 'mahm_gatineau_2026.gpkg'},
  'trois_rivieres': {'nrcan': 'auto_heigh_trois_rivieres.gpkg'},
}

nrcan_usage_roll_unnecessary_fields = []

def normalize_fsa(fsa):
  if fsa is None:
    raise ValueError('fsa is required for the NRCAN FSA workflow.')
  if not isinstance(fsa, str):
    raise TypeError('fsa must be a string.')

  normalized_fsa = fsa.strip().upper()
  if not _FSA_PATTERN.match(normalized_fsa):
    raise ValueError(
      'fsa must be a three-character Canadian FSA, for example H3H.')
  return normalized_fsa


@dataclass(frozen=True)
class CityWorkflowConfig:
  """Paths and output templates for one city, independent of other runs."""

  city_name: str
  data_dir: str
  input_data_dir: str
  input_paths: dict[str, str]
  output_paths_dir: str
  output_paths: dict[str, str]
  default_retained_output_keys: frozenset[str]
  qgis_path: str
  fsa_field_name: str = 'g_fsa'

  def get_fsa_output_paths_dir(self, fsa):
    return os.path.join(self.output_paths_dir, normalize_fsa(fsa))


def get_city_config(city_name):
  """Resolve fresh city configuration without reading or creating datasets.

  QUEBEC_GISOO_NRCAN_FSA_DATA_DIR is the shared input root containing
  data_{city_name} directories. QUEBEC_GISOO_NRCAN_FSA_OUTPUT_DIR, if set,
  is a shared output root; outputs go under {root}/{city_name}/{fsa}.
  Otherwise they go under {data_dir}/output_data/{fsa}.
  """
  city_name = normalize_city_name(city_name)
  data_root = os.getenv(
    'QUEBEC_GISOO_NRCAN_FSA_DATA_DIR', _DEFAULT_DATA_ROOT)
  data_dir = os.path.join(data_root, f'data_{city_name}')
  input_data_dir = os.path.join(data_dir, 'input_data')
  filename_overrides = _INPUT_FILENAME_OVERRIDES.get(city_name, {})
  input_paths = {
    key: os.path.join(
      input_data_dir,
      directory,
      filename_overrides.get(key, filename.format(city_name=city_name)))
    for key, (directory, filename) in _INPUT_PATH_TEMPLATES.items()
  }
  output_root = os.getenv('QUEBEC_GISOO_NRCAN_FSA_OUTPUT_DIR')
  output_paths_dir = (
    os.path.join(output_root, city_name) if output_root
    else os.path.join(data_dir, 'output_data'))
  return CityWorkflowConfig(
    city_name=city_name,
    data_dir=data_dir,
    input_data_dir=input_data_dir,
    input_paths=input_paths,
    output_paths_dir=output_paths_dir,
    output_paths={
      key.replace('{city_name}', city_name): value
      for key, value in _OUTPUT_PATH_TEMPLATES.items()
    },
    default_retained_output_keys=frozenset(
      key.replace('{city_name}', city_name)
      for key in _DEFAULT_RETAINED_OUTPUT_KEYS),
    qgis_path=os.getenv('QUEBEC_GISOO_QGIS_PATH', _DEFAULT_QGIS_PATH))


# Preparing a bedding for output data layers paths
_OUTPUT_PATH_TEMPLATES = {
  'fsa_boundary': '',
  'nrcan_preserved': '',
  'nrcan': '',
  'usage': '',
  'roll': '',
  'nrcan_fixed': '',
  'nrcan_preserved_fixed': '',
  'usage_fixed': '',
  'usage_dup_fixed': '',
  'usage_margin_san': '',
  'usage_clean': '',
  'usage_margin': '',
  'usage_only': '',
  'roll_only': '',
  'usage_roll_only_all': '',
  'usage_roll_only': '',
  'usage_roll_only_unique': '',
  'roll_clean': '',
  'usage_roll': '',
  'usage_roll_all': '',
  'usage_roll_all_unresolved': '',
  'usage_roll_unresolved_areas': '',
  'usage_roll_all_unresolved_grouped': '',
  'usage_roll_all_resolved': '',
  'usage_dup_clean': '',
  'inter_nrcan': '',
  'inter_summary': '',
  'summary_joined': '',
  'inter_kept': '',
  'nrcan_joined_summary': '',
  'nrcan_restored': '',
  'dominant_parts': '',
  'nrcan_restored_with_usage_id': '',
  'nrcan_intersected': '',
  'nrcan_intersected_points': '',
  'nrcan_points_resolved': '',
  'nrcan_points_unresolved': '',
  'nrcan_in_usage_roll_points': '',
  'nrcan_unresolved': '',
  'nrcan_unresolved_grouped': '',
  'nrcan_unresolved_preferred': '',
  'nrcan_unresolved_oversized': '',
  'nrcan_unresolved_oversized_projected': '',
  'nrcan_unresolved_subdivided_singleparts': '',
  'nrcan_unresolved_subdivided': '',
  'nrcan_unresolved_original_candidates': '',
  'nrcan_unresolved_candidates': '',
  'usage_roll_nrcan_unresolved_resolved': '',
  'usage_roll_nrcan_unresolved_resolved_cleaned': '',
  'nrcan_usage_roll_with_missing': '',
  'usage_roll_all_only': '',
  'nrcan_usage_roll': '',
  'nrcan_usage_roll_merged': '',
  STANDARDIZED_DEDUPLICATION_WORK: '',
  '{city_name}_{fsa}_gisoo': '',
  '{city_name}_{fsa}_gisoo_standardized': '',
}

# Outputs retained when opt-in cleanup is enabled.
_DEFAULT_RETAINED_OUTPUT_KEYS = frozenset({
  'fsa_boundary',
  'nrcan_fixed',
  'roll',
  'usage_fixed',
  'usage_roll_all_unresolved',
  'usage_roll_unresolved_areas',
  'nrcan_unresolved',
  'nrcan_usage_roll',
  'usage_roll_nrcan_unresolved_resolved',
  '{city_name}_{fsa}_gisoo',
  '{city_name}_{fsa}_gisoo_standardized',
})
