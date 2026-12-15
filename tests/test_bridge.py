import ctypes
from contextlib import redirect_stderr
from io import StringIO
import http.client
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from bridge import Bridge, PointerInfo, PenInfo, TouchInfo, TypeInfo, WindowsPen, clean_batch, lan_ips, main


class FakePen:
    def __init__(self):
        self.events = []
    def send(self, state, sample):
        self.events.append((state, sample))


class BridgeTest(unittest.TestCase):
    def test_validation_clamps_and_rejects_bad_packets(self):
        self.assertEqual(clean_batch([['move', 2, -1, .33, -120, 0]]),
                         [('move', (1, 0, .33, -90, 0))])
        for bad in [None, [], [['move', 0, 0, float('nan'), 0, 0]], [['fake']]]:
            with self.assertRaises(ValueError):
                clean_batch(bad)

    def test_release_on_timeout_and_client_isolation(self):
        pen = FakePen()
        bridge = Bridge(pen)
        p = (.2, .4, .9, 0, 0)
        with patch('bridge.time.monotonic', side_effect=[10, 11, 12.01, 13]):
            self.assertTrue(bridge.handle('A', [('down', p)]))
            self.assertFalse(bridge.handle('B', [('move', p)]))
            bridge.reap()
            self.assertTrue(bridge.handle('B', [('move', p)]))
        self.assertEqual(pen.events, [('down', p), ('cancel', p)])

    @unittest.skipUnless(ctypes.sizeof(ctypes.c_void_p) == 8, 'Only x64 bundled')
    def test_native_structs_and_reported_pressure(self):
        self.assertEqual([ctypes.sizeof(t) for t in (PointerInfo, PenInfo, TouchInfo, TypeInfo)], [96,120,144,152])
        self.assertEqual((PenInfo.pressure.offset, TypeInfo.data.offset), (104,8))
        pen = object.__new__(WindowsPen)
        pen.width, pen.height, pen.x0, pen.y0, pen.device = 101, 51, 1920, 0, 1
        def inject(device, ptr, count):
            ev = ctypes.cast(ptr, ctypes.POINTER(TypeInfo)).contents
            data = ev.data.penInfo
            self.assertEqual((ev.type, data.pointerInfo.pointerType, count), (3,3,1))
            self.assertEqual((data.pointerInfo.ptPixelLocation.x, data.pointerInfo.ptPixelLocation.y), (1970,25))
            self.assertEqual((data.pressure, data.tiltX, data.tiltY), (256,10,-4))
            return True
        class Native:
            InjectSyntheticPointerInput = staticmethod(inject)
        pen.u = Native()
        pen.send('down', (.5,.5,.25,10,-4))

    def test_selects_private_ips_from_physical_adapter_query(self):
        result = subprocess.CompletedProcess([], 0, stdout=b'192.168.100.122\r\n169.254.1.1\r\n8.8.8.8\r\n')
        with patch('bridge.subprocess.run', return_value=result) as run:
            self.assertEqual(lan_ips(), ['192.168.100.122'])

        command = run.call_args.args[0][-1]
        self.assertIn('Get-NetAdapter -Physical', command)
        self.assertIn('$_.InterfaceIndex -in $indices', command)

    def test_rejects_manually_selected_ip_outside_physical_adapter_list(self):
        with patch('bridge.lan_ips', return_value=['192.168.100.122']), patch('bridge.WindowsPen') as pen, \
                patch.object(sys, 'argv', ['bridge.py', '--ip', '172.16.0.1']), redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit) as result:
                main()

        self.assertEqual(result.exception.code, 2)
        pen.assert_not_called()

    def test_http_entry_point(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        script = Path(__file__).resolve().parents[1] / 'src/bridge.py'
        with subprocess.Popen([sys.executable, str(script), '--dry-run', '--port', str(port)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8') as host:
            try:
                self.assertIn('PenBridge', host.stdout.readline())
                address = re.search(r'http://127\.0\.0\.1:\d+/$', host.stdout.readline())
                self.assertIsNotNone(address)
                code = re.search(r'Kod parowania: ([0-9]{6})$', host.stdout.readline())[1]
                host.stdout.readline()
                client = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
                client.request('GET', '/')
                res = client.getresponse()
                self.assertEqual(res.status, 200)
                self.assertIn(b'1920/1080', res.read())
                for route, mime, signature in [
                    ('/penbridge.png', 'image/png', b'\x89PNG'),
                    ('/penbridge-pairing-logo.png', 'image/png', b'\x89PNG'),
                    ('/penbridge-logo.png', 'image/png', b'\x89PNG'),
                    ('/rotate.svg', 'image/svg+xml', b'<svg'),
                    ('/undo.svg', 'image/svg+xml', b'<svg'),
                    ('/urbanist.ttf', 'font/ttf', b'\x00\x01\x00\x00'),
                ]:
                    client.request('GET', route)
                    res = client.getresponse()
                    self.assertEqual(res.status, 200)
                    self.assertEqual(res.getheader('Content-Type'), mime)
                    self.assertTrue(res.read().startswith(signature))
                headers = {'Origin':f'http://127.0.0.1:{port}', 'X-Pencil-Key':'wrong', 'X-Pencil-Client':'a'*24}
                packet = json.dumps([['down', .2, .3, .1, 0, 0], ['move', .3, .4, .85, 0, 0],
                                     ['up', .3, .4, 0, 0, 0]])
                client.request('POST','/ink',packet, headers)
                res = client.getresponse()
                self.assertEqual(res.status, 403)
                res.read()
                headers['X-Pencil-Key'] = code
                client.request('POST', '/pair', headers=headers)
                res = client.getresponse()
                self.assertEqual(res.status, 200)
                key = res.read().decode()
                self.assertEqual(len(key), 24)
                self.assertNotIn(code, host.stdout.readline())

                for expected in [403, 403, 403, 403, 429, 429]:
                    client.request('POST', '/pair', headers=headers)
                    res = client.getresponse()
                    self.assertEqual(res.status, expected)
                    res.read()

                headers['X-Pencil-Key'] = key
                client.request('POST','/ink',packet, headers)
                res = client.getresponse()
                self.assertEqual(res.status, 204)
                res.read()
                for state, pressure in [('down', '.1'), ('move','.85'), ('up','0')]:
                    line = host.stdout.readline().strip()
                    self.assertTrue(line.startswith(state + ' '))
                    self.assertIn(pressure, line)
                client.request('POST', '/ink', '[["down",0.5,0.5,0.2,0,0]]', headers)
                response = client.getresponse()
                self.assertEqual(response.status, 204)
                response.read()
                self.assertTrue(host.stdout.readline().startswith('down '))
                client.request('POST', '/disconnect', headers=headers)
                response = client.getresponse()
                self.assertEqual(response.status, 204)
                response.read()
                self.assertTrue(host.stdout.readline().startswith('cancel '))
                client.request('POST', '/ink', '[["ping"]]', headers)
                response = client.getresponse()
                self.assertEqual(response.status, 403)
                response.read()
                client.close()

            finally:
                host.terminate()
                host.wait(3)

    def test_session_replacement_pc_revocation_and_expiry(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        origin = f'http://127.0.0.1:{port}'
        script = 'import bridge; bridge.SESSION_IDLE_SECONDS = 1; bridge.main()'
        args = [sys.executable, '-B', '-X', 'utf8', '-c', script, '--dry-run', '--desktop', '--port', str(port)]

        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, encoding='utf-8') as host:
            client = http.client.HTTPConnection('127.0.0.1', port, timeout=3)

            def read_code():
                for line in host.stdout:
                    match = re.fullmatch(r'Kod parowania: ([0-9]{6})', line.strip())
                    if match:
                        return match[1]
                self.fail('Serwer nie podał kodu parowania.')

            def request(path, client_id, key, payload=None):
                headers = {'Origin': origin, 'X-Pencil-Key': key, 'X-Pencil-Client': client_id}
                client.request('POST', path, payload, headers)
                result = client.getresponse()
                return result.status, result.read().decode()

            try:
                first, second = 'a' * 24, 'b' * 24
                status, token = request('/pair', first, read_code())
                self.assertEqual(status, 200)
                self.assertEqual(request('/ink', first, token, '[["ping"]]')[0], 204)
                self.assertEqual(request('/ink', second, token, '[["ping"]]')[0], 403)

                status, replacement = request('/pair', second, read_code())
                self.assertEqual(status, 200)
                self.assertNotEqual(token, replacement)
                self.assertEqual(request('/ink', first, token, '[["ping"]]')[0], 403)
                self.assertEqual(request('/ink', second, replacement, '[["ping"]]')[0], 204)
                previous_code = read_code()

                host.stdin.write('REVOKE\n')
                host.stdin.flush()
                current_code = read_code()
                self.assertNotEqual(previous_code, current_code)
                self.assertEqual(request('/ink', second, replacement, '[["ping"]]')[0], 403)
                self.assertEqual(request('/pair', second, previous_code)[0], 403)

                status, temporary = request('/pair', first, current_code)
                self.assertEqual(status, 200)
                time.sleep(1.05)
                self.assertEqual(request('/ink', first, temporary, '[["ping"]]')[0], 403)
            finally:
                client.close()
                if host.poll() is None:
                    host.terminate()
                    host.wait(3)


if __name__ == '__main__':
    unittest.main()
