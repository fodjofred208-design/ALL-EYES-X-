"""Dashboard alerts in a disposable database, with no external IP lookups."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class DashboardAlertIsolationTests(unittest.TestCase):
    def test_alerts_and_authentication_in_isolated_server(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            server = Path(temp) / 'server'
            server.mkdir()
            for name in ('app.py', 'sigma_engine.py'):
                shutil.copy2(root / 'server' / name, server / name)
            script = r'''
import json, os, sys
from unittest.mock import patch, MagicMock
sys.path.insert(0, 'server')
import app
app.app.testing = True
client = app.app.test_client()

# An untrusted forged XFF must never become the trusted source or be looked up.
headers = {'X-Forwarded-For': '8.8.8.8', 'User-Agent': 'test-browser'}
with patch.object(app.socketio, 'start_background_task') as spawn, \
     patch.object(app.logger, 'warning') as log:
    assert client.post('/api/auth/login-visit', headers=headers).status_code == 200
    msg = json.loads(log.call_args[0][1])
    assert msg['peer_ip'] == '127.0.0.1' and msg['source_ip'] == '127.0.0.1', msg
    assert msg['forwarded_ip_unverified'] == '8.8.8.8', msg
    assert msg['mac'] == 'unavailable from browser' and msg['computer_name'] == 'unavailable from browser'
    assert msg['browser'] == 'test-browser'
    assert not spawn.called
    client.post('/api/auth/login-visit', headers=headers)
    assert log.call_count == 1, 'visits should be deduplicated'

# Trust is explicitly configured: only the nearest forwarded hop is a candidate.
os.environ['AEX_ALERT_TRUSTED_PROXIES'] = '127.0.0.1'
with patch.object(app.socketio, 'start_background_task') as spawn, \
     patch.object(app.logger, 'warning') as log:
    r = client.post('/api/auth/login', json={'username':'incorrect-lab-user', 'password':'never-log-this-lab-secret'}, headers={'X-Forwarded-For':'1.1.1.1, 8.8.8.8'})
    assert r.status_code == 401
    logs = [str(c) for c in log.call_args_list]
    assert not any('never-log-this-lab-secret' in c for c in logs)
    item = json.loads(log.call_args[0][1])
    assert item['source_ip'] == '8.8.8.8' and item['source_kind'] == 'proxy-reported (verify)', item
    assert item['event'] == 'login_failed'
    assert spawn.call_count == 1
    assert spawn.call_args[0][1] == '8.8.8.8'

# A successful login still works and its alert never contains the password.
with patch.object(app.socketio, 'start_background_task'), patch.object(app.logger, 'warning') as log:
    r = client.post('/api/auth/login', json={'username':os.environ['ADMIN_USER'], 'password':os.environ['ADMIN_PASS']})
    assert r.status_code == 200 and r.json['success']
    assert json.loads(log.call_args[0][1])['event'] == 'login_success'
    assert os.environ['ADMIN_PASS'] not in str(log.call_args_list)

# Invalid/forwarded/private/multicast addresses never cause lookups.
assert not app._is_public_ip('127.0.0.1')
assert not app._is_public_ip('100.70.239.62')
assert not app._is_public_ip('224.0.0.1')
assert not app._is_public_ip('garbage')
assert app._is_public_ip('8.8.8.8')

# Lookup is isolated from HTTP handler, bounded and formatted approximately.
response = MagicMock()
response.__enter__.return_value = response
response.status_code = 200
response.iter_content.return_value = [b'{"city":"Example City","country_name":"Example Country"}']
with patch.object(app.requests, 'get', return_value=response) as request_get, patch.object(app.logger, 'warning') as log:
    app._dashboard_geo_lookup('8.8.8.8')
    assert json.loads(log.call_args[0][1])['approximate_location'] == 'Example City, Example Country'
    assert request_get.call_args.kwargs['allow_redirects'] is False

# Lookup failure is marked unavailable, rather than inventing a location.
with patch.object(app.requests, 'get', side_effect=OSError('offline')), patch.object(app.logger, 'warning') as log:
    app._dashboard_geo_lookup('8.8.8.8')
    assert json.loads(log.call_args[0][1])['approximate_location'] == 'unavailable'
print('isolated dashboard alert checks passed')
'''
            env = {**os.environ, 'PYTHONPATH': '', 'ADMIN_USER': 'lab-user',
                   'ADMIN_PASS': 'lab-secret-only', 'SECRET_KEY': 'lab-key-only',
                   'AEX_LOGIN_GEOLOOKUP': '1', 'AEX_ALERT_TRUSTED_PROXIES': ''}
            proc = subprocess.run([sys.executable, '-c', script], cwd=temp, env=env,
                                  text=True, capture_output=True, timeout=40)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == '__main__':
    unittest.main()
