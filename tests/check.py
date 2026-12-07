#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Muhammad H. Ali
# SPDX-License-Identifier: MIT
"""Compile this checkout and run its example using an installed Clyth SDK."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEPENDENCIES = [('h2wire@0.1.0', [])]
EXAMPLE = 'examples/service.clyth'
COMMAND_PACKAGE = False
TITLE = 'HTTP/1.1 middleware and HTTP/2 prior-knowledge route'


def checked(*argv, cwd, **kwargs):
    return subprocess.run(list(argv), cwd=cwd, timeout=90, check=True, **kwargs)


def example(args):
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    compiler = str(Path(shutil.which(args.compiler) or args.compiler).absolute())
    manifest = json.loads((ROOT / "package.json").read_bytes())
    name = manifest["name"]
    if DEPENDENCIES:
        if args.sources:
            # Manual source packages work without a package manager or network.
            base = args.sources.resolve()
            packages = {}
            for metadata in base.glob("*/package.json"):
                pkg = json.loads(metadata.read_bytes())
                packages[pkg["name"] + "@" + pkg["version"]] = metadata.parent
        else:
            if args.registry is None:
                raise SystemExit("Supply --registry OFFLINE_MIRROR or --sources SIBLING_CHECKOUTS")
            pm = shutil.which("clythp")
            if pm is None:
                raise SystemExit("Install clythp or supply --sources")
            installed = out / "deps"
            # A registry ZIP cannot carry a lock containing its own content digest.
            # Independent repository checkouts ship release.lock alongside the ZIP.
            lock = ROOT / "release.lock"
            if not lock.is_file():
                lock = out / "release.lock"
                identity = name + "@" + manifest["version"]
                checked(pm, "--registry", args.registry.resolve(), "lock", identity, "-o", lock, cwd=out)
            checked(pm, "--offline", "--registry", args.registry.resolve(), "sync", lock, "--dest", installed, cwd=out)
            packages = {p.name:p for p in (installed / "current").iterdir() if p.is_dir()}
    else:
        packages = {}
    modules = {}
    def bindings(names):
        return [arg for dep in names for arg in ("--module", f"{dep}={modules[dep]}")]
    for full, dependencies in DEPENDENCIES:
        unit = full.split("@")[0]
        if full not in packages:
            raise SystemExit("Missing pinned source dependency " + full)
        modules[unit] = out / (unit + ".cmod")
        checked(compiler, "build-module", packages[full], "--no-packages", "--name", unit, *bindings(dependencies), "-o", modules[unit], cwd=out)
    all_deps = list(modules)
    if not COMMAND_PACKAGE:
        modules[name] = out / (name + ".cmod")
        checked(compiler, "build-module", ROOT, "--no-packages", "--name", name, *bindings(all_deps), "-o", modules[name], cwd=out)
    source = ROOT if COMMAND_PACKAGE else ROOT / EXAMPLE
    exe = out / "application"
    checked(compiler, "build", source, "--no-packages", *bindings(modules), "-o", exe, cwd=out)
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        work = Path(scratch)
        test(exe, work, args)
    if not Path(str(exe) + ".licenses.json").is_file():
        raise SystemExit("Expected application license metadata")
    print(TITLE + " passed")
    print(exe)


import socket
import http.client
import time
import signal
from contextlib import contextmanager

@contextmanager
def server(argv):
    with subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True) as p:
        try:
            yield p
        finally:
            if p.poll() is None:os.killpg(p.pid,signal.SIGTERM)
            try:p.wait(2)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid,signal.SIGKILL);p.wait(2)


def connect(port, proc):
    end=time.monotonic()+8
    while time.monotonic()<end:
        if proc.poll() is not None:
            raise RuntimeError(f"server exited {proc.returncode}: {proc.communicate()}")
        try:return socket.create_connection(("127.0.0.1",port),timeout=3)
        except ConnectionRefusedError:time.sleep(.015)
    raise TimeoutError("server did not open listener")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        return s.getsockname()[1]


def http1(stream,path="/hello/Mira",headers=b"",close=True):
    stream.sendall(b"GET "+path.encode()+b" HTTP/1.1\r\nHost: api.example.test\r\n"+headers+(b"Connection: close\r\n" if close else b"")+b"\r\n")
    response=http.client.HTTPResponse(stream)
    response.begin()
    return response.status,response.read()


def exact(stream,n):
    result=bytearray()
    while len(result)<n:
        block=stream.recv(n-len(result))
        if not block:raise EOFError("incomplete frame")
        result.extend(block)
    return bytes(result)


def h2frame(kind,flags,stream_id,payload):
    return len(payload).to_bytes(3,"big")+bytes([kind,flags])+stream_id.to_bytes(4,"big")+payload


def h2get(stream,secure=False):
    path=b"/hello/Mira";host=b"api.example.test"
    fields=bytes([0x82,0x87 if secure else 0x86,1,len(host)])+host+bytes([4,len(path)])+path
    stream.sendall(b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n"+h2frame(4,0,0,b"")+h2frame(1,5,1,fields))
    body=b""; headers=False
    for _ in range(24):
        h=exact(stream,9);payload=exact(stream,int.from_bytes(h[:3],"big"));kind,flags=h[3],h[4];number=int.from_bytes(h[5:],"big")
        if kind==4 and not flags&1:stream.sendall(h2frame(4,1,0,b""))
        if kind==1 and number==1:headers=True
        if kind==0 and number==1:body+=payload
        if kind in (0,1) and flags&1 and number==1:
            assert headers and body==b"Hello Mira",body
            return body
    raise AssertionError("HTTP/2 stream did not complete")


def test_web(exe):
    for h1 in (True,False):
        port=free_port();args=[exe,*(["--http1"] if h1 else []),str(port),"127.0.0.1","7"]
        with server(args) as proc:
            with connect(port,proc) as stream:
                if h1:
                    assert http1(stream,close=False)==(200,b"Hello Mira")
                    assert http1(stream)==(200,b"Hello Mira")
                else:h2get(stream)
            if h1:
                with connect(port,proc) as stream:assert http1(stream,headers=b"x-paused: yes\r\n")== (503,b"Temporarily paused")
    return "separate plaintext HTTP/1.1 and prior-knowledge HTTP/2 sessions, route parameter and middleware response"


def test(exe, work, args):
    test_web(exe)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default="clythc")
    parser.add_argument("--registry", type=Path, help="extracted official offline source registry")
    parser.add_argument("--sources", type=Path, help="directory of independently checked-out dependency sources")
    parser.add_argument("--out", type=Path, default=ROOT / ".build/check")

    example(parser.parse_args())
