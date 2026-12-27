"""Measure the real CLI audit path, retaining no source text or local paths."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from v13.__main__ import main
from .bench_ingest import instrument, ms, stages


if __name__ == "__main__":
    instrument()
    with TemporaryDirectory() as kb:
        sys.argv = ["v13", "--kb", kb, "audit", "--validate"]
        start = perf_counter()
        result = main()
        assert not Path(kb, "notebook.sqlite3").exists()
        assert len(result["records"]) == 168 and result["baseline"]["SHACL"]
        assert result["baseline"]["consistent"] and result["baseline"]["DL"]
        assert not result["baseline"]["unsatisfiable"]
        print(json.dumps(dict(ms=ms(start), records=len(result["records"]), stages=stages,
                              extension=result["extension"], baseline=result["baseline"])))
