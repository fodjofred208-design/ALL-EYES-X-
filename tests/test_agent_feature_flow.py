"""Exercise agent/server feature paths in a disposable server, without real control or scans."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class FeatureFlowTests(unittest.TestCase):
    def test_inventory_command_scan_transfer_and_touch(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            server = Path(temp) / 'server'
            server.mkdir()
            for name in ('app.py', 'sigma_engine.py'):
                shutil.copy2(root / 'server' / name, server / name)
            script = r'''
import io, json, sys, time
from unittest.mock import patch
sys.path.insert(0, 'server')
sys.path.insert(0, ROOT)
import app
from client import client as agent
browser = app.app.test_client()
with browser.session_transaction() as sess: sess['user'] = 'lab-admin'
node = app.app.test_client()
def request(endpoint, data=None, method='POST'):
    r = node.open(endpoint, method=method, json=data)
    value = r.get_json() or {}
    if r.status_code >= 400: value['error'] = value.get('error', str(r.status_code))
    return value
assert request('/api/register', {'device_id':'flow-test','hostname':'lab'})['success']
hw = {'os': {'name': 'Test OS'}, 'processor': {'model': 'Test CPU'}, 'memory': {'total_gb': 16, 'slots': [{'capacity_gb':16}]}, 'graphics': [], 'storage': [], 'network_interfaces': [], 'peripherals': []}
assert request('/api/device/flow-test/hardware', hw)['success']
assert request('/api/device/flow-test/software', {'installed_apps': {'apps':[{'name':'Test app'}]}, 'user_files': {'files':[]}})['success']
detail = browser.get('/api/device/flow-test/detail').get_json()
assert detail['processor']['model'] == 'Test CPU' and detail['memory']['slots_used'] == 1
assert detail['software']['installed_apps'][0]['name'] == 'Test app'
r = browser.post('/api/command', json={'device_id':'flow-test','command':'agent_status'})
assert r.status_code == 200, r.get_json()
r = browser.post('/api/security/nmap/scan', json={'device_id':'flow-test','target':'192.168.1.1','scan_type':'ping'})
assert r.status_code == 200, r.get_json()
scan_id = r.get_json()['scan_id']
tasks = request('/api/heartbeat', {'device_id':'flow-test'})['pending_tasks']
assert len(tasks) == 2
worker = agent.ALLEYESXClient()
worker.device_id = 'flow-test'
with patch.object(agent, 'execute_command', return_value={'success':True,'result':'agent online'}), \
     patch.object(agent, 'run_nmap_scan', return_value={'success':True,'result':'test output','parsed':{}}), \
     patch.object(agent, 'api_request', side_effect=request):
    for task in tasks: worker.handle_task(task)
    deadline = time.monotonic() + 3
    while worker._task_results.qsize() < 2 and time.monotonic() < deadline: time.sleep(.01)
    assert worker._task_results.qsize() == 2
    worker.send_task_results(); worker.send_task_results()
worker.running = False
r = browser.get('/api/command/results?limit=10')
assert any(x['result'] == 'agent online' for x in r.get_json()['results']), r.get_json()
r = browser.get('/api/security/nmap/scans')
assert any(x['scan_id'] == scan_id and x['status'] == 'completed' for x in r.get_json()['scans']), r.get_json()
r = node.post('/api/screenshot/flow-test', json={'image':'dGVzdA==','full_frame':True,'width':640,'height':480,'screen_width':640,'screen_height':480})
assert r.status_code == 200 and r.get_json()['status'] == 'ok'
assert browser.get('/api/screenshot/flow-test').get_json()['image'] == 'dGVzdA=='
r = browser.post('/api/touch', json={'device_id':'flow-test','event':'down','x':5,'y':6})
assert r.status_code == 200
assert request('/api/touch/poll/flow-test', method='GET')['events'][0]['x'] == 5
r = browser.post('/api/transfer/upload', data={'file': (io.BytesIO(b'hello'), 'example.txt')}, content_type='multipart/form-data')
assert r.status_code == 200, r.get_json()
f = r.get_json()
assert browser.get(f['url']).data == b'hello'
'''.replace('ROOT', repr(str(root)))
            proc = subprocess.run([sys.executable, '-c', script], cwd=temp,
                                  env={**os.environ, 'PYTHONPATH': '', 'SECRET_KEY': 'test-only'},
                                  text=True, capture_output=True, timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == '__main__':
    unittest.main()
