"""Explicit clock observations feeding an effect-free hosted CIR kernel.

Authority is a host-owned object, never a JSON member supplied by a program.
Replay checks consistency only; hashes do not attest a real clock observation.
"""
from __future__ import annotations

import copy
import re
import threading
import time
from typing import Any

from ailig.memory_json_0_4 import equal
from ailig.canonical import canonical_hash
from ailig.result_value_0_3 import validate_typed_runtime_value_0_3
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3

OPERATIONS = frozenset(('clock.monotonic-ns', 'clock.unix-ns'))
FAILURES = frozenset(('authority_denied', 'revoked', 'expired', 'call_budget_exceeded', 'cancelled', 'clock_unavailable'))
NAME = re.compile(r'[a-z][a-z0-9-]{0,63}')


def _exact(value: Any, fields: set[str]) -> None:
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError('hosted clock members differ')


def _uint(value: Any, maximum: int = 2**64-1) -> bool:
    return type(value) is int and 0 <= value <= maximum


def _hex(value: Any, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{'+str(length)+'}', value) is not None


def _parameters(artifact):
    body = next(b for b in artifact['kernel']['bodies'] if b['function'] == artifact['entrypoint'])
    return next(b for b in body['blocks'] if b['name'] == body['entry_block'])['parameters']


def validate_artifact(value):
    _exact(value, {'schema', 'kernel', 'entrypoint', 'bindings', 'limits', 'read_only', 'artifact_sha256'})
    if value['schema'] != 'ailig.hosted-clock-artifact/0.4' or value['read_only'] is not True:
        raise ValueError('unsupported hosted clock artifact')
    validate_structured_linked_module_0_3(value['kernel'])
    validate_structured_linked_execution_limits_0_3(value['limits'])
    if value['kernel']['interface']['profile'] != 'hosted' or value['entrypoint'] not in value['kernel']['entrypoints']:
        raise ValueError('hosted clock requires exported hosted kernel')
    bindings = value['bindings']
    parameters = _parameters(value)
    if not isinstance(bindings, list) or not 1 <= len(bindings) <= 64 or len(bindings) != len(parameters):
        raise ValueError('hosted clock binding count differs')
    nodes = {t['type_sha256']: t['type'] for t in value['kernel']['interface']['types']}
    arguments = 0
    clocks = 0
    for binding, parameter in zip(bindings, parameters, strict=True):
        if isinstance(binding, dict) and binding.get('kind') == 'clock':
            _exact(binding, {'kind', 'capability', 'operation'})
            if not isinstance(binding['capability'], str) or not NAME.fullmatch(binding['capability']) or not isinstance(binding['operation'], str) or binding['operation'] not in OPERATIONS:
                raise ValueError('invalid hosted clock import')
            if nodes[parameter['type_sha256']] != {'kind': 'primitive', 'name': 'u64'}:
                raise ValueError('hosted clock result must be u64')
            clocks += 1
        else:
            _exact(binding, {'kind', 'index'})
            if binding['kind'] != 'argument' or not _uint(binding['index'], 63) or binding['index'] != arguments:
                raise ValueError('hosted arguments must be consecutive')
            arguments += 1
    if clocks == 0:
        raise ValueError('hosted clock artifact has no clock imports')
    unsigned = {k: v for k, v in value.items() if k != 'artifact_sha256'}
    if value['artifact_sha256'] != canonical_hash(unsigned):
        raise ValueError('hosted clock artifact identity mismatch')
    return value


def build_artifact(kernel, entrypoint, bindings, limits):
    value = {'schema': 'ailig.hosted-clock-artifact/0.4', 'kernel': kernel,
             'entrypoint': entrypoint, 'bindings': bindings, 'limits': limits, 'read_only': True}
    return validate_artifact({**value, 'artifact_sha256': canonical_hash(value)})


def _preflight(artifact, arguments):
    validate_artifact(artifact)
    if not isinstance(arguments, list):
        raise ValueError('hosted arguments must be an array')
    count = sum(b['kind'] == 'argument' for b in artifact['bindings'])
    if len(arguments) != count:
        raise ValueError('hosted argument count differs')
    nodes = {t['type_sha256']: t['type'] for t in artifact['kernel']['interface']['types']}
    for binding, parameter in zip(artifact['bindings'], _parameters(artifact), strict=True):
        if binding['kind'] == 'argument':
            argument = arguments[binding['index']]
            _exact(argument, {'type_sha256', 'value'})
            if argument['type_sha256'] != parameter['type_sha256']:
                raise ValueError('hosted argument type differs')
            validate_typed_runtime_value_0_3(argument['value'], nodes[parameter['type_sha256']])


def replay(artifact, arguments, observations, terminal_failure=None):
    """No clock, grant, filesystem, process or network calls occur here."""
    _preflight(artifact, arguments)
    imports = [(i, b) for i, b in enumerate(artifact['bindings']) if b['kind'] == 'clock']
    if not isinstance(observations, list) or len(observations) > len(imports):
        raise ValueError('invalid hosted observations')
    epoch = None
    previous = None
    for observation, (index, binding) in zip(observations, imports):
        _exact(observation, {'binding', 'capability', 'operation', 'epoch', 'value'})
        if type(observation['binding']) is not int or observation['binding'] != index or any(observation[k] != binding[k] for k in ('capability', 'operation')):
            raise ValueError('hosted observation does not match import')
        if not _hex(observation['epoch'], 32) or not _uint(observation['value']):
            raise ValueError('invalid hosted clock observation')
        if epoch is not None and observation['epoch'] != epoch:
            raise ValueError('clock observations mix epochs')
        epoch = observation['epoch']
        if binding['operation'] == 'clock.monotonic-ns':
            if previous is not None and observation['value'] < previous:
                raise ValueError('monotonic clock regressed')
            previous = observation['value']
    if terminal_failure is None:
        if len(observations) != len(imports):
            raise ValueError('missing hosted observations')
    else:
        _exact(terminal_failure, {'binding', 'code'})
        if (len(observations) == len(imports) or type(terminal_failure['binding']) is not int
                or terminal_failure['binding'] != imports[len(observations)][0]
                or not isinstance(terminal_failure['code'], str) or terminal_failure['code'] not in FAILURES):
            raise ValueError('invalid hosted terminal failure')
    kernel_outcome = None
    if terminal_failure is None:
        by_index = {v['binding']: v for v in observations}
        values = [arguments[b['index']] if b['kind'] == 'argument' else
                  {'type_sha256': p['type_sha256'], 'value': by_index[i]['value']}
                  for i, (b, p) in enumerate(zip(artifact['bindings'], _parameters(artifact), strict=True))]
        kernel_outcome = execute_structured_linked_module_outcome_0_3(
            artifact['kernel'], artifact['entrypoint'], values, artifact['limits'])
    unsigned = {'schema': 'ailig.hosted-clock-receipt/0.4', 'artifact_sha256': artifact['artifact_sha256'],
                'arguments': arguments, 'observations': observations, 'terminal_failure': terminal_failure,
                'kernel_outcome': kernel_outcome,
                'status': 'succeeded' if kernel_outcome is not None and kernel_outcome['status'] == 'succeeded' else 'failed',
                'read_only': False}
    return {**unsigned, 'receipt_sha256': canonical_hash(unsigned)}


class ClockAuthority:
    """Trusted host configuration; labels/hashes in JSON never create this object.

    A caller chooses a fresh epoch for each authority instance. Epochs are public
    correlation labels, not secrets or bearer credentials. State is process-local.
    """
    def __init__(self, artifact_sha256, grants, *, epoch, max_calls=64, ttl_ms=5000):
        if not _hex(artifact_sha256, 64) or not _hex(epoch, 32) or not _uint(max_calls, 64) or not _uint(ttl_ms, 60000) or ttl_ms == 0:
            raise ValueError('invalid host clock authority')
        if not isinstance(grants, dict) or any(not isinstance(k, str) or not NAME.fullmatch(k)
                or not isinstance(v, (list, tuple)) or not v or any(not isinstance(op, str) or op not in OPERATIONS for op in v) for k, v in grants.items()):
            raise ValueError('invalid clock grants')
        self._artifact = artifact_sha256
        self._grants = {k: frozenset(v) for k, v in grants.items()}
        self._epoch = epoch
        self._remaining = max_calls
        self._start = time.monotonic_ns()
        self._ttl = ttl_ms * 1_000_000
        self._revoked = set()
        self._cancelled = False
        self._lock = threading.Lock()

    def revoke(self, capability):
        with self._lock:
            self._revoked.add(capability)

    def cancel(self):
        with self._lock:
            self._cancelled = True

    def _sample(self, artifact_sha256, binding, index):
        with self._lock:
            if artifact_sha256 != self._artifact or binding['operation'] not in self._grants.get(binding['capability'], ()):
                return None, 'authority_denied'
            if self._cancelled:
                return None, 'cancelled'
            if binding['capability'] in self._revoked:
                return None, 'revoked'
            try:
                elapsed = time.monotonic_ns() - self._start
                if elapsed < 0 or elapsed >= self._ttl:
                    return None, 'expired'
                if self._remaining == 0:
                    return None, 'call_budget_exceeded'
                self._remaining -= 1  # Consume before observation; failures do not refund.
                value = elapsed if binding['operation'] == 'clock.monotonic-ns' else time.time_ns()
                if not _uint(value):
                    raise ValueError('clock outside u64')
            except (OSError, OverflowError, ValueError):
                return None, 'clock_unavailable'
            return {'binding': index, 'capability': binding['capability'], 'operation': binding['operation'],
                    'epoch': self._epoch, 'value': value}, None


def execute(artifact, arguments, authority):
    artifact, arguments = copy.deepcopy((artifact, arguments))
    _preflight(artifact, arguments)  # Complete static validation before the first sample.
    if type(authority) is not ClockAuthority:
        raise ValueError('host-owned ClockAuthority required')
    observations = []
    failure = None
    for index, binding in enumerate(artifact['bindings']):
        if binding['kind'] == 'clock':
            value, code = authority._sample(artifact['artifact_sha256'], binding, index)
            if code is not None:
                failure = {'binding': index, 'code': code}
                break
            observations.append(value)
    return replay(artifact, arguments, observations, failure)


def validate_receipt(artifact, receipt):
    _exact(receipt, {'schema', 'artifact_sha256', 'arguments', 'observations', 'terminal_failure',
                     'kernel_outcome', 'status', 'read_only', 'receipt_sha256'})
    expected = replay(artifact, receipt['arguments'], receipt['observations'], receipt['terminal_failure'])
    if not equal(expected, receipt):
        raise ValueError('hosted clock receipt mismatch')
    return receipt
