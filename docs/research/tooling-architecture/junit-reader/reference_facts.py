"""Project ElementTree facts for test comparisons and timing."""

import json

MARKERS = ("failure", "skipped", "error")
STREAMS = {"system-out": "system_out", "system-err": "system_err"}


def document(cases):
    return {"schema_version": 1, "cases": cases}


def elementtree_facts(tree):
    return document([
        {
            "attributes": item.attrib,
            **{name: item.find(name) is not None for name in MARKERS},
            **{key: item.findtext(name) for name, key in STREAMS.items()},
        }
        for item in tree.findall(".//testcase")
    ])


def serialize(facts):
    return (json.dumps(facts, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


if __name__ == "__main__":
    import argparse
    import sys
    from xml.etree import ElementTree

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report")
    args = parser.parse_args()
    sys.stdout.buffer.write(serialize(elementtree_facts(ElementTree.parse(args.report))))
