"""Only self-generated in-memory fixtures; no disk, volume or arbitrary input path."""
import argparse,hashlib,io,json,sqlite3,subprocess
from pathlib import Path
from contextlib import closing
from random import Random
from PIL import Image
from .core import scan,verify_image,PNG
ENGINE=Path(__file__).resolve().parent/'cain24'
MODES=('contiguous','split','swapped','overwritten')
PAD=b'\x00LAB-ONLY-GAP\x00'
NEURAL_SHA='f164cc3c313c01825edbb300bd6d32657405b5c4c8b35492b36f89fe2b8b9d00'
FEATURES=['first_png','second_png','first_fraction','second_fraction','lab_gap','reverse_order','strip_gap','baseline_miss']
def sha(v):return hashlib.sha256(v).hexdigest()
def digest(v):return sha(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode())
class LabSource:
    def __init__(self,data):self._bytes=data;self.size=len(data)
    def read(self,offset,length):
        if offset<0 or length<0 or offset>self.size:raise ValueError('invalid lab offset')
        return self._bytes[offset:offset+length]
def fixture(seed,mode):
    if type(seed)is not int or not 0<=seed<=100000 or mode not in MODES:raise ValueError('only generated fixtures')
    rng=Random(seed);im=Image.new('RGB',(19,17));im.putdata([(rng.randrange(256),rng.randrange(256),rng.randrange(256)) for _ in range(19*17)])
    buffer=io.BytesIO();im.save(buffer,format='PNG');original=buffer.getvalue();half=len(original)//2
    a,b=original[:half],original[half:]
    if mode=='contiguous':blocks=(a,b)
    elif mode=='split':blocks=(a+PAD,b)
    elif mode=='swapped':blocks=(b+PAD,a)
    else:
        b=bytes([b[0]^1])+b[1:];blocks=(a+PAD,b)
    return original,blocks
def verify_vendor():
    for path,sha_ in json.loads((ENGINE/'MANIFEST.json').read_text('utf-8')).items():
        if sha((ENGINE/path).read_bytes())!=sha_:raise ValueError('CAIN integrity')
    if sha(Path(__file__).with_name('receiver-neural.cjs').read_bytes())!=NEURAL_SHA:raise ValueError('adapter integrity')
