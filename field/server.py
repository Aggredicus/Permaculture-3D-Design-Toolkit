"""Single-operator Linux pilot. Bind to loopback only."""
import argparse
import asyncio
from collections import deque
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlsplit

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route

from .store import Store, Denied, RESERVE_MS
from .project import MAX_BYTES, FORMATS, decode

ROOT = Path(__file__).resolve().parent.parent
ASSETS = {'': 'index.html', 'studio.js': 'studio.js', 'studio.css': 'studio.css',
          'walk.js': 'walk.js', 'example.json': '../examples/garden.json'}
HEADERS = {'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; "
           "connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
           'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer',
           'Cache-Control': 'no-store', 'Cross-Origin-Resource-Policy': 'same-origin',
           'Permissions-Policy': 'camera=(), geolocation=(), microphone=()'}


def compute(data, fmt):
    return subprocess.run([os.sys.executable, '-s', '-m', 'field.worker', fmt], cwd=ROOT, input=data,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=RESERVE_MS/1000,
                          env={'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'PYTHONNOUSERSITE': '1'})


async def body(req):
    if req.headers.get('content-type', '').split(';')[0] != 'application/json':
        raise Denied(415)
    data = bytearray()
    async with asyncio.timeout(6):
        async for chunk in req.stream():
            if len(data)+len(chunk) > MAX_BYTES:
                raise Denied(413)
            data.extend(chunk)
    try:
        p = decode(data)
        return bytes(data), p['title']
    except (ValueError, RecursionError, TypeError, OverflowError):
        raise Denied(422)


def application(store, origin):
    address = urlsplit(origin)
    if not re.fullmatch(r'https://[a-zA-Z0-9.-]+(:[0-9]+)?|http://127[.]0[.]0[.]1:[0-9]+', origin):
        raise ValueError('use loopback or an HTTPS proxy origin')
    slots = asyncio.Semaphore(2)
    starts = deque()

    async def dispatch(req: Request):
        if (req.headers.get('host') != address.netloc or req.headers.get('origin', origin) != origin
                or req.headers.get('sec-fetch-site', 'none') not in ('same-origin', 'none')):
            raise Denied(403)
        path = req.path_params['path']
        method = req.method
        if path in ASSETS and method == 'GET':
            return FileResponse(ROOT/'web'/ASSETS[path])
        if not path.startswith('api/'):
            raise Denied(404)
        now = time.monotonic()
        while starts and starts[0] < now-60:
            starts.popleft()
        if len(starts) >= 300:
            raise Denied(429)
        starts.append(now)
        auth = req.headers.get('authorization', '')
        if not auth.startswith('Bearer '):
            raise Denied(401)
        token = auth[7:]
        with store.authenticated(token):
            pass
        if path == 'api/projects':
            if method == 'GET':
                return JSONResponse(store.dashboard(token))
            if method == 'POST':
                data, title = await body(req)
                return JSONResponse(store.save(token, title, data), 201)
        if re.fullmatch('api/projects/[0-9a-f]{32}', path):
            key = path.split('/')[-1]
            if method == 'GET':
                blob, v = store.read(token, key)
                return Response(blob, media_type='application/json', headers={'ETag': f'"{v}"'})
            match = re.fullmatch('"([1-9][0-9]{0,9})"', req.headers.get('if-match', ''))
            if not match:
                raise Denied(428)
            v = int(match[1])
            if method == 'PUT':
                data, title = await body(req)
                return JSONResponse(store.save(token, title, data, key, v))
            if method == 'DELETE':
                store.read(token, key, True, v)
                return Response(status_code=204)
        if method == 'POST' and path in {'api/run/'+f for f in FORMATS}:
            fmt = path.split('/')[-1]
            data, _ = await body(req)
            if slots.locked():
                raise Denied(503)
            async with slots:
                ticket = store.reserve(token, fmt)
                start = time.monotonic()
                state = 'failed'
                try:
                    result = await asyncio.to_thread(compute, data, fmt)
                    if result.returncode:
                        raise Denied(422)
                    state = 'ok'
                    if fmt == 'json':
                        return Response(result.stdout, media_type='application/json')
                    return Response(result.stdout, media_type='application/octet-stream',
                                    headers={'Content-Disposition': f'attachment; filename="site.{fmt}"'})
                except subprocess.TimeoutExpired:
                    state = 'timeout'
                    raise Denied(504)
                finally:
                    store.settle(ticket, round(1000*(time.monotonic()-start)), state)
        raise Denied(404)

    async def route(req):
        try:
            response = await dispatch(req)
        except Denied as exc:
            response = Response(status_code=exc.code)
        except TimeoutError:
            response = Response(status_code=408)
        for k, v in HEADERS.items():
            response.headers[k] = v
        return response
    return Starlette(routes=[Route('/{path:path}', route, methods=['GET', 'POST', 'PUT', 'DELETE'])])


if __name__ == '__main__':
    import uvicorn
    cli = argparse.ArgumentParser()
    cli.add_argument('command', choices=['serve', 'issue', 'disable', 'usage'])
    cli.add_argument('--owner')
    cli.add_argument('--month')
    cli.add_argument('--slots', type=int, default=12)
    cli.add_argument('--seconds', type=int, default=600)
    cli.add_argument('--origin', default='http://127.0.0.1:8765')
    args = cli.parse_args()
    os.umask(0o077)
    directory = Path(os.getenv('FIELD_DATA', 'var'))
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    store = Store(directory/'field.sqlite')
    if args.command == 'issue':
        owner, key = store.issue(args.slots, args.seconds)
        print('Account', owner)
        print('Access key (shown once)', key)
    elif args.command == 'usage':
        if not args.month:
            cli.error('supply --month YYYY-MM')
        print(json.dumps(store.report(args.month), indent=2))
    elif args.command == 'disable':
        store.disable(args.owner)
    else:
        uvicorn.run(application(store, args.origin), host='127.0.0.1', port=8765,
                    proxy_headers=False, access_log=False, limit_concurrency=32)
