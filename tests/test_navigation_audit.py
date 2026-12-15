"""Navigation audit is session-bound and does not claim an agent is browsing."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class NavigationAuditTests(unittest.TestCase):
    def test_navigation_events_in_disposable_server(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            server = Path(temp) / 'server'
            server.mkdir()
            for name in ('app.py', 'sigma_engine.py'):
                shutil.copy2(root / 'server' / name, server / name)
            script = r'''
import sys,json
from unittest.mock import patch
sys.path.insert(0, 'server')
import app
browser = app.app.test_client()
with patch.object(app.logger, 'info') as info:
    assert browser.post('/api/audit/navigation', json={'path':'/alerts'}).status_code == 401
    assert not info.called
    with browser.session_transaction() as sess:
        sess['user'] = 'lab-admin'
    r=browser.post('/api/audit/navigation', json={'path':'/alerts', 'device':'Kali'})
    assert r.status_code == 200
    item=json.loads(info.call_args[0][1])
    assert item['viewer_account']=='lab-admin' and item['page']=='Alert Panel'
    assert item['viewer_device']=='not verified' and 'Kali' not in str(item)
    assert browser.post('/api/audit/navigation', json={'path':'/'}).status_code == 200
    assert browser.post('/api/audit/navigation', json={'path':'/device/123'}).status_code == 200
    assert browser.post('/api/audit/navigation', json={'path':'/secret?password=bad'}).status_code == 400
    assert browser.post('/api/audit/navigation', json={'path':42}).status_code == 400
    assert browser.post('/api/audit/navigation', json=[]).status_code == 400
'''
            proc = subprocess.run([sys.executable, '-c', script], cwd=temp,
                                  env={**os.environ, 'PYTHONPATH': '', 'SECRET_KEY':'lab-only'},
                                  text=True, capture_output=True, timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

if __name__ == '__main__':
    unittest.main()
