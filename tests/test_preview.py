import http.client
from io import BytesIO
from pathlib import Path
import re
import socket
import subprocess
import sys
import unittest
from unittest.mock import patch
from PIL import Image
from bridge import DryPen, OptionalPreview


class PreviewTest(unittest.TestCase):
    def test_pen_starts_without_screen_module(self):
        with patch.dict(sys.modules, {'screen': None}):
            preview = OptionalPreview(DryPen(), dry_run=True, max_width=960)

            with self.assertRaisesRegex(RuntimeError, 'Podglad niedostepny'):
                preview.frame()

    def test_preview_cli_end_to_end(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        script = Path(__file__).resolve().parents[1] / 'src/bridge.py'
        with subprocess.Popen([sys.executable, str(script), '--dry-run', '--preview', '--port', str(port)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8') as host:
            client = None
            try:
                self.assertIn('PenBridge', host.stdout.readline())
                self.assertIn('http://', host.stdout.readline())
                key = re.search(r'Kod parowania: ([0-9]{6})$', host.stdout.readline())[1]
                host.stdout.readline()
                client = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
                base = {'Origin':f'http://127.0.0.1:{port}', 'X-Pencil-Key':key, 'X-Pencil-Client':'a'*24}
                def request(path, headers=None, body=None, method='POST'):
                    client.request(method, path, body=body, headers=base if headers is None else headers)
                    result = client.getresponse()
                    return result.status, result.headers, result.read()
                self.assertEqual(request('/pair', {**base, 'Origin':'http://evil.test'})[0], 403)
                self.assertEqual(request('/ink', body='[["ping"]]')[0], 403)
                status, _, token = request('/pair')
                self.assertEqual(status, 200)
                base['X-Pencil-Key'] = token.decode()
                page = request('/', method='GET')
                self.assertIn(b"'true' === 'true'", page[2])
                self.assertEqual(request('/frame', {})[0], 403)
                self.assertEqual(request('/frame', {**base, 'Origin':'http://evil.test'})[0], 403)
                self.assertEqual(request('/frame', {**base, 'X-Pencil-Key':'wrong'})[0], 403)
                self.assertEqual(request('/frame', method='GET')[0], 404)
                self.assertEqual(request('/frame', body='x')[0], 400)
                self.assertEqual(request('/frame')[0], 409)
                self.assertEqual(request('/ink', body='[["ping"]]')[0], 204)
                self.assertEqual(request('/frame', {**base, 'X-Pencil-Client':'b'*24})[0], 403)
                status, headers, body = request('/frame')
                self.assertEqual(status, 200)
                self.assertEqual(headers['Content-Type'], 'image/jpeg')
                self.assertEqual(headers['Cache-Control'], 'no-store')
                img = Image.open(BytesIO(body))
                img.load()
                self.assertEqual((img.format, img.size), ('JPEG', (1280,720)))
                self.assertNotEqual(body, request('/frame')[2])
                self.assertEqual(request('/ink', body='[["down",0.5,0.5,0.2,0,0]]')[0], 204)
                self.assertTrue(host.stdout.readline().startswith('Kod parowania:'))
                self.assertTrue(host.stdout.readline().startswith('down '))
                self.assertEqual(request('/disconnect')[0], 204)
                self.assertTrue(host.stdout.readline().startswith('cancel '))
                self.assertEqual(request('/frame')[0], 403)
                self.assertEqual(request('/ink', body='[["ping"]]')[0], 403)
            finally:
                if client:
                    client.close()
                host.terminate()
                host.wait(3)
