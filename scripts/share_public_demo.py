#!/usr/bin/env python3
"""Share a clean demo-only Clarity instance temporarily using Cloudflare Quick Tunnels.

The app and tunnel run on this computer. A connected hosting account is required
for an independent permanent deployment. Existing local client data is not served.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from redflag import settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cloudflared', default=shutil.which('cloudflared'))
    parser.add_argument('--public-url', help='Use an already running external tunnel instead of Cloudflare.')
    parser.add_argument('--port', type=int, default=8877)
    parser.add_argument('--data-directory', default=str(ROOT / 'data' / 'public-demo'))
    args = parser.parse_args()
    if not args.public_url and (not args.cloudflared or not Path(args.cloudflared).is_file()):
        parser.error('Provide the installed cloudflared executable with --cloudflared.')
    # Do not attach a public tunnel to some other process already using the port.
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', args.port))
    data_dir = Path(args.data_directory).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    private_settings = settings.load()
    config_file = data_dir / 'settings.json'
    if not config_file.exists():
        config_file.write_text(json.dumps({'model': private_settings.get('model', ''), 'parallel': 4}))
        config_file.chmod(0o600)
    tunnel = app = None
    try:
        with open(data_dir / 'tunnel.log', 'w') as tunnel_log, open(data_dir / 'app.log', 'a') as app_log:
            origin = args.public_url.rstrip('/') if args.public_url else None
            if origin and not re.fullmatch(r'https://[a-zA-Z0-9.-]+', origin):
                parser.error('--public-url must be an HTTPS origin without a path.')
            if not origin:
                tunnel = subprocess.Popen([args.cloudflared, 'tunnel', '--no-autoupdate', '--protocol', 'http2', '--url',
                                       'http://127.0.0.1:%d' % args.port], stdout=tunnel_log, stderr=subprocess.STDOUT)
            deadline = time.monotonic() + 55
            while not origin and time.monotonic() < deadline:
                if tunnel.poll() is not None:
                    raise RuntimeError('Tunnel startup failed. See %s.' % (data_dir / 'tunnel.log'))
                match = re.search(r'https://[a-z0-9-]+\.trycloudflare\.com', (data_dir / 'tunnel.log').read_text())
                if match:
                    origin = match[0]
                    break
                time.sleep(.25)
            if not origin:
                raise RuntimeError('The tunnel did not return a public address. See tunnel.log.')
            app_env = dict(os.environ, HOST='127.0.0.1', PORT=str(args.port), PUBLIC_URL=origin,
                           CLARITY_DATA_DIR=str(data_dir), CLARITY_DEMO_ONLY='1', CLARITY_LOCK_SETTINGS='1',
                           PYTHONUNBUFFERED='1')
            app_env.pop('DEMO_SITE_URL', None)
            app_env.pop('CLARITY_PASSWORD', None)
            if private_settings.get('key'):
                app_env['GEMINI_API_KEY'] = private_settings['key']
            app = subprocess.Popen([sys.executable, str(ROOT / 'app.py'), '--no-browser'],
                                   cwd=str(ROOT), env=app_env, stdout=app_log, stderr=subprocess.STDOUT)
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if app.poll() is not None:
                    raise RuntimeError('The demo app did not start. See app.log.')
                try:
                    with urllib.request.urlopen('http://127.0.0.1:%d/healthz' % args.port, timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    time.sleep(.25)
            else:
                raise RuntimeError('The demo app health check timed out.')
            with urllib.request.urlopen(origin + '/healthz', timeout=30) as response:
                if response.status != 200:
                    raise RuntimeError('The public demo health check failed.')
            (data_dir / 'share.json').write_text(json.dumps({'origin': origin, 'demo_url': origin + '/demo/',
                                                           'local_port': args.port, 'temporary': True}, indent=2))
            print('Clarity: ' + origin, flush=True)
            print('Lanternway: ' + origin + '/demo/', flush=True)
            print('Temporary share. Keep this computer awake and this process running. Ctrl+C stops it.', flush=True)
            while app.poll() is None and (tunnel is None or tunnel.poll() is None):
                time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        (data_dir / 'share.json').unlink(missing_ok=True)
        for process in (app, tunnel):
            if process and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()


if __name__ == '__main__':
    main()
