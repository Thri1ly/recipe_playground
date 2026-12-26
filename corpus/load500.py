"""500 records in an isolated SQLite fixture. No real library path accepted."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from scripts.bench_ingest import instrument, stages, ms
from v13.catalog import Catalog
from v13.ingest import Pipeline
from v13.contract import offline
from v13.store import UserKB, Snapshot

def main():
    instrument()
    with TemporaryDirectory() as tmp:
        db=UserKB(Path(tmp))
        pipe=Pipeline(db,Catalog())
        count=len(pipe.catalog.records)
        assert count==168
        for i in range(500-count):
            draft=offline(f"仅供负载测试{i}号\n食材：鸡蛋 {i+1}个\n步骤：\n1. 煮熟。")
            _,entry,*_=pipe._prepare(draft,Snapshot(),None,None,None)
            db._append(entry,db.snapshot().revision)
        assert count+len(db.snapshot().entries)==500
        for k in range(3):
            d=offline(f"合成试稿第{k}号\n食材：土豆 {k+1}个、盐 1克\n步骤：\n1. 切丝。\n2. 翻炒至熟。")
            stages.clear()
            start=perf_counter()
            result=pipe.preview(d)
            detail={name:[len(vals),round(sum(vals),2)] for name,vals in stages.items()}
            print(json.dumps(dict(existing=500,case=k,ms=ms(start),stages=detail,
                                  checks=result['checks'])),flush=True)
        assert count+len(db.snapshot().entries)==500

if __name__=="__main__":
    main()
