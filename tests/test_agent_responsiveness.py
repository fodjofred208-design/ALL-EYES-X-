"""Slow collections and scans must not monopolize the agent's main loop."""
import sys
import threading
import time
import types
import unittest
from unittest.mock import patch
from client import client


class AgentResponsivenessTests(unittest.TestCase):
    def setUp(self):
        self.agent = client.ALLEYESXClient()
        self.agent.device_id = 'test'

    def tearDown(self):
        self.agent.running = False

    def test_slow_scan_runs_off_main_thread_and_result_is_retried(self):
        started, release = threading.Event(), threading.Event()
        def scan(*args):
            started.set()
            release.wait(2)
            return {'success': True, 'result': 'done', 'parsed': {}}
        with patch.object(client, 'run_nmap_scan', side_effect=scan), \
             patch.object(client, 'api_request', side_effect=[{'error':'offline'}, {'success': True}]) as request:
            self.agent.handle_task({'id': 'scan1', 'type': 'nmap_scan', 'target': '192.168.1.1'})
            self.assertTrue(started.wait(1))
            self.assertTrue(self.agent._task_results.empty())
            release.set()
            self.agent._task_queue.join()
            self.agent.send_task_results()
            self.assertEqual(self.agent._task_results.qsize(), 1)
            self.agent.send_task_results()
            self.assertEqual(request.call_count, 1)
            self.agent._task_retry_after = 0
            self.agent.send_task_results()
            self.assertTrue(self.agent._task_results.empty())
            self.assertEqual(request.call_count, 2)

    def test_slow_inventory_collection_is_off_main_thread(self):
        started, release = threading.Event(), threading.Event()
        def collect():
            started.set()
            release.wait(2)
            return {'memory': {'slots': []}}
        with patch.object(client, 'collect_hardware_inventory', side_effect=collect), \
             patch.object(client, 'api_request', return_value={'success': True}) as request:
            self.agent.send_hardware_inventory()
            self.assertTrue(started.wait(1))
            self.agent.send_hardware_inventory()
            self.assertEqual(self.agent._inventory_queue.qsize(), 0)
            request.assert_not_called()
            release.set()
            self.agent._inventory_queue.join()
            self.agent._send_inventory_results()
            request.assert_called_once_with('/api/device/test/hardware', {'memory': {'slots': []}})

    def test_remote_input_scales_captured_frame_to_physical_display(self):
        calls = []
        pyautogui = types.SimpleNamespace(
            size=lambda: types.SimpleNamespace(width=3840, height=2160),
            moveTo=lambda x, y: calls.append((x, y)),
            mouseDown=lambda: None,
        )
        with patch.object(client, 'capability_profile', return_value={'remote_input': True}), \
             patch.dict(sys.modules, {'pyautogui': pyautogui}):
            self.assertTrue(client.handle_touch_event({'event': 'down', 'x': 960, 'y': 540, 'width': 1920, 'height': 1080}))
        self.assertEqual(calls, [(1920, 1080)])


if __name__ == '__main__':
    unittest.main()
