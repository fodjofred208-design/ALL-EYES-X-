"""Regression tests for failed inventory writes leaving SQLite locked."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class InventoryLockTests(unittest.TestCase):
    def test_inventory_and_failed_transactions_release_write_lock(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            server = Path(temp) / 'server'
            server.mkdir()
            for name in ('app.py', 'sigma_engine.py'):
                shutil.copy2(root / 'server' / name, server / name)
            script = r'''
import sys
sys.path.insert(0, 'server')
import app
client = app.app.test_client()
assert client.post('/api/register', json={'device_id': 'test', 'hostname': 'lab'}).status_code == 200
hardware = {'os': {'name': 'Windows'}, 'memory': {'total_gb': 16, 'slots': [{'capacity_gb': 8}, {'capacity_gb': 8}]}}
r = client.post('/api/device/test/hardware', json=hardware)
assert r.status_code == 200, r.json
conn = app.get_db()
assert conn.execute('SELECT slots_used FROM memory_info WHERE device_id=?', ('test',)).fetchone()[0] == 2
conn.close()
# Reporting unchanged hardware twice must not create a false drift alert.
r = client.post('/api/device/test/hardware', json=hardware)
assert r.status_code == 200, r.json
conn = app.get_db()
assert conn.execute("SELECT count(*) FROM alerts WHERE type='hardware_change'").fetchone()[0] == 0
conn.close()
# Fail after the OS insert began a write transaction. Its entire transaction
# must roll back, including the OS write, and subsequent requests must succeed.
bad = {'os': {'name': 'MUST ROLL BACK'}, 'graphics': [None]}
r = client.post('/api/device/test/hardware', json=bad)
assert r.status_code == 400, r.json
conn = app.get_db()
assert conn.execute('SELECT os_name FROM os_info WHERE device_id=?', ('test',)).fetchone()[0] == 'Windows'
conn.close()
r = client.post('/api/heartbeat', json={'device_id': 'test', 'cpu': 2})
assert r.status_code == 200 and r.json.get('success'), r.json
r = client.post('/api/device/test/software', json={'installed_apps': {'apps': []}, 'user_files': {'files': []}})
assert r.status_code == 200, r.json
conn = app.get_db()
conn.execute("CREATE TRIGGER reject_software BEFORE INSERT ON software_inventory BEGIN SELECT RAISE(ABORT, 'test failure'); END")
conn.commit()
conn.close()
r = client.post('/api/device/test/software', json={'installed_apps': {'apps': []}, 'user_files': {'files': []}})
assert r.status_code == 400, r.json
r = client.post('/api/heartbeat', json={'device_id': 'test'})
assert r.status_code == 200 and r.json.get('success'), r.json
# A failed save_device_to_db must also close its transaction.
try:
    app.save_device_to_db({'id': 'test', 'hostname': ['invalid']})
    raise AssertionError('invalid value was accepted')
except app.sqlite3.Error:
    pass
r = client.post('/api/heartbeat', json={'device_id': 'test'})
assert r.status_code == 200 and r.json.get('success'), r.json
'''
            proc = subprocess.run([sys.executable, '-c', script], cwd=temp,
                                  env={**os.environ, 'PYTHONPATH': '', 'SECRET_KEY': 'test-only'},
                                  text=True, capture_output=True, timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == '__main__':
    unittest.main()
