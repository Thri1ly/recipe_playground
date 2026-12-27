"""Recompute the review fingerprints. Does not promote new versions."""
import pantry
from rdflib import Graph
from rdflib.compare import to_canonical_graph
from rdflib.plugins.serializers.nt import _nt_row
from v13.catalog import Catalog, ROOT, digest
from v13.extension_guard import PIN, directory


def main():
    c=Catalog()
    static=c.base+c.staging_overlay(Graph())+Graph().parse(ROOT/"v13/personal.ttl")
    checksum=digest("".join(sorted(map(_nt_row,to_canonical_graph(static)))))
    print("S",len(static),checksum)
    assert len(static)==58403 and checksum==PIN
    rows=frozenset(pantry.graph())
    print("directory",len(rows),digest("".join(sorted(map(_nt_row,rows)))))
    assert rows and rows==directory()


if __name__=="__main__":
    main()
