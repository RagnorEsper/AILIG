"""Reproducible byte benchmark. It intentionally makes no tokenizer/model claims."""
import json

from ailig import ai_typed_patch_0_4 as graph
from ailig.validator import canonical_bytes, canonical_hash


def benchmark() -> dict:
    cases=[]
    for size in (20, 100, 200):
        source='ailig 0.3\nmodule benchmark\nprofile pure\nexport fn main(value:f32) -> f32\n  block entry(value:f32)\n'
        for n in range(size):
            before='value' if n==0 else f'v{n-1}'
            source+=f'    let v{n}:f32 = float.soft.f32.add {before} value\n'
        source+=f'    return v{size-1}\nend\n'
        snapshot=graph.build_snapshot(source)
        middle=size//2
        node=next(n for n in snapshot['nodes'] if n['operation']==f'v{middle}')
        context=graph.select(snapshot,[node['node_id']])
        patch=graph.build_patch(snapshot,{node['node_id']:f'let v{middle}:f32 = float.soft.f32.mul v{middle-1} value'})
        result=graph.apply(snapshot,patch,[node['node_id']])
        cases.append({'operations':size,'source_bytes':len(source.encode()),'snapshot_bytes':len(canonical_bytes(snapshot)),'selected_context_bytes':len(canonical_bytes(context)),'patch_bytes':len(canonical_bytes(patch)),'before_snapshot_sha256':snapshot['snapshot_sha256'],'after_snapshot_sha256':result['snapshot']['snapshot_sha256']})
    unsigned={'schema':'ailig.ai-patch-byte-benchmark/0.4','metric':'UTF-8 bytes; not tokens or model quality','cases':cases,'read_only':True}
    return {**unsigned,'benchmark_sha256':canonical_hash(unsigned)}


if __name__=='__main__':print(json.dumps(benchmark(),indent=2))
