"""A deliberately small controlled gateway for the cache and desynchronization labs.

All other paths are forwarded to the Flask application. The special parser behavior
exists only inside this isolated CTF container; it is not a general-purpose proxy.
"""
import asyncio
import os


CACHE = {}
FLAG_DESYNC = os.environ['FLAG_DESYNC']
BACKEND_HOST = os.environ.get('BACKEND_HOST', 'web')
BACKEND_PORT = int(os.environ.get('BACKEND_PORT', '8000'))
GATEWAY_PORT = int(os.environ.get('GATEWAY_PORT', '8087'))


def headers_from(raw_head):
    lines = raw_head.decode('iso-8859-1').split('\r\n')
    request_line = lines[0]
    pairs = []
    lower = {}
    for line in lines[1:]:
        if ':' not in line:
            continue
        name, value = line.split(':', 1)
        value = value.strip()
        pairs.append((name, value))
        lower.setdefault(name.lower(), []).append(value)
    return request_line, pairs, lower


def response_with_header(response, name, value):
    split = response.find(b'\r\n\r\n')
    if split < 0:
        return response
    return response[:split] + ('\r\n%s: %s' % (name, value)).encode() + response[split:]


def lab_response(title, message, flag):
    body = '''<!doctype html><html><head><meta charset="utf-8"><title>%s</title><style>body{font-family:system-ui;background:#f7f5ef;color:#132526;padding:8vw}main{background:#fff;border:1px solid #d7dfda;border-radius:16px;max-width:760px;padding:36px}code{overflow-wrap:anywhere;background:#eef3e5;padding:4px}</style></head><body><main><p>MERIDIAN TRANSPORT LAB</p><h1>%s</h1><p>%s</p><p>Transport audit reference: <code>%s</code></p></main></body></html>''' % (title, title, message, flag)
    encoded = body.encode()
    return b'HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nContent-Length: ' + str(len(encoded)).encode() + b'\r\nConnection: close\r\n\r\n' + encoded


async def forward(request_line, pairs, body):
    outgoing = [request_line]
    outgoing.extend('%s: %s' % (name, value) for name, value in pairs if name.lower() != 'connection')
    outgoing.append('Connection: close')
    raw = ('\r\n'.join(outgoing) + '\r\n\r\n').encode('iso-8859-1') + body
    backend_reader, backend_writer = await asyncio.open_connection(BACKEND_HOST, BACKEND_PORT)
    backend_writer.write(raw)
    await backend_writer.drain()
    response = await backend_reader.read()
    backend_writer.close()
    await backend_writer.wait_closed()
    return response


async def handle(reader, writer):
    try:
        raw_head = await reader.readuntil(b'\r\n\r\n')
        request_line, pairs, lower = headers_from(raw_head[:-4])
        parts = request_line.split(' ')
        if len(parts) < 2:
            raise ValueError('invalid request line')
        method, target = parts[0], parts[1]
        content_length = int(lower.get('content-length', ['0'])[-1])
        body = await reader.readexactly(content_length) if content_length else b''

        has_conflicting_lengths = 'content-length' in lower and any('chunked' in value.lower() for value in lower.get('transfer-encoding', []))
        if target.startswith('/relay/dispatch') and method == 'POST' and has_conflicting_lengths:
            # Front parser uses Content-Length. The isolated downstream lab parser reads the
            # chunk boundary and observes the queued internal request in the remaining bytes.
            if b'0\r\n\r\nGET /relay/private-note HTTP/1.1' in body:
                response = lab_response('Boundary mismatch observed', 'The controlled downstream parser accepted a second request after the chunk terminator.', FLAG_DESYNC)
            else:
                response = lab_response('Boundary mismatch rejected', 'The relay saw conflicting request framing but no valid queued lab request.', 'No transport audit record issued.')
        elif method == 'GET' and target.startswith('/bulletins/weekly'):
            if target in CACHE:
                response = response_with_header(CACHE[target], 'X-Meridian-Cache', 'HIT')
            else:
                response = await forward(request_line, pairs, body)
                CACHE[target] = response
                response = response_with_header(response, 'X-Meridian-Cache', 'MISS')
        else:
            response = await forward(request_line, pairs, body)
        writer.write(response)
        await writer.drain()
    except (asyncio.IncompleteReadError, ValueError, ConnectionError):
        writer.write(b'HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
        await writer.drain()
    finally:
        writer.close()
        await writer.wait_closed()


async def main():
    server = await asyncio.start_server(handle, '0.0.0.0', GATEWAY_PORT)
    async with server:
        await server.serve_forever()


if __name__ == '__main__':
    asyncio.run(main())
