"""Freeze exact rejected-token anchors, including upstream NameProfiles examples."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.parsers.expat as expat
from xml.etree import ElementTree as ET

from lab import current, save

# Each pair splits at the reviewed token boundary.
CASES = [
    ("", "", "malformed_xml"),
    ("<r>", "", "malformed_xml"),
    ("<r>", "&#xD800;</r>", "malformed_xml"),
    ("<r>", "&#1114112;</r>", "malformed_xml"),
    ("<r>", "<a x='&#55296;'/>", "malformed_xml"),
    ("<r>", "a&amp;bad&b;</r>", "malformed_xml"),
    ("<r>", "<a x='' x=''/>", "malformed_xml"),
    ("<r>", "<a xmlns:p='u' xmlns:q='u' p:x='' q:x=''/>", "malformed_xml"),
    ("<r>", "<a xmlns:p='u' xmlns:p='v'/>", "malformed_xml"),
    ("<r>", "<x:a/>", "malformed_xml"),
    ("<r>", "<a xmlns='}'/>", "malformed_xml"),
    ("<r>", "<a xmlns:xml='u'/>", "malformed_xml"),
    ("<r>", "<?a:b?>", "malformed_xml"),
    ("<r>", "<!--x--->", "malformed_xml"),
    ("<r>", "<![CDATA[", "malformed_xml"),
    ("<r>", "<a x='1'y='2'/>", "malformed_xml"),
    ("<r>", "</R>", "malformed_xml"),
    ("<r><testcase/></r>", "<extra/>", "malformed_xml"),
    ("<r><testcase/></r>", "  trailing", "malformed_xml"),
    ("<r><testcase/></r>", "<", "malformed_xml"),
    ("<?xml version='1.0'?>", "<!DOCTYPE doc><doc/>", "unsupported_dtd"),
    ("<!--π-->", "<!DOCTYPE a SYSTEM 'urn:none'><a/>", "unsupported_dtd"),
    ("", "<?xml version='1.1' encoding='ASCII'?><r/>", "unsupported_version"),
    ("", "<?xml version='1.0' encoding='ASCII'?><r/>", "unsupported_encoding"),
    ("", "<?xml encoding='UTF-8'?><r/>", "malformed_xml"),
    ("", "<?xml version='1.0' encoding='UTF-8' standalone='true'?><r/>", "malformed_xml"),
    ("", "<r><!--<!DOCTYPE x>--><![CDATA[<!DOCTYPE y>]]></r>", "ok"),
    ("", "<r xmlns:a='u'><a:r xmlns:a='v'/><a:r/></r>", "ok"),
    ("", "<r><testcase a='x\t\r\ny&#13;'/></r>", "ok"),
]
for name in ("Ĳ", "ŀ", "⁰", "𐀀", "é", "한", "à"):
    for form in ("<{0}/>", "<r {0}='v'/>", "<?{0}?><r/>"):
        CASES.append(("", form.format(name), "malformed_xml" if name in ("Ĳ", "ŀ", "⁰", "𐀀") else "ok"))


def result(binary, path):
    p = subprocess.run([binary, path], capture_output=True, timeout=5)
    if p.returncode == 0:
        current.same(p.stderr, b"")
        return ["ok", None]
    current.same((p.returncode, p.stdout), (4, b""))
    item = json.loads(p.stderr)
    current.same((item["kind"], item["path"]), ("xml", str(path)))
    return [item["code"], item["byte_offset"]]


def check(path, old, new):
    rows = []
    for prefix, tail, code in CASES:
        for bom in ("", "\ufeff"):
            path.write_bytes((bom + prefix + tail).encode())
            try:
                ET.parse(path)
                accepted = True
            except ET.ParseError:
                accepted = False
            before, after = result(old, path), result(new, path)
            rows.append(dict(xml=bom + prefix + tail, extended=before, r2=after, elementtree=accepted))
            current.same(after, [code, None if code == "ok" else len((bom + prefix).encode())])
            current.same(before, after)
    save("diagnostics", dict(expat=expat.EXPAT_VERSION, checks=rows))
    print(len(rows), "checks,", sum(r["extended"] != r["r2"] for r in rows), "name profile differences")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp) / "report.xml", *sys.argv[1:])
