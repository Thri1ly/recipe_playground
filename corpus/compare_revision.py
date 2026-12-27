"""Reconcile API outputs and recompute the evidence summary from raw runs."""
from . import HERE
from .collect import export
import json

FOLDER=HERE/"revision"


def read(name):
    return [json.loads(line) for line in (FOLDER/(name+".log")).read_text(encoding="utf8").splitlines()]


def main():
    rows=[]
    reference=None
    for name in ("baseline","p0bench","p0second","first","optbench","tuned","rev2","final-http"):
        outcomes=[]
        for d in read(name):
            if d.get("status"):
                outcomes.append((d["case"],d["api"],d["status"],d["response"],d.get("persisted")))
            if not d.get("checks") and d["api"]!="ready":
                continue
            stages=d["stages"]
            def duration(k):
                return round(sum(stages.get(k,[])),3) or ""
            rows.append(dict(测次=name,场景=d["case"],接口=d["api"],总毫秒=d["ms"],
                             装载=duration("Catalog.staging_overlay"),形状=duration("checks.shacl"),
                             回读=duration("exact_roundtrip"),轮廓=duration("robot_jvm"),
                             全图一致性=duration("classify_jvm"),扩展一致性=duration("extension_jvm"),
                             写入=duration("UserKB._write"),三元组=d.get("checks",{}).get("triples","")))
        if name=="baseline":
            continue
        if reference is None:
            reference=outcomes
        assert len(outcomes)==len(reference) and len(outcomes)>=17
        print(name,"requests",len(outcomes),"response diffs",[(a[0],a[1]) for a,b in
              zip(outcomes,reference) if a!=b])
        assert outcomes==reference
    export("revision/performance.csv",rows)
    assert read("multi")[0]["outcome"]==read("offpositive")[0]["outcome"]
    print("FAST=0/1 edit, persistence, risk and references agree.")
    for name in ("matrix","final-matrix"):
        samples=read(name)
        cases={r['case'] for r in samples}
        assert len(cases)==8 and {(r["fast"],r["case"]) for r in samples}=={
            (mode,k) for mode in "01" for k in cases}
        assert all(r["outcome"]["unchanged"] and r["outcome"]["rejected"] for r in samples)
        print(name,len(samples),"rejected and unchanged",round(sum(r['ms'] for r in samples)/1000,3),"seconds in cases")


if __name__=="__main__":
    main()
