"""
quebec_gisoo package
Municipalities: Gatineau, Trois-Rivieres and Saint-Jerome
contract_adapter module
Preparation of standardized building datasets.

Project Designer and Developer: Alireza Adli
alireza.adli@mail.concordia.ca
alireza.adli4@gmail.com
www.demianadli.com
"""

import argparse
import os
import sys
from time import perf_counter

from citygisoo import BuildingContractAdapter
from sabu_chassis.logging import configure_logging, get_logger

try:
    from ..cities import SUPPORTED_CITIES, normalize_city_name
    from . import workflow_config
except ImportError:
    from quebec_gisoo.cities import SUPPORTED_CITIES, normalize_city_name
    import workflow_config


logger = get_logger(__name__)

workflow_output_layer_name = '{city_name}_{fsa}_gisoo'
workflow_output_layer_suffix = '.gpkg'

output_layer_name = '{city_name}_{fsa}_gisoo_standardized'
output_geojson_suffix = '.geojson'
output_geopackage_suffix = '.gpkg'

id_field_name = 'id'
id_start_value = 100000

rename_fields = {
    'citygisoo_id': 'citygisoo_id',
    'ur_r_ueid_provinc': 'roll_provincial_id',
    'processing_tool': 'processing_tool',
    'processed_by': 'processed_by',
    'FSA': 'FSA',
    'citygisoo_area': 'citygisoo_area',
    '_max': 'height',
    'ur_r_uerl0105a': 'function',
    'ur_r_uerl0306a': 'floor_num',
    'ur_r_uerl0302a': 'roll_area',
    'ur_r_uerl0307a': 'year_of_construction',
    'ur_r_uerl0307b': 'year_of_construction_estimate',
    'ur_r_uerl0308a': 'main_floor_area',
    'ur_r_uerl0309a': 'building_type',
    'ur_r_uerl0310a': 'construction_type',
    'ur_r_uerl0311a': 'dwelling_num',
    'ur_r_ad_addr_all': 'address',
    'ur_r_ad_addr_count': 'address_count',
    'ur_ro_ueid_provinc': 'roll_provincial_id_2',
    'ur_ro_uerl0105a': 'function_2',
    'ur_ro_uerl0306a': 'floor_num_2',
    'ur_ro_uerl0302a': 'roll_area_2',
    'ur_ro_uerl0307a': 'year_of_construction_2',
    'ur_ro_uerl0307b': 'year_of_construction_estimate_2',
    'ur_ro_uerl0308a': 'main_floor_area_2',
    'ur_ro_uerl0309a': 'building_type_2',
    'ur_ro_uerl0310a': 'construction_type_2',
    'ur_ro_uerl0311a': 'dwelling_num_2',
    'ur_ro_ad_addr_all': 'address_2',
    'ur_ro_ad_addr_count': 'address_count_2',
    'r_ueid_provinc': 'roll_provincial_id_3',
    'r_uerl0105a': 'function_3',
    'r_uerl0306a': 'floor_num_3',
    'r_uerl0302a': 'roll_area_3',
    'r_uerl0307a': 'year_of_construction_3',
    'r_uerl0307b': 'year_of_construction_estimate_3',
    'r_uerl0308a': 'main_floor_area_3',
    'r_uerl0309a': 'building_type_3',
    'r_uerl0310a': 'construction_type_3',
    'r_uerl0311a': 'dwelling_num_3',
    'r_ad_addr_all': 'address_3',
    'r_ad_addr_count': 'address_count_3',
    'ur_g_id_provi': 'usage_provincial_id',
    'bldgarea': 'nrcan_building_area',
    'ur_g_sup_tota': 'usage_area',
    'ur_g_utilisat': 'usage_function',
    'nrcan_id': 'nrcan_id',
}

field_fallbacks = {
    field_name: (f'{field_name}_3', f'{field_name}_2')
    for field_name in (
        'roll_provincial_id',
        'function',
        'floor_num',
        'roll_area',
        'year_of_construction',
        'year_of_construction_estimate',
        'main_floor_area',
        'building_type',
        'construction_type',
        'dwelling_num',
        'address',
        'address_count',
    )
}
field_fallbacks['function'] += ('usage_function',)

