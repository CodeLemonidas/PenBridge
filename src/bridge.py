"""Private LAN Apple Pencil -> Windows PT_PEN prototype. Stdlib only."""
import argparse
import ctypes as C
import ctypes.wintypes as W
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import math
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import threading
import time

PT_PEN, INRANGE, INCONTACT = 3, 2, 4
DOWN, UPDATE, UP = 0x10000, 0x20000, 0x40000
CANCELED = 0x8000
PRESSURE, TILT_X, TILT_Y = 1, 4, 8


class Point(C.Structure):
    _fields_ = [('x', C.c_int32), ('y', C.c_int32)]


class Rect(C.Structure):
    _fields_ = [(name, C.c_int32) for name in ('left','top','right','bottom')]


class PointerInfo(C.Structure):
    _fields_ = [
        ('pointerType', C.c_uint32), ('pointerId', C.c_uint32),
        ('frameId', C.c_uint32), ('pointerFlags', C.c_uint32),
        ('sourceDevice', C.c_void_p), ('hwndTarget', C.c_void_p),
        *[(n, Point) for n in ('ptPixelLocation', 'ptHimetricLocation',
                                  'ptPixelLocationRaw', 'ptHimetricLocationRaw')],
        ('dwTime', C.c_uint32), ('historyCount', C.c_uint32),
        ('InputData', C.c_int32), ('dwKeyStates', C.c_uint32),
        ('PerformanceCount', C.c_uint64), ('ButtonChangeType', C.c_uint32),
    ]


class PenInfo(C.Structure):
    _fields_ = [('pointerInfo', PointerInfo),
                *[(n, C.c_uint32) for n in ('penFlags', 'penMask', 'pressure', 'rotation')],
                ('tiltX', C.c_int32), ('tiltY', C.c_int32)]


class TouchInfo(C.Structure):
    _fields_ = [('pointerInfo', PointerInfo), ('touchFlags', C.c_uint32),
                ('touchMask', C.c_uint32), ('rcContact', Rect),
                ('rcContactRaw', Rect), ('orientation', C.c_uint32),
                ('pressure', C.c_uint32)]


class PointerUnion(C.Union):
    _fields_ = [('penInfo', PenInfo), ('touchInfo', TouchInfo)]


class TypeInfo(C.Structure):
    _fields_ = [('type', C.c_uint32), ('data', PointerUnion)]


WHEEL_DELTA = 120
WHEEL_FLAG = 0x0800
CONTROL_KEY = 0x11
KEY_UP = 0x0002
UNDO_KEY = 0x5A
INPUT_KEYBOARD = 1


class MouseInput(C.Structure):
    _fields_ = [('dx', W.LONG), ('dy', W.LONG), ('data', W.DWORD),
                ('flags', W.DWORD), ('time', W.DWORD), ('extra', C.c_size_t)]


class KeyboardInput(C.Structure):
    _fields_ = [('key', W.WORD), ('scan', W.WORD), ('flags', W.DWORD),
                ('time', W.DWORD), ('extra', C.c_size_t)]


class InputData(C.Union):
    _fields_ = [('mouse', MouseInput), ('keyboard', KeyboardInput)]


class WindowsInput(C.Structure):
    _fields_ = [('type', W.DWORD), ('data', InputData)]


