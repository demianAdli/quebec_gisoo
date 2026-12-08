"""
quebec_gisoo package
Municipalities: Gatineau, Trois-Rivieres and Saint-Jerome
workflow module
Cleaning and updating buildings by FSA district.

Project Designer and Developer: Alireza Adli
alireza.adli@mail.concordia.ca
alireza.adli4@gmail.com
www.demianadli.com
"""

import argparse
import os
import sys
from collections import Counter
from contextlib import contextmanager
from time import perf_counter

from citygisoo import GeoPackageFeatureProcessor
from citygisoo.geopackage_feature_processor import FieldSpec
from citygisoo.scrub_layer_class import ScrubLayer
from sabu_chassis.logging import configure_logging, get_logger

try:
  from ..cities import SUPPORTED_CITIES, normalize_city_name
  from . import workflow_config
except ImportError:
  from quebec_gisoo.cities import SUPPORTED_CITIES, normalize_city_name
  import workflow_config


logger = get_logger(__name__)


def _log_layer_summary(layer):
  logger.info('%s', layer)


def _ensure_source_id(layer, field_name):
  """Add a missing workflow identifier to a clipped output layer only."""
  if layer.layer.fields().indexFromName(field_name) < 0:
    layer.assign_field_expression(
      target_field=field_name,
      expression="replace(replace(uuid(), '{', ''), '}', '')",
      field_type=10,
      field_length=36)
    logger.info('Generated missing %s identifiers for %s.', field_name, layer.layer_name)


def _resolve_output_key(output_key, fsa):
  return output_key.format(fsa=fsa)


def _create_geopackage_output_paths(output_paths, output_paths_dir, fsa):
  resolved_output_paths = {}
  for output_key in output_paths:
    resolved_key = _resolve_output_key(output_key, fsa)
    output_folder = os.path.join(output_paths_dir, resolved_key)
    os.makedirs(output_folder, exist_ok=True)
    resolved_output_paths[resolved_key] = os.path.join(
      output_folder,
      f'{resolved_key}.gpkg')
  output_paths.clear()
  output_paths.update(resolved_output_paths)


def _load_output_layer(config, output_paths, output_key, fsa, layer_name=None):
  loaded_layer = ScrubLayer(
    config.qgis_path,
    output_paths[output_key],
    layer_name or f'{output_key}_{fsa}')
  loaded_layer.create_spatial_index()
  _log_layer_summary(loaded_layer)
  return loaded_layer


