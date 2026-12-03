"""Confined, read-only access to verified content-store namespace bindings."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from ailig.content_store import ContentStore, StoreError
from ailig.effect_context import ContextResolutionError, RootResolver
from ailig.validator import ValidationError, canonical_hash, validate_effect_outcome, validate_ticket_consumption, validate_read_effect

class ReadEffectError(ValueError):
    def __init__(self, code:str, message:str, *, retryable:bool=False):
        super().__init__(message); self.code=code; self.retryable=retryable

def read_namespace_separated(store_root:str|Path, authorization_root:str|Path, consumption:dict[str,Any])->dict[str,Any]:
    validate_ticket_consumption(consumption)
    if consumption["capability"]!="namespace.read": raise ReadEffectError("invalid_request","requires namespace.read consumption")
    durable_path=Path(authorization_root)/"consumed-tickets"/f"{consumption['ticket_sha256']}.json"
    try: durable=json.loads(durable_path.read_text(encoding="utf-8"))
    except (OSError,json.JSONDecodeError) as error: raise ReadEffectError("authorization_unavailable","durable consumption is unavailable",retryable=True) from error
    if durable!=consumption: raise ReadEffectError("authorization_mismatch","consumption does not match durable receipt")
    try: bindings=ContentStore(store_root).namespaces()
    except (OSError,StoreError) as error: raise ReadEffectError("store_unavailable","content store is unavailable",retryable=True) from error
    identity=bindings.get(consumption["namespace"])
    if identity is None: raise ReadEffectError("namespace_unbound","namespace is not bound")
    unsigned={"schema":"ailig.read-effect/0.1","consumption_sha256":consumption["consumption_sha256"],"operation":"namespace.read","namespace":consumption["namespace"],"generation":identity,"read_only":True}
    return validate_read_effect({**unsigned,"effect_sha256":canonical_hash(unsigned)})


def read_namespace(root:str|Path, consumption:dict[str,Any])->dict[str,Any]:
    """Compatibility wrapper for a colocated test store and authorization journal."""
    return read_namespace_separated(root, root, consumption)


def read_namespace_with_context(context:dict[str,Any], resolver:RootResolver, consumption:dict[str,Any])->dict[str,Any]:
    store_root,authorization_root=resolver.resolve(context)
    return read_namespace_separated(store_root,authorization_root,consumption)


def read_namespace_outcome(context:dict[str,Any], resolver:RootResolver, consumption:dict[str,Any])->dict[str,Any]:
    """Capture an external read failure as canonical typed data."""
    request_sha256=canonical_hash(consumption)
    try:
        effect=read_namespace_with_context(context,resolver,consumption)
    except ReadEffectError as error:
        code,retryable=error.code,error.retryable
        unsigned={"schema":"ailig.effect-outcome/0.1","operation":"namespace.read","request_sha256":request_sha256,"status":"error","effect":None,"error":{"code":code,"retryable":retryable}}
    except ContextResolutionError:
        unsigned={"schema":"ailig.effect-outcome/0.1","operation":"namespace.read","request_sha256":request_sha256,"status":"error","effect":None,"error":{"code":"invalid_context","retryable":False}}
    except ValidationError:
        unsigned={"schema":"ailig.effect-outcome/0.1","operation":"namespace.read","request_sha256":request_sha256,"status":"error","effect":None,"error":{"code":"invalid_request","retryable":False}}
    except (ValueError,OSError):
        code,retryable="store_unavailable",True
        unsigned={"schema":"ailig.effect-outcome/0.1","operation":"namespace.read","request_sha256":request_sha256,"status":"error","effect":None,"error":{"code":code,"retryable":retryable}}
    else:
        unsigned={"schema":"ailig.effect-outcome/0.1","operation":"namespace.read","request_sha256":request_sha256,"status":"ok","effect":effect,"error":None}
    return validate_effect_outcome({**unsigned,"outcome_sha256":canonical_hash(unsigned)})