class WindowsPen:
    def __init__(self):
        if not hasattr(C, 'WinDLL'):
            raise RuntimeError('Uruchom na Windows 10 1809+ lub Windows 11.')
        self.u = u = C.WinDLL('user32', use_last_error=True)
        u.SetProcessDpiAwarenessContext.argtypes = [C.c_void_p]
        u.SetProcessDpiAwarenessContext.restype = W.BOOL
        u.SetProcessDpiAwarenessContext(C.c_void_p(-4))
        u.GetSystemMetrics.argtypes, u.GetSystemMetrics.restype = [C.c_int], C.c_int
        # Primary monitor in physical pixels; its top-left in virtual-screen coordinates.
        self.width, self.height = u.GetSystemMetrics(0), u.GetSystemMetrics(1)
        self.x0, self.y0 = -u.GetSystemMetrics(76), -u.GetSystemMetrics(77)
        u.CreateSyntheticPointerDevice.argtypes = [C.c_uint32] * 3
        u.CreateSyntheticPointerDevice.restype = C.c_void_p
        u.InjectSyntheticPointerInput.argtypes = [C.c_void_p, C.POINTER(TypeInfo), C.c_uint32]
        u.InjectSyntheticPointerInput.restype = W.BOOL
        u.DestroySyntheticPointerDevice.argtypes = [C.c_void_p]
        u.DestroySyntheticPointerDevice.restype = None
        u.SetCursorPos.argtypes = [C.c_int, C.c_int]
        u.SetCursorPos.restype = W.BOOL
        u.SendInput.argtypes = [W.UINT, C.POINTER(WindowsInput), C.c_int]
        u.SendInput.restype = W.UINT
        u.GetAsyncKeyState.argtypes = [C.c_int]
        u.GetAsyncKeyState.restype = C.c_short
        self.device = u.CreateSyntheticPointerDevice(PT_PEN, 1, 3)  # POINTER_FEEDBACK_NONE
        if not self.device:
            raise C.WinError(C.get_last_error())

    def send(self, state, sample):
        x, y, p, tx, ty = sample
        info = TypeInfo()
        info.type = PT_PEN
        pen = info.data.penInfo
        pi = pen.pointerInfo
        pi.pointerType, pi.pointerId = PT_PEN, 1
        pi.pointerFlags = {
            'down': DOWN | INRANGE | INCONTACT,
            'move': UPDATE | INRANGE | INCONTACT,
            'up': UP,
            'cancel': UP | CANCELED,
        }[state]
        pi.ptPixelLocation.x = self.x0 + round(x * (self.width - 1))
        pi.ptPixelLocation.y = self.y0 + round(y * (self.height - 1))
        pen.penMask = PRESSURE | TILT_X | TILT_Y
        pen.pressure = max(1, round(1024 * p)) if state in ('down', 'move') else 0
        pen.tiltX, pen.tiltY = round(tx), round(ty)
        if not self.u.InjectSyntheticPointerInput(self.device, C.byref(info), 1):
            raise C.WinError(C.get_last_error())

    def gesture(self, state, sample):
        if state == 'undo':
            self.send_with_control([
                WindowsInput(INPUT_KEYBOARD, InputData(keyboard=KeyboardInput(key=UNDO_KEY))),
                WindowsInput(INPUT_KEYBOARD, InputData(keyboard=KeyboardInput(key=UNDO_KEY, flags=KEY_UP))),
            ])
            return

        steps, x, y = sample
        # SetCursorPos używa współrzędnych pulpitu z początkiem na głównym monitorze.
        if not self.u.SetCursorPos(round(x * (self.width - 1)), round(y * (self.height - 1))):
            raise C.WinError(C.get_last_error())

        wheel = WindowsInput(0, InputData(mouse=MouseInput(data=steps * WHEEL_DELTA, flags=WHEEL_FLAG)))
        if state == 'zoom':
            self.send_with_control([wheel])
        else:
            self.send_inputs([wheel])

    def send_with_control(self, events):
        if self.u.GetAsyncKeyState(CONTROL_KEY) & 0x8000:
            self.send_inputs(events)
            return

        down = WindowsInput(INPUT_KEYBOARD, InputData(keyboard=KeyboardInput(key=CONTROL_KEY)))
        up = WindowsInput(INPUT_KEYBOARD, InputData(keyboard=KeyboardInput(key=CONTROL_KEY, flags=KEY_UP)))
        self.send_inputs([down, *events, up], release=[*events[1::2], up])

    def send_inputs(self, events, release=None):
        sent = self.u.SendInput(len(events), (WindowsInput * len(events))(*events), C.sizeof(WindowsInput))
        if sent != len(events):
            if sent and release:
                self.u.SendInput(len(release), (WindowsInput * len(release))(*release), C.sizeof(WindowsInput))
            raise OSError('Windows rejected gesture input.')

    def close(self):
        self.u.DestroySyntheticPointerDevice(self.device)