def run_workflow(fsa, *, city_name):
  """Run the NRCAN FSA GISOO cleaning workflow for an explicit city."""
  config = workflow_config.get_city_config(city_name)
  city_name = config.city_name
  city_display_name = city_name.replace('_', '-').title()

  @contextmanager
  def _workflow_step(step_name, fsa):
    step_t0 = perf_counter()
    logger.info(
      'Starting %s %s workflow step: %s.',
      city_display_name,
      fsa,
      step_name)
    try:
      yield
    except Exception:
      logger.exception(
        'Failed %s %s workflow step: %s after %.3fs.',
        city_display_name,
        fsa,
        step_name,
        perf_counter() - step_t0)
      raise
    logger.info(
      'Completed %s %s workflow step: %s in %.3fs.',
      city_display_name,
      fsa,
      step_name,
      perf_counter() - step_t0)

  normalized_fsa = workflow_config.normalize_fsa(fsa)
  output_paths = dict(config.output_paths)
  output_paths_dir = config.get_fsa_output_paths_dir(normalized_fsa)
  processor = GeoPackageFeatureProcessor()
  workflow_t0 = perf_counter()
  logger.info(
    'Starting %s FSA GISOO workflow. FSA=%s Output directory=%s',
    city_display_name,
    normalized_fsa,
    output_paths_dir)

  try:
    with _workflow_step('prepare output folders', normalized_fsa):
      _create_geopackage_output_paths(
        output_paths,
        output_paths_dir,
        normalized_fsa)

    with _workflow_step('load input layers', normalized_fsa):
      roll_city = ScrubLayer(
        config.qgis_path,
        config.input_paths['roll'],
        f'roll_{city_name}')
      nrcan_city = ScrubLayer(
        config.qgis_path,
        config.input_paths['nrcan'],
        f'nrcan_{city_name}')
      usage_city = ScrubLayer(
        config.qgis_path,
        config.input_paths['usage'],
        f'usage_{city_name}')
      fsa_layer = ScrubLayer(
        config.qgis_path,
        config.input_paths['fsa'],
        'fsa_boundaries')
      _log_layer_summary(roll_city)
      _log_layer_summary(nrcan_city)
      _log_layer_summary(usage_city)
      _log_layer_summary(fsa_layer)

    with _workflow_step('extract FSA boundary', normalized_fsa):
      fsa_layer.extract_by_attribute(
        config.fsa_field_name,
        '=',
        normalized_fsa,
        output_paths['fsa_boundary'])
      fsa_boundary = _load_output_layer(
        config,
        output_paths,
        'fsa_boundary',
        normalized_fsa)
      if fsa_boundary.data_count != 1:
        raise ValueError(
          f'Expected exactly one {city_display_name} FSA boundary '
          f'for {normalized_fsa}; '
          f'found {fsa_boundary.data_count}.')

    with _workflow_step('clip input layers to FSA boundary', normalized_fsa):
      nrcan_city.clip_layer(
        fsa_boundary.layer_path,
        output_paths['nrcan'])
      nrcan = _load_output_layer(
        config,
        output_paths,
        'nrcan',
        normalized_fsa,
        layer_name=f'nrcan_clipped_{normalized_fsa}')
      _ensure_source_id(nrcan, 'nrcan_id')

      nrcan.duplicate_layer(output_paths['nrcan_preserved'])
      nrcan_preserved = _load_output_layer(
        config,
        output_paths,
        'nrcan_preserved',
        normalized_fsa)

      roll_city.clip_layer(
        fsa_boundary.layer_path,
        output_paths['roll'])
      roll = _load_output_layer(
        config,
        output_paths,
        'roll',
        normalized_fsa,
        layer_name=f'roll_clipped_{normalized_fsa}')
      _ensure_source_id(roll, 'roll_id')

      usage_city.clip_layer(
        fsa_boundary.layer_path,
        output_paths['usage'])
      usage = _load_output_layer(
        config,
        output_paths,
        'usage',
        normalized_fsa,
        layer_name=f'usage_clipped_{normalized_fsa}')
      _ensure_source_id(usage, 'usage_id')

    with _workflow_step('remove excluded roll codes', normalized_fsa):
      for roll_code in ('9100', '4561', '6242', '4829', '1701'):
        roll.conditional_delete_record('uerl0105a', '=', roll_code)
      roll.data_count = roll.layer.featureCount()
      _log_layer_summary(roll)

    with _workflow_step('fix nrcan geometries', normalized_fsa):
      nrcan.fix_geometries(output_paths['nrcan_fixed'])
      nrcan_fixed = _load_output_layer(
        config,
        output_paths,
        'nrcan_fixed',
        normalized_fsa)

    with _workflow_step('assign nrcan area field', normalized_fsa):
      processor.add_area_field(nrcan_fixed, 'nrcan_area')

    with _workflow_step('duplicate fixed nrcan for preservation', normalized_fsa):
      nrcan_fixed.duplicate_layer(output_paths['nrcan_preserved_fixed'])
      nrcan_preserved_fixed = _load_output_layer(
        config,
        output_paths,
        'nrcan_preserved_fixed',
        normalized_fsa)

    with _workflow_step('fix usage geometries', normalized_fsa):
      usage.fix_geometries(output_paths['usage_fixed'])
      usage_fixed = _load_output_layer(
        config,
        output_paths,
        'usage_fixed',
        normalized_fsa)

    with _workflow_step('remove excluded usage codes', normalized_fsa):
      for usage_code in ('9100', '4561', '6242', '4829', '1701'):
        usage_fixed.conditional_delete_record('g_utilisat', '=', usage_code)
      usage_fixed.data_count = usage_fixed.layer.featureCount()
      _log_layer_summary(usage_fixed)

    with _workflow_step('duplicate filtered usage', normalized_fsa):
      usage_fixed.duplicate_layer(output_paths['usage_dup_fixed'])
      usage_dup_fixed = _load_output_layer(
        config,
        output_paths,
        'usage_dup_fixed',
        normalized_fsa)

    # Procedure: Roll joins Usage Workflow
    with _workflow_step('extract usage records missing from roll',
                        normalized_fsa):
      processor.extract_by_membership(
        source_layer=usage_fixed,
        lookup_layer=roll,
        source_field='g_id_provi',
        lookup_field='id_provinc',
        output_path=output_paths['usage_margin_san'],
        include_matches=False,
        layer_name=f'usage_margin_san_{normalized_fsa}')
      usage_margin_san = _load_output_layer(
        config,
        output_paths,
        'usage_margin_san',
        normalized_fsa)

    with _workflow_step('difference usage with usage margin san',
                        normalized_fsa):
      usage_fixed.difference_layer(
        overlay_layer=usage_margin_san,
        output_path=output_paths['usage_clean'])
      usage_clean = _load_output_layer(
        config,
        output_paths,
        'usage_clean',
        normalized_fsa)

    with _workflow_step('extract usage margin records with provincial id',
                        normalized_fsa):
      processor.extract_where(
        source_layer=usage_margin_san,
        predicate=(
          lambda feature:
          processor.is_not_null_value(feature['g_id_provi'])
          and feature['g_id_provi'] != 'Sans correspondance'),
        output_path=output_paths['usage_margin'],
        layer_name=f'usage_margin_{normalized_fsa}')
      usage_margin = _load_output_layer(
        config,
        output_paths,
        'usage_margin',
        normalized_fsa)

    with _workflow_step('assign usage margin area field', normalized_fsa):
      processor.add_area_field(usage_margin, 'area_ex')

    with _workflow_step('extract usage-only records by area',
                        normalized_fsa):
      processor.extract_where(
        source_layer=usage_margin,
        predicate=(
          lambda feature:
          processor.is_not_null_value(feature['area_ex'])
          and processor.is_not_null_value(feature['g_sup_tota'])
          and float(feature['area_ex']) > 0.9 * float(feature['g_sup_tota'])),
        output_path=output_paths['usage_only'],
        layer_name=f'usage_only_{normalized_fsa}')
      usage_only = _load_output_layer(
        config,
        output_paths,
        'usage_only',
        normalized_fsa)

    with _workflow_step('extract roll records missing from usage',
                        normalized_fsa):
      processor.extract_by_membership(
        source_layer=roll,
        lookup_layer=usage_fixed,
        source_field='id_provinc',
        lookup_field='g_id_provi',
        output_path=output_paths['roll_only'],
        include_matches=False,
        layer_name=f'roll_only_{normalized_fsa}')
      roll_only = _load_output_layer(
        config,
        output_paths,
        'roll_only',
        normalized_fsa)

    with _workflow_step('spatial join usage with roll-only',
                        normalized_fsa):
      usage_fixed.spatial_join_with_predicate(
        joining_layer_path=roll_only.layer_path,
        joined_layer_path=output_paths['usage_roll_only_all'],
        predicate='contains',
        join_method='one-to-many',
        prefix='ro_')
      usage_roll_only_all = _load_output_layer(
        config,
        output_paths,
        'usage_roll_only_all',
        normalized_fsa)

    with _workflow_step('extract usage-roll-only matched records',
                        normalized_fsa):
      processor.extract_where(
        source_layer=usage_roll_only_all,
        predicate=(
          lambda feature:
          processor.is_not_null_value(feature['ro_roll_id'])),
        output_path=output_paths['usage_roll_only'],
        layer_name=f'usage_roll_only_{normalized_fsa}')
      usage_roll_only = _load_output_layer(
        config,
        output_paths,
        'usage_roll_only',
        normalized_fsa)

    with _workflow_step('extract unique usage-roll-only records',
                        normalized_fsa):
      processor.extract_unique_by_field(
        source_layer=usage_roll_only,
        field_name='ro_id_provinc',
        output_path=output_paths['usage_roll_only_unique'],
        include_null=False,
        layer_name=f'usage_roll_only_unique_{normalized_fsa}')
      usage_roll_only_unique = _load_output_layer(
        config,
        output_paths,
        'usage_roll_only_unique',
        normalized_fsa)

    with _workflow_step('difference roll with roll-only', normalized_fsa):
      roll.difference_layer(
        overlay_layer=roll_only,
        output_path=output_paths['roll_clean'])
      roll_clean = _load_output_layer(
        config,
        output_paths,
        'roll_clean',
        normalized_fsa)

    with _workflow_step('duplicate roll provincial id field',
                        normalized_fsa):
      roll_clean.duplicate_text_field(
        source_field='id_provinc',
        target_field='r_id_provinc',
        field_length=36)

    with _workflow_step('join usage clean with roll clean',
                        normalized_fsa):
      usage_clean.add_layer_join(
        joining_layer_path=roll_clean.layer_path,
        joining_layer_name=roll_clean.layer_name,
        join_field='r_id_provinc',
        target_field='g_id_provi',
        prefix='r_',
        output_path=output_paths['usage_roll'])
      usage_roll = _load_output_layer(
        config,
        output_paths,
        'usage_roll',
        normalized_fsa)

    with _workflow_step('merge usage roll layers', normalized_fsa):
      ScrubLayer.merge_layer_paths(
        layer_paths=[
          usage_roll.layer_path,
          usage_only.layer_path,
          usage_roll_only_unique.layer_path,
        ],
        output_path=output_paths['usage_roll_all'])
      usage_roll_all = _load_output_layer(
        config,
        output_paths,
        'usage_roll_all',
        normalized_fsa)

    with _workflow_step('assign usage roll uuid field', normalized_fsa):
      usage_roll_all.assign_field_expression(
        target_field='usage_roll_id',
        expression="replace(replace(uuid(), '{', ''), '}', '')",
        field_type=10,
        field_length=36)

    # Procedure: NRCan Intersection by Usage begins from here.
    with _workflow_step('delete duplicate usage geometries', normalized_fsa):
      usage_dup_fixed.delete_duplicate_geometries(
        output_paths['usage_dup_clean'])
      clean_usage_dup = _load_output_layer(
        config,
        output_paths,
        'usage_dup_clean',
        normalized_fsa)

    with _workflow_step('intersect nrcan with clean usage duplicate',
                        normalized_fsa):
      nrcan_fixed.intersection_layer(
        overlay_layer=clean_usage_dup,
        output_path=output_paths['inter_nrcan'],
        overlay_fields=['usage_id'])
      inter_nrcan = _load_output_layer(
        config,
        output_paths,
        'inter_nrcan',
        normalized_fsa)

    with _workflow_step('assign inter nrcan area field', normalized_fsa):
      processor.add_area_field(inter_nrcan, 'inter_area')

    with _workflow_step('assign inter nrcan area ratio field',
                        normalized_fsa):
      processor.add_ratio_field(
        inter_nrcan,
        target_field='area_ratio',
        numerator_field='inter_area',
        denominator_field='nrcan_area')

    with _workflow_step('summarize inter nrcan by nrcan id',
                        normalized_fsa):
      processor.aggregate_by_group(
        source_layer=inter_nrcan,
        group_field='nrcan_id',
        aggregates=[
          {
            'output_field': 'nrcan_id',
            'aggregate_function': 'first_value',
            'input_field': 'nrcan_id',
            'field_type': 10,
          },
          {
            'output_field': 'number_parts',
            'aggregate_function': 'count',
            'input_field': 'nrcan_id',
            'field_type': 2,
          },
          {
            'output_field': 'min_inter_area',
            'aggregate_function': 'minimum',
            'input_field': 'inter_area',
            'field_type': 6,
          },
          {
            'output_field': 'max_inter_area',
            'aggregate_function': 'maximum',
            'input_field': 'inter_area',
            'field_type': 6,
          },
          {
            'output_field': 'max_area_ratio',
            'aggregate_function': 'maximum',
            'input_field': 'area_ratio',
            'field_type': 6,
          },
          {
            'output_field': 'nrcan_area',
            'aggregate_function': 'first_value',
            'input_field': 'nrcan_area',
            'field_type': 6,
          },
          {
            'output_field': 'sum_inter_area',
            'aggregate_function': 'sum',
            'input_field': 'inter_area',
            'field_type': 6,
          },
          {
            'output_field': 'sum_area_ratio',
            'aggregate_function': 'sum',
            'input_field': 'area_ratio',
            'field_type': 6,
          },
        ],
        output_path=output_paths['inter_summary'],
        layer_name=f'inter_summary_{normalized_fsa}')
      inter_summary = _load_output_layer(
        config,
        output_paths,
        'inter_summary',
        normalized_fsa)

    with _workflow_step('assign inter summary restore group field',
                        normalized_fsa):
      inter_summary.assign_field_expression(
        target_field='restore_group',
        expression=(
          'CASE\n'
          'WHEN\n'
          '    "number_parts" > 1\n'
          '    AND "min_inter_area" < 30\n'
          '    AND "max_area_ratio" >= 0.70\n'
          'THEN 1\n'
          'WHEN\n'
          '    "number_parts" >= 3\n'
          '    AND "nrcan_area" <= 75\n'
          '    AND "max_inter_area" < 30\n'
          '    AND "sum_area_ratio" >= 0.95\n'
          'THEN 1\n'
          'ELSE 0\n'
          'END'),
        field_type=2)

    with _workflow_step('assign inter summary restore reason field',
                        normalized_fsa):
      inter_summary.assign_field_expression(
        target_field='restore_reason',
        expression=(
          'CASE\n'
          'WHEN\n'
          '    "number_parts" > 1\n'
          '    AND "min_inter_area" < 30\n'
          '    AND "max_area_ratio" >= 0.70\n'
          "THEN 'dominant_piece'\n"
          'WHEN\n'
          '    "number_parts" >= 3\n'
          '    AND "nrcan_area" <= 75\n'
          '    AND "max_inter_area" < 30\n'
          '    AND "sum_area_ratio" >= 0.95\n'
          "THEN 'small_building_multi_split'\n"
          "ELSE 'keep'\n"
          'END'),
        field_type=10,
        field_length=32)

    with _workflow_step('join inter summary with inter nrcan',
                        normalized_fsa):
      inter_nrcan.field_join(
        joining_layer_path=inter_summary.layer_path,
        joining_layer_name=inter_summary.layer_name,
        target_field='nrcan_id',
        join_field='nrcan_id',
        join_fields=[
          'restore_group',
          'restore_reason',
          'number_parts',
          'min_inter_area',
          'max_inter_area',
          'max_area_ratio',
        ],
        prefix='sum_',
        output_path=output_paths['summary_joined'],
        selected_features_only=False,
        joining_selected_features_only=False,
        join_method='first match',
        discard_nonmatching=False)
      summary_joined = _load_output_layer(
        config,
        output_paths,
        'summary_joined',
        normalized_fsa)

    with _workflow_step('extract kept summary joined records',
                        normalized_fsa):
      processor.extract_where(
        source_layer=summary_joined,
        predicate=(
          lambda feature:
          feature['sum_restore_group'] == 0
          or processor.is_null_value(feature['sum_restore_group'])),
        output_path=output_paths['inter_kept'],
        layer_name=f'inter_kept_{normalized_fsa}')
      inter_kept = _load_output_layer(
        config,
        output_paths,
        'inter_kept',
        normalized_fsa)

    with _workflow_step('join nrcan with inter summary', normalized_fsa):
      nrcan_preserved_fixed.field_join(
        joining_layer_path=inter_summary.layer_path,
        joining_layer_name=inter_summary.layer_name,
        target_field='nrcan_id',
        join_field='nrcan_id',
        join_fields=[
          'restore_group',
          'restore_reason',
        ],
        output_path=output_paths['nrcan_joined_summary'])
      nrcan_joined_summary = _load_output_layer(
        config,
        output_paths,
        'nrcan_joined_summary',
        normalized_fsa)

    with _workflow_step('extract nrcan restored records', normalized_fsa):
      processor.extract_where(
        source_layer=nrcan_joined_summary,
        predicate=(
          lambda feature:
          feature['restore_group'] == 1),
        output_path=output_paths['nrcan_restored'],
        layer_name=f'nrcan_restored_{normalized_fsa}')
      nrcan_restored = _load_output_layer(
        config,
        output_paths,
        'nrcan_restored',
        normalized_fsa)

    with _workflow_step('extract dominant summary joined parts',
                        normalized_fsa):
      processor.extract_where(
        source_layer=summary_joined,
        predicate=(
          lambda feature:
          feature['sum_restore_group'] == 1
          and feature['inter_area'] == feature['sum_max_inter_area']),
        output_path=output_paths['dominant_parts'],
        layer_name=f'dominant_parts_{normalized_fsa}')
      dominant_parts = _load_output_layer(
        config,
        output_paths,
        'dominant_parts',
        normalized_fsa)

    with _workflow_step('join nrcan restored with dominant usage id',
                        normalized_fsa):
      nrcan_restored.field_join(
        joining_layer_path=dominant_parts.layer_path,
        joining_layer_name=dominant_parts.layer_name,
        target_field='nrcan_id',
        join_field='nrcan_id',
        join_fields=['usage_id'],
        output_path=output_paths['nrcan_restored_with_usage_id'])
      nrcan_restored_with_usage_id = _load_output_layer(
        config,
        output_paths,
        'nrcan_restored_with_usage_id',
        normalized_fsa)

    with _workflow_step('merge kept and restored nrcan intersections',
                        normalized_fsa):
      nrcan_intersected_layer_name = (
        f'c_nrcan_intersected_{normalized_fsa}')
      ScrubLayer.merge_layer_paths(
        layer_paths=[
          inter_kept.layer_path,
          nrcan_restored_with_usage_id.layer_path,
        ],
        output_path=output_paths['nrcan_intersected'])
      nrcan_intersected = _load_output_layer(
        config,
        output_paths,
        'nrcan_intersected',
        normalized_fsa,
        layer_name=nrcan_intersected_layer_name)

    # Procedure: Joining usage_roll_all attributes to the
    # nrcan_intersected features

    with _workflow_step('assign nrcan intersected uuid field',
                        normalized_fsa):
      nrcan_intersected.assign_field_expression(
        target_field='nrcan_in_id',
        expression="replace(replace(uuid(), '{', ''), '}', '')",
        field_type=10,
        field_length=36)

    with _workflow_step('create nrcan intersected points', normalized_fsa):
      nrcan_intersected.point_on_surface(
        output_path=output_paths['nrcan_intersected_points'])
      nrcan_intersected_points = _load_output_layer(
        config,
        output_paths,
        'nrcan_intersected_points',
        normalized_fsa,
        layer_name='nrcan_intersected_points')

    with _workflow_step('count identical usage roll geometries', normalized_fsa):
      usage_roll_all.assign_field_expression(
        target_field='identical_count',
        expression=(
          'array_length(\n'
          '    overlay_equals(\n'
          f"        '{usage_roll_all.layer_name}',\n"
          '        "usage_roll_id"\n'
          '    )\n'
          ') + 1'),
        field_type=2)

    # Treat null function values as resolved so the two extracts are exhaustive.
    unresolved_usage_roll_expression = (
      'coalesce("identical_count" > 1 '
      'AND "r_uerl0105a" = \'1211\', FALSE)')

    with _workflow_step('extract unresolved usage roll records', normalized_fsa):
      usage_roll_all.extract_by_expression(
        expression=unresolved_usage_roll_expression,
        output_path=output_paths['usage_roll_all_unresolved'])
      usage_roll_all_unresolved = _load_output_layer(
        config,
        output_paths,
        'usage_roll_all_unresolved',
        normalized_fsa)

    with _workflow_step('extract resolved usage roll records', normalized_fsa):
      usage_roll_all.extract_by_expression(
        expression=f'NOT ({unresolved_usage_roll_expression})',
        output_path=output_paths['usage_roll_all_resolved'])
      usage_roll_all_resolved = _load_output_layer(
        config,
        output_paths,
        'usage_roll_all_resolved',
        normalized_fsa)

    with _workflow_step('extract resolved nrcan points', normalized_fsa):
      nrcan_intersected_points.extract_by_expression(
        expression=(
          f"NOT overlay_within('{usage_roll_all_unresolved.layer_name}')"),
        output_path=output_paths['nrcan_points_resolved'])
      nrcan_points_resolved = _load_output_layer(
        config,
        output_paths,
        'nrcan_points_resolved',
        normalized_fsa)

    with _workflow_step('extract unresolved nrcan points', normalized_fsa):
      nrcan_intersected_points.extract_by_location(
        comparing_layer=usage_roll_all_unresolved,
        output_path=output_paths['nrcan_points_unresolved'],
        predicate='within')
      nrcan_points_unresolved = _load_output_layer(
        config,
        output_paths,
        'nrcan_points_unresolved',
        normalized_fsa)

    with _workflow_step('spatial join resolved nrcan points with usage roll',
                        normalized_fsa):
      nrcan_points_resolved.spatial_join_with_predicate(
        joining_layer_path=usage_roll_all_resolved.layer_path,
        joined_layer_path=output_paths['nrcan_in_usage_roll_points'],
        predicate='within',
        join_method='one-to-many',
        prefix='ur_')
      nrcan_in_usage_roll_points = _load_output_layer(
        config,
        output_paths,
        'nrcan_in_usage_roll_points',
        normalized_fsa)

    nrcan_geometry_expression = (
      "geometry(\n"
      "    get_feature(\n"
      f"        '{nrcan_intersected_layer_name}',\n"
      "        'nrcan_in_id',\n"
      "        attribute(@feature, 'nrcan_in_id')\n"
      "    )\n"
      ")")

    with _workflow_step('restore unresolved nrcan footprints', normalized_fsa):
      nrcan_points_unresolved.geometry_by_expression(
        expression=nrcan_geometry_expression,
        output_path=output_paths['nrcan_unresolved'],
        output_geometry_type='polygon')
      nrcan_unresolved = _load_output_layer(
        config,
        output_paths,
        'nrcan_unresolved',
        normalized_fsa)

    with _workflow_step('restore nrcan geometry on usage roll points',
                        normalized_fsa):
      nrcan_in_usage_roll_points.geometry_by_expression(
        expression=nrcan_geometry_expression,
        output_path=output_paths['nrcan_usage_roll_with_missing'],
        output_geometry_type='polygon')
      nrcan_usage_roll_with_missing = _load_output_layer(
        config,
        output_paths,
        'nrcan_usage_roll_with_missing',
        normalized_fsa,
        layer_name='nrcan_usage_roll_with_missing')

    with _workflow_step('extract usage roll missing nrcan geometry',
                        normalized_fsa):
      processor.extract_by_membership(
        source_layer=usage_roll_all_resolved,
        lookup_layer=nrcan_usage_roll_with_missing,
        source_field='id_provinc',
        lookup_field='ur_id_provinc',
        output_path=output_paths['usage_roll_all_only'],
        include_matches=False,
        layer_name=f'usage_roll_all_only_{normalized_fsa}')
      usage_roll_all_only = _load_output_layer(
        config,
        output_paths,
        'usage_roll_all_only',
        normalized_fsa)

    with _workflow_step('merge nrcan usage roll layers',
                        normalized_fsa):
      ScrubLayer.merge_layer_paths(
        layer_paths=[
          nrcan_usage_roll_with_missing.layer_path,
          usage_roll_all_only.layer_path,
        ],
        output_path=output_paths['nrcan_usage_roll'])
      nrcan_usage_roll = _load_output_layer(
        config,
        output_paths,
        'nrcan_usage_roll',
        normalized_fsa)

    with _workflow_step('extract distinct unresolved usage roll areas',
                        normalized_fsa):
      usage_roll_all_unresolved.delete_duplicate_geometries(
        output_path=output_paths['usage_roll_unresolved_areas'])
      usage_roll_unresolved_areas = _load_output_layer(
        config,
        output_paths,
        'usage_roll_unresolved_areas',
        normalized_fsa)

    with _workflow_step('assign unresolved usage roll area group IDs',
                        normalized_fsa):
      if not usage_roll_all_unresolved.find_missing_fields(['group_id']):
        raise ValueError('Unresolved Usage-Roll already contains a group_id field.')
      usage_roll_unresolved_areas.assign_field_expression(
        target_field='group_id',
        expression='$id',
        field_type=4)

      usage_roll_all_unresolved.spatial_join_with_predicate(
        joining_layer_path=usage_roll_unresolved_areas.layer_path,
        joined_layer_path=output_paths['usage_roll_all_unresolved_grouped'],
        predicate='equal',
        join_method='one-to-one-first',
        join_fields=['group_id'])
      usage_roll_all_unresolved_grouped = _load_output_layer(
        config,
        output_paths,
        'usage_roll_all_unresolved_grouped',
        normalized_fsa)

    with _workflow_step('intersect unresolved nrcan footprints with grouped areas',
                        normalized_fsa):
      if not nrcan_unresolved.find_missing_fields(['group_id']):
        raise ValueError('Unresolved NRCan already contains a group_id field.')
      nrcan_unresolved.intersection_layer(
        overlay_layer=usage_roll_unresolved_areas,
        output_path=output_paths['nrcan_unresolved_grouped'],
        overlay_fields=['group_id'])
      nrcan_unresolved_grouped = _load_output_layer(
        config,
        output_paths,
        'nrcan_unresolved_grouped',
        normalized_fsa)

    with _workflow_step('extract preferred unresolved nrcan footprints',
                        normalized_fsa):
      nrcan_unresolved_grouped.extract_by_expression(
        expression='"bldgarea" >= 50 AND "bldgarea" <= 100',
        output_path=output_paths['nrcan_unresolved_preferred'])
      nrcan_unresolved_preferred = _load_output_layer(
        config,
        output_paths,
        'nrcan_unresolved_preferred',
        normalized_fsa)

    with _workflow_step('calculate required unresolved footprint counts',
                        normalized_fsa):
      usage_roll_unresolved_areas.assign_field_expression(
        target_field='required_count',
        expression=(
          'max(0, '
          'coalesce(aggregate('
          f"'{usage_roll_all_unresolved_grouped.layer.id()}', 'count', \"group_id\", "
          'filter:="group_id" = attribute(@parent, \'group_id\')), 0) - '
          'coalesce(aggregate('
          f"'{nrcan_unresolved_preferred.layer.id()}', 'count', \"group_id\", "
          'filter:="group_id" = attribute(@parent, \'group_id\')), 0))'
        ),
        field_type=4)

    with _workflow_step('prepare oversized unresolved nrcan footprints',
                        normalized_fsa):
      nrcan_unresolved_grouped.extract_by_expression(
        expression='"bldgarea" > 140',
        output_path=output_paths['nrcan_unresolved_oversized'])
      nrcan_unresolved_oversized = _load_output_layer(
        config,
        output_paths,
        'nrcan_unresolved_oversized',
        normalized_fsa)
      nrcan_unresolved_oversized.assign_field_expression(
        target_field='div_int',
        expression='floor("bldgarea" / 70)',
        field_type=4)

    with _workflow_step('subdivide oversized unresolved nrcan footprints',
                        normalized_fsa):
      nrcan_unresolved_oversized.reproject_layer(
        target_crs='EPSG:32189',
        output_path=output_paths['nrcan_unresolved_oversized_projected'],
        source_fid_field='subdivision_source_fid')
      nrcan_unresolved_oversized_projected = _load_output_layer(
        config,
        output_paths,
        'nrcan_unresolved_oversized_projected',
        normalized_fsa)
      nrcan_unresolved_oversized_projected.subdivide_polygons_by_count(
        count_field='div_int',
        output_path=output_paths['nrcan_unresolved_subdivided'],
        validate_coverage=True,
        area_abs_tol_m2=1e-6,
        inspection_mode=False)
      nrcan_unresolved_subdivided = _load_output_layer(
        config,
        output_paths,
        'nrcan_unresolved_subdivided',
        normalized_fsa)

    with _workflow_step('convert subdivided unresolved footprints to singleparts',
                        normalized_fsa):
      nrcan_unresolved_subdivided.multipart_to_singleparts(
        output_paths['nrcan_unresolved_subdivided_singleparts'])
      nrcan_unresolved_subdivided_singleparts = _load_output_layer(
        config,
        output_paths,
        'nrcan_unresolved_subdivided_singleparts',
        normalized_fsa)

    with _workflow_step('calculate subdivided unresolved footprint areas',
                        normalized_fsa):
      processor.add_area_field(
        nrcan_unresolved_subdivided_singleparts, 'resolving_areas')

    with _workflow_step('sort unresolved usage roll records by area group',
                        normalized_fsa):
      sorted_usage_roll_features = processor.sorted_features(
        source_layer=usage_roll_all_unresolved_grouped,
        key=lambda feature: (feature['group_id'],
                            -float(feature['r_uerl0308a'])))

    with _workflow_step('extract original unresolved nrcan candidates',
                        normalized_fsa):
      nrcan_unresolved_grouped.extract_by_expression(
        expression='"bldgarea" <= 140',
        output_path=output_paths['nrcan_unresolved_original_candidates'])
      nrcan_unresolved_original_candidates = _load_output_layer(
        config,
        output_paths,
        'nrcan_unresolved_original_candidates',
        normalized_fsa)

    with _workflow_step('merge unresolved nrcan candidates and calculate areas',
                        normalized_fsa):
      ScrubLayer.merge_layer_paths(
        layer_paths=[
          nrcan_unresolved_original_candidates.layer_path,
          nrcan_unresolved_subdivided_singleparts.layer_path,
        ],
        output_path=output_paths['nrcan_unresolved_candidates'],
        crs='EPSG:32189')
      nrcan_unresolved_candidates = _load_output_layer(
        config,
        output_paths,
        'nrcan_unresolved_candidates',
        normalized_fsa)
      processor.add_area_field(
        nrcan_unresolved_candidates, 'resolving_areas', overwrite=True)

    with _workflow_step('sort unresolved nrcan candidates by area group and size',
                        normalized_fsa):
      sorted_nrcan_features = processor.sorted_features(
        source_layer=nrcan_unresolved_candidates,
        key=lambda feature: (
          feature['group_id'],
          0 if 50 <= feature['resolving_areas'] <= 100 else
          1 if feature['resolving_areas'] > 100 else
          2 if 40 <= feature['resolving_areas'] < 50 else 3,
          -float(feature['resolving_areas'])))

    with _workflow_step('check unresolved nrcan footprint shortages by area group',
                        normalized_fsa):
      usage_roll_counts = Counter(
        feature['group_id'] for feature in sorted_usage_roll_features)
      nrcan_candidate_counts = Counter(
        feature['group_id'] for feature in sorted_nrcan_features)
      footprint_shortages = {}
      for group_id, required_count in usage_roll_counts.items():
        available_count = nrcan_candidate_counts[group_id]
        shortage = required_count - available_count
        if shortage > 0:
          footprint_shortages[group_id] = shortage
          logger.warning(
            '%s %s unresolved NRCan footprint shortage for group %s. '
            'Required=%d Available=%d Shortage=%d.',
            city_display_name, normalized_fsa, group_id,
            required_count, available_count, shortage)

    synthetic_nrcan_features = []
    if footprint_shortages:
      with _workflow_step('fill unresolved nrcan footprint shortages by area group',
                          normalized_fsa):
        def is_eligible_nrcan_donor(feature):
          return (processor.is_null_value(feature['subdivision_source_fid'])
                  and 60 <= feature['resolving_areas'] <= 90)

        eligible_donor_counts = Counter(
          feature['group_id'] for feature in sorted_nrcan_features
          if feature['group_id'] in footprint_shortages and is_eligible_nrcan_donor(feature))
        synthetic_nrcan_features = nrcan_unresolved_candidates.translated_copies_by_group(
          sorted_nrcan_features,
          group_field='group_id',
          copy_counts=footprint_shortages,
          is_eligible=is_eligible_nrcan_donor)
        sorted_nrcan_features.extend(synthetic_nrcan_features)
        for group_id, shortage in footprint_shortages.items():
          logger.info(
            '%s %s filled NRCan footprint shortage for group %s. '
            'Shortage=%d Eligible donors=%d Copies created=%d.',
            city_display_name, normalized_fsa, group_id,
            shortage, eligible_donor_counts[group_id], shortage)

    with _workflow_step('pair unresolved usage roll and nrcan features by area group',
                        normalized_fsa):
      matched_unresolved_features = processor.pair_features_by_group(
        source_features=sorted_usage_roll_features,
        candidate_features=sorted_nrcan_features,
        source_group_field='group_id',
        candidate_group_field='group_id')

    with _workflow_step('write paired unresolved usage roll and nrcan features',
                        normalized_fsa):
      usage_roll_all_unresolved_grouped.join_paired_features(
        pairs=matched_unresolved_features,
        paired_layer=nrcan_unresolved_candidates,
        output_path=output_paths['usage_roll_nrcan_unresolved_resolved'],
        prefix='nrcan_',
        geometry_from='paired',
        overwrite=True)
      usage_roll_nrcan_unresolved_resolved = _load_output_layer(
        config,
        output_paths,
        'usage_roll_nrcan_unresolved_resolved',
        normalized_fsa)

    with _workflow_step('prepare cleaned unresolved records', normalized_fsa):
      cleaned_output_key = 'usage_roll_nrcan_unresolved_resolved_cleaned'
      usage_roll_nrcan_unresolved_resolved.duplicate_layer(
        output_paths[cleaned_output_key])
      usage_roll_nrcan_unresolved_resolved_cleaned = _load_output_layer(
        config,
        output_paths,
        cleaned_output_key,
        normalized_fsa)

    with _workflow_step('replace unresolved nrcan building areas', normalized_fsa):
      usage_roll_nrcan_unresolved_resolved_cleaned.assign_field_expression(
        target_field='nrcan_bldgarea',
        expression='"nrcan_resolving_areas"')

    with _workflow_step('assign nrcan footprint origin', normalized_fsa):
      synthetic_feature_refs = {id(feature) for feature in synthetic_nrcan_features}
      synthetic_usage_roll_ids = {
        usage_roll_feature['usage_roll_id']
        for usage_roll_feature, nrcan_feature in matched_unresolved_features
        if id(nrcan_feature) in synthetic_feature_refs
      }

      def unresolved_footprint_origin(feature):
        if feature['usage_roll_id'] in synthetic_usage_roll_ids:
          return 'synthetic'
        if processor.is_null_value(feature['nrcan_subdivision_source_fid']):
          return 'original'
        return 'subdivided'

      footprint_origin_field = FieldSpec('footprint_origin', field_type=10, length=10)
      processor.add_calculated_field(
        usage_roll_nrcan_unresolved_resolved_cleaned,
        footprint_origin_field,
        unresolved_footprint_origin)
      processor.add_calculated_field(
        nrcan_usage_roll,
        footprint_origin_field,
        lambda feature: None if processor.is_null_value(feature['nrcan_in_id']) else 'original')

    with _workflow_step('remove unresolved resolution fields', normalized_fsa):
      usage_roll_nrcan_unresolved_resolved_cleaned.field_schema_manager.drop_fields(
        fields_to_drop=[
          'nrcan_usage_id',
          'nrcan_layer',
          'nrcan_path',
          'nrcan_fid',
          'required_count',
          'group_id',
          'nrcan_group_id',
          'nrcan_div_int',
          'nrcan_subdivision_source_fid',
          'nrcan__subdivision_fid',
          'nrcan_resolving_areas',
          '_citygisoo_fid',
        ],
        strict=False)

    with _workflow_step('rename cleaned unresolved fields', normalized_fsa):
      unresolved_schema = (
        usage_roll_nrcan_unresolved_resolved_cleaned.field_schema_manager)
      unresolved_field_renames = {}
      for field_name in unresolved_schema.list_fields():
        if field_name.startswith('r_') or field_name in (
                'g_utilisat', 'g_sup_tota', 'g_id_provi'):
          unresolved_field_renames[field_name] = f'ur_{field_name}'
        elif field_name.startswith('nrcan_'):
          unresolved_field_renames[field_name] = field_name[len('nrcan_'):]
      unresolved_schema.rename_fields(unresolved_field_renames)

    with _workflow_step('remove fields exclusive to cleaned unresolved records',
                        normalized_fsa):
      nrcan_usage_roll_fields = set(
        nrcan_usage_roll.field_schema_manager.list_fields())
      unresolved_schema.drop_fields([
        field_name for field_name in unresolved_schema.list_fields()
        if field_name not in nrcan_usage_roll_fields
      ])

    with _workflow_step('merge cleaned unresolved records with nrcan usage roll',
                        normalized_fsa):
      ScrubLayer.merge_layer_paths(
        layer_paths=[
          nrcan_usage_roll.layer_path,
          usage_roll_nrcan_unresolved_resolved_cleaned.layer_path,
        ],
        output_path=output_paths['nrcan_usage_roll_merged'])
      nrcan_usage_roll = _load_output_layer(
        config,
        output_paths,
        'nrcan_usage_roll_merged',
        normalized_fsa)

    with _workflow_step('assign nrcan usage roll FSA field',
                        normalized_fsa):
      nrcan_usage_roll.assign_field_expression(
        target_field='FSA',
        expression=f"'{normalized_fsa}'",
        field_type=10,
        field_length=3)

    with _workflow_step('assign nrcan usage roll citygisoo id field',
                        normalized_fsa):
      nrcan_usage_roll.assign_field_expression(
        target_field='citygisoo_id',
        expression="replace(replace(uuid(), '{', ''), '}', '')",
        field_type=10,
        field_length=36)

    with _workflow_step('assign nrcan usage roll citygisoo area field',
                        normalized_fsa):
      processor.add_area_field(nrcan_usage_roll, 'citygisoo_area')

    with _workflow_step('remove nrcan usage roll features below minimum area',
                        normalized_fsa):
      minimum_citygisoo_area = 25  # Square metres.
      nrcan_usage_roll.conditional_delete_record(
        'citygisoo_area', '<', minimum_citygisoo_area)
      nrcan_usage_roll.data_count = nrcan_usage_roll.layer.featureCount()
      _log_layer_summary(nrcan_usage_roll)

    with _workflow_step('assign nrcan usage roll processing tool field',
                        normalized_fsa):
      nrcan_usage_roll.assign_field_expression(
        target_field='processing_tool',
        expression="'citygisoo'",
        field_type=10,
        field_length=32)

    with _workflow_step('assign nrcan usage roll processed by field',
                        normalized_fsa):
      nrcan_usage_roll.assign_field_expression(
        target_field='processed_by',
        expression="'Sabu GIS Cities'",
        field_type=10,
        field_length=32)

    final_output_key = f'{city_name}_{normalized_fsa}_gisoo'
    with _workflow_step('create finalized GISOO layer', normalized_fsa):
      processor.extract_where(
        source_layer=nrcan_usage_roll,
        predicate=lambda feature: True,
        output_path=output_paths[final_output_key],
        layer_name=final_output_key)
      finalized_layer = _load_output_layer(
        config,
        output_paths,
        final_output_key,
        normalized_fsa,
        layer_name=final_output_key)

  except Exception:
    logger.exception(
      '%s FSA GISOO workflow failed. FSA=%s',
      city_display_name,
      normalized_fsa)
    raise

  output_path = finalized_layer.layer_path
  logger.info(
    'Completed %s FSA GISOO workflow. FSA=%s Output=%s Elapsed=%.3fs',
    city_display_name,
    normalized_fsa,
    output_path,
    perf_counter() - workflow_t0)
  return output_path


