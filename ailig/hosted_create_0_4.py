"""Independent create-new artifact/receipt checking and explicit operator adapter.

No guest tool may issue approval automatically. Receipt replay is consistency
checking, not proof that a file exists or that an operator approved publication.
"""
from __future__ import annotations
import base64
import copy
import json
from pathlib import Path
import subprocess
import tempfile

from ailig.canonical import canonical_bytes, canonical_hash
from ailig.hosted_clock_0_4 import _exact, _hex, _uint, _parameters, NAME
from ailig.hosted_file_0_4 import safe_path, MAX_FILE
from ailig.result_value_0_3 import validate_typed_runtime_value_0_3
from ailig.structured_linked_module_0_3 import validate_structured_linked_module_0_3
from ailig.structured_linked_execution_limits_0_3 import validate_structured_linked_execution_limits_0_3
from ailig.structured_linked_outcome_0_3 import execute_structured_linked_module_outcome_0_3


def validate_artifact(a):
    _exact(a, {'schema','kernel','entrypoint','target','limits','read_only','artifact_sha256'})
    if a['schema'] != 'ailig.hosted-create-artifact/0.4' or a['read_only'] is not True:
        raise ValueError('invalid create artifact')
    validate_structured_linked_module_0_3(a['kernel'])
    validate_structured_linked_execution_limits_0_3(a['limits'])
    if (a['kernel']['interface']['profile'] != 'pure' or not isinstance(a['entrypoint'], str)
            or a['entrypoint'] not in a['kernel']['entrypoints']):
        raise ValueError('create requires exported pure kernel')
    target=a['target']; _exact(target, {'capability','path','max_bytes'})
    if (not isinstance(target['capability'],str) or not NAME.fullmatch(target['capability'])
            or not safe_path(target['path']) or '/' in target['path'] or not _uint(target['max_bytes'], MAX_FILE)):
        raise ValueError('invalid create target')
    types={t['type_sha256']:t['type'] for t in a['kernel']['interface']['types']}
    function=next(f for f in a['kernel']['interface']['functions'] if f['name']==a['entrypoint'])
    if types[function['type_sha256']]['result'] != {'kind':'bytes','max_bytes':target['max_bytes']}:
        raise ValueError('create result must match bounded bytes target')
    if a['artifact_sha256'] != canonical_hash({k:v for k,v in a.items() if k!='artifact_sha256'}):
        raise ValueError('create artifact identity mismatch')
    return a


def build_artifact(kernel, entrypoint, target, limits):
    a={'schema':'ailig.hosted-create-artifact/0.4','kernel':kernel,'entrypoint':entrypoint,
       'target':target,'limits':limits,'read_only':True}
    return validate_artifact({**a,'artifact_sha256':canonical_hash(a)})


def prepare(a, arguments):
    validate_artifact(a)
    params=_parameters(a)
    if not isinstance(arguments,list) or len(arguments)!=len(params): raise ValueError('create argument count differs')
    types={t['type_sha256']:t['type'] for t in a['kernel']['interface']['types']}
    for arg,p in zip(arguments,params,strict=True):
        _exact(arg,{'type_sha256','value'})
        if arg['type_sha256']!=p['type_sha256']: raise ValueError('create argument type differs')
        validate_typed_runtime_value_0_3(arg['value'],types[p['type_sha256']])
    return execute_structured_linked_module_outcome_0_3(a['kernel'],a['entrypoint'],arguments,a['limits'])


def _intent(a, arguments, outcome, session, nonce):
    encoded=outcome['receipt']['result']['value']['bytes']
    raw=base64.urlsafe_b64decode(encoded+'='*(-len(encoded)%4))
    return canonical_hash({'session':session,'nonce':nonce,'path':a['target']['path'],'bytes':list(raw),
        'context':{'kind':'pure-program-output','artifact_sha256':a['artifact_sha256'],
            'kernel_sha256':canonical_hash(a['kernel']),'entrypoint':a['entrypoint'],
            'arguments_sha256':canonical_hash(arguments),'limits_sha256':canonical_hash(a['limits']),
            'outcome_sha256':outcome['outcome_sha256']}})


