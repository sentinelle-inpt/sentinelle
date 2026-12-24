"""Egress guard: the only way out to the web for collectors.

A small forward proxy that lives inside the worker process, on a loopback port, for the duration of
one acquisition. Browsers and HTTP clients are pointed at it, so the SSRF policy applies to every
connection they open: first request, redirect, image, script, fetch(), WebSocket. The guard connects
to the very address it checked, which also defeats DNS rebinding.

HTTPS stays end-to-end encrypted: the guard sees the host name, never the content.
"""
from __future__ import annotations

import asyncio
import contextlib
from urllib.parse import urlsplit

from sentinelle_contracts import UnsafeURLError, resolve_public

MAX_HEADER = 64 * 1024
CONNECT_TIMEOUT = 15.0
HEADER_TIMEOUT = 30.0
IDLE_TIMEOUT = 120.0
HOP_BY_HOP = {b"proxy-connection", b"proxy-authorization", b"connection", b"keep-alive"}


class EgressGuard:
    def __init__(self) -> None:
        self._server: asyncio.Server | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        self.blocked: list[str] = []          # "host:port: reason", shown in the agent log

    @property
    def url(self) -> str:
        if self._server is None:
            raise RuntimeError("the egress guard is not running")
        return f"http://127.0.0.1:{self._server.sockets[0].getsockname()[1]}"

    async def __aenter__(self) -> EgressGuard:
        self._server = await asyncio.start_server(self._accept, "127.0.0.1", 0, limit=MAX_HEADER)
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._server is not None:
            self._server.close()
        for t in list(self._tasks):
            t.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._server = None

    async def _accept(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        if task is not None:
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)
        try:
            await self._handle(reader, writer)
        except (OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, TimeoutError, ValueError):
            pass
        finally:
            writer.close()
            with contextlib.suppress(Exception):
                await writer.wait_closed()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), HEADER_TIMEOUT)
        request_line, *header_lines = head[:-4].split(b"\r\n")
        method, target, version = request_line.split(b" ", 2)
        tunnel = method.upper() == b"CONNECT"
        parts = urlsplit(("//" if tunnel else "") + target.decode("ascii"))
        host, port = parts.hostname or "", parts.port or (443 if tunnel else 80)
        if not host or (not tunnel and parts.scheme != "http"):
            return await self._refuse(writer, host, port, "malformed proxy request")
        try:
            addresses = await asyncio.to_thread(resolve_public, host, port)
        except UnsafeURLError as e:
            return await self._refuse(writer, host, port, str(e))
        upstream = await self._connect(addresses, port)
        if upstream is None:
            writer.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            return await writer.drain()
        up_reader, up_writer = upstream
        try:
            if tunnel:
                writer.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
                await writer.drain()
            else:
                # One request per connection: a second request on it could name another host.
                keep = [h for h in header_lines if h.split(b":", 1)[0].strip().lower() not in HOP_BY_HOP]
                path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
                up_writer.write(b"\r\n".join([b" ".join([method, path.encode("ascii"), version]), *keep,
                                              b"Connection: close"]) + b"\r\n\r\n")
                await up_writer.drain()
            await self._relay(reader, writer, up_reader, up_writer)
        finally:
            up_writer.close()

    async def _refuse(self, writer: asyncio.StreamWriter, host: str, port: int, reason: str) -> None:
        self.blocked.append(f"{host}:{port}: {reason}")
        body = f"Blocked by the Sentinelle egress guard: {reason}".encode()
        writer.write(b"HTTP/1.1 403 Forbidden\r\nX-Sentinelle-Blocked: 1\r\nContent-Type: text/plain\r\n"
                     b"Connection: close\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
        await writer.drain()

    @staticmethod
    async def _connect(addresses: list[str], port: int
                       ) -> tuple[asyncio.StreamReader, asyncio.StreamWriter] | None:
        for a in addresses:
            with contextlib.suppress(OSError, TimeoutError):
                return await asyncio.wait_for(asyncio.open_connection(a, port), CONNECT_TIMEOUT)
        return None

    @staticmethod
    async def _relay(c_reader: asyncio.StreamReader, c_writer: asyncio.StreamWriter,
                     u_reader: asyncio.StreamReader, u_writer: asyncio.StreamWriter) -> None:
        async def pump(src: asyncio.StreamReader, dst: asyncio.StreamWriter) -> None:
            while data := await asyncio.wait_for(src.read(65536), IDLE_TIMEOUT):
                dst.write(data)
                await dst.drain()
            if dst.can_write_eof():
                dst.write_eof()

        up = asyncio.create_task(pump(c_reader, u_writer))
        try:
            await pump(u_reader, c_writer)          # the answer decides when the exchange is over
        finally:
            up.cancel()
            await asyncio.gather(up, return_exceptions=True)
