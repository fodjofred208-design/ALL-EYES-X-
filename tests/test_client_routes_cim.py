"""Failover decisions and Windows CIM compatibility without a Windows host."""
import json
import unittest
from unittest.mock import patch
from client import client


class RouteSelectionTests(unittest.TestCase):
    def setUp(self):
        self.agent = client.ALLEYESXClient()
        self.agent._server_process_id = 'same-process'
        self.urls = ['https://one.example', 'http://100.70.239.62:5000']

    def test_alternate_requires_same_process(self):
        with patch.object(client, 'SERVER_URL', self.urls[0]), \
             patch.object(client, 'SERVER_CANDIDATES', self.urls), \
             patch.object(client, '_ping_hint', return_value='no reply'), \
             patch.object(client, '_route_hint', return_value='unknown'), \
             patch.object(client, '_close_all_conns'), \
             patch.object(client, 'api_request', return_value={'service': 'ALL EYES X', 'process_id': 'other'}):
            self.assertFalse(self.agent._select_server(alternate_only=True))
            self.assertEqual(client.SERVER_URL, self.urls[0])

    def test_alternate_works_even_when_ping_is_blocked(self):
        with patch.object(client, 'SERVER_URL', self.urls[0]), \
             patch.object(client, 'SERVER_CANDIDATES', self.urls), \
             patch.object(client, '_ping_hint', return_value='no reply (may be blocked)'), \
             patch.object(client, '_route_hint', return_value='unknown'), \
             patch.object(client, '_close_all_conns'), \
             patch.object(client, 'api_request', return_value={'service': 'ALL EYES X', 'process_id': 'same-process'}):
            self.assertTrue(self.agent._select_server(alternate_only=True))
            self.assertEqual(client.SERVER_URL, self.urls[1])

    def test_tls_failure_does_not_trigger_downgrade(self):
        with patch.object(client, 'SERVER_URL', self.urls[0]), \
             patch.object(client, 'SERVER_CANDIDATES', self.urls), \
             patch.object(client, '_ping_hint', return_value='not available'), \
             patch.object(client, '_route_hint', return_value='unknown'), \
             patch.object(client, '_close_all_conns'), \
             patch.object(client, 'api_request', return_value={'error_code': 'tls_verification'}) as request:
            self.assertFalse(self.agent._select_server())
            self.assertEqual(request.call_count, 1)
            self.assertEqual(client.SERVER_URL, self.urls[0])

    def test_no_failover_without_original_identity(self):
        self.agent._server_process_id = None
        with patch.object(client, 'SERVER_URL', self.urls[0]), \
             patch.object(client, 'SERVER_CANDIDATES', self.urls), \
             patch.object(client, 'api_request') as request:
            self.assertFalse(self.agent._select_server(alternate_only=True))
            request.assert_not_called()

    def test_auth_errors_do_not_trigger_failover(self):
        self.assertFalse(client._can_failover({'status': 401}))
        self.assertFalse(client._can_failover({'status': 403}))
        self.assertTrue(client._can_failover({'status': 503}))
        self.assertTrue(client._can_failover({'error_code': 'connection_failed'}))


class WindowsCimTests(unittest.TestCase):
    def test_cpu_query_uses_cim_and_keeps_expected_csv_order(self):
        data = [{'MaxClockSpeed': 2300, 'Name': 'Test CPU', 'NumberOfCores': 4, 'NumberOfLogicalProcessors': 8}]
        with patch.object(client.subprocess, 'check_output', return_value=json.dumps(data).encode()) as run:
            result = client._windows_cim_compat('wmic cpu get name,numberofcores,numberoflogicalprocessors,maxclockspeed /format:csv').decode()
        self.assertIn('MaxClockSpeed,Name,NumberOfCores,NumberOfLogicalProcessors', result)
        self.assertIn('2300,Test CPU,4,8', result)
        self.assertEqual(run.call_args.args[0][0], 'powershell.exe')
        self.assertIn('Get-CimInstance -ClassName Win32_Processor', run.call_args.args[0][-1])

    def test_peripheral_query_returns_text(self):
        with patch.object(client.subprocess, 'check_output', return_value=b'[{"Name":"Test USB"}]'):
            result = client._windows_cim_compat(['wmic', 'path', 'Win32_PnPEntity', 'get', 'Name'], universal_newlines=True)
        self.assertEqual(result.splitlines(), ['Name', 'Test USB'])

    def test_windows_basic_cpu_and_memory_collection_use_cim(self):
        def fake(cmd, **kwargs):
            script = cmd[-1]
            if 'Win32_Processor' in script:
                return b'{"name":"Test CPU"}'
            if 'Win32_PhysicalMemory' in script:
                return b'[{"capacity":8589934592},{"capacity":8589934592}]'
            raise AssertionError(script)
        with patch.object(client.sys, 'platform', 'win32'), \
             patch.object(client.subprocess, 'check_output', side_effect=fake):
            self.assertEqual(client.get_cpu_info(), 'Test CPU')
            self.assertEqual(client.get_ram_total_gb(), 16.0)

    def test_memory_csv_preserves_expected_field_order(self):
        data = [{'Capacity': 8589934592, 'Speed': 3200, 'Manufacturer': 'Lab', 'PartNumber': 'P', 'MemoryType': 0}]
        with patch.object(client.subprocess, 'check_output', return_value=json.dumps(data).encode()):
            result = client._windows_cim_compat('wmic memorychip get capacity,speed,manufacturer,partnumber,memorytype /format:csv').decode()
        self.assertIn('Capacity,Speed,Manufacturer,PartNumber,MemoryType', result)
        self.assertIn('8589934592,3200,Lab,P,0', result)

    def test_rejects_arbitrary_commands(self):
        with patch.object(client.subprocess, 'check_output') as run:
            with self.assertRaises(ValueError):
                client._windows_cim_compat('wmic cpu get Name; whoami')
            run.assert_not_called()

    def test_windows_managed_aliases_do_not_use_wmic(self):
        aliases = ['os_info', 'cpu_info', 'mem_info', 'disk_usage', 'disk_list', 'startup_items',
                   'installed_apps', 'hotfixes', 'usb_devices', 'battery_status', 'printers']
        with patch.object(client.sys, 'platform', 'win32'):
            for alias in aliases:
                with self.subTest(alias=alias):
                    self.assertNotIn('wmic', client.resolve_managed_command(alias).lower())

if __name__ == '__main__':
    unittest.main()
