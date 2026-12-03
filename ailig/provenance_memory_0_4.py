"""Modeled allocation/loan authority. No host address is ever dereferenced."""
from copy import deepcopy
from ailig.memory_json_0_4 import bounded
from ailig import physical_layout_0_4 as physical, physical_codec_0_4 as codec
from ailig.memory_model_0_3 import validate_memory_model_0_3
from ailig.type_system_0_3 import build_language_type_descriptor_0_3
from ailig.validator import canonical_bytes, canonical_hash


def overlap(left, right):
    return left[0]<right[1] and right[0]<left[1]


class Memory:
    """Trusted embedding context; opaque minted IDs bind immutable typed claims."""
    def __init__(self, model, capabilities=()):
        bounded(model,1048576)
        if not isinstance(model,dict) or model.get('profile') not in ('pure','hosted','systems','freestanding'):
            physical.fail('invalid dynamic memory profile')
        physical.target_contract(model.get('target'))
        validate_memory_model_0_3(model)
        physical.target_contract(model['target'])
        if model['loans'] or model['layouts']:physical.fail('dynamic context derives its own loans and layouts')
        if len(model['regions'])>64:physical.fail('too many dynamic regions')
        self.model=deepcopy(model);self.profile=model['profile'];self.target=self.model['target']
        self.regions={r['name']:r for r in self.model['regions']}
        self.allocations={};self.loans={};self.handles={};self.types={};self.type_bytes=0;self.capabilities={}
        self.scopes=['root'];self.parents={'root':None};self.protected={'root':[]};self.unsafe=[];self.next_address={}
        self.total_bytes=0;self.layout_bytes=0;self.operations=0
        if not isinstance(capabilities,(list,tuple)) or len(capabilities)>128:physical.fail('too many allocation capabilities')
        for capability in capabilities:
            if not isinstance(capability,dict) or set(capability)!={'id','region','max_allocations','max_bytes','alignment'}:
                physical.fail('allocation capability members differ')
            name=capability['id'];region=capability['region']
            if not isinstance(name,str) or not name or len(name)>96 or name in self.capabilities or not isinstance(region,str) or region not in self.regions:
                physical.fail('invalid allocation capability identity')
            if any(type(capability[k]) is not int or not 1<=capability[k]<=1048576 for k in ('max_allocations','max_bytes','alignment')):
                physical.fail('allocation capability exceeds policy')
            a=capability['alignment']
            if a>16 or a&(a-1):physical.fail('invalid capability alignment')
            self.capabilities[name]={**deepcopy(capability),'allocations':0,'bytes':0}

    def _charge(self):
        if self.operations>=10000:physical.fail('memory operation budget exhausted')
        self.operations+=1

    def layout(self,node,representation='native'):
        return physical.build({'profile':self.profile,'target':self.target,'type':node,'representation':representation})

    def _identity(self,node):
        return build_language_type_descriptor_0_3(self.profile,node)['type_sha256']

    def _unsafe(self,operation):
        if not self.unsafe or self.unsafe[-1]['scope']!=self.scopes[-1] or operation not in self.unsafe[-1]['operations']:
            physical.fail('operation requires a lexical unsafe obligation')

    def enter_unsafe(self,operations,obligations):
        if self.profile not in ('systems','freestanding') or not isinstance(operations,list) or not operations or len(operations)>5 or any(not isinstance(op,str) for op in operations) or operations!=sorted(set(operations)):
            physical.fail('unsafe operations require a systems profile and canonical list')
        if any(op not in self.model['unsafe_operations'] for op in operations):physical.fail('unsafe operation not admitted by model')
        if not isinstance(obligations,list) or not obligations or len(obligations)>16 or any(not isinstance(s,str) or not s or len(s)>256 for s in obligations):
            physical.fail('explicit unsafe obligations required')
        if len(self.unsafe)>=16:physical.fail('unsafe nesting exceeds policy')
        self._charge();self.unsafe.append({'scope':self.scopes[-1],'operations':operations[:],'obligations':obligations[:]})

    def leave_unsafe(self):
        if not self.unsafe or self.unsafe[-1]['scope']!=self.scopes[-1]:physical.fail('no local unsafe region')
        self._charge();self.unsafe.pop()

    def allocate(self,name,region,node,value=None,*,initialized=False,capability=None,representation='native'):
        if not isinstance(name,str) or not name or len(name)>96 or not isinstance(region,str) or region not in self.regions:physical.fail('invalid allocation identity')
        if type(initialized) is not bool or capability is not None and not isinstance(capability,str):physical.fail('invalid allocation initialization/capability')
        old=self.allocations.get(name)
        if old and old['alive']:physical.fail('allocation already live')
        if not old and len(self.allocations)>=128:physical.fail('allocation table exhausted')
        policy=self.regions[region];layout=self.layout(node,representation);size=layout['layout']['size_bytes'];alignment=layout['layout']['alignment']
        layout_cost=len(canonical_bytes(layout))
        if self.layout_bytes+layout_cost>1048576:physical.fail('live layout metadata budget exhausted')
        if self.total_bytes+size>1048576:physical.fail('live modeled memory exceeds 1 MiB')
        cap=None
        if policy['storage'] in ('heap','device'):
            cap=self.capabilities.get(capability)
            if cap is None or cap['region']!=region or cap['allocations']>=cap['max_allocations'] or cap['bytes']+size>cap['max_bytes'] or cap['alignment']<alignment:
                physical.fail('allocation capability does not cover request')
        elif capability is not None:physical.fail('implicit/static allocation does not consume a heap capability')
        if policy['storage']=='device':self._unsafe('memory.pointer-dereference')
        if representation=='packed':self._unsafe('memory.raw-cast')
        space='device' if policy['storage']=='device' else 'ram'
        base=(self.next_address.get(space,4096)+alignment-1)//alignment*alignment
        if base+max(1,size)>=2**self.target['pointer_bits']:physical.fail('target address space exhausted')
        payload=codec.encode(layout,value,self.check_handle) if initialized else {'bytes_hex':'00'*size,'relocations':[]}
        scope=self.scopes[-1] if policy['storage']=='stack' else 'root'
        self._escape(payload,policy['storage'],scope)
        if policy['initialization']=='initialized' and not initialized:physical.fail('initialized region requires a typed initial value')
        ready=initialized or policy['initialization']=='zeroed'
        self._charge()
        self.allocations[name]={'generation':1 if old is None else old['generation']+1,'region':region,'storage':policy['storage'],
            'scope':scope,'created_scope':self.scopes[-1],'address_space':space,'base':base,'layout':layout,'layout_sha256':layout['layout_sha256'],'layout_cost':layout_cost,
            'bytes':bytearray.fromhex(payload['bytes_hex']),'initialized':bytearray([int(ready)])*size,
            'relocations':deepcopy(payload['relocations']),'alive':True}
        self.next_address[space]=base+max(1,size);self.total_bytes+=size;self.layout_bytes+=layout_cost
        if cap is not None:cap['allocations']+=1;cap['bytes']+=size
        return {'allocation':name,'generation':self.allocations[name]['generation']}

    def _allocation(self,name,generation=None):
        if not isinstance(name,str):physical.fail('allocation identity required')
        allocation=self.allocations.get(name)
        if allocation is None or not allocation['alive'] or generation is not None and allocation['generation']!=generation:
            physical.fail('allocation is dead or generation differs')
        return allocation

    def _admit_mint(self,node):
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        identity=self._identity(node);size=0 if identity in self.types else len(canonical_bytes(node))
        if self.type_bytes+size>1048576:physical.fail('handle type table budget exhausted')
        return identity,size

    def _mint(self,claim):
        identity,size=self._admit_mint(claim['node'])
        if identity not in self.types:
            self.types[identity]=deepcopy(claim['node']);self.type_bytes+=size
        name=f'h{len(self.handles):04d}'
        self.handles[name]=deepcopy({k:v for k,v in claim.items() if k!='node'})
        self.handles[name]['type_sha256']=identity
        return {'id':name,'address':claim['address']}

    def _claim(self,handle):
        if not isinstance(handle,dict) or set(handle)!={'id','address'} or not isinstance(handle['id'],str):physical.fail('opaque handle required')
        claim=self.handles.get(handle['id'])
        if claim is None or type(handle['address']) is not int or claim['address']!=handle['address']:physical.fail('unminted or modified handle')
        return {**claim,'node':self.types[claim['type_sha256']]}

    def _ancestors(self,loan):
        result=set()
        while loan is not None:
            if loan in result:physical.fail('loan parent cycle')
            result.add(loan);loan=self.loans[loan]['parent']
        return result

    def _usable(self,claim,write=False):
        allocation=self._allocation(claim['allocation'],claim['generation'])
        for guard in claim.get('guards',[]):
            offset=guard['offset_bytes']
            if not all(allocation['initialized'][offset:offset+4]) or int.from_bytes(allocation['bytes'][offset:offset+4],self.target['endianness'])!=guard['tag']:
                physical.fail('variant subobject guard no longer holds')
        if claim['loan'] is not None:
            loan=self.loans.get(claim['loan'])
            if loan is None or not loan['active']:physical.fail('borrow ended')
            if write and loan['access']!='unique':physical.fail('write requires a unique loan')
        ancestors=self._ancestors(claim['loan']) if claim['loan'] is not None else set()
        if any(not self.loans[name]['active'] for name in ancestors):physical.fail('ancestor borrow ended')
        for name,loan in self.loans.items():
            if not loan['active'] or loan['allocation']!=claim['allocation'] or loan['generation']!=claim['generation'] or name in ancestors:continue
            if overlap((claim['lower'],claim['upper']),(loan['lower'],loan['upper'])) and (write or loan['access']=='unique'):
                physical.fail('access conflicts with an active borrow')
        return allocation

    def borrow(self,name,access='shared'):
        allocation=self._allocation(name)
        if access not in ('shared','unique') or access=='unique' and self.regions[allocation['region']]['access']!='unique':physical.fail('invalid borrow access')
        layout=allocation['layout'];size=layout['layout']['size_bytes']
        if layout['representation']!='native':physical.fail('packed root cannot form a safe reference')
        if not all(allocation['initialized']):physical.fail('borrow of uninitialized memory')
        # Valid initialization includes typed validity and nested reference authority.
        codec.decode(layout,{'bytes_hex':allocation['bytes'].hex(),'relocations':allocation['relocations']},self.check_handle)
        for loan in self.loans.values():
            if loan['active'] and loan['allocation']==name and overlap((0,size),(loan['lower'],loan['upper'])) and (access=='unique' or loan['access']=='unique'):
                physical.fail('overlapping safe loans')
        if len(self.loans)>=1024:physical.fail('loan budget exhausted')
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        self._admit_mint(layout['type'])
        self._charge();loan=f'l{len(self.loans):04d}'
        self.loans[loan]={'allocation':name,'generation':allocation['generation'],'lower':0,'upper':size,'access':access,'parent':None,'scope':self.scopes[-1],'active':True,'protected':0}
        return self._mint({'allocation':name,'generation':allocation['generation'],'address':allocation['base'],'offset':0,'lower':0,'upper':size,
            'loan':loan,'address_space':allocation['address_space'],'node':layout['type'],'reference':True,'mutable':access=='unique','representation':'native'})

    def check_handle(self,node,handle,extent=None):
        claim=self._claim(handle);kind=node['kind']
        target=node['element'] if kind=='slice' else node['target']
        if canonical_bytes(target)!=canonical_bytes(claim['node']):physical.fail('handle pointee type differs')
        if kind=='pointer':
            if claim['reference'] or claim['address_space']!=node['address_space'] or node['mutable'] and not claim['mutable']:physical.fail('raw pointer type differs')
            return
        if not claim['reference'] or claim['loan'] is None:physical.fail('safe reference authority required')
        allocation=self._usable(claim)
        loan=self.loans[claim['loan']]
        if kind=='reference' and (node['region']!=allocation['region'] or node['access']!=loan['access']):physical.fail('reference region/access differs')
        shape=self.layout(target)['layout'];size=shape['size_bytes']
        if kind=='slice':
            if type(extent) is not int or not 0<=extent<=1048576:physical.fail('invalid slice extent')
            if extent>claim.get('extent',1):physical.fail('slice length exceeds minted logical extent')
            size*=extent
        if claim['address']%shape['alignment'] or claim['offset']<claim['lower'] or claim['offset']+size>claim['upper']:
            physical.fail('reference is misaligned or out of bounds')

    def end_borrow(self,handle):
        claim=self._claim(handle);name=claim['loan']
        if name is None or name not in self.loans or not self.loans[name]['active']:physical.fail('borrow already ended')
        loan=self.loans[name]
        if not claim['reference'] or loan['scope']!=self.scopes[-1]:physical.fail('borrow may only end through an owning safe handle')
        self._endable(name)
        self._charge();loan['active']=False

    def _endable(self,name):
        loan=self.loans[name]
        if not loan['active'] or loan['scope']!=self.scopes[-1]:physical.fail('borrow is not locally owned')
        if loan['protected'] or any(l['active'] and l['parent']==name for l in self.loans.values()):physical.fail('borrow protected by a call or child')
        for allocation in self.allocations.values():
            if not allocation['alive']:continue
            for relocation in allocation['relocations']:
                stored=self._claim(relocation['handle'])
                if stored['reference'] and stored['loan']==name:physical.fail('borrow still stored in live memory')
    def free(self,name):
        allocation=self._allocation(name)
        if allocation['storage'] in ('static','device'):physical.fail('static/external lifetime cannot be freed by a program')
        if allocation['storage']=='stack' and allocation['scope']!=self.scopes[-1]:physical.fail('cannot free another frame allocation')
        if any(l['active'] and l['allocation']==name and l['generation']==allocation['generation'] for l in self.loans.values()):physical.fail('free with live borrows')
        self._charge();allocation['alive']=False;self.total_bytes-=len(allocation['bytes'])
        self.layout_bytes-=allocation['layout_cost'];allocation['layout']=None
        allocation['bytes'].clear();allocation['initialized'].clear();allocation['relocations']=[]

    def raw(self,name,mutable=False):
        self._unsafe('memory.raw-cast');allocation=self._allocation(name)
        if type(mutable) is not bool:physical.fail('raw mutability must be boolean')
        if mutable and self.regions[allocation['region']]['access']!='unique':physical.fail('raw mutable access requires unique region')
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        self._admit_mint(allocation['layout']['type'])
        self._charge()
        return self._mint({'allocation':name,'generation':allocation['generation'],'address':allocation['base'],'offset':0,'lower':0,'upper':len(allocation['bytes']),
            'loan':None,'address_space':allocation['address_space'],'node':allocation['layout']['type'],'reference':False,'mutable':mutable,'representation':allocation['layout']['representation']})

    def read(self,node,handle,*,_charge=True):
        claim=self._claim(handle)
        if canonical_bytes(node)!=canonical_bytes(claim['node']):physical.fail('access type differs from handle')
        if not claim['reference']:self._unsafe('memory.pointer-dereference')
        allocation=self._usable(claim);layout=self.layout(node,claim['representation']);size=layout['layout']['size_bytes'];offset=claim['offset']
        if claim['address']%layout['layout']['alignment'] or offset<claim['lower'] or offset+size>claim['upper']:physical.fail('read is misaligned or out of bounds')
        if not all(allocation['initialized'][offset:offset+size]):physical.fail('read of uninitialized memory')
        relocations=[{'offset_bytes':r['offset_bytes']-offset,'handle':r['handle']} for r in allocation['relocations'] if offset<=r['offset_bytes']<offset+size]
        value=codec.decode(layout,{'bytes_hex':allocation['bytes'][offset:offset+size].hex(),'relocations':relocations},self.check_handle)
        if _charge:self._charge()
        return value

    def write(self,node,handle,value):
        claim=self._claim(handle)
        if canonical_bytes(node)!=canonical_bytes(claim['node']):physical.fail('access type differs from handle')
        if not claim['reference']:self._unsafe('memory.pointer-dereference')
        if not claim['mutable']:physical.fail('write through immutable handle')
        allocation=self._usable(claim,True);layout=self.layout(node,claim['representation']);size=layout['layout']['size_bytes'];offset=claim['offset']
        if claim['address']%layout['layout']['alignment'] or offset<claim['lower'] or offset+size>claim['upper']:physical.fail('write is misaligned or out of bounds')
        payload=codec.encode(layout,value,self.check_handle)
        self._escape(payload,allocation['storage'],allocation['scope'])
        retained=[r for r in allocation['relocations'] if not overlap((r['offset_bytes'],r['offset_bytes']+self.target['pointer_bits']//8),(offset,offset+size))]
        retained.extend({'offset_bytes':r['offset_bytes']+offset,'handle':deepcopy(r['handle'])} for r in payload['relocations'])
        if len(retained)>8192:physical.fail('stored sidecar budget exhausted')
        self._charge();allocation['bytes'][offset:offset+size]=bytes.fromhex(payload['bytes_hex'])
        allocation['initialized'][offset:offset+size]=b'\x01'*size
        allocation['relocations']=sorted(retained,key=lambda r:r['offset_bytes'])

    def _escape(self,payload,storage,scope):
        for relocation in payload['relocations']:
            stored=self._claim(relocation['handle'])
            if stored.get('owner',False):
                source=self._allocation(stored['allocation'],stored['generation'])
                if storage!='stack' or source.get('owner_scope')!=scope:physical.fail('owned handle storage requires its owning frame')
            if stored['reference']:
                source=self._allocation(stored['allocation'],stored['generation'])
                if source['storage']=='stack' and (storage!='stack' or not self._outlives(source['scope'],scope)):
                    physical.fail('stack reference escapes into longer-lived storage')
                if storage=='static' and source['storage']!='static':physical.fail('nonstatic reference escapes into static storage')
                if not self._outlives(self.loans[stored['loan']]['scope'],scope):physical.fail('borrow escapes its lexical scope through storage')

    def _outlives(self,source,destination):
        while destination is not None:
            if source==destination:return True
            destination=self.parents[destination]
        return False

    def field(self,handle,name):
        claim={k:v for k,v in self._claim(handle).items() if k!='owner'};node=claim['node']
        if node['kind'] not in ('record','tuple'):physical.fail('field projection requires a product')
        self._usable(claim)
        shape=self.layout(node,claim['representation'])['layout']
        entry=next((f for f in shape['fields'] if f['name']==name),None)
        if entry is None:physical.fail('unknown subobject')
        index=shape['fields'].index(entry)
        child=node['fields'][index]['type'] if node['kind']=='record' else node['elements'][index]
        offset=claim['offset']+entry['offset_bytes'];allocation=self._allocation(claim['allocation'],claim['generation'])
        if claim['reference'] and (allocation['base']+offset)%self.layout(child)['layout']['alignment']:
            physical.fail('cannot form an unaligned safe subobject reference')
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        self._admit_mint(child)
        self._charge()
        if 'extent' in claim:claim={**claim,'extent':1}
        return self._mint({**claim,'node':child,'offset':offset,'address':allocation['base']+offset,'lower':offset,
            'upper':offset+entry['layout']['size_bytes'],'representation':'native'})

    def index(self,handle,index,length=None):
        claim={k:v for k,v in self._claim(handle).items() if k!='owner'};node=claim['node']
        if type(index) is not int or index<0:physical.fail('invalid element index')
        if length is not None:
            if type(length) is not int or not 0<=length<=1048576:physical.fail('invalid borrowed extent')
            if length>claim.get('extent',1):physical.fail('borrowed extent exceeds minted bound')
            count=length;child=node
        elif node['kind']=='array':
            count=node['length'];child=node['element']
        else:physical.fail('element projection requires an array or explicit borrowed extent')
        if index>=count:physical.fail('element index out of bounds')
        self._usable(claim)
        size=self.layout(child)['layout']['size_bytes'];offset=claim['offset']+index*size
        if offset+size>claim['upper']:physical.fail('element exceeds borrowed bounds')
        allocation=self._allocation(claim['allocation'],claim['generation'])
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        self._admit_mint(child)
        self._charge()
        if 'extent' in claim:claim={**claim,'extent':1}
        return self._mint({**claim,'node':child,'offset':offset,'address':allocation['base']+offset,'lower':offset,'upper':offset+size,'representation':'native'})

    def reborrow(self,handle,access='shared'):
        claim={k:v for k,v in self._claim(handle).items() if k!='owner'}
        if not claim['reference']:physical.fail('safe reborrow requires reference authority')
        self._usable(claim,access=='unique')
        parent=self.loans[claim['loan']]
        if access not in ('shared','unique') or access=='unique' and parent['access']!='unique':physical.fail('reborrow escalates access')
        if len(self.loans)>=1024 or len(self.handles)>=4096:physical.fail('borrow/handle budget exhausted')
        self._charge();name=f'l{len(self.loans):04d}'
        self.loans[name]={**parent,'lower':claim['lower'],'upper':claim['upper'],'access':access,'parent':claim['loan'],'scope':self.scopes[-1],'protected':0}
        return self._mint({**claim,'loan':name,'mutable':access=='unique'})

    def make_slice(self,handle,start,length):
        claim={k:v for k,v in self._claim(handle).items() if k!='owner'};node=claim['node']
        if node['kind']!='array' or not claim['reference']:physical.fail('slice requires a borrowed array')
        child=node['element'];self.layout({'kind':'slice','element':child})
        if type(start) is not int or type(length) is not int or start<0 or length<0 or start>node['length'] or length>node['length']-start:
            physical.fail('slice range outside array')
        self._usable(claim)
        size=self.layout(child)['layout']['size_bytes'];offset=claim['offset']+start*size
        if offset+length*size>claim['upper']:physical.fail('slice exceeds borrowed bounds')
        allocation=self._allocation(claim['allocation'],claim['generation'])
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        self._admit_mint(child)
        self._charge()
        pointer=self._mint({**claim,'node':child,'offset':offset,'address':allocation['base']+offset,'lower':offset,'upper':offset+length*size,'representation':'native','extent':length})
        return {'pointer':pointer,'length':length}

    def slice_index(self,value,index):
        if not isinstance(value,dict) or set(value)!={'pointer','length'}:physical.fail('borrowed slice value required')
        claim=self._claim(value['pointer']);node={'kind':'slice','element':claim['node']}
        self.layout(node);self.check_handle(node,value['pointer'],value['length'])
        return self.index(value['pointer'],index,value['length'])

    def case(self,handle,name):
        claim={k:v for k,v in self._claim(handle).items() if k!='owner'};node=claim['node'];kind=node['kind']
        if kind not in ('variant','option','result'):physical.fail('case projection requires a tagged value')
        shape=self.layout(node,claim['representation'])['layout']
        entries=shape['cases'];names=[c['name'] for c in entries]
        if not isinstance(name,str) or name not in names:physical.fail('unknown variant case')
        value=self.read(node,handle,_charge=False)
        if value['case']!=name:physical.fail('inactive variant case')
        child=next(c['type'] for c in node['cases'] if c['name']==name) if kind=='variant' else (
            {'kind':'primitive','name':'unit'} if kind=='option' and name=='none' else node['value'] if kind=='option' else node[name])
        index=names.index(name);offset=claim['offset']+shape['payload_offset_bytes']
        allocation=self._allocation(claim['allocation'],claim['generation'])
        if claim['reference'] and (allocation['base']+offset)%self.layout(child)['layout']['alignment']:physical.fail('unaligned safe case reference')
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        self._admit_mint(child)
        if len(claim.get('guards',[]))>=32:physical.fail('variant guard depth exceeds policy')
        self._charge()
        if 'extent' in claim:claim={**claim,'extent':1}
        return self._mint({**claim,'node':child,'offset':offset,'address':allocation['base']+offset,'lower':offset,
            'upper':offset+entries[index]['layout']['size_bytes'],'representation':'native',
            'guards':claim.get('guards',[])+[{'offset_bytes':claim['offset'],'tag':index}]})

    def checked_reference(self,handle,region,access='shared'):
        self._unsafe('memory.pointer-dereference')
        claim={k:v for k,v in self._claim(handle).items() if k!='owner'}
        if claim['reference'] or access not in ('shared','unique') or access=='unique' and not claim['mutable']:
            physical.fail('raw-to-reference conversion escalates access')
        allocation=self._allocation(claim['allocation'],claim['generation'])
        if allocation['region']!=region or access=='unique' and self.regions[region]['access']!='unique':physical.fail('raw-to-reference region/access differs')
        if claim['representation']!='native':physical.fail('packed storage cannot form a safe reference')
        size=self.layout(claim['node'])['layout']['size_bytes']
        claim['lower']=claim['offset'];claim['upper']=claim['offset']+size
        original=self._claim(handle)
        if claim['upper']>original['upper']:physical.fail('raw-to-reference bounds exceed provenance')
        self._usable(claim,access=='unique')
        self.read(claim['node'],handle,_charge=False)
        if len(self.loans)>=1024:physical.fail('loan budget exhausted')
        self._admit_mint(claim['node']);self._charge();name=f'l{len(self.loans):04d}'
        self.loans[name]={k:claim[k] for k in ('allocation','generation','lower','upper')}
        self.loans[name].update(access=access,parent=claim['loan'],scope=self.scopes[-1],active=True,protected=0)
        return self._mint({**claim,'loan':name,'reference':True,'mutable':access=='unique'})

    def to_raw(self,handle,*,mutable=None):
        self._unsafe('memory.raw-cast');claim=self._claim(handle);self._usable(claim)
        if mutable is not None:
            if type(mutable) is not bool or mutable and not claim['mutable']:physical.fail('raw conversion escalates mutability')
            claim={**claim,'mutable':mutable}
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        self._charge();return self._mint({**claim,'reference':False})

    def cast(self,handle,target,*,mutable=None):
        self._unsafe('memory.raw-cast');claim=self._claim(handle)
        if claim['reference']:physical.fail('cast requires a raw pointer')
        if mutable is not None:
            if type(mutable) is not bool or mutable and not claim['mutable']:physical.fail('pointer cast escalates mutability')
            claim={**claim,'mutable':mutable}
        self.layout({'kind':'pointer','address_space':claim['address_space'],'mutable':claim['mutable'],'target':target})
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        self._admit_mint(target)
        self._charge();return self._mint({**claim,'node':deepcopy(target),'representation':'native'})

    def with_address(self,handle,address):
        self._unsafe('memory.raw-cast');claim=self._claim(handle)
        if claim['reference']:physical.fail('address arithmetic requires a raw pointer')
        allocation=self._allocation(claim['allocation'],claim['generation'])
        if type(address) is not int or not 0<=address<2**self.target['pointer_bits']:physical.fail('address exceeds target width')
        offset=address-allocation['base']
        if not claim['lower']<=offset<=claim['upper']:physical.fail('address escapes pointer provenance bounds')
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        self._charge();return self._mint({**claim,'address':address,'offset':offset})

    def from_address(self,target,address,address_space='ram',mutable=False):
        self._unsafe('memory.raw-cast')
        self.layout({'kind':'pointer','address_space':address_space,'mutable':mutable,'target':target})
        if type(address) is not int or not 0<=address<2**self.target['pointer_bits'] or address_space not in ('ram','device') or type(mutable) is not bool:
            physical.fail('invalid unprovenanced address')
        if len(self.handles)>=4096:physical.fail('handle budget exhausted')
        self._admit_mint(target)
        self._charge()
        return self._mint({'allocation':None,'generation':0,'address':address,'offset':0,'lower':0,'upper':0,'loan':None,
            'address_space':address_space,'node':deepcopy(target),'reference':False,'mutable':mutable,'representation':'native'})

    def null_pointer(self,target,address_space='ram',mutable=False):
        self.layout({'kind':'pointer','address_space':address_space,'mutable':mutable,'target':target})
        if address_space not in ('ram','device') or type(mutable) is not bool:physical.fail('invalid null pointer type')
        self._admit_mint(target);self._charge()
        return self._mint({'allocation':None,'generation':0,'address':0,'offset':0,'lower':0,'upper':0,'loan':None,
            'address_space':address_space,'node':deepcopy(target),'reference':False,'mutable':mutable,'representation':'native'})

    def mark_owned(self,handle):
        claim=self._claim(handle);a=self._allocation(claim['allocation'],claim['generation'])
        if a['storage'] not in ('stack','heap') or a['created_scope']!=self.scopes[-1] or 'owner_scope' in a:
            physical.fail('allocation ownership is not available in this frame')
        if not claim['mutable'] or claim['offset']!=0 or claim['lower']!=0 or claim['upper']!=len(a['bytes']) or claim['node']!=a['layout']['type']:
            physical.fail('ownership requires the original complete mutable allocation')
        if claim['loan'] is not None and (self.loans[claim['loan']]['parent'] is not None or self.loans[claim['loan']]['protected']):
            physical.fail('borrowed call parameter cannot acquire ownership')
        self._admit_mint(claim['node']);self._charge()
        a['owner_scope']=self.scopes[-1]
        return self._mint({**claim,'owner':True})

    def pointer_view(self,handle):
        claim=self._claim(handle)
        if claim['reference']:physical.fail('raw pointer view requires a raw pointer')
        self._admit_mint(claim['node']);self._charge()
        return self._mint({k:v for k,v in claim.items() if k!='owner'})

    def borrowed_view(self,handle):
        claim=self._claim(handle)
        if not claim.get('owner',False):return deepcopy(handle)
        self._admit_mint(claim['node']);self._charge()
        return self._mint({k:v for k,v in claim.items() if k!='owner'})

    def readonly_pointer(self,handle):
        claim=self._claim(handle)
        if claim['reference']:physical.fail('raw pointer value required')
        if not claim['mutable']:return deepcopy(handle)
        self._admit_mint(claim['node']);self._charge()
        return self._mint({**claim,'mutable':False})

    def free_owned(self,handle):
        claim=self._claim(handle);a=self._allocation(claim['allocation'],claim['generation'])
        if not claim.get('owner',False) or a.get('owner_scope')!=self.scopes[-1]:physical.fail('free requires allocation ownership in this frame')
        if a['storage'] not in ('stack','heap') or claim['offset']!=0 or claim['lower']!=0 or claim['upper']!=len(a['bytes']):physical.fail('free requires the complete allocation base')
        if not claim['reference']:self._unsafe('memory.raw-cast')
        ending=claim['loan'] if claim['loan'] is not None and self.loans[claim['loan']]['active'] else None
        if ending is not None:self._endable(ending)
        if any(l['active'] and name!=ending and l['allocation']==claim['allocation'] and l['generation']==claim['generation'] for name,l in self.loans.items()):physical.fail('free with outstanding borrows')
        if self.operations+(2 if ending is not None else 1)>10000:physical.fail('memory operation budget exhausted')
        if ending is not None:self._charge();self.loans[ending]['active']=False
        self.free(claim['allocation'])

    def enter_frame(self,handles=(),*,move_owners=False):
        if len(self.scopes)>=64 or len(self.parents)>=1024:physical.fail('frame budget exhausted')
        protected=[];moving=set();allowed_loans=set()
        for handle in handles:
            claim=self._claim(handle)
            if claim['loan'] is not None:allowed_loans.update(self._ancestors(claim['loan']))
            if move_owners and claim.get('owner',False):
                a=self._allocation(claim['allocation'],claim['generation'])
                if a['storage']!='heap' or a.get('owner_scope')!=self.scopes[-1]:physical.fail('move requires locally owned heap allocation')
                moving.add(claim['allocation'])
        for name,loan in self.loans.items():
            if loan['active'] and loan['allocation'] in moving and (name not in allowed_loans or loan['scope']!=self.scopes[-1] or loan['protected']):physical.fail('owner move leaves an outstanding external borrow')
        for handle in handles:
            claim=self._claim(handle)
            if claim['reference']:
                self._usable(claim)
                if claim['allocation'] not in moving and claim['loan'] not in protected:protected.append(claim['loan'])
        self._charge();name=f'f{len(self.parents):04d}'
        self.parents[name]=self.scopes[-1];self.scopes.append(name);self.protected[name]=protected
        for allocation in moving:self.allocations[allocation]['owner_scope']=name
        for loan in self.loans.values():
            if loan['active'] and loan['allocation'] in moving:loan['scope']=name
        for loan in protected:self.loans[loan]['protected']+=1
        return name

    def leave_frame(self,returned=()):
        if len(self.scopes)==1:physical.fail('cannot leave root frame')
        scope=self.scopes[-1];caller=self.scopes[-2]
        if any(s['scope']==scope for s in self.unsafe):physical.fail('unsafe region not closed at return')
        transfer=set();owner_transfer=set()
        for handle in returned:
            claim=self._claim(handle)
            if claim.get('owner',False):
                a=self.allocations.get(claim['allocation'])
                if a is not None and a['alive'] and a['generation']==claim['generation'] and a['storage']=='heap' and a.get('owner_scope')==scope:
                    owner_transfer.add(claim['allocation'])
                    for name in self._ancestors(claim['loan']):
                        if self.loans[name]['scope']==scope:transfer.add(name)
            if not claim['reference']:continue
            allocation=self._usable(claim)
            if allocation['storage']=='stack' and allocation['scope']==scope:physical.fail('return of a frame-local reference')
            for name in self._ancestors(claim['loan']):
                if self.loans[name]['scope']==scope:transfer.add(name)
        local={name for name,a in self.allocations.items() if a['alive'] and (
            a['storage']=='stack' and a['scope']==scope or
            a['storage']=='heap' and a.get('owner_scope')==scope and name not in owner_transfer)}
        for handle in returned:
            claim=self._claim(handle)
            if claim['reference'] and claim['allocation'] in local:physical.fail('borrow escapes an allocation whose owner is dropped')
        ending={name for name,l in self.loans.items() if l['active'] and l['scope']==scope and name not in transfer}
        for name,allocation in self.allocations.items():
            if not allocation['alive'] or name in local:continue
            for relocation in allocation['relocations']:
                claim=self._claim(relocation['handle'])
                if claim['reference'] and (claim['allocation'] in local or claim['loan'] in ending):physical.fail('frame reference escapes through memory')
        self._charge()
        for name in owner_transfer:self.allocations[name]['owner_scope']=caller
        for loan in transfer:self.loans[loan]['scope']=caller
        for loan in ending:self.loans[loan]['active']=False
        for name in local:
            self.allocations[name]['alive']=False;self.total_bytes-=len(self.allocations[name]['bytes'])
            self.layout_bytes-=self.allocations[name]['layout_cost'];self.allocations[name]['layout']=None
            self.allocations[name]['bytes'].clear();self.allocations[name]['initialized'].clear();self.allocations[name]['relocations']=[]
        for name in self.protected[scope]:self.loans[name]['protected']-=1
        self.scopes.pop()

    def snapshot(self):
        allocations=[]
        for name,a in sorted(self.allocations.items()):
            allocations.append({'name':name,**{k:v for k,v in a.items() if k not in ('bytes','initialized')},
                'bytes_hex':a['bytes'].hex(),'initialized_hex':a['initialized'].hex()})
        value={'schema':'ailig.provenance-memory-state/0.4','memory_sha256':self.model['memory_sha256'],'allocations':allocations,
            'loans':[{'id':name,**loan} for name,loan in sorted(self.loans.items())],
            'handles':[{'id':name,**claim} for name,claim in sorted(self.handles.items())],
            'types':[{'type_sha256':name,'type':node} for name,node in sorted(self.types.items())],
            'scopes':self.scopes[:],'parents':deepcopy(self.parents),'protected':deepcopy(self.protected),'unsafe':deepcopy(self.unsafe),'operations':self.operations,
            'next_address':deepcopy(self.next_address),'total_bytes':self.total_bytes,'layout_bytes':self.layout_bytes,'type_bytes':self.type_bytes,
            'capabilities':[{'id':name,**cap} for name,cap in sorted(self.capabilities.items())],'read_only':True}
        if len(canonical_bytes(value))>8*1048576:physical.fail('memory state wire budget exhausted')
        return deepcopy({**value,'state_sha256':canonical_hash(value)})
