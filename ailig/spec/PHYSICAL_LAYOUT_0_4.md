# Physical data layouts 0.4

Status: experimental M2 foundation. This contract is not M2 acceptance, a calling
convention, native code generation, or permission to access host memory.

`build-physical-layout-0.4 REQUEST.json` accepts exactly `profile`, `target`,
`type` (a descriptor-0.3 type node), and `representation` (`native` or `packed`).
The target supplies pointer_bits (32/64), endianness (little/big), and
maximum_alignment (1/2/4/8/16). The content-addressed derived artifact binds the
complete request, type identity, recursive layout, unsafe_required and read_only.
`check-physical-layout-0.4 ARTIFACT.json` independently rederives it: recomputing
the hash after changing an offset does not make that artifact valid.

`native` here names a data representation selected explicitly by this contract,
not a promise about an existing host ABI. Scalar alignment is its nonzero width
capped at maximum_alignment. Unit has size zero/alignment one; bool one byte,
char four bytes, integers/floats their registered width, address/reference/pointer
one target word. Slice has pointer and length (two words). Provenance and loan
metadata are semantic sidecars; this layout does not erase or mint that authority.
Pointer pointees do not recursively occupy the pointer's storage.

Arrays use element size rounded to element alignment as stride. Tuples follow
declaration order, records their canonical sorted field order. Each field starts
at its alignment, and total size includes tail padding. Empty aggregates have
size zero/alignment one; zero-length arrays retain element alignment.

Variants have an unsigned four-byte discriminant. Tags are zero-based canonical
case order; option is none/some, result error/ok. Payload starts after the tag
rounded to the maximum of tag/case alignment. Total size covers the largest case
and tail padding. A single-case variant still has a tag. Empty variants have no
inhabited physical representation and are rejected by this extension.

Bounded bytes/string reserve one word for the current byte length followed by
the declared maximum byte capacity, rounded to word alignment. These are bounded
value containers; slice is the separate borrowed pointer/length representation.

`packed` recursively uses alignment one, including fields and payloads, with no
inter-field or tail padding. Only systems/freestanding admit it; unsafe_required
is true. A packed field can be unaligned: its layout does not establish that a
safe typed reference may be formed to that field. Access validation must enforce
the natural alignment or an explicitly supported unaligned operation.

Resource policy: derived size <=1 MiB; expanded logical value slots <=131072
(one per scalar/container, sum for products, maximum active variant payload);
array length <=1 MiB even for zero-sized
elements; <=64 fields/cases per aggregate; layout recursion <=32; preflight of
type JSON <=64 levels/8192 nodes; artifact <=1 MiB. Functions as stored values and other unsupported representations fail closed.
Graph arenas and graph-ref indices use the bounded layout in MEMORY_EXECUTION_0_4. CLI input is read with a 1 MiB
bound before JSON parsing. No allocation, dereference, FFI, or hardware access is
performed. Full M2 still requires executable typed references,
provenance/lifetime/escape/alias checks, allocation and unsafe obligations.

Implementations: physical_layout_0_4.py and Rust physical_layout_0_4.rs.
Witnesses: test_physical_layout_0_4.py (independent output and rejection parity).

## Physical value codecs

`encode-physical-value-0.4 REQUEST.json` takes exactly layout/value and returns
bytes_hex/relocations. `decode-physical-value-0.4 REQUEST.json` takes exactly
layout/payload and returns the canonical typed value. Physical codec CLI input is
bounded to 8 MiB before JSON parsing (hex alone can be twice the 1 MiB storage
budget). Neither command grants a live memory context: handle-bearing values are
rejected even if their supplied pointer bits look valid.

Primitive codecs retain exact fixed-width integer, Unicode scalar and canonical
soft-float bit semantics. Unit is null. Address is an unsigned target-width
integer. Arrays, records and tuples recursively encode at derived offsets.
Variants/option/result use their existing canonical tagged value shapes. Bytes
use canonical unpadded base64url; strings use strict UTF-8. Unoccupied bytes,
inactive variant payloads and padding are zero. Decoding reencodes the entire
value and rejects invalid tags, nonzero padding, invalid UTF-8/scalars/float
representations, excess buffer lengths and noncanonical representations.

The embedding codec API has a read-only check_handle callback. A trusted memory
executor must validate the handle's allocation/generation, loan, bounds, lifetime,
profile, target and type. A successful callback is a precondition, not evidence
that this codec has implemented that executor. Numeric pointer bits occupy the
word, while sorted offset/handle relocations preserve provenance separately.
Slices encode pointer/length and pass the extent to that callback. Decode rejects
missing, duplicate, unordered, mismatched or unused relocations. At most 8192
relocations are admitted; copying only pointer bytes cannot reconstruct them.
Unsafe access policy and authority remain responsibilities of the memory executor.

Implementations: physical_codec_0_4.py and independent Rust physical_codec_0_4.rs.
Tests: test_physical_codec_0_4.py plus native codec unit tests. The expanded-slot
limit applies before decoding, including nested arrays of zero-sized elements.
