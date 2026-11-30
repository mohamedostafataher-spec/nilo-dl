#!/usr/bin/env python3
"""Usage: publish.py <build_run_id> "<version>" "<changelog line>" [more lines]
Downloads APKs of a GREEN Build APK run, writes version.json with build = the run's run_number (read from the API),
refuses if build <= previous release, pushes, then verifies the live page serves the new build and APK sizes."""
import sys,os,json,subprocess,urllib.request,zipfile,io,time,datetime
T=open('/tmp/gt').read().strip(); R='mohamedostafataher-spec/nilo-app'
class NoRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None
def api(u,raw=False):
    rq=urllib.request.Request(u,headers={'Authorization':'Bearer '+T})
    try: d=urllib.request.build_opener(NoRedir).open(rq,timeout=120).read()
    except urllib.error.HTTPError as e:
        if e.code in (301,302,303,307) and raw: d=urllib.request.urlopen(e.headers['Location'],timeout=300).read()
        else: raise
    return d if raw else json.loads(d)
rid,ver,*log=sys.argv[1:]
run=api(f'https://api.github.com/repos/{R}/actions/runs/{rid}')
assert run['name']=='Build APK' and run['conclusion']=='success','run not green'
build=run['run_number']; prev=json.load(open('version.json'))['build']
assert build>prev,f'build {build} not greater than previous {prev}'
for art in api(f'https://api.github.com/repos/{R}/actions/runs/{rid}/artifacts')['artifacts']:
    out={'nilo-apk-arm64':'Nilo.apk','nilo-apk':'Nilo-universal.apk'}.get(art['name'])
    if out:
        z=zipfile.ZipFile(io.BytesIO(api(art['archive_download_url'],True)))
        open(out,'wb').write(z.read(z.namelist()[0]))
j=json.load(open('version.json'))
j.update(version=ver,date=datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'),arm64_bytes=os.path.getsize('Nilo.apk'),universal_bytes=os.path.getsize('Nilo-universal.apk'),commit=run['head_sha'][:7],build=build,ci_run=build,changelog=log)
h=[x for x in j.get('history',[]) if x['build']!=build]; h.insert(0,{'build':build,'date':j['date'][:10],'notes':list(log)}); j['history']=h[:30]
json.dump(j,open('version.json','w'))
R="https://x-access-token:%s@github.com/mohamedostafataher-spec/nilo-dl.git"%T
subprocess.check_call('git add -A && git commit -qm "release %s build=%d" && git pull -q --rebase "%s" main && git push -q "%s" HEAD:main'%(ver,build,R,R),shell=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
base='https://mohamedostafataher-spec.github.io/nilo-dl/'
for i in range(20):
    try:
        s=json.load(urllib.request.urlopen(base+'version.json?x=%d'%time.time(),timeout=20))
        if s['build']==build: break
    except Exception: pass
    time.sleep(15)
else: sys.exit('FAIL: Pages does not serve the new build')
for f,n in (('Nilo.apk',j['arm64_bytes']),('Nilo-universal.apk',j['universal_bytes'])):
    h=urllib.request.urlopen(urllib.request.Request(base+f,method='HEAD'),timeout=30)
    assert h.status==200 and int(h.headers['content-length'])==n,f'{f} not served correctly'
print('OK published',ver,'build',build)
