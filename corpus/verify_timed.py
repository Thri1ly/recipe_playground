"""Full release verification including all 1,707 pantry entries and exact result comparison."""
from contextlib import redirect_stdout
from io import StringIO
import json
import argparse
from time import perf_counter
from . import HERE
from .verify import validate
from scripts.bench_ingest import instrument, stages, ms

if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--current", action="store_true", help="核对 114 篇增补食谱的现行营养投影")
    args = parser.parse_args()
    instrument()
    start=perf_counter()
    output=StringIO()
    try:
        with redirect_stdout(output):
            validate(current=args.current)
    finally:
        print(output.getvalue(),end="")
        print(json.dumps(dict(ms=ms(start), stages=stages)))
    old=json.loads((HERE/"revision/original-full.log").read_text(encoding="utf8").splitlines()[-1])
    assert old==json.loads(output.getvalue().splitlines()[-1])
    print("Identical classifications and checks to original full direct queries.")