class DryPen:
    width, height = 1920, 1080
    def send(self, state, sample):
        print(state, sample, flush=True)
    def gesture(self, state, steps):
        print(state, steps, flush=True)

    def close(self):
        pass


def clean_batch(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 48:
        raise ValueError()
    clean = []
    for row in value:
        if row == ['undo']:
            clean.append(('undo', None))
            continue
        if row == ['ping']:
            clean.append(('ping', None))
            continue
        if isinstance(row, list) and len(row) == 4 and row[0] in ('scroll', 'zoom'):
            steps, x, y = row[1:]
            if (type(steps) is not int or steps not in (-1, 1)
                    or not all(type(v) in (int, float) and 0 <= v <= 1 for v in (x, y))):
                raise ValueError()
            clean.append((row[0], (steps, x, y)))
            continue
        if (not isinstance(row, list) or len(row) != 6
                or row[0] not in ('down', 'move', 'up', 'cancel')):
            raise ValueError()
        if not all(type(v) in (float, int) and math.isfinite(v) for v in row[1:]):
            raise ValueError()
        clean.append((row[0], tuple(min(hi, max(lo, v)) for v, (lo, hi) in
                                   zip(row[1:], [(0, 1)] * 3 + [(-90, 90)] * 2))))
    return clean


class Bridge:
    def __init__(self, sink):
        self.sink, self.lock = sink, threading.Lock()
        self.contact, self.sample, self.owner, self.touched = False, None, None, 0

    def _release(self):
        if self.contact:
            try:
                self.sink.send('cancel', self.sample)
            except OSError:
                # A DC/API may accept a plain UP even if CANCELED was rejected.
                self.sink.send('up', self.sample)
            finally:
                self.contact = False

    def handle(self, owner, batch):
        with self.lock:
            now = time.monotonic()
            if now - self.touched > 2:
                self._release()
                self.owner = None
            if self.owner not in (None, owner):
                return False
            self.owner, self.touched = owner, now
            for state, sample in batch:
                if state in ('scroll', 'zoom', 'undo'):
                    if not self.contact:
                        self.sink.gesture(state, sample)
                    continue
                if state == 'down':
                    if self.contact:
                        self._release()
                    self.sink.send('down', sample)
                    self.contact = True
                elif state in ('move', 'up', 'cancel') and self.contact:
                    self.sink.send(state, sample)
                    if state != 'move':
                        self.contact = False
                if sample is not None and self.contact:
                    self.sample = sample
            return True

    def reap(self, force=False):
        with self.lock:
            if force or time.monotonic() - self.touched > 2:
                try:
                    self._release()
                finally:
                    self.owner = None


PAIR_ATTEMPTS = 5
PAIR_COOLDOWN = 60
PAIR_DIGITS = 6
SESSION_IDLE_SECONDS = 20


def new_code(previous=None):
    code = str(secrets.randbelow(10 ** PAIR_DIGITS)).zfill(PAIR_DIGITS)
    while code.encode() == previous:
        code = str(secrets.randbelow(10 ** PAIR_DIGITS)).zfill(PAIR_DIGITS)

    print(f'Kod parowania: {code}', flush=True)
    return code.encode()


def serve(ip, port, sink, preview=None, desktop=False):
    capture = threading.Lock()
    networks = PRIVATE_LAN_NETWORKS
    if ipaddress.IPv4Address(ip).is_loopback:
        networks = (ipaddress.IPv4Network('127.0.0.0/8'),)
    bridge = Bridge(sink)
    pairing_lock = threading.Lock()
    session = None

    def revoke_session():
        nonlocal session
        session = None
        try:
            bridge.reap(force=True)
        except OSError as error:
            print(f'Could not release pen: {error}', flush=True)

    def valid_session(client, token):
        if session is not None and time.monotonic() >= session[2]:
            revoke_session()

        return session is not None and session[0] == client and secrets.compare_digest(session[1], token)

    def frame_allowed(client, token):
        with pairing_lock:
            if not valid_session(client, token):
                return 403
            with bridge.lock:
                return 200 if bridge.owner == client and time.monotonic() - bridge.touched <= 2 else 409

    attempts = 0
    blocked_until = 0
    host = f'{ip}:{port}'
    origin = f'http://{host}'
    page = (Path(__file__).with_name('pad.html').read_text(encoding='utf-8')
            .replace('__ASPECT__', f'{sink.width}/{sink.height}')
            .replace('__RATIO__', str(sink.width / sink.height))
            .replace('__PREVIEW__', 'true' if preview is not None else 'false').encode())

    assets = {
        '/penbridge.png': ('desktop-assets/app-icon.png', 'image/png'),
        '/penbridge-logo.png': ('desktop-assets/logo.png', 'image/png'),
        '/penbridge-pairing-logo.png': ('web-assets/pairing-logo.png', 'image/png'),
        '/rotate.svg': ('web-assets/rotate.svg', 'image/svg+xml'),
        '/undo.svg': ('web-assets/undo.svg', 'image/svg+xml'),
        '/urbanist.ttf': ('desktop-assets/Urbanist.ttf', 'font/ttf'),
    }
    static_files = {}
    for route, (name, mime) in assets.items():
        path = Path(__file__).resolve().parents[1] / name
        if path.is_file():
            static_files[route] = (path.read_bytes(), mime)

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'
        def setup(self):
            super().setup()
            self.connection.settimeout(4)
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        def log_message(self, *_):
            pass
        def respond(self, code, body=b'', mime='text/plain; charset=utf-8'):
            self.send_response(code)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('X-Content-Type-Options', 'nosniff')
            if code >= 400:
                self.send_header('Connection', 'close')
                self.close_connection = True
            self.end_headers()
            if body:
                self.wfile.write(body)
        def do_GET(self):
            if self.headers.get('Host') == host and self.path == '/':
                self.respond(200, page, 'text/html; charset=utf-8')
            elif self.headers.get('Host') == host and self.path in static_files:
                self.respond(200, *static_files[self.path])
            else:
                self.respond(404)

        def pair(self, client, supplied):
            nonlocal code, attempts, blocked_until, session
            if self.headers.get('Content-Length', '0') != '0' or self.headers.get('Transfer-Encoding'):
                return self.respond(400)

            # Wspólny limit chroni krótki kod również przy próbach z kilku urządzeń.
            token = b''
            with pairing_lock:
                now = time.monotonic()
                if now < blocked_until:
                    status = 429
                elif secrets.compare_digest(supplied, code):
                    revoke_session()
                    token = secrets.token_urlsafe(18).encode()
                    session = (client, token, now + SESSION_IDLE_SECONDS)
                    code = new_code(code)
                    attempts = 0
                    status = 200
                else:
                    attempts += 1
                    status = 403
                    if attempts >= PAIR_ATTEMPTS:
                        blocked_until = now + PAIR_COOLDOWN
                        attempts = 0
                        status = 429

            return self.respond(status, token)

        def do_POST(self):
            nonlocal session
            if (self.path not in ('/ink', '/frame', '/pair', '/disconnect') or self.headers.get('Host') != host
                    or not any(ipaddress.IPv4Address(self.client_address[0]) in net for net in networks)):
                return self.respond(404)
            if self.headers.get('Origin') != origin:
                return self.respond(403)
            supplied = self.headers.get('X-Pencil-Key', '').encode('latin1')
            client = self.headers.get('X-Pencil-Client', '')
            if len(client) != 24 or any(c not in 'abcdef0123456789' for c in client):
                return self.respond(400)
            if self.path == '/pair':
                return self.pair(client, supplied)
            if self.path == '/disconnect':
                if self.headers.get('Content-Length', '0') != '0' or self.headers.get('Transfer-Encoding'):
                    return self.respond(400)
                with pairing_lock:
                    accepted = valid_session(client, supplied)
                    if accepted:
                        revoke_session()
                return self.respond(204 if accepted else 403)
            if self.path == '/frame':
                if self.headers.get('Content-Length', '0') != '0' or self.headers.get('Transfer-Encoding'):
                    return self.respond(400)
                status = frame_allowed(client, supplied)
                if status != 200:
                    return self.respond(status)
                if preview is None:
                    return self.respond(404)
                if not capture.acquire(blocking=False):
                    return self.respond(429)
                try:
                    frame = preview.frame()
                except (OSError, RuntimeError) as error:
                    print(f'Preview unavailable: {error}', flush=True)
                    return self.respond(503, b'Podglad tymczasowo niedostepny.')
                finally:
                    capture.release()
                status = frame_allowed(client, supplied)
                if status != 200:
                    return self.respond(status)
                return self.respond(200, frame, 'image/jpeg')

            with pairing_lock:
                accepted = valid_session(client, supplied)
            if not accepted:
                return self.respond(403)

            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 1 <= size <= 8192 or self.headers.get('Transfer-Encoding'):
                    raise ValueError()
                batch = clean_batch(json.loads(self.rfile.read(size)))
            except (ValueError, OverflowError, TypeError, RecursionError):
                return self.respond(400)
            try:
                with pairing_lock:
                    if not valid_session(client, supplied):
                        status = 403
                    elif bridge.handle(client, batch):
                        session = (client, supplied, time.monotonic() + SESSION_IDLE_SECONDS)
                        status = 204
                    else:
                        status = 409
            except OSError as error:
                print(f'Windows rejected pen input: {error}', flush=True)
                return self.respond(503, b'Windows odrzucil dane piora.')
            self.respond(status)

    stop = threading.Event()
    def watchdog():
        state = None
        had_connection = False
        while not stop.wait(.15):
            try:
                with pairing_lock:
                    if session is not None and time.monotonic() >= session[2]:
                        revoke_session()
                    else:
                        bridge.reap()
                if desktop:
                    with bridge.lock:
                        connected = bridge.owner is not None
                    had_connection = had_connection or connected
                    current = "connected" if connected else ("disconnected" if had_connection else "waiting")
                    if current != state:
                        print(f"STATE {current}", flush=True)
                        state = current
            except OSError as e:
                print(f'Nie udalo sie zwolnic piora: {e}', flush=True)

    code = None

    def serve_forever(server):
        nonlocal code
        print('PenBridge | Apple Pencil -> Windows', flush=True)
        print(f'Na iPadzie w Safari otworz: {origin}/', flush=True)
        code = new_code()
        print('Tylko prywatna siec lokalna. Ctrl+C zamyka tryb konsolowy.', flush=True)
        t = threading.Thread(target=watchdog, daemon=True)
        t.start()
        if desktop:
            def read_desktop_commands():
                nonlocal code
                for line in sys.stdin:
                    if line.strip() == 'REVOKE':
                        with pairing_lock:
                            revoke_session()
                            code = new_code(code)
                server.shutdown()

            threading.Thread(target=read_desktop_commands, daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            t.join()
            try:
                bridge.reap(force=True)
            except OSError:
                pass

    with ThreadingHTTPServer((ip, port), Handler) as server:
        serve_forever(server)


PRIVATE_LAN_NETWORKS = tuple(map(ipaddress.IPv4Network, ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')))
ADAPTER_QUERY_TIMEOUT = 12
PHYSICAL_ADAPTER_QUERY = """
$ErrorActionPreference = 'Stop'
$physical = @(Get-NetAdapter -Physical | Where-Object Status -eq 'Up')
if ($physical.Count -eq 0) { exit 0 }
$indices = @($physical | Select-Object -ExpandProperty ifIndex)
Get-NetIPAddress -AddressFamily IPv4 -AddressState Preferred |
    Where-Object { $_.InterfaceIndex -in $indices } |
    Select-Object -ExpandProperty IPAddress
"""


def lan_ips():
    """Zwraca prywatne adresy IPv4 aktywnych fizycznych kart zgłoszonych przez Windows."""
    powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    output = subprocess.run(
        [str(powershell), '-NoProfile', '-NonInteractive', '-Command', PHYSICAL_ADAPTER_QUERY],
        check=True, capture_output=True, timeout=ADAPTER_QUERY_TIMEOUT, creationflags=subprocess.CREATE_NO_WINDOW,
    ).stdout
    addresses = set()
    for line in output.splitlines():
        try:
            address = ipaddress.IPv4Address(line.strip().decode('ascii'))
        except (UnicodeDecodeError, ipaddress.AddressValueError):
            continue
        if any(address in network for network in PRIVATE_LAN_NETWORKS):
            addresses.add(address)

    return [str(address) for address in sorted(addresses)]


class OptionalPreview:
    def __init__(self, sink, dry_run, max_width):
        self._sink = sink
        self._dry_run = dry_run
        self._max_width = max_width
        self._preview = None

    def frame(self):
        # Blokada capture serializuje żądania klatek. Brak Pillow nie może blokować startu pióra.
        if self._preview is None:
            try:
                from screen import ScreenPreview
            except (ImportError, OSError) as error:
                print(f'Preview unavailable: {error}', flush=True)
                raise RuntimeError('Podglad niedostepny. Wylacz obraz i uzyj piora.') from error

            self._preview = ScreenPreview(self._sink, dry_run=self._dry_run, max_width=self._max_width)

        return self._preview.frame()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--ip')
    parser.add_argument('--desktop', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--dry-run', action='store_true', help='Test HTTP bez podawania wejscia do Windows.')
    parser.add_argument('--preview', action='store_true', help='Udostepnij obraz glownego monitora sparowanemu iPadowi.')
    parser.add_argument('--preview-width', type=int, default=1280, choices=(960, 1280, 1600))
    args = parser.parse_args()
    if args.dry_run:
        ip = args.ip or '127.0.0.1'
        try:
            loopback = ipaddress.IPv4Address(ip).is_loopback
        except ipaddress.AddressValueError:
            loopback = False
        if not loopback:
            parser.error('Tryb testowy wymaga adresu IPv4 pętli zwrotnej.')
    else:
        try:
            ips = lan_ips()
        except (OSError, subprocess.SubprocessError):
            parser.error('Nie udało się odczytać fizycznych kart sieciowych Windows.')
        if not ips:
            parser.error('Brak aktywnej fizycznej karty z prywatnym adresem IPv4.')
        if args.ip:
            if args.ip not in ips:
                parser.error('Podany adres nie należy do aktywnej fizycznej karty w prywatnej sieci.')
            ip = args.ip
        elif len(ips) > 1 and args.desktop:
            print('NETWORK ' + ' '.join(ips), flush=True)
            selected = sys.stdin.readline().strip()
            if selected not in ips:
                parser.error('Wybierz adres IPv4 z listy fizycznych kart.')
            ip = selected
        elif len(ips) > 1:
            print('Wybierz IPv4 karty Wi-Fi/Ethernet w tej samej sieci co iPad:')
            for i, candidate in enumerate(ips, 1):
                print(f'{i}. {candidate}')
            try:
                choice = int(input('Numer: '))
                if not 1 <= choice <= len(ips):
                    raise ValueError()
                ip = ips[choice - 1]
            except (ValueError, EOFError):
                parser.error('Nieprawidlowy wybor. Uzyj --ip ADRES_IP.')
        else:
            ip = ips[0]
    sink = DryPen() if args.dry_run else WindowsPen()
    try:
        preview = None
        if args.preview:
            preview = OptionalPreview(sink, dry_run=args.dry_run, max_width=args.preview_width)
        serve(ip, args.port, sink, preview, desktop=args.desktop)
    finally:
        sink.close()


if __name__ == '__main__':
    main()
