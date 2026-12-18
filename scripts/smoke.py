import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def unused_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def main():
    go = shutil.which('go')
    if go is None:
        raise SystemExit('Install Go 1.24+ and add it to PATH')
    engine_port = unused_port()
    api_port = unused_port()
    while api_port == engine_port:
        api_port = unused_port()
    engine_url = f'http://127.0.0.1:{engine_port}'
    api_url = f'http://127.0.0.1:{api_port}'
    env = dict(os.environ, HTTP_ADDR=f'127.0.0.1:{engine_port}', FEED_MODE='demo',
               ENGINE_URL=engine_url, API_TOKEN='smoke-engine-token',
               STRATEGY_API_TOKEN='smoke-service-token', PYTHONPATH=str(ROOT / 'python'))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(path, body=None):
        raw = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(api_url + path, data=raw,
                                     headers={'Content-Type': 'application/json',
                                              'Authorization': 'Bearer smoke-service-token'})
        try:
            with opener.open(req, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    processes = []
    with tempfile.TemporaryDirectory() as directory:
        binary = str(Path(directory) / ('engine.exe' if os.name == 'nt' else 'engine'))
        subprocess.run([go, 'build', '-buildvcs=false', '-o', binary, './cmd/server'], cwd=ROOT, check=True)
        log_path = Path(directory) / 'services.log'
        with log_path.open('w') as log:
            try:
                processes.append(subprocess.Popen([binary], cwd=ROOT, env=env, stdout=log, stderr=log))
                processes.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', 'strategy.api.main:app',
                                                    '--host', '127.0.0.1', '--port', str(api_port)],
                                                   cwd=ROOT, env=env, stdout=log, stderr=log))
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    if any(p.poll() is not None for p in processes):
                        raise RuntimeError(log_path.read_text())
                    try:
                        status, state = request('/v1/engine/state')
                        if status == 200 and state['ready']:
                            break
                    except OSError:
                        pass
                    time.sleep(.1)
                else:
                    raise RuntimeError('Services are not yet ready: ' + log_path.read_text())
                assert request('/healthz')[0] == 200
                assert request('/openapi.json')[0] == 200
                order = {'client_order_id': 'smoke-id', 'side': 'buy', 'type': 'market', 'quantity': '0.001'}
                status, original = request('/v1/engine/orders', order)
                assert status == 200 and original['status'] == 'FILLED', original
                status, repeated = request('/v1/engine/orders', order)
                assert repeated['id'] == original['id']
                assert request('/v1/engine/orders', dict(order, quantity='0.002'))[0] == 409
                _, resting = request('/v1/engine/orders', dict(order, client_order_id='smoke-limit', type='limit', limit_price='1.00'))
                assert resting['status'] == 'OPEN', resting
                assert request(f"/v1/engine/orders/{resting['id']}/cancel", {})[1]['status'] == 'CANCELLED'
                assert request('/v1/engine/halt', {'enabled': True})[0] == 200
                _, rejected = request('/v1/engine/orders', dict(order, client_order_id='halted-order'))
                assert rejected['status'] == 'REJECTED' and 'kill switch' in rejected['reason']
                assert request('/v1/engine/halt', {'enabled': False})[0] == 200
                runner = subprocess.run([sys.executable, '-m', 'strategy.runner', '--url', engine_url,
                                         '--signal-url', api_url, '--fast', '1', '--slow', '3',
                                         '--threshold-bps', '0', '--interval', '.1', '--steps', '32'],
                                        cwd=ROOT, env=env, capture_output=True, text=True, timeout=20)
                assert runner.returncode == 0, runner.stderr
                _, state = request('/v1/engine/state')
                algo_orders = [o for o in state['orders'] if o['source'] == 'python-sma']
                assert any(o['filled_quantity'] != '0.00000000' for o in algo_orders), runner.stderr
                assert '/v1/signals' in log_path.read_text(), 'runner did not call FastAPI'
                print('PASS: Go + FastAPI + Python runner; signal calls, fills, duplicate IDs, cancellation and risk halt')
                print(runner.stderr.strip())
            finally:
                for process in reversed(processes):
                    process.terminate()
                for process in reversed(processes):
                    try:
                        process.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()


if __name__ == '__main__':
    main()