def model_db(path):
    path=Path(path)
    if not path.name.endswith('.cain-fixture.sqlite') or path.is_symlink():raise ValueError('dedicated fixture profile required')
    if path.exists():
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as old:
            if old.execute("SELECT value FROM fixture_meta WHERE key='profile'").fetchone()!=('tom-synthetic-lab',):raise ValueError('foreign profile')
    c=sqlite3.connect(path,timeout=5)
    try:
        c.execute('CREATE TABLE IF NOT EXISTS fixture_meta(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        c.execute("INSERT OR IGNORE INTO fixture_meta VALUES ('profile','tom-synthetic-lab')")
        c.execute('CREATE TABLE IF NOT EXISTS observations(id TEXT PRIMARY KEY,cycle INTEGER NOT NULL,report TEXT NOT NULL)')
        c.execute('CREATE TABLE IF NOT EXISTS profiles(name TEXT PRIMARY KEY,state TEXT NOT NULL)')
        return c
    except Exception:c.close();raise
def planner(memory_path=None):
    verify_vendor()
    votes={}
    if memory_path and Path(memory_path).is_file():
        with closing(model_db(memory_path)) as db:
            row=db.execute("SELECT state FROM profiles WHERE name='graph'").fetchone()
            if row:
                for e in json.loads(row[0])['arestas']:votes[e['acao']]=votes.get(e['acao'],0)+e['acertos']-e['erros']
    actions=[dict(id=name,role=name,requires=[[0,0,0]],delta=[],assign=[[0,i]]) for i,name in enumerate(('forward','reverse'),1)]
    actions.extend(dict(id=name,role=name,requires=[[0,1,2],[1,0,0]],delta=[],assign=[[1,i]]) for i,name in enumerate(('raw','strip_lab_gap'),1))
    q=dict(version=3,goal='plan',id='lab-only',context=dict(domain='tom-synthetic-lab',initial=[0,0],limits=[2,2],target=[[0,1,2],[1,1,2]],actions=actions,horizon=2),constraints=dict(budget=60,alternatives=4))
    r=subprocess.run(['node',str(ENGINE/'bridge-r24.cjs')],input=json.dumps(dict(action='request',request=q,memory={})),encoding='utf-8',capture_output=True,timeout=10,check=True)
    r=json.loads(r.stdout)
    if not r.get('ok'):raise ValueError('CAIN refused')
    r=r['result']
    if r.get('id')!='lab-only' or r.get('version')!=3 or r.get('used',61)>60:raise ValueError('invalid plan')
    out=[]
    for a in r.get('alternatives',[]):
        p=a.get('path')
        if not isinstance(p,list) or len(p)!=2 or p[0] not in ('forward','reverse') or p[1] not in ('raw','strip_lab_gap'):raise ValueError('invalid plan')
        if p not in out:out.append(p)
    return sorted(out,key=lambda p:(-sum(votes.get(x,0) for x in p),p))
def record(db_path,entries):
    with closing(model_db(db_path)) as c,c:
        cycle=c.execute('SELECT COALESCE(MAX(cycle),-1)+1 FROM observations').fetchone()[0]
        added=0
        for entry in entries:added+=c.execute('INSERT OR IGNORE INTO observations VALUES (?,?,?)',(entry['receipt'],cycle,json.dumps(entry))).rowcount
        old=c.execute("SELECT state FROM profiles WHERE name='neural'").fetchone()
        if not added and old:
            return json.loads(old[0])['summary']
        rows=[dict(json.loads(s),cycle=i) for i,s in c.execute('SELECT cycle,report FROM observations ORDER BY cycle,id')]
        r=subprocess.run(['node',str(Path(__file__).with_name('cain_fixture_profile.cjs'))],input=json.dumps(rows),encoding='utf-8',capture_output=True,timeout=15,check=True)
        state=json.loads(r.stdout)
        if state['neural']['receiver']!='tom-synthetic-lab' or state['graph']['projeto']!='tom-synthetic-lab':raise ValueError('profile integrity')
        for name in ('neural','graph'):
            value=state[name]
            if name=='neural':value={'receiver':state[name]['receiver'],'snapshot':state[name],'summary':state['summary']}
            c.execute('INSERT INTO profiles VALUES (?,?) ON CONFLICT(name) DO UPDATE SET state=excluded.state',(name,json.dumps(value)))
        return state['summary']
def benchmark(seed=17,mode='split',memory_path=None):
    original,blocks=fixture(seed,mode);expected=sha(original);source=b''.join(blocks);before=sha(source)
    found=[];scan(LabSource(source),found.append)
    base=any(x.sha256==expected for x in found)
    result=dict(scope='self-generated in-memory synthetic fixture only',seed=seed,mode=mode,baseline_exact=base,
        baseline_candidates=len(found),source_sha=before,source_unchanged=True,expected_sha=expected,alternatives=[],engine='CAIN R24 symbolic',status='normal_recovered' if base else 'abstention')
    if base:return result
    try:
        for p in planner(memory_path):
            seq=list(blocks)
            if p[1]=='strip_lab_gap':
                # Strip only the known lab marker from self-generated blocks, not arbitrary media.
                seq=[x[:-len(PAD)] if x.endswith(PAD) else x for x in seq]
            if p[0]=='reverse':seq.reverse()
            data=b''.join(seq);observed=sha(data);decoded=verify_image(data,'PNG');success=bool(decoded and observed==expected)
            x=[int(blocks[0].startswith(PNG)),int(blocks[1].startswith(PNG)),len(blocks[0])/len(source),len(blocks[1])/len(source),int(any(b.endswith(PAD) for b in blocks)),int(p[0]=='reverse'),int(p[1]=='strip_lab_gap'),1]
            entry=dict(path=p,expected_sha=expected,observed_sha=observed,decoded=decoded,exact_verified=success,x=x,y=int(success))
            entry['receipt']=digest(dict(seed=seed,mode=mode,entry=entry))
            result['alternatives'].append(entry)
        if any(a['exact_verified'] for a in result['alternatives']):result['status']='exact_fixture_recovered'
        if memory_path and result['alternatives']:result['receiver_profile']=record(memory_path,result['alternatives'])
    except (ValueError,KeyError,TypeError,OSError,sqlite3.Error,subprocess.SubprocessError):
        result['status']='engine_unavailable';result['alternatives']=[]
    result['source_unchanged']=sha(source)==before
    return result
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seed',type=int,default=17);p.add_argument('--mode',choices=MODES,default='split')
    p.add_argument('--memory',type=Path,help='optional explicit synthetic QA profile database')
    p.add_argument('--report',type=Path,help='new report file only')
    a=p.parse_args(argv);r=benchmark(a.seed,a.mode,a.memory)
    if a.report:
        with a.report.open('x',encoding='utf-8') as f:json.dump(r,f,ensure_ascii=False)
    else:print(json.dumps(r,ensure_ascii=False))
if __name__=='__main__':main()
