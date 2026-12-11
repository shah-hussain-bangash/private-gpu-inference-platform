"""Synthetic UUID parsing and disposable CPU helpers; no model or GPU queries."""
import asyncio
import subprocess
import sys
import unittest
from unittest.mock import patch

from rehearsal.workstation_metadata import capture_metadata
from rehearsal.workstation_serving import query_gpu_uuid


UUID = 'GPU-00000000-0000-0000-0000-000000000000'


class GpuInventoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_exactly_one_valid_physical_uuid_is_required(self):
        for output in ('', 'PRIVATE invalid device', UUID+'\n'+UUID, 'MIG-'+UUID, 'GPU-'+'-'*36):
            with self.subTest(output=output), patch(
                    'rehearsal.workstation_serving.capture_metadata',return_value=output):
                with self.assertRaisesRegex(ValueError,'exactly one') as error:
                    await query_gpu_uuid('/fixture/nvidia-smi')
                self.assertNotIn('PRIVATE',str(error.exception))
        with patch('rehearsal.workstation_serving.capture_metadata',return_value=UUID+'\n') as capture:
            self.assertEqual(await query_gpu_uuid('/fixture/nvidia-smi'),UUID)
        capture.assert_called_once_with(['/fixture/nvidia-smi','--query-gpu=uuid','--format=csv,noheader'])

    async def test_owned_cpu_inventory_keeps_event_loop_responsive(self):
        entered, ticks = asyncio.Event(), []
        loop = asyncio.get_running_loop()

        def cpu_query(_command):
            loop.call_soon_threadsafe(entered.set)
            return capture_metadata([sys.executable,'-S','-c',
                f"import time; time.sleep(0.1); print('{UUID}')"],timeout_seconds=2)

        with patch('rehearsal.workstation_serving.capture_metadata',side_effect=cpu_query):
            task = asyncio.create_task(query_gpu_uuid('/fixture/no-gpu-query'))
            await asyncio.wait_for(entered.wait(),2)
            while not task.done():
                ticks.append(1)
                await asyncio.sleep(0.005)
            self.assertEqual(await task,UUID)
        self.assertGreater(len(ticks),0)

    async def test_owned_cpu_inventory_deadline_propagates(self):
        def cpu_query(_command):
            return capture_metadata([sys.executable,'-S','-c','import time; time.sleep(30)'],
                                    timeout_seconds=0.2)

        with patch('rehearsal.workstation_serving.capture_metadata',side_effect=cpu_query):
            with self.assertRaises(subprocess.TimeoutExpired):
                await query_gpu_uuid('/fixture/no-gpu-query')
