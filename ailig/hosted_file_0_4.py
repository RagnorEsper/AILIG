"""Bounded read-only file boundary and effect-free replay.

Python uses an owned native provider over private pipes. The provider retains
the directory handle; Python never reopens guest paths using ambient authority.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import queue
import re
import subprocess
import tempfile
import threading
import uuid

from ailig.memory_json_0_4 import equal
from ailig.canonical import canonical_bytes, canonical_hash
from ailig.hosted_clock_0_4 import _exact, _hex, _uint, _parameters, NAME
from ailig.result_value_0_3 import validate_typed_runtime_value_0_3
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3

MAX_FILE = 1_048_576
MAX_TOTAL = 4_194_304
MAX_RESPONSE = 2_097_152
FAILURES = frozenset(('authority_denied', 'revoked', 'cancelled', 'expired', 'call_budget_exceeded',
                     'byte_budget_exceeded', 'not_found', 'not_regular', 'size_exceeded', 'access_denied',
                     'io_error', 'backend_timeout', 'backend_unavailable', 'backend_protocol_error'))


def safe_path(path):
    if not isinstance(path, str) or not re.fullmatch(r'[A-Za-z0-9_./-]{1,1024}', path): return False
    for part in path.split('/'):
        stem = part.split('.')[0].lower()
        if (not part or part in ('.', '..') or part.endswith('.') or stem in ('con', 'prn', 'aux', 'nul')
                or re.fullmatch(r'(com|lpt)[0-9]', stem)): return False
    return True


def validate_artifact(artifact):
    _exact(artifact, {'schema', 'kernel', 'entrypoint', 'bindings', 'limits', 'read_only', 'artifact_sha256'})
    if artifact['schema'] != 'ailig.hosted-file-artifact/0.4' or artifact['read_only'] is not True:
        raise ValueError('unsupported hosted file artifact')
    validate_structured_linked_module_0_3(artifact['kernel'])
    validate_structured_linked_execution_limits_0_3(artifact['limits'])
    if artifact['kernel']['interface']['profile'] != 'hosted' or artifact['entrypoint'] not in artifact['kernel']['entrypoints']:
        raise ValueError('file observations require exported hosted kernel')
    bindings, parameters = artifact['bindings'], _parameters(artifact)
    if not isinstance(bindings, list) or not 1 <= len(bindings) <= 64 or len(bindings) != len(parameters):
        raise ValueError('file binding count differs')
    types = {t['type_sha256']: t['type'] for t in artifact['kernel']['interface']['types']}
    args = reads = reservation = 0
    for binding, parameter in zip(bindings, parameters, strict=True):
        if isinstance(binding, dict) and binding.get('kind') == 'file-read':
            _exact(binding, {'kind', 'capability', 'path', 'max_bytes'})
            if not isinstance(binding['capability'], str) or not NAME.fullmatch(binding['capability']) or not safe_path(binding['path']):
                raise ValueError('invalid file import path/capability')
            if not _uint(binding['max_bytes'], MAX_FILE): raise ValueError('invalid file bound')
            if types[parameter['type_sha256']] != {'kind': 'bytes', 'max_bytes': binding['max_bytes']}:
                raise ValueError('file import must match bounded bytes parameter')
            reads += 1
            reservation += binding['max_bytes'] + 1
        else:
            _exact(binding, {'kind', 'index'})
            if binding['kind'] != 'argument' or not _uint(binding['index'], 63) or binding['index'] != args:
                raise ValueError('file arguments must be consecutive')
            args += 1
    if reads == 0 or reservation > MAX_TOTAL: raise ValueError('invalid aggregate file capacity')
    if artifact['artifact_sha256'] != canonical_hash({k: v for k, v in artifact.items() if k != 'artifact_sha256'}):
        raise ValueError('file artifact identity mismatch')
    return artifact


def build_artifact(kernel, entrypoint, bindings, limits):
    value = {'schema': 'ailig.hosted-file-artifact/0.4', 'kernel': kernel, 'entrypoint': entrypoint,
             'bindings': bindings, 'limits': limits, 'read_only': True}
    return validate_artifact({**value, 'artifact_sha256': canonical_hash(value)})


def _preflight(artifact, arguments):
    validate_artifact(artifact)
    count = sum(b['kind'] == 'argument' for b in artifact['bindings'])
    if not isinstance(arguments, list) or len(arguments) != count: raise ValueError('file argument count differs')
    types = {t['type_sha256']: t['type'] for t in artifact['kernel']['interface']['types']}
    for binding, parameter in zip(artifact['bindings'], _parameters(artifact), strict=True):
        if binding['kind'] == 'argument':
            arg = arguments[binding['index']]
            _exact(arg, {'type_sha256', 'value'})
            if arg['type_sha256'] != parameter['type_sha256']: raise ValueError('file argument type differs')
            validate_typed_runtime_value_0_3(arg['value'], types[parameter['type_sha256']])


def replay(artifact, arguments, observations, terminal_failure=None):
    _preflight(artifact, arguments)
    imports = [(i, b) for i, b in enumerate(artifact['bindings']) if b['kind'] == 'file-read']
    if not isinstance(observations, list) or len(observations) > len(imports): raise ValueError('invalid file observations')
    epoch = None
    for observed, (index, binding) in zip(observations, imports):
        _exact(observed, {'binding', 'capability', 'operation', 'path', 'epoch', 'value'})
        if (type(observed['binding']) is not int or observed['binding'] != index or observed['operation'] != 'file.read'
                or observed['capability'] != binding['capability'] or observed['path'] != binding['path']):
            raise ValueError('file observation differs from import')
        if not _hex(observed['epoch'], 32) or epoch is not None and epoch != observed['epoch']:
            raise ValueError('invalid/mixed file epoch')
        epoch = observed['epoch']
        validate_typed_runtime_value_0_3(observed['value'], {'kind': 'bytes', 'max_bytes': binding['max_bytes']})
    if terminal_failure is None:
        if len(observations) != len(imports): raise ValueError('missing file observations')
    else:
        _exact(terminal_failure, {'binding', 'code'})
        if (len(observations) == len(imports) or type(terminal_failure['binding']) is not int
                or terminal_failure['binding'] != imports[len(observations)][0]
                or not isinstance(terminal_failure['code'], str) or terminal_failure['code'] not in FAILURES):
            raise ValueError('invalid file terminal failure')
    kernel = None
    if terminal_failure is None:
        observed = {v['binding']: v for v in observations}
        values = [arguments[b['index']] if b['kind'] == 'argument' else
                  {'type_sha256': p['type_sha256'], 'value': observed[i]['value']}
                  for i, (b, p) in enumerate(zip(artifact['bindings'], _parameters(artifact), strict=True))]
        kernel = execute_structured_linked_module_outcome_0_3(artifact['kernel'], artifact['entrypoint'], values, artifact['limits'])
    value = {'schema': 'ailig.hosted-file-receipt/0.4', 'artifact_sha256': artifact['artifact_sha256'],
             'arguments': arguments, 'observations': observations, 'terminal_failure': terminal_failure,
             'kernel_outcome': kernel, 'status': 'succeeded' if kernel is not None and kernel['status'] == 'succeeded' else 'failed',
             'read_only': False}
    return {**value, 'receipt_sha256': canonical_hash(value)}


def validate_receipt(artifact, receipt):
    _exact(receipt, {'schema', 'artifact_sha256', 'arguments', 'observations', 'terminal_failure', 'kernel_outcome', 'status', 'read_only', 'receipt_sha256'})
    expected = replay(artifact, receipt['arguments'], receipt['observations'], receipt['terminal_failure'])
    if not equal(expected, receipt):
        raise ValueError('file receipt mismatch')
    return receipt


def _receive(process, responses, stopped):
    try:
        while not stopped.is_set():
            line = process.stdout.readline(MAX_RESPONSE + 1)
            if not line: break
            if len(line) > MAX_RESPONSE or not line.endswith(b'\n'): raise ValueError('invalid provider response size')
            value = json.loads(line)
            while not stopped.is_set():
                try: responses.put(value, timeout=0.1); break
                except queue.Full: pass
    except (OSError, ValueError):
        pass
    finally:
        while not stopped.is_set():
            try: responses.put(None, timeout=0.1); break
            except queue.Full: pass


class NativeFileAuthority:
    """Trusted host configuration; requires a private owned native provider.

    Use a context manager. A request timeout terminates this provider permanently;
    it is not a promise of hard I/O deadlines for arbitrary OS filesystems.
    """
    def __init__(self, artifact, capability, root, binary, *, epoch=None, max_calls=64,
                 max_total_bytes=MAX_TOTAL, ttl_ms=5000, request_timeout_ms=5000):
        artifact = copy.deepcopy(artifact)
        validate_artifact(artifact)
        epoch = uuid.uuid4().hex if epoch is None else epoch
        if (not isinstance(capability, str) or not NAME.fullmatch(capability) or not _hex(epoch, 32)
                or not Path(root).is_absolute() or not Path(binary).is_absolute()
                or not _uint(max_calls, 64) or not _uint(max_total_bytes, MAX_TOTAL)
                or not _uint(ttl_ms, 60000) or ttl_ms == 0
                or not _uint(request_timeout_ms, 60000) or request_timeout_ms == 0):
            raise ValueError('invalid native file authority configuration')
        self._artifact = artifact['artifact_sha256']
        self._epoch = epoch
        self._timeout = request_timeout_ms / 1000
        self._io = threading.Lock()
        self._state = threading.Lock()
        self._reason = None
        self._stopped = threading.Event()
        self._responses = queue.Queue(maxsize=2)
        self._temp = tempfile.TemporaryDirectory(prefix='ailig-file-authority-')
        self._process = None
        try:
            path = Path(self._temp.name) / 'artifact.json'
            path.write_bytes(canonical_bytes(artifact))
            self._process = subprocess.Popen([str(binary), 'hosted-files', 'serve', str(path), capability,
                str(root), epoch, str(max_calls), str(max_total_bytes), str(ttl_ms)], stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, shell=False, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            self._reader = threading.Thread(target=_receive, args=(self._process, self._responses, self._stopped), daemon=True)
            self._reader.start()
            ready = self._responses.get(timeout=max(5.0, self._timeout))
            if ready != {'ready': True, 'artifact_sha256': self._artifact, 'epoch': epoch}:
                raise ValueError('native file provider unavailable')
        except (OSError, ValueError, queue.Empty):
            self.close()
            raise ValueError('native file provider unavailable') from None

    def _stop(self, reason):
        with self._state:
            if self._reason is None: self._reason = reason
        process = self._process
        if process is not None and process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                process.kill()
                try: process.wait(timeout=1)
                except subprocess.TimeoutExpired: pass
            except OSError: pass

    def revoke(self): self._stop('revoked')
    def cancel(self): self._stop('cancelled')

    def _observe(self, artifact_sha256, index):
        with self._io:
            if artifact_sha256 != self._artifact: return None, 'authority_denied'
            with self._state:
                if self._reason is not None: return None, self._reason
            try:
                request = {'schema': 'ailig.file-provider-request/0.4', 'artifact_sha256': artifact_sha256, 'binding': index}
                self._process.stdin.write(canonical_bytes(request) + b'\n')
                self._process.stdin.flush()
                value = self._responses.get(timeout=self._timeout)
                _exact(value, {'schema', 'artifact_sha256', 'binding', 'observation', 'failure'})
                if value['schema'] != 'ailig.file-provider-response/0.4' or value['artifact_sha256'] != artifact_sha256 or type(value['binding']) is not int or value['binding'] != index:
                    raise ValueError('invalid provider response')
                if value['failure'] is not None:
                    if value['observation'] is not None or not isinstance(value['failure'], str) or value['failure'] not in FAILURES:
                        raise ValueError('invalid provider failure')
                elif not isinstance(value['observation'], dict): raise ValueError('missing provider observation')
                return value['observation'], value['failure']
            except queue.Empty:
                self._stop('backend_timeout')
            except (OSError, ValueError):
                self._stop('backend_protocol_error')
            with self._state: return None, self._reason

    def close(self):
        if not hasattr(self, '_state'): return
        self._stop('backend_unavailable')
        self._stopped.set()
        process = self._process
        if hasattr(self, '_reader'): self._reader.join(timeout=0.2)
        if process is not None:
            streams = [process.stdin]
            if not hasattr(self, '_reader') or not self._reader.is_alive(): streams.append(process.stdout)
            for stream in streams:
                if stream is not None:
                    try: stream.close()
                    except OSError: pass
        self._temp.cleanup()

    def __enter__(self): return self
    def __exit__(self, *_): self.close()
    def __del__(self):
        try: self.close()
        except (OSError, AttributeError): pass


def execute(artifact, arguments, authority):
    artifact, arguments = copy.deepcopy((artifact, arguments))
    _preflight(artifact, arguments)
    if type(authority) is not NativeFileAuthority: raise ValueError('host-owned NativeFileAuthority required')
    observations = []
    failure = None
    for index, binding in enumerate(artifact['bindings']):
        if binding['kind'] == 'file-read':
            value, code = authority._observe(artifact['artifact_sha256'], index)
            if code is not None:
                failure = {'binding': index, 'code': code}
                break
            observations.append(value)
    return replay(artifact, arguments, observations, failure)
