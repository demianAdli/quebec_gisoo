"""
QuebecGISOO project
Direct Python execution entrypoint for quebec_gisoo.
Project Designer and Developer: Alireza Adli
alireza.adli@mail.concordia.ca
alireza.adli4@gmail.com
www.demianadli.com
"""
from __future__ import annotations

import argparse
import sys

from sabu_chassis.logging import get_logger

from .application import (
    GISCitiesApplicationService,
    GisComponentRunMode,
    qgis_session,
    run_fsa_batch,
)
from .cities import SUPPORTED_CITIES, normalize_city_name
from .logging_setup import configure_service_logging


logger = get_logger(__name__)


def _build_parser():
    parser = argparse.ArgumentParser(
        description='Run a quebec_gisoo component directly.')
    parser.add_argument(
        '--component',
        required=True,
        help=(
            'Component package name, for example quebec_nrcan_fsa_gisoo.'))
    city_selection = parser.add_mutually_exclusive_group()
    city_selection.add_argument(
        '--city',
        dest='city_name',
        metavar='CITY',
        help=(
            'City identifier: ' + ', '.join(SUPPORTED_CITIES) + '. '
            'Select a city for multi-city components.'))
    city_selection.add_argument(
        '--all-cities',
        action='store_true',
        help='Run every supported city in sequence. Requires --all-fsas.')
    parser.add_argument(
        '--mode',
        default=GisComponentRunMode.STANDARDIZE.value,
        choices=[mode.value for mode in GisComponentRunMode],
        help=(
            'Execution mode. independent runs only workflow.py; '
            'standardize runs workflow.py and contract_adapter.py.'))
    fsa_selection = parser.add_mutually_exclusive_group()
    fsa_selection.add_argument(
        '--fsa',
        help=(
            'Three-character Canadian FSA for components that require '
            'district selection.'))
    fsa_selection.add_argument(
        '--fsas',
        nargs='+',
        metavar='FSA',
        help='Selected FSAs to run as a batch.')
    fsa_selection.add_argument(
        '--all-fsas',
        action='store_true',
        help=(
            'Discover and run every FSA configured by the selected '
            'component and city, when provided.'))
    parser.add_argument(
        '--max-workers',
        type=int,
        default=1,
        metavar='COUNT',
        help='Maximum parallel FSA workers for batch execution.')
    parser.add_argument(
        '--drop-null-fields',
        nargs='+',
        default=None,
        metavar='FIELD',
        help=(
            'Optional standardized field names that must be non-null when '
            'running standardize mode. Features with null or empty values in '
            'any listed field are deleted. By default, no features are '
            'deleted based on null attributes.'))
    parser.add_argument(
        '--cleanup-outputs',
        action='store_true',
        help=(
            'Delete unretained intermediate datasets after a successful '
            'component run. By default, every generated output is kept.'))
    parser.add_argument(
        '--keep-output',
        action='append',
        default=None,
        metavar='OUTPUT_KEY',
        help=(
            'Additional workflow output key to retain when cleanup is '
            'enabled. Repeat this option to retain multiple outputs.'))
    return parser


def _run_fsa_batches(args, city_names):
    exit_code = 0
    for city_name in city_names:
        try:
            result = run_fsa_batch(
                component_name=args.component,
                fsas=None if args.all_fsas else args.fsas,
                mode=args.mode,
                max_workers=args.max_workers,
                non_null_required_fields=args.drop_null_fields,
                cleanup_outputs=args.cleanup_outputs,
                keep_outputs=args.keep_output,
                city_name=city_name)
        except Exception as exc:
            logger.error(
                'Direct FSA batch failed. Component=%s City=%s Mode=%s Error=%s',
                args.component, city_name, args.mode, exc)
            exit_code = 1
            continue

        print(f'Component: {result.component_name}')
        if result.city_name is not None:
            print(f'City: {result.city_name}')
        print(f'Mode: {result.mode}')
        print(f'FSAs: {len(result.results)}')
        print(f'Succeeded: {result.succeeded_count}')
        print(f'Failed: {result.failed_count}')
        for item in result.results:
            if not item.succeeded:
                print(f'{item.fsa}: {item.error}')
        if not result.succeeded:
            exit_code = 1
    return exit_code


def main(argv=None):
    configure_service_logging('quebec_gisoo-direct')
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.all_cities and not args.all_fsas:
        parser.error('--all-cities requires --all-fsas.')
    is_batch = args.all_fsas or args.fsas is not None
    if not is_batch and args.max_workers != 1:
        parser.error('--max-workers requires --fsas or --all-fsas.')

    try:
        try:
            if args.city_name is not None:
                args.city_name = normalize_city_name(args.city_name)
            args.component = GISCitiesApplicationService._normalize_component_name(
                args.component)
            city_names = (
                SUPPORTED_CITIES if args.all_cities else (args.city_name,))
            for city_name in city_names:
                GISCitiesApplicationService._validate_component_city_name(
                    component_name=args.component,
                    mode=GisComponentRunMode(args.mode),
                    cleanup_outputs=args.cleanup_outputs,
                    city_name=city_name)
        except (TypeError, ValueError) as exc:
            parser.error(str(exc))
        with qgis_session():
            if is_batch:
                return _run_fsa_batches(args, city_names)
            city_kwargs = (
                {'city_name': args.city_name} if args.city_name is not None else {})
            result = GISCitiesApplicationService.run_component(
                component_name=args.component,
                mode=args.mode,
                fsa=args.fsa,
                non_null_required_fields=args.drop_null_fields,
                cleanup_outputs=args.cleanup_outputs,
                keep_outputs=args.keep_output,
                **city_kwargs)
    except Exception as exc:
        logger.error(
            'Direct quebec_gisoo execution failed. Component=%s City=%s Mode=%s '
            'FSA=%s Error=%s',
            args.component,
            args.city_name,
            args.mode,
            args.fsa,
            exc)
        return 1

    print(f'Component: {result.component_name}')
    if result.city_name is not None:
        print(f'City: {result.city_name}')
    print(f'Mode: {result.mode.value}')
    if result.fsa is not None:
        print(f'FSA: {result.fsa}')
    print(f'Workflow output: {result.workflow_output_path}')
    if result.standardized_output_path is not None:
        print(f'Standardized output: {result.standardized_output_path}')
    if result.cleaned_output_paths:
        print(f'Cleaned outputs: {len(result.cleaned_output_paths)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
    
