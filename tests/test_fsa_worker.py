"""Check that the parallel FSA runner owns a session in each worker."""

import unittest
from unittest.mock import patch

from quebec_gisoo.application import fsa_batch_runner as batch


class FsaWorkerTests(unittest.TestCase):
    def test_pool_keeps_qgis_alive_until_worker_exit(self):
        with patch.object(batch, 'ProcessPoolExecutor') as pool:
            batch._run_fsa_batch_parallel(
                component_name='quebec_nrcan_fsa_gisoo', fsas=[],
                mode='standardize', non_null_required_fields=None,
                cleanup_outputs=False, keep_outputs=None, max_workers=2,
                result_callback=None, city_name='saint_jerome')

        initialize = pool.call_args.kwargs['initializer']
        with patch.object(batch, 'qgis_session') as session, \
                patch.object(batch, 'Finalize') as finalize:
            initialize()
            session.return_value.__enter__.assert_called_once()
            session.return_value.__exit__.assert_not_called()
            close = finalize.call_args.args[1]
            close()
            session.return_value.__exit__.assert_called_once()