def intent_sha256(a, arguments, session, nonce):
    if not _hex(session,32) or not _hex(nonce,32): raise ValueError('invalid create session/nonce')
    outcome=prepare(a,arguments)
    if outcome['status']!='succeeded': raise ValueError('failed kernel cannot be approved')
    return _intent(a,arguments,outcome,session,nonce)


def replay(a, arguments, session, nonce, status):
    if not _hex(session,32) or not _hex(nonce,32): raise ValueError('invalid create session/nonce')
    outcome=prepare(a,arguments); failed=outcome['status']!='succeeded'
    if (failed and status!='kernel_failed') or (not failed and status not in ('created','conflict','uncertain')):
        raise ValueError('create status inconsistent with kernel')
    r={'schema':'ailig.hosted-create-receipt/0.4','artifact_sha256':a['artifact_sha256'],
       'arguments':arguments,'session':session,'nonce':nonce,'status':status,
       'intent_sha256':None if failed else _intent(a,arguments,outcome,session,nonce),
       'kernel_outcome':outcome,'read_only':False}
    return {**r,'receipt_sha256':canonical_hash(r)}


def validate_receipt(a, r):
    _exact(r,{'schema','artifact_sha256','arguments','session','nonce','status','intent_sha256','kernel_outcome','read_only','receipt_sha256'})
    if canonical_bytes(r)!=canonical_bytes(replay(a,r['arguments'],r['session'],r['nonce'],r['status'])):
        raise ValueError('create receipt mismatch')
    return r


class UnconfirmedCreateError(RuntimeError):
    """No complete receipt: publication may have happened. Never retry implicitly."""


def run_operator_approved(a, arguments, *, capability, root, private_state, binary,
                          session, nonce, approved_intent_sha256, timeout_seconds=30):
    """Trusted operator adapter, never a guest approval endpoint.

    The operator must approve the exact preview identity. This method never
    invents approval from text/JSON in the artifact. State must be private from
    untrusted writers. A timeout kills only this owned native process and is
    reported as unconfirmed, never as proof that no file was created.
    """
    a=copy.deepcopy(a); arguments=copy.deepcopy(arguments)
    expected=intent_sha256(a,arguments,session,nonce)
    if (not _hex(approved_intent_sha256,64) or expected!=approved_intent_sha256
            or capability!=a['target']['capability']): raise ValueError('exact operator approval required')
    if not all(Path(p).is_absolute() for p in (root,private_state,binary)):
        raise ValueError('host paths must be absolute')
    if type(timeout_seconds) not in (int,float) or not 0<timeout_seconds<=300:
        raise ValueError('invalid operator timeout')
    if len(canonical_bytes(a))+len(canonical_bytes(arguments))>8_388_608:
        raise ValueError('create adapter input too large')
    with tempfile.TemporaryDirectory(prefix='ailig-create-') as directory:
        artifact_path=Path(directory)/'artifact.json'; argument_path=Path(directory)/'arguments.json'
        artifact_path.write_bytes(canonical_bytes(a)); argument_path.write_bytes(canonical_bytes(arguments))
        command=[str(binary),'hosted-create','run',str(artifact_path),str(argument_path),'--approve-create',
                 capability,str(root),str(private_state),session,nonce]
        try:
            completed=subprocess.run(command,shell=False,capture_output=True,timeout=timeout_seconds,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        except (OSError,subprocess.TimeoutExpired) as error:
            raise UnconfirmedCreateError('native create did not return a confirmed receipt; inspect journal before any new approval') from error
    if completed.returncode or len(completed.stdout)>33_554_432:
        raise UnconfirmedCreateError('native create result unconfirmed; no automatic retry')
    try:
        receipt=validate_receipt(a,json.loads(completed.stdout))
        if (receipt['arguments']!=arguments or receipt['session']!=session or receipt['nonce']!=nonce
                or receipt['intent_sha256']!=expected): raise ValueError('native receipt belongs to a different request')
        return receipt
    except (ValueError,TypeError,KeyError) as error:
        raise UnconfirmedCreateError('native create receipt invalid; no automatic retry') from error
