# Stable task process identity 0.1

`ailig.task-process-identity/0.1` binds a PID to a platform kernel start token, the
canonical hash of the executable path, and a fresh observer nonce. Its content identity
is the `process_identity_sha256` used by backend evidence, running receipts, and
terminal outcomes.

On Windows the start token is the process creation `FILETIME` obtained through
`GetProcessTimes`; the executable comes from `QueryFullProcessImageNameW`. On Linux the
token is field 22 (`starttime`) from `/proc/<pid>/stat`, and the executable is resolved
from `/proc/<pid>/exe`.

Reconciliation is read-only and returns:

- `running` when platform, start token, and executable still match;
- `gone` when the PID no longer exists or cannot be observed;
- `reused-or-changed` when the PID names a different process.

The observer never signals a PID during reconciliation. The stable identity is stored
before backend start evidence so recovery can verify the exact binding. Existing
legacy journal chains without this document remain readable but are classified
`identity-unavailable` and cannot be safely reattached.
