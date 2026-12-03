"""Pure derivation of a bounded retry schedule from validated artifacts."""
from __future__ import annotations

from typing import Any

from ailig.validator import canonical_hash, validate_effect_outcome, validate_retry_plan, validate_retry_policy


def plan_retry(policy:dict[str,Any],outcome:dict[str,Any])->dict[str,Any]:
    validate_retry_policy(policy); validate_effect_outcome(outcome)
    if policy["operation"]!=outcome["operation"]: raise ValueError("retry policy operation mismatch")
    if outcome["status"]=="ok": decision,reason,delays="stop","success",[]
    else:
        code=outcome["error"]["code"]
        allowed=outcome["error"]["retryable"] and code in policy["retryable_codes"]
        if not allowed: decision,reason,delays="stop","non_retryable",[]
        else:
            decision,reason,delays="retry","transient",[]; delay=policy["initial_delay_ms"]
            for _ in range(policy["max_attempts"]-1):
                delays.append(min(delay,policy["max_delay_ms"])); delay=min(delay*policy["backoff_multiplier"],policy["max_delay_ms"])
    unsigned={"schema":"ailig.retry-plan/0.1","policy_sha256":policy["policy_sha256"],"outcome_sha256":outcome["outcome_sha256"],"decision":decision,"reason":reason,"delays_ms":delays}
    return validate_retry_plan({**unsigned,"plan_sha256":canonical_hash(unsigned)})
