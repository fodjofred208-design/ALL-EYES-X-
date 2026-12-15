"""Opt-in integration matrix against a disposable local stable-mode stack.

Run only after starting a throwaway server/database and Caddy, with:
  AEX_STABLE_TEST_BASE=http://127.0.0.1:8080 AEX_TEST_USER=... AEX_TEST_PASS=... python tests/stable_mode_matrix.py
Never run against a real installation: registration creates a disposable row.
"""
import os
import re
import unittest
from urllib.parse import urlparse
import requests

BASE = os.environ.get('AEX_STABLE_TEST_BASE', '')
USER = os.environ.get('AEX_TEST_USER', '')
PASSWORD = os.environ.get('AEX_TEST_PASS', '')
if urlparse(BASE).hostname not in ('127.0.0.1', 'localhost') or not USER or not PASSWORD:
    raise SystemExit('Start an isolated local stack and explicitly supply AEX_STABLE_TEST_BASE, AEX_TEST_USER and AEX_TEST_PASS.')
BASE = BASE.rstrip('/')

PAGES = ['/', '/loading', '/dashboard', '/analysis', '/topology', '/alerts',
         '/chart-analysis', '/devices', '/device/lab-node', '/live_monitor',
         '/terminal', '/webcam', '/touch_monitor', '/p2p_share', '/security',
         '/multi-shell', '/device-wall']

class StableIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.browser = requests.Session()
        response = cls.browser.post(BASE + '/api/auth/login', json={'username': USER, 'password': PASSWORD}, timeout=10)
        if response.status_code != 200 or not response.json().get('success'):
            raise RuntimeError('Laboratory authentication failed')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()

    def test_login_page_is_accessible(self):
        r = requests.get(BASE + '/login', timeout=10)
        self.assertEqual(r.status_code, 200)
        self.assertIn('id="root"', r.text)

    def test_anonymous_auth_status(self):
        r = requests.get(BASE + '/api/auth/status', timeout=10)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()['authenticated'])

    def test_authenticated_auth_status(self):
        r = self.browser.get(BASE + '/api/auth/status', timeout=10)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()['authenticated'])

    def test_built_assets_referenced_in_index_are_accessible(self):
        r = self.browser.get(BASE + '/', timeout=10)
        assets = re.findall(r'(?:src|href)="(/assets/[^\"]+)"', r.text)
        self.assertTrue(any(p.endswith('.js') for p in assets))
        self.assertTrue(any(p.endswith('.css') for p in assets))
        for asset in assets:
            response = self.browser.get(BASE + asset, timeout=10)
            self.assertEqual(response.status_code, 200, asset)
            self.assertGreater(len(response.content), 100, asset)

    def test_agent_download(self):
        r = requests.get(BASE + '/client.py', timeout=10)
        self.assertEqual(r.status_code, 200)
        self.assertIn('ALLEYESXClient', r.text)

    def test_agent_registration_and_heartbeat(self):
        device = {'device_id': 'isolated-stable-test', 'hostname': 'lab-only', 'os': 'Linux', 'mac': '00:00:00:00:00:00'}
        r = requests.post(BASE + '/api/register', json=device, timeout=10)
        self.assertTrue(r.json().get('success'), r.text)
        r = requests.post(BASE + '/api/heartbeat', json={'device_id': r.json()['device_id']}, timeout=10)
        self.assertTrue(r.json().get('success'), r.text)

    def test_socketio_polling_handshake(self):
        r = requests.get(BASE + '/socket.io/', params={'EIO': '4', 'transport': 'polling'}, timeout=10)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.text.startswith('0{'), r.text[:100])

    def test_missing_asset_does_not_return_dashboard(self):
        r = requests.get(BASE + '/assets/not-a-real-lab-asset.js', timeout=10)
        self.assertEqual(r.status_code, 404)


def page_test(path, method, authenticated):
    def run(self):
        session = self.browser if authenticated else requests
        r = session.request(method, BASE + path, allow_redirects=False, timeout=10)
        if authenticated:
            self.assertEqual(r.status_code, 200, path)
            self.assertIn('text/html', r.headers.get('Content-Type', ''))
            if method == 'GET':
                self.assertIn('id="root"', r.text)
        else:
            self.assertEqual(r.status_code, 302, path)
            self.assertTrue(r.headers.get('Location', '').endswith('/login'), path)
    return run

for i, path in enumerate(PAGES):
    for method in ('GET', 'HEAD'):
        for authenticated in (False, True):
            name = f'test_page_{i:02d}_{method.lower()}_{"auth" if authenticated else "anonymous"}'
            setattr(StableIntegration, name, page_test(path, method, authenticated))

if __name__ == '__main__':
    unittest.main(verbosity=2)
