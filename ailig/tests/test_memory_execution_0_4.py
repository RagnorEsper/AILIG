"""Real typed CIR execution with independent native memory receipts."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from ailig import memory_cir_0_4 as cir, memory_execution_0_4 as execution
from ailig.type_system_0_3 import build_language_type_descriptor_0_3 as descriptor
from ailig.typed_module_0_3 import build_typed_module_interface_0_3 as interface
from ailig.structured_linked_execution_limits_0_3 import build_structured_linked_execution_limits_0_3 as limits
from ailig.tests.test_provenance_memory_0_4 import fixture, U64
from ailig.validator import ValidationError,canonical_bytes,canonical_hash

UNIT={'kind':'primitive','name':'unit'}
REF={'kind':'reference','region':'local','access':'unique','target':U64}
ROOT=Path(__file__).parents[1]
BIN=ROOT/'validator-rs/target/debug'/('ailig.exe' if os.name=='nt' else 'ailig')


class Builder:
    def __init__(self,profile='hosted'):
        self.profile=profile;self.types={};self.functions=[];self.specs=[]
    def identity(self,node):
        d=descriptor(self.profile,node);self.types[d['type_sha256']]=d;return d['type_sha256']
    def port(self,name,node,source=None,literal=None):
        return {'name':name,'type_sha256':self.identity(node),**({'source':source} if source is not None else {'literal':literal})}
    def op(self,name,opcode,out,inputs=(),effects=(),**extra):
        return dict(id=name,op=opcode,inputs=sorted(inputs,key=lambda p:p['name']),outputs=[dict(name='value',type_sha256=self.identity(out))],effects=list(effects),**extra)
    def function(self,name,params,out,ops,source,effects=('memory',),blocks=None,export=True):
        for _,t in params:self.identity(t)
        self.identity(out)
        signature=dict(kind='function',parameters=[t for _,t in params],result=out,effects=list(effects),abi='ailig')
        self.functions.append(dict(name=name,type_sha256=self.identity(signature),export=export))
        block=dict(name='entry',parameters=[dict(name=n,type_sha256=self.identity(t)) for n,t in params],operations=ops,
                   terminator=dict(kind='return',value=dict(type_sha256=self.identity(out),source=source)))
        self.specs.append((name,blocks or [block]))
    def program(self,statics=(),arguments=(),bits=64):
        i=interface('memory.execution',self.profile,sorted(self.types.values(),key=lambda d:d['type_sha256']),sorted(self.functions,key=lambda f:f['name']))
        bodies=[cir.build_body(i,n,blocks[0]['name'],blocks) for n,blocks in sorted(self.specs)]
        module=cir.build(i,bodies,['main'],statics)
        m=fixture(self.profile,bits)
        caps=[{k:v for k,v in c.items() if k not in ('allocations','bytes')} for c in m.capabilities.values()]
        return execution.build_program(module,m.model,caps,'main',list(arguments),limits(16,100,100,4096,8192))


def allocation(b,name='owner',value=7,node=U64,region='local'):
    ref=dict(kind='reference',region=region,access='unique',target=node)
    return b.op(name,'mem.alloc',ref,[b.port('value',node,literal=value)],['memory'],region=region,capability='allocator' if region=='heap' else None,storage='heap' if region=='heap' else 'stack',representation='native')


def basic(profile='hosted',free=True,bits=64):
    b=Builder(profile)
    ops=[allocation(b),b.op('answer','ref.load',U64,[b.port('reference',REF,'owner:value')],['memory'])]
    if free:ops.append(b.op('release','mem.free',UNIT,[b.port('value',REF,'owner:value')],['memory']))
    b.function('main',[],U64,ops,'answer:value')
    return b.program(bits=bits)


class MemoryExecutionTests(unittest.TestCase):
    def native(self,program,reject=False):
        self.assertTrue(BIN.is_file(),'native binary required')
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'program.json';path.write_bytes(canonical_bytes(program))
            run=subprocess.run([str(BIN),'execute-structured-memory-program-0.4',str(path)],capture_output=True,timeout=30)
        if reject:self.assertNotEqual(0,run.returncode);return
        self.assertEqual(0,run.returncode,run.stderr.decode());return json.loads(run.stdout)
    def both(self,program):
        from ailig import g_memory_0_4 as source
        text=source.format_module(program['module'])
        self.assertEqual(program['module'],source.compile(text))
        self.assertEqual(text,source.format(text))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'source.ailig';path.write_bytes(text.encode('utf-8'))
            run=subprocess.run([str(BIN),'compile-g-memory-0.4',str(path)],capture_output=True,timeout=30)
            self.assertEqual(0,run.returncode,run.stderr.decode());self.assertEqual(program['module'],json.loads(run.stdout))
        before=deepcopy(program);result=execution.execute(program)
        self.assertEqual(before,program)
        self.assertEqual(canonical_bytes(result),canonical_bytes(self.native(program)))
        import jsonschema
        for name,value in [('structured-memory-program',program),('structured-memory-module',program['module']),('structured-memory-execution-receipt',result)]:
            jsonschema.validate(value,json.loads((ROOT/('schemas/'+name+'-0.4.schema.json')).read_text(encoding='utf-8')))
        for body in program['module']['bodies']:
            jsonschema.validate(body,json.loads((ROOT/'schemas/structured-memory-function-body-0.4.schema.json').read_text(encoding='utf-8')))
        return result
    def reject(self,program):
        with self.assertRaises(ValidationError):execution.execute(program)
        self.native(program,True)
    def test_structured_atomic_fence_has_a_portable_sequential_receipt(self):
        for order in ("acquire", "release", "acq_rel", "seq_cst"):
            with self.subTest(order=order):
                builder = Builder("freestanding")
                ops = [
                    allocation(builder),
                    builder.op("fence", "atomic.fence", UNIT, effects=["synchronization"], order=order),
                    builder.op("answer", "ref.load", U64,
                               [builder.port("reference", REF, "owner:value")], ["memory"]),
                ]
                builder.function("main", [], U64, ops, "answer:value",
                                 effects=("memory", "synchronization"))
                result = self.both(builder.program())
                self.assertEqual(7, result["result"]["value"])
                self.assertIn("synchronization", result["effects"])
                self.assertIn("atomic.fence", [item.get("op") for item in result["trace"]])

    def test_structured_atomic_fetch_add_reads_previous_and_wraps(self):
        largest = 2**64 - 1
        cases = (
            ("fetch-add", largest, 2, 1),
            ("fetch-sub", 0, 2, largest - 1),
            ("fetch-and", 0xAA, 0x0F, 0x0A),
            ("fetch-or", 0xAA, 0x0F, 0xAF),
            ("fetch-xor", 0xAA, 0x0F, 0xA5),
        )
        for opcode, initial, operand, updated in cases:
            for source, expected in (("previous:value", initial), ("current:value", updated)):
                with self.subTest(opcode=opcode, source=source):
                    builder = Builder("freestanding")
                    ops = [
                        allocation(builder, value=initial),
                        builder.op("previous", f"atomic.{opcode}", U64, [
                            builder.port("reference", REF, "owner:value"),
                            builder.port("value", U64, literal=operand),
                        ], ["memory", "synchronization"], order="acq_rel"),
                        builder.op("current", "ref.load", U64,
                                   [builder.port("reference", REF, "owner:value")], ["memory"]),
                    ]
                    builder.function("main", [], U64, ops, source,
                                     effects=("memory", "synchronization"))
                    result = self.both(builder.program())
                    self.assertEqual(expected, result["result"]["value"])

    def test_structured_atomic_load_store_and_exchange(self):
        for source, expected in (("previous:value", 41), ("current:value", 42)):
            with self.subTest(source=source):
                builder = Builder("freestanding")
                reference = builder.port("reference", REF, "owner:value")
                effects = ["memory", "synchronization"]
                ops = [
                    allocation(builder),
                    builder.op("stored", "atomic.store", UNIT, [
                        reference, builder.port("value", U64, literal=41),
                    ], effects, order="release"),
                    builder.op("previous", "atomic.exchange", U64, [
                        reference, builder.port("value", U64, literal=42),
                    ], effects, order="acq_rel"),
                    builder.op("current", "atomic.load", U64, [reference], effects, order="acquire"),
                ]
                builder.function("main", [], U64, ops, source, effects=tuple(effects))
                receipt = self.both(builder.program())
                self.assertEqual(expected, receipt["result"]["value"])

    def test_structured_compare_exchange_updates_only_on_match(self):
        effects = ["memory", "synchronization"]
        for initial, updated in ((41, 42), (40, 40)):
            for source, expected in (("previous:value", initial), ("current:value", updated)):
                with self.subTest(initial=initial, source=source):
                    builder = Builder("freestanding")
                    reference = builder.port("reference", REF, "owner:value")
                    ops = [
                        allocation(builder, value=initial),
                        builder.op("previous", "atomic.compare-exchange", U64, [
                            builder.port("expected", U64, literal=41), reference,
                            builder.port("value", U64, literal=42),
                        ], effects, order="acq_rel", failure_order="acquire"),
                        builder.op("current", "ref.load", U64, [reference], ["memory"]),
                    ]
                    builder.function("main", [], U64, ops, source, effects=tuple(effects))
                    receipt = self.both(builder.program())
                    self.assertEqual(expected, receipt["result"]["value"])

    def test_owned_stack_free_and_automatic_drop_in_mutable_profiles(self):
        for profile in ('hosted','systems','freestanding'):
            for bits in (32,64):
                for free in (False,True):
                    with self.subTest(profile=profile,bits=bits,free=free):
                        receipt=self.both(basic(profile,free,bits));self.assertEqual(7,receipt['result']['value'])
                        self.assertEqual(0,receipt['memory_state']['total_bytes'])
    def test_use_after_free_and_double_free_fail_closed(self):
        for opcode in ('ref.load','mem.free'):
            b=Builder();ops=[allocation(b),b.op('release','mem.free',UNIT,[b.port('value',REF,'owner:value')],['memory'])]
            ops.append(b.op('invalid',opcode,U64 if opcode=='ref.load' else UNIT,[b.port('reference' if opcode=='ref.load' else 'value',REF,'owner:value')],['memory']))
            b.function('main',[],U64 if opcode=='ref.load' else UNIT,ops,'invalid:value');self.reject(b.program())
    def test_stack_reference_cannot_escape(self):
        b=Builder();b.function('main',[],REF,[allocation(b)],'owner:value');self.reject(b.program())
    def test_heap_owner_return_move_and_borrow_protection(self):
        heap={**REF,'region':'heap'}
        for ownership in ('borrow','move'):
            b=Builder();b.function('create',[],heap,[allocation(b,region='heap')],'owner:value',export=False)
            b.function('consume',[('input',heap)],UNIT,[b.op('release','mem.free',UNIT,[b.port('value',heap,'param:input')],['memory'])],'release:value',export=False)
            ops=[b.op('owner','call.memory',heap,[],['memory'],callee='create',ownership='borrow'),
                 b.op('done','call.memory',UNIT,[b.port('arg0000',heap,'owner:value')],['memory'],callee='consume',ownership=ownership)]
            b.function('main',[],UNIT,ops,'done:value');p=b.program()
            if ownership=='move':self.both(p)
            else:self.reject(p)
    def test_pure_static_shared_reference(self):
        b=Builder('pure');ref={**REF,'region':'static','access':'shared'}
        ops=[b.op('data','mem.static',ref,static='constant'),b.op('answer','ref.load',U64,[b.port('reference',ref,'data:value')])]
        b.function('main',[],U64,ops,'answer:value',effects=())
        self.assertEqual(41,self.both(b.program(statics=[dict(name='constant',region='static',type_sha256=b.identity(U64),value=41)]))['result']['value'])

    def test_borrowed_buffer_crosses_call_and_return(self):
        b=Builder();array=dict(kind='array',element=U64,length=3);ref={**REF,'target':array};slice_type=dict(kind='slice',element=U64)
        b.function('view',[('buffer',ref)],slice_type,[b.op('slice','slice.from-array',slice_type,[b.port('length',U64,literal=2),b.port('reference',ref,'param:buffer'),b.port('start',U64,literal=1)])],'slice:value',export=False)
        ops=[allocation(b,node=array,value=[3,5,8]),
             b.op('slice','call.memory',slice_type,[b.port('arg0000',ref,'owner:value')],['memory'],callee='view',ownership='borrow'),
             b.op('element','slice.index',REF,[b.port('index',U64,literal=1),b.port('slice',slice_type,'slice:value')],['memory']),
             b.op('answer','ref.load',U64,[b.port('reference',REF,'element:value')],['memory'])]
        b.function('main',[],U64,ops,'answer:value');self.assertEqual(8,self.both(b.program())['result']['value'])

    def test_initialized_raw_storage_can_form_checked_reference(self):
        from ailig.tests.test_provenance_memory_0_4 import OPS
        for initialized in (False,True):
            b=Builder('systems');ptr=dict(kind='pointer',address_space='ram',mutable=True,target=U64);ref={**REF,'region':'scratch'};fx=['memory','memory.unsafe']
            ops=[b.op('begin','unsafe.begin',UNIT,effects=fx,operations=OPS,obligations=['provenance, alignment and initialized representation remain checked']),
                 b.op('owner','mem.alloc-uninit',ptr,effects=fx,region='scratch',storage='stack',capability=None,representation='native')]
            if initialized:ops.append(b.op('initialize','ptr.store',UNIT,[b.port('pointer',ptr,'owner:value'),b.port('value',U64,literal=23)],fx))
            ops.extend([b.op('view','ptr.to-reference',ref,[b.port('pointer',ptr,'owner:value')],fx),
                        b.op('answer','ref.load',U64,[b.port('reference',ref,'view:value')],['memory']),
                        b.op('endview','ref.end',UNIT,[b.port('reference',ref,'view:value')],['memory']),
                        b.op('release','mem.free',UNIT,[b.port('value',ptr,'owner:value')],fx),
                        b.op('endunsafe','unsafe.end',UNIT,effects=fx)])
            b.function('main',[],U64,ops,'answer:value',effects=fx)
            if initialized:self.assertEqual(23,self.both(b.program())['result']['value'])
            else:self.reject(b.program())

    def test_recursive_linked_arena_survives_physical_storage(self):
        from ailig.tests.test_recursive_graph_0_4 import SPEC
        graph=deepcopy(SPEC);value={'nodes':[{'next':{'case':'some','value':{'index':1}},'value':7},{'next':{'case':'some','value':{'index':0}},'value':11}]}
        b=Builder();ref={**REF,'target':graph};ops=[allocation(b,node=graph,value=value),b.op('answer','ref.load',graph,[b.port('reference',ref,'owner:value')],['memory'])]
        b.function('main',[],graph,ops,'answer:value');self.assertEqual(value,self.both(b.program())['result']['value'])

    def test_source_compilation_formatting_and_maps_match_native(self):
        from ailig import g_memory_0_4 as source
        programs=[basic(profile) for profile in ('hosted','systems','freestanding')]
        for program in programs:
            module=program['module'];text=source.format_module(module)
            for original in (text,'# comment\r\n'+text.replace('\n','\r\n')):
                self.assertEqual(module,source.compile(original));self.assertEqual(text,source.format(original))
                with tempfile.TemporaryDirectory() as tmp:
                    path=Path(tmp)/'source.ailig';path.write_bytes(original.encode())
                    for command,expected,args in [('compile-g-memory-0.4',module,[]),('format-g-memory-0.4',text,[]),('source-map-g-memory-0.4',source.source_map(original,'test.ailig'),['test.ailig'])]:
                        run=subprocess.run([str(BIN),command,str(path),*args],capture_output=True,timeout=30)
                        self.assertEqual(0,run.returncode,run.stderr.decode())
                        actual=run.stdout.decode() if isinstance(expected,str) else json.loads(run.stdout)
                        self.assertEqual(expected,actual)

    def test_reference_through_branch_join_preserves_alias_authority(self):
        b=Builder();boolean=dict(kind='primitive',name='bool')
        first=dict(name='a',parameters=[],operations=[allocation(b),b.op('condition','const.value',boolean,[b.port('literal',boolean,literal=True)])],
                   terminator=dict(kind='branch',condition=dict(type_sha256=b.identity(boolean),source='condition:value'),true_target='z',false_target='b',
                                   true_arguments=[dict(type_sha256=b.identity(REF),source='owner:value')],false_arguments=[dict(type_sha256=b.identity(REF),source='owner:value')]))
        last=dict(name='z',parameters=[dict(name='view',type_sha256=b.identity(REF))],operations=[b.op('answer','ref.load',U64,[b.port('reference',REF,'param:view')],['memory'])],terminator=dict(kind='return',value=dict(type_sha256=b.identity(U64),source='answer:value')))
        middle=dict(name='b',parameters=[dict(name='view',type_sha256=b.identity(REF))],operations=[],terminator=dict(kind='jump',target='z',arguments=[dict(type_sha256=b.identity(REF),source='param:view')]))
        # Explicit entry need not be a block named entry.
        b.function('main',[],U64,[],'unused:value',blocks=[first,middle,last]);p=b.program()
        self.assertEqual(7,self.both(p)['result']['value'])
        from ailig import g_memory_0_4 as source
        self.assertEqual(p['module'],source.compile(source.format_module(p['module'])))

    def test_rehashed_receipt_does_not_substitute_for_replay(self):
        program=basic();receipt=self.both(program);execution.validate_receipt(program,receipt)
        altered=deepcopy(receipt);altered['result']['value']=99
        altered['execution_sha256']=canonical_hash({k:v for k,v in altered.items() if k!='execution_sha256'})
        with self.assertRaises(ValidationError):execution.validate_receipt(program,altered)
        for value,expected in ((receipt,0),(altered,2)):
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'check.json';path.write_bytes(canonical_bytes(dict(program=program,receipt=value)))
                run=subprocess.run([str(BIN),'check-structured-memory-execution-receipt-0.4',str(path)],capture_output=True,timeout=30)
                self.assertEqual(expected,run.returncode,run.stderr.decode())

    def test_unit_addresses_and_null_function_pointers(self):
        address=dict(kind='primitive',name='address')
        for profile in ('pure','hosted','systems','freestanding'):
            for node,value in ([(UNIT,None),(address,23)] if profile in ('systems','freestanding') else [(UNIT,None)]):
                b=Builder(profile);b.function('main',[],node,[b.op('answer','const.value',node,[b.port('literal',node,literal=value)])],'answer:value',effects=())
                self.assertEqual(value,self.both(b.program())['result']['value'])
        for profile in ('systems','freestanding'):
            target=dict(kind='function',parameters=[],result=UNIT,effects=[],abi='ailig')
            ptr=dict(kind='pointer',address_space='ram',mutable=False,target=target)
            b=Builder(profile);b.function('main',[],ptr,[b.op('answer','ptr.null',ptr)],'answer:value',effects=())
            self.assertEqual(0,self.both(b.program())['result']['value']['address'])
        b=Builder('systems');b.function('main',[],address,[b.op('answer','const.address',address,[b.port('literal',address,literal=2**32)])],'answer:value',effects=())
        with self.assertRaises(ValidationError):b.program(bits=32)

    def test_source_and_program_reject_invented_handle_authority(self):
        from ailig import g_memory_0_4 as source
        p=basic();text=source.format_module(p['module'])
        for bad in (text.replace('"literal":7','"literal":7,"literal":8'),text.replace('"literal":7','"literal":7.0'),text.replace('ref.load','unknown.load')):
            with self.assertRaises(ValidationError):source.compile(bad)
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'bad.ailig';path.write_bytes(bad.encode())
                run=subprocess.run([str(BIN),'compile-g-memory-0.4',str(path)],capture_output=True,timeout=30)
                self.assertNotEqual(0,run.returncode);self.assertFalse(run.stdout);self.assertNotIn(b'panicked',run.stderr)
        b=Builder();b.function('main',[('input',REF)],U64,[b.op('answer','ref.load',U64,[b.port('reference',REF,'param:input')],['memory'])],'answer:value')
        with self.assertRaises(ValidationError):b.program(arguments=[dict(type_sha256=b.identity(REF),value=dict(id='h0000',address=4096))])


if __name__=='__main__':unittest.main()