required_fields = [
    'citygisoo_id',
    'roll_provincial_id',
    'processing_tool',
    'processed_by',
    'FSA',
    'citygisoo_area',
    'height',
    'function',
    'floor_num',
    'roll_area',
    'year_of_construction',
    'year_of_construction_estimate',
    'main_floor_area',
    'building_type',
    'construction_type',
    'dwelling_num',
    'address',
    'address_count',
    'usage_provincial_id',
    'nrcan_building_area',
    'usage_area',
    'usage_function',
    'nrcan_id',
]
field_order = list(required_fields)


def _build_adapter_paths(config, fsa):
    output_paths_dir = config.get_fsa_output_paths_dir(fsa)
    resolved_workflow_output_layer_name = workflow_output_layer_name.format(
        city_name=config.city_name,
        fsa=fsa)
    workflow_output_layer_path = os.path.join(
        output_paths_dir,
        resolved_workflow_output_layer_name,
        resolved_workflow_output_layer_name + workflow_output_layer_suffix)
    resolved_output_layer_name = output_layer_name.format(
        city_name=config.city_name,
        fsa=fsa)
    output_layer_dir = os.path.join(
        output_paths_dir,
        resolved_output_layer_name)
    output_geojson_path = os.path.join(
        output_layer_dir,
        resolved_output_layer_name + output_geojson_suffix)
    output_geopackage_path = os.path.join(
        output_layer_dir,
        resolved_output_layer_name + output_geopackage_suffix)
    return (
        workflow_output_layer_path,
        output_geojson_path,
        output_geopackage_path,
        resolved_output_layer_name,
    )


def run_contract_adapter(fsa, non_null_required_fields=None, *, city_name):
    """Run building contract adaptation for an explicit supported city."""
    config = workflow_config.get_city_config(city_name)
    city_display_name = config.city_name.replace('_', '-').title()
    normalized_fsa = workflow_config.normalize_fsa(fsa)
    (
        workflow_output_layer_path,
        output_geojson_path,
        output_geopackage_path,
        resolved_output_layer_name,
    ) = _build_adapter_paths(config, normalized_fsa)
    adapter_t0 = perf_counter()
    logger.info(
        'Starting %s FSA contract adapter. FSA=%s Input=%s Output=%s',
        city_display_name,
        normalized_fsa,
        workflow_output_layer_path,
        output_geojson_path)

    adapter = BuildingContractAdapter(
        qgis_path=config.qgis_path,
        input_layer_path=workflow_output_layer_path,
        input_layer_name=workflow_output_layer_name.format(
            city_name=config.city_name,
            fsa=normalized_fsa),
        output_geojson_path=output_geojson_path,
        field_rename_map=rename_fields,
        required_fields=required_fields,
        non_null_required_fields=non_null_required_fields,
        id_field_name=id_field_name,
        id_start_value=id_start_value,
        output_layer_name=resolved_output_layer_name,
        field_order=field_order,
        output_geopackage_path=output_geopackage_path,
        field_fallbacks=field_fallbacks)

    try:
        standardized_output_path = adapter.run()
    except Exception:
        logger.exception(
            '%s FSA contract adapter failed. FSA=%s',
            city_display_name,
            normalized_fsa)
        raise

    logger.info(
        'Completed %s FSA contract adapter. FSA=%s Output=%s '
        'Elapsed=%.3fs',
        city_display_name,
        normalized_fsa,
        standardized_output_path,
        perf_counter() - adapter_t0)
    return standardized_output_path


def _build_parser():
    parser = argparse.ArgumentParser(
        description='Run the NRCAN FSA contract adapter directly.')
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
        '--drop-null-fields',
        nargs='+',
        default=None,
        metavar='FIELD',
        help=(
            'Optional standardized field names that must be non-null. '
            'Features with null or empty values in any listed field are '
            'deleted. By default, no features are deleted based on null '
            'attributes.'))
    return parser


def main(argv=None):
    configure_logging()
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        args.city_name = normalize_city_name(args.city_name)
    except ValueError as exc:
        parser.error(str(exc))
    run_contract_adapter(
        args.fsa,
        city_name=args.city_name,
        non_null_required_fields=args.drop_null_fields)
    return 0


if __name__ == '__main__':
    sys.exit(main())
