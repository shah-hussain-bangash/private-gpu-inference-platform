"""Failed revalidation must not leave an older candidate approval usable."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from platform_local.managed_gateway import build_managed_gateway
from platform_local.platform_auth import LocalIdentity
from rehearsal.operations_demo import FixtureRevision
from test_operations_platform import configuration, OPS_HEADERS


class ValidationFailureTests(unittest.IsolatedAsyncioTestCase):
    async def test_error_revokes_prior_approval_persists_and_blocks_promotion(self):
        for error in (ValueError('fixture confidential detail'), RuntimeError('fixture confidential detail'),
                      httpx.ProtocolError('fixture confidential detail'), TypeError('fixture confidential detail')):
            with self.subTest(error=type(error).__name__), tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/'state.sqlite'
                def gateway():
                    return build_managed_gateway(configuration(), path, LocalIdentity('app-test', 'operator-test'),
                                                 backend_factory=lambda spec: FixtureRevision(spec.name))
                app = gateway()
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False),
                                             base_url='http://fixture') as client:
                    async def release(action, generation):
                        return await client.post('/internal/releases/'+action, json={'revision':'candidate'},
                            headers={**OPS_HEADERS, 'X-Release-Generation':str(generation)})
                    self.assertEqual((await release('validate', 0)).status_code, 200)
                    self.assertTrue(app.state.release_store.status()['approval']['passed'])
                    with self.assertLogs('platform_local.managed_gateway', level='WARNING') as logs, \
                         patch('platform_local.managed_gateway.evaluate', new=AsyncMock(side_effect=error)):
                        failed = await release('validate', 1)
                    self.assertNotIn('confidential', '\n'.join(logs.output))
                    self.assertEqual(failed.status_code, 422)
                    detail = failed.json()['validation']
                    self.assertFalse(detail['passed'])
                    self.assertEqual(detail['reason'], 'validation_error')
                    self.assertEqual(detail['error_type'], type(error).__name__)
                    self.assertNotIn('confidential', failed.text)
                    reopened = gateway().state.release_store
                    state = reopened.status()
                    self.assertEqual(state['generation'], 3)
                    self.assertIsNone(state['approval'])
                    self.assertEqual(state['active'], 'stable')
                    self.assertEqual((await release('promote', 1)).status_code, 409)
                    self.assertEqual((await release('promote', 3)).status_code, 409)
                    events = reopened.history(0, 10)
                    self.assertEqual([event['action'] for event in events], ['validate','validate_start','validate'])
                    self.assertEqual(events[-1]['detail'], detail)
                    self.assertNotIn('confidential', json.dumps(events))
                    self.assertEqual((await release('validate', 3)).status_code, 200)
                    self.assertEqual((await release('promote', 4)).status_code, 200)
