"""Versioned legal T0 generation, never a running-world asset reset API.

The adapter accepts only the frozen SHARED3/CULTIVATION_SAVE1 initial fixture.
Native restore remains the authority for content, growth and conservation.
"""
import hashlib
import json
import random
import shlex

SCHEMA='shared-t0-generation/0.1'
PROFILE='independent-t0-v1'
PROFILES=('legacy-v1',PROFILE)
YEAR=360*86400
T0=1000*YEAR
DEFAULTS=dict(knowledge_permille=500,red_method_permille=333,root_min=20,root_max=80)
DOMAINS=('inventory','knowledge','methods','ages','roots','money','preferences','scheduler')
BAGS=((1000,100,1,0),(2000,0,0,0),(0,200,0,0),(0,0,2,0))


def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False)


def integer(value,low,high):
    if type(value) is not int or not low<=value<=high:raise ValueError('generation integer range')


def settings_for(profile,settings=None):
    if profile not in PROFILES:raise ValueError('unknown generation_profile')
    if settings is None:settings={}
    if not isinstance(settings,dict) or set(settings)-set(DEFAULTS):raise ValueError('unknown generation_settings')
    if profile=='legacy-v1':
        if settings:raise ValueError('legacy generation_settings must be empty')
        return {}
    value={**DEFAULTS,**settings}
    for key in ('knowledge_permille','red_method_permille'):integer(value[key],0,1000)
    integer(value['root_min'],1,100);integer(value['root_max'],value['root_min'],100)
    return value


