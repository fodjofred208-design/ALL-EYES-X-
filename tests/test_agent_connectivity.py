"""Agent URL handling and registration must work without internet geolocation."""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from client import client


class Handler(BaseHTTPRequestHandler):
    paths = []
    def do_POST(self):
        self.paths.append(self.path)
        self.rfile.read(int(self.headers.get('Content-Length', '0')))
        status, obj = (401, {'message': 'denied'}) if self.path.endswith('/denied') else (200, {'success': True})
        data = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def log_message(self, *_args):
        pass


class AgentConnectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
    def tearDown(self):
        client._close_all_conns()
    def test_url_trailing_slash_is_normalized(self):
        with patch.object(client, 'SERVER_URL', f'http://127.0.0.1:{self.server.server_port}/base/'):
            self.assertTrue(client.api_request('/api/register', {'hostname':'lab'})['success'])
        self.assertEqual(Handler.paths[-1], '/base/api/register')
    def test_bad_url_returns_useful_error(self):
        for address in ('localhost:5000', 'http://localhost:broken', 'ftp://host/', 'http://name:password@host/'):
            with self.subTest(address=address), patch.object(client, 'SERVER_URL', address):
                self.assertIn('Invalid server URL', client.api_request('/api/register')['error'])
    def test_non_success_status_is_reported(self):
        with patch.object(client, 'SERVER_URL', f'http://127.0.0.1:{self.server.server_port}'):
            result = client.api_request('/denied', {})
        self.assertEqual(result['status'], 401)
        self.assertIn('HTTP 401: denied', result['error'])
    def test_initial_system_info_does_not_need_public_network(self):
        with patch.object(client, 'get_public_ip', side_effect=AssertionError('unexpected network lookup')), \
             patch.object(client, 'get_geo_location', side_effect=AssertionError('unexpected geo lookup')):
            info = client.get_system_info(include_network_location=False)
        self.assertEqual(info['public_ip'], '')
        self.assertIn('hostname', info)

if __name__ == '__main__':
    unittest.main()
