"""Canonical structural AILIG 0.2 type descriptors."""
from __future__ import annotations
from typing import Any
from ailig.validator import canonical_hash,validate_language_type_descriptor
def build_language_type_descriptor(profile:str,type_node:dict[str,Any])->dict[str,Any]:
 unsigned={"schema":"ailig.language-type-descriptor/0.2","profile":profile,"type":type_node,"read_only":True}
 return validate_language_type_descriptor({**unsigned,"type_sha256":canonical_hash(unsigned)})