def generate(population,seed,scarcity,settings=None):
    integer(population,2,2000);integer(seed,0,2**31-1);integer(scarcity,1,20)
    settings=settings_for(PROFILE,settings)
    streams={name:int.from_bytes(hashlib.sha256(f'{PROFILE}/{seed}/{name}'.encode()).digest()[:8],'big')&((1<<63)-1)
             for name in DOMAINS}
    rng={name:random.Random(value) for name,value in streams.items()}
    bags=[list(bag) for i,bag in enumerate(BAGS) for _ in range(population//4+int(i<population%4))]
    rng['inventory'].shuffle(bags)
    knowers=population*settings['knowledge_permille']//1000
    knowledge=[True]*knowers+[False]*(population-knowers);rng['knowledge'].shuffle(knowledge)
    red=population*settings['red_method_permille']//1000
    methods=['method.red_furnace']*red+['method.clear_balance']*(population-red);rng['methods'].shuffle(methods)
    money=[]
    for _ in range(population//2):
        amount=rng['money'].randint(20,40);money.extend((amount,60-amount))
    if population%2:money.append(30)
    rng['money'].shuffle(money)
    actors=[]
    for actor in range(population):
        actors.append(dict(id=actor,entity_id=f'npc-{actor}',inventory=bags[actor],knows_ink=knowledge[actor],
            method_id=methods[actor],money=money[actor],age_years=rng['ages'].randint(16,45),
            roots=[rng['roots'].randint(settings['root_min'],settings['root_max']) for _ in range(5)],
            preferences={key:rng['preferences'].randint(10,100) for key in ('growth','wealth','learning','autonomy','patience')}))
    stock=[population*1000//scarcity,population*100//scarcity,population//scarcity,0]
    initial=[stock[i]+sum(p['inventory'][i] for p in actors) for i in range(4)]
    result=dict(schema=SCHEMA,profile=PROFILE,population=population,seed=seed,scarcity=scarcity,settings=settings,
        at=T0,streams=streams,random_algorithm='sha256-domain-seeds/python-random-MT19937-shuffle/1',
        actors=actors,stock=stock,initial_items=initial,money_initial=population*30,
        origins=dict(assets='INITIAL_STOCK: declared finite qualified holdings/cache at T0; no replenishment',
            growth='INITIAL_HISTORY: qi.layer_01 chapter learned/control20 before T0, declared test history; no fabricated relationships',
            scope='one location/four resources; private roots and other preferences are not personal observations'))
    result['sha256']=hashlib.sha256(canonical(result).encode()).hexdigest()
    return result


def validate(descriptor):
    try:
        expected=generate(descriptor['population'],descriptor['seed'],descriptor['scarcity'],descriptor['settings'])
        if canonical(descriptor)!=canonical(expected):raise ValueError('generation descriptor binding')
    except (KeyError,TypeError) as e:raise ValueError('invalid generation descriptor') from e
    return descriptor


def quote(value):
    # C++ std::quoted escapes only slash/quote. JSON quoting would destroy newlines.
    return '"'+value.replace('\\','\\\\').replace('"','\\"')+'"'


def initialize(world,descriptor):
    validate(descriptor);count=descriptor['population']
    raw=world.dump()
    if len(raw.encode())>32*1024**2:raise ValueError('generation T0 snapshot bound')
    tokens=shlex.split(raw,comments=False,posix=True)
    expected=['SHARED','3',str(descriptor['seed']),str(descriptor['scarcity']),'0','0']
    if (tokens[:6]!=expected or len(tokens)!=30+6*count or tokens[7]!=str(count) or
        tokens[-5:]!=['0','0','0','0','END'] or any(int(v)!=0 for v in tokens[17:25])):
        raise ValueError('generation requires untouched SHARED3 T0')
    core=tokens[8].splitlines()
    if (core[0]!='CULTIVATION_SAVE 1' or core[2]!=f'{T0} 0 {descriptor["seed"]}' or
        core[3]!=f'ACTORS {count}' or any(section not in core for section in
        ('OCCUPANCY 0','COMMANDS 0','ACTIONS 0','RECEIPTS 0','EVENTS 0'))):
        raise ValueError('generation requires untouched Core T0')
    seen=set()
    for index in range(4,4+count):
        row=shlex.split(core[index],comments=False,posix=True)
        if (len(row)!=21 or row[1]!='realm.qi.layer_01' or row[3]!='INITIAL_HISTORY/shared-test-0.1/chapter-control-before-T0' or
            row[5]!='' or row[7:18]!=['1000','20','1','1','1','1','50','50','50','50','50'] or row[18:]!=['0','0','1']):
            raise ValueError('generation requires initial actor template')
        try:actor=int(row[0].removeprefix('npc-'))
        except ValueError as e:raise ValueError('generation actor ID') from e
        if not 0<=actor<count or row[0]!=f'npc-{actor}' or actor in seen:raise ValueError('generation actor binding')
        seen.add(actor);person=descriptor['actors'][actor]
        row[2]=person['method_id']
        row[3]=f'INITIAL_HISTORY/{PROFILE}/{descriptor["sha256"][:16]}/chapter-control20-before-T0'
        row[6]=str(T0-person['age_years']*YEAR)
        row[13:18]=map(str,person['roots'])
        core[index]=' '.join([*(quote(v) for v in row[:6]),*row[6:]])
    output=f'SHARED 3 {descriptor["seed"]} {descriptor["scarcity"]} 0 0 {descriptor["money_initial"]} {count}\n'
    output+=quote('\n'.join(core)+'\n')+'\n'
    output+=' '.join(map(str,descriptor['stock']+descriptor['initial_items']+[0]*8))+'\n'
    for person in descriptor['actors']:
        output+=' '.join(map(str,[person['money'],int(person['knows_ink']),*person['inventory']]))+'\n'
    output+='0\n0\n0\n0\nEND\n'
    # Fully validate in a separate native instance before publishing to the caller.
    probe=type(world)(2,1,1,dll_path=world.dll._name)
    try:
        probe.restore(output);state=probe.state()
        if (state['initial']!=descriptor['initial_items'] or state['money_initial']!=descriptor['money_initial'] or
            any((a['inventory'],a['money'],a['knows_ink'])!=(b['inventory'],b['money'],b['knows_ink'])
                for a,b in zip(state['actors'],descriptor['actors']))):raise ValueError('generation native readback')
        verified=probe.dump()
    finally:probe.close()
    world.restore(verified)
