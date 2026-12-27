"""Offline entry. The legacy negative DL fixture writes logs, so run it in a private copy."""
import os,sys,subprocess,shutil,tempfile,zipfile,re,datetime
from score import ROOT,sha,write,LOCK
from pathlib import Path
import owlready2
os.chdir(ROOT)
out=ROOT/'v12/out'
out.mkdir(exist_ok=True)
os.environ.update(PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',PILOT='0')
os.environ['PATH']=str(ROOT/'.tools')+os.pathsep+os.environ['PATH']
if not __debug__:raise RuntimeError('Run without -O')
jar=Path(owlready2.__file__).parent/'hermit/HermiT.jar'
with zipfile.ZipFile(jar) as z:
    version=re.search('Implementation-Version: (.*)',z.read('META-INF/MANIFEST.MF').decode())[1].strip()
log=dict(time=datetime.datetime.now().astimezone().isoformat(),hermit=version,hermitJar=sha(jar),steps=[])
def run(args,cwd=ROOT,test=None):
    result=subprocess.run([sys.executable,'-B',*args.split()],cwd=cwd,capture_output=True)
    text=result.stdout.decode('utf8','replace')
    step=dict(command='python -B '+args,exit=result.returncode,isolated=cwd!=ROOT)
    log['steps'].append(step)
    write(out/'execution.json',log)
    if result.returncode:
        print(text,result.stderr.decode('utf8','replace'))
        raise SystemExit(result.returncode)
    if test:
        passed=[l.split(' PASSED')[0] for l in text.splitlines() if ' PASSED' in l and '::' in l]
        assert passed and (test!='legacy' or len(passed)==65) and not re.search(r'\d+ (?:skipped|failed|xfailed|errors?)',text)
        (out/(test+'.txt')).write_text('\n'.join(passed)+'\n','utf8',newline='\n')
        step['passed']=len(passed)
    print(args,'OK',flush=True)
    write(out/'execution.json',log)
def legacy():
    with tempfile.TemporaryDirectory() as d:
        cwd=Path(d)
        for line in (ROOT/'SHA256SUMS').read_text('utf8').splitlines():
            path=line.split('  ',1)[1]
            (cwd/path).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(ROOT/path,cwd/path)
        run('-m pytest -p no:cacheprovider -v tests/test_ontology.py',cwd,'legacy')
def main():
    run('verify_snapshot.py')
    run('v12/extract.py check')
    legacy()
    run('v12/run.py')
    run('v12/summary.py')
    run('v12/phase_a.py')
    run('v12/phase_b.py')
    run('-m pytest -p no:cacheprovider -v v12/test_release.py',test='new')
    run('verify_snapshot.py')
    run('v12/report.py')
if __name__=='__main__':main()