def _build_parser():
  parser = argparse.ArgumentParser(
    description='Run the NRCAN FSA GISOO workflow directly.')
  parser.add_argument(
    '--city',
    dest='city_name',
    required=True,
    metavar='CITY',
    help='City identifier: ' + ', '.join(SUPPORTED_CITIES) + '.')
  parser.add_argument(
    '--fsa',
    required=True,
    help='Three-character Canadian FSA, for example J8T.')
  parser.add_argument(
    '--cleanup-outputs',
    action='store_true',
    help=(
      'Delete unretained intermediate datasets after a successful run. '
      'By default, every generated output is kept.'))
  parser.add_argument(
    '--keep-output',
    action='append',
    default=None,
    metavar='OUTPUT_KEY',
    help=(
      'Additional workflow output key to retain when cleanup is enabled. '
      'Repeat this option to retain multiple outputs.'))
  return parser


def main(argv=None):
  configure_logging()
  parser = _build_parser()
  args = parser.parse_args(argv)
  try:
    args.city_name = normalize_city_name(args.city_name)
  except ValueError as exc:
    parser.error(str(exc))
  if args.keep_output and not args.cleanup_outputs:
    parser.error('--keep-output requires --cleanup-outputs.')
  if args.cleanup_outputs:
    try:
      from ..application import GISCitiesApplicationService
    except ImportError:
      try:
        from quebec_gisoo.application import GISCitiesApplicationService
      except ImportError as exc:
        raise RuntimeError(
          'Cleanup-enabled direct workflow execution requires the '
          'quebec_gisoo package to be installed.') from exc
    GISCitiesApplicationService.run_component(
      component_name='quebec_nrcan_fsa_gisoo',
      city_name=args.city_name,
      mode='independent',
      fsa=args.fsa,
      cleanup_outputs=True,
      keep_outputs=args.keep_output)
  else:
    run_workflow(args.fsa, city_name=args.city_name)
  return 0


if __name__ == '__main__':
  sys.exit(main())
