"""Reconstruct the title / time-window screening inventory; paths only outside samples."""
from pathlib import Path
import re,sys,subprocess
from score import LOCK,read,write
def scan(up):
    m=read(LOCK/'sample.json')
    commit=m['commit']
    paths=subprocess.check_output(['git','-C',up,'ls-tree','-r','--name-only','-z',commit,'dishes']).decode('utf8').split('\0')
    items=[p for p in paths if p.endswith('.md')]
    assert len(items)==m['scanned']
    chosen={r['source_path']:r['id'] for r in m['records']}
    result=[]
    # Use a read-only batch process with the locked Git objects.
    with subprocess.Popen(['git','-C',up,'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as p:
        for path in items:
            p.stdin.write((commit+':'+path+'\n').encode());p.stdin.flush()
            oid,kind,n=p.stdout.readline().decode().split()
            text=p.stdout.read(int(n)).decode('utf-8-sig');assert p.stdout.read(1)==b'\n'
            intro=text.split('预估烹饪难度')[0]
            matches=re.findall(r'.{0,12}(?<!\d)(?:[1-9]|1\d|20|[一二三四五六七八九十]{1,3})\s*分钟.{0,5}',intro)
            result.append(dict(path=path,object=oid,selected=chosen.get(path),shortTimeMentions=matches))
        p.stdin.close()
    assert p.returncode==0
    write(Path(sys.argv[2]),result)
if __name__=='__main__':scan(Path(sys.argv[1]))
