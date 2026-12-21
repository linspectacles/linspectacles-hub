#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# LinSpectacles - Linux Inspection Suite
# Copyright (C) 2026 brunonlinespace
# GPL-3.0-or-later

"""Single-user local Hub control channel; terminal imports only the standard library.

No background daemon, network listener or system-service control is created.
The GUI owns an AF_UNIX socket, watched in its existing Qt event loop.
"""

import hashlib
import json
import os
import socket
import stat
import tempfile
from pathlib import Path

MAX_REQUEST = 2048


def _private_directory(create=False):
    """Use only a private, current-user-owned location for the local control socket."""
    uid = os.getuid()
    xdg = os.environ.get('XDG_RUNTIME_DIR', '').strip()
    candidates = [Path(xdg)] if xdg and Path(xdg).is_absolute() else []
    candidates.append(Path(tempfile.gettempdir()) / f'linspectacles-{uid}')
    for index, path in enumerate(candidates):
        if index and create:
            try:
                path.mkdir(mode=0o700, parents=False, exist_ok=True)
            except OSError:
                continue
        try:
            details = path.lstat()
        except OSError:
            continue
        if (stat.S_ISDIR(details.st_mode) and details.st_uid == uid and
                not (details.st_mode & 0o077)):
            return path
    return None


def socket_path(program_root, create=False):
    directory = _private_directory(create=create)
    if directory is None:
        raise RuntimeError('No private user runtime directory available for Hub control')
    suffix = hashlib.sha256(str(Path(program_root).resolve()).encode('utf-8')).hexdigest()[:16]
    return directory / f'linspectacles-hub-{suffix}.sock'


def send_command(program_root, command):
    """Contact only the GUI running from this exact Hub program root."""
    path = socket_path(program_root)
    conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    conn.settimeout(2.0)
    try:
        conn.connect(str(path))
        conn.sendall((json.dumps({'command': command}) + '\n').encode('utf-8'))
        data = conn.recv(MAX_REQUEST)
        response = json.loads(data.decode('utf-8').strip())
        if not isinstance(response, dict) or not isinstance(response.get('ok'), bool):
            raise ValueError('Invalid Hub control response')
        return response
    finally:
        conn.close()


class LocalControlServer:
    """Nonblocking listener; caller uses QSocketNotifier for readiness."""
    def __init__(self, program_root):
        self.path = socket_path(program_root, create=True)
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.setblocking(False)
        self.inode = None
        try:
            if os.path.lexists(self.path):
                # Never displace a live Hub's control socket.
                probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                probe.settimeout(0.3)
                try:
                    probe.connect(str(self.path))
                except OSError as exc:
                    if isinstance(exc, (ConnectionRefusedError, FileNotFoundError)):
                        self.path.unlink(missing_ok=True)
                    else:
                        raise RuntimeError(f'Existing Hub socket cannot be verified: {exc}')
                else:
                    raise RuntimeError('Another Hub instance already owns the control socket')
                finally:
                    probe.close()
            self.sock.bind(str(self.path))
            os.chmod(self.path, 0o600)
            self.inode = self.path.stat().st_ino
            self.sock.listen(5)
        except Exception:
            self.sock.close()
            raise

    def fileno(self):
        return self.sock.fileno()

    def process_ready(self, handler):
        while True:
            try:
                connection, _ = self.sock.accept()
            except BlockingIOError:
                return
            except OSError:
                return
            with connection:
                # Small bounded read grace avoids a connect/send race.
                connection.settimeout(0.2)
                try:
                    data = connection.recv(MAX_REQUEST)
                    request = json.loads(data.decode('utf-8').strip())
                    action = request.get('command') if isinstance(request, dict) else None
                    if action not in ('refresh', 'restart', 'config'):
                        raise ValueError('Unsupported Hub control request')
                    response = handler(action)
                    if not isinstance(response, dict) or not isinstance(response.get('ok'), bool):
                        raise ValueError('Invalid control handler response')
                except (OSError, ValueError, UnicodeError) as exc:
                    response = {'ok': False, 'message': str(exc)}
                try:
                    connection.sendall((json.dumps(response) + '\n').encode('utf-8'))
                except OSError:
                    pass

    def close(self):
        self.sock.close()
        try:
            if self.inode is not None and self.path.stat().st_ino == self.inode:
                self.path.unlink()
        except OSError:
            pass
