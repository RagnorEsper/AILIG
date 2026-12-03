from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import unittest

from ailig import ai_typed_patch_0_4 as graph
from ailig.g_structured_parser_0_3 import compile_g_structured_0_3
from ailig.tests import test_float_structured_0_4 as execution
from ailig.validator import canonical_bytes, canonical_hash

ROOT=Path(__file__).parents[1]
BIN=ROOT/'validator-rs/target/debug'/('ailig-graph.exe' if os.name=='nt' else 'ailig-graph')
SOURCE='# preserved comment\n'+(ROOT/'examples/soft_float_structured.ailig').read_text(encoding='utf-8')


class TypedPatchTests(unittest.TestCase):
    def rust(self, command, fails=False, **fields):
        process=subprocess.run([str(BIN)],input=canonical_bytes({'command':command,**fields}),capture_output=True,timeout=30)
        if fails:
            self.assertNotEqual(0,process.returncode)
            return
        self.assertEqual(0,process.returncode,process.stderr.decode())
        return json.loads(process.stdout)

    def setup_patch(self):
        snapshot=graph.build_snapshot(SOURCE)
        node=next(n for n in snapshot['nodes'] if n['operation']=='doubled')
        patch=graph.build_patch(snapshot,{node['node_id']:'let doubled:f32 = float.soft.f32.neg value'})
        return snapshot,node,patch

    def test_snapshot_projection_selection_and_patch_builder_parity(self):
        snapshot,node,patch=self.setup_patch()
        self.assertEqual(snapshot,self.rust('snapshot',source=SOURCE,source_name='module.ailig'))
        self.assertEqual(SOURCE,graph.project(snapshot))
        self.assertEqual(SOURCE,self.rust('project',snapshot=snapshot))
        self.assertEqual(graph.select(snapshot,[node['node_id']]),self.rust('select',snapshot=snapshot,node_ids=[node['node_id']]))
        self.assertEqual(patch,self.rust('patch',snapshot=snapshot,replacements={node['node_id']:patch['edits'][0]['statement']}))
        from jsonschema import Draft202012Validator
        from referencing import Registry, Resource
        body_schema=json.loads((ROOT/'schemas/structured-function-body-0.3.schema.json').read_text())
        registry=Registry().with_resource(body_schema['$id'],Resource.from_contents(body_schema))
        for name,value in [('ai-snapshot-0.4',snapshot),('ai-typed-patch-0.4',patch)]:
            schema=json.loads((ROOT/f'schemas/{name}.schema.json').read_text())
            Draft202012Validator.check_schema(schema)
            Draft202012Validator(schema,registry=registry).validate(value)

    def test_valid_patch_changes_executed_behavior_and_preserves_identity(self):
        snapshot,node,patch=self.setup_patch()
        result=graph.apply(snapshot,patch,[node['node_id']])
        self.assertEqual(result,self.rust('apply',snapshot=snapshot,patch=patch,allowed_node_ids=[node['node_id']]))
        updated=result['snapshot']
        changed=next(n for n in updated['nodes'] if n['node_id']==node['node_id'])
        self.assertNotEqual(node['revision_sha256'],changed['revision_sha256'])
        self.assertEqual(SOURCE.replace(node['statement'],patch['edits'][0]['statement']),graph.project(updated))
        interface,_,_=compile_g_structured_0_3(updated['source'])
        types={t['type']['name']:t['type_sha256'] for t in interface['types'] if t['type']['kind']=='primitive'}
        args=[{'type_sha256':types['bool'],'value':True},{'type_sha256':types['f32'],'value':{'bits':'3f800000'}}]
        executed=execution.FloatStructuredTests().both(updated['source'],'choose',args)
        self.assertEqual('succeeded',executed['status'])
        self.assertEqual({'bits':'bf800000'},executed['execution']['receipt']['result']['value'])
        with self.assertRaises(ValueError):graph.apply(updated,patch,[node['node_id']])
        self.rust('apply',fails=True,snapshot=updated,patch=patch,allowed_node_ids=[node['node_id']])

    def test_negative_edits_rejected_by_both_implementations(self):
        snapshot,node,patch=self.setup_patch()
        cases=[]
        for statement in ['let doubled:f32 = float.soft.f32.neg missing','let renamed:f32 = float.soft.f32.neg value','let doubled:bool = float.soft.f32.eq value value','let doubled:f32 = float.soft.f32.neg value\n    return doubled','let doubled:f32 = float.soft.f64.neg value']:
            bad=deepcopy(patch);bad['edits'][0]['statement']=statement;cases.append(bad)
        for key in ['base_snapshot_sha256']:
            bad=deepcopy(patch);bad[key]='0'*64;cases.append(bad)
        for key in ['node_id','expected_revision_sha256']:
            bad=deepcopy(patch);bad['edits'][0][key]='0'*64;cases.append(bad)
        bad=deepcopy(patch);bad['edits']*=2;cases.append(bad)
        bad=deepcopy(patch);bad['extra']=True;cases.append(bad)
        for bad in cases:
            bad['patch_sha256']=canonical_hash({k:v for k,v in bad.items() if k!='patch_sha256'})
            with self.subTest(patch=bad):
                with self.assertRaises(ValueError):graph.apply(snapshot,bad,[node['node_id']])
                self.rust('apply',fails=True,snapshot=snapshot,patch=bad,allowed_node_ids=[node['node_id']])
        other=next(n['node_id'] for n in snapshot['nodes'] if n['node_id']!=node['node_id'])
        with self.assertRaises(ValueError):graph.apply(snapshot,patch,[other])
        self.rust('apply',fails=True,snapshot=snapshot,patch=patch,allowed_node_ids=[other])
        self.assertEqual(snapshot,graph.build_snapshot(SOURCE))

    def test_snapshot_tampering_and_source_limits(self):
        snapshot,node,_=self.setup_patch()
        bad=deepcopy(snapshot);bad['nodes'][0]['cir']['op']='bool.not'
        bad['snapshot_sha256']=canonical_hash({k:v for k,v in bad.items() if k!='snapshot_sha256'})
        with self.assertRaises(ValueError):graph.validate_snapshot(bad)
        self.rust('project',fails=True,snapshot=bad)
        for source in [SOURCE.replace('\n','\r\n'),'#' * 65537,SOURCE+'\u2028']:
            with self.assertRaises(ValueError):graph.build_snapshot(source)
            self.rust('snapshot',fails=True,source=source,source_name='module.ailig')

    def test_repair_is_bounded_and_abstains(self):
        snapshot,node,patch=self.setup_patch()
        bad=deepcopy(patch);bad['base_snapshot_sha256']='0'*64
        bad['patch_sha256']=canonical_hash({k:v for k,v in bad.items() if k!='patch_sha256'})
        self.assertEqual('abstained',graph.repair(snapshot,[bad],[node['node_id']])['status'])
        repaired=graph.repair(snapshot,[bad,patch],[node['node_id']])
        self.assertEqual(repaired,self.rust('repair',snapshot=snapshot,candidates=[bad,patch],allowed_node_ids=[node['node_id']]))
        self.assertEqual(graph.repair(snapshot,[bad],[node['node_id']]),self.rust('repair',snapshot=snapshot,candidates=[bad],allowed_node_ids=[node['node_id']]))
        self.assertEqual('structurally-valid',repaired['status'])
        self.assertEqual(2,len(repaired['attempts']))
        with self.assertRaises(ValueError):graph.repair(snapshot,[bad]*9,[node['node_id']])

    def test_context_and_patch_byte_benchmark_on_same_program(self):
        source='ailig 0.3\nmodule benchmark\nprofile pure\nexport fn main(value:f32) -> f32\n  block entry(value:f32)\n'
        for n in range(200):
            before='value' if n==0 else f'v{n-1}'
            source+=f'    let v{n}:f32 = float.soft.f32.add {before} value\n'
        source+='    return v199\nend\n'
        snapshot=graph.build_snapshot(source)
        self.assertEqual(snapshot,self.rust('snapshot',source=source,source_name='module.ailig'))
        node=next(n for n in snapshot['nodes'] if n['operation']=='v100')
        context=graph.select(snapshot,[node['node_id']])
        patch=graph.build_patch(snapshot,{node['node_id']:'let v100:f32 = float.soft.f32.mul v99 value'})
        self.assertLess(len(canonical_bytes(context)),len(source.encode()))
        self.assertLess(len(canonical_bytes(patch)),len(source.encode()))


if __name__=='__main__':unittest.main()
