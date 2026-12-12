"""Real Make, CMake and CTest registration transport. No guest is run."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from stages import MAIN, REGEX, ROOT, current

sys.path[:0] = [str(MAIN/"tools"), str(MAIN/"tests/integration")]
import native_oracles
from process_evidence_fixtures import configured

PROBE = """
package ctestadmission
import ("os";"testing";"encoding/json/v2")
func TestRegistration(t *testing.T){
    var s Selection
    b,err:=os.ReadFile("../../ctest-junit/selections.json")
    if err!=nil || json.Unmarshal(b,&s)!=nil{t.Fatal("selection")}
    raw,err:=os.ReadFile(os.Getenv("CAPTURE"))
    if err!=nil{t.Fatal(err)}
    _,err=s.ValidateConfigured(raw,os.Getenv("ROLE"),os.Getenv("PRODUCTS"))
    if (err==nil)!=(os.Getenv("VALID")=="yes"){t.Fatalf("registration: %v",err)}
}
"""


def registration(work, preset):
    config = "Release" if preset=="release" else "Debug"
    path = work/("build π "+preset)
    path.mkdir()
    products = path/"products"
    (products/"tests").mkdir(parents=True)
    lines = ["cmake_minimum_required(VERSION 3.20)", "project(registration NONE)", "enable_testing()"]

    def quote(arg):
        arg = str(arg).replace("/build/", str(products)+"/")
        return "[=["+arg+"]=]"

    for name in native_oracles.NATIVE_TESTS:
        row = configured(name, preset)
        args = row.get("command", ["unused"])
        args[0] = sys.executable
        lines.append("add_test(NAME "+name+" COMMAND "+" ".join(map(quote, args))+")")
        for prop in row.get("properties", []):
            v = prop["value"]
            value = ";".join(v) if isinstance(v,list) else v
            lines.append(f"set_tests_properties({name} PROPERTIES {prop['name']} {quote(value)})")
    (path/"CMakeLists.txt").write_text("\n".join(lines)+"\n")
    subprocess.run(["cmake", "-S", ".", "-B", "out", "-DCMAKE_BUILD_TYPE="+config], cwd=path,
                   check=True, stdout=subprocess.DEVNULL)
    (path/"Makefile").write_bytes((MAIN/"Makefile").read_bytes())
    (path/"cmake").mkdir()
    (path/"cmake/workflow.py").write_text(
        "import os,shlex,subprocess,sys,json\n"
        "args=shlex.split(os.environ['CTEST_ARGS'])\n"
        "print(json.dumps(args),file=sys.stderr)\n"
        "subprocess.run(['ctest','--test-dir','out','-C',os.environ['CONFIG'],"
        "*(args[args.index('-R'):] if '-R' in args else []),'--show-only=json-v1'],check=True)\n")
    expected = ["--test-output-size-passed","1048576","--test-output-size-failed","1048576",
                "--output-junit",str(products/"required-tests.xml")]
    transport = " ".join(expected[:5])+' "'+expected[5]+'"'
    if preset=="release":
        expected += ["-R",REGEX]
        transport += ' -R "'+REGEX+'$"'
    elif preset=="sanitize":
        expected += ["--timeout","900"]
        transport += " --timeout 900"
    result = subprocess.run(["make", "test", "PRESET="+preset, "BUILD_TESTING=ON", "CTEST_ARGS="+transport],
                            cwd=path, env=os.environ|{"CONFIG":config}, capture_output=True, check=True)
    assert json.loads(result.stderr)==expected
    original = result.stdout
    native_oracles.preflight(products,preset,original)
    capture = products/"inventory.json"
    assert capture.read_bytes()==original
    rows = json.loads(original)["tests"]
    assert len(rows)==(7 if preset=="release" else 89)
    probe, overlay = path/"probe.go",path/"overlay.json"
    probe.write_text(PROBE)
    overlay.write_text(json.dumps({"Replace":{str(ROOT/"tools/internal/ctestadmission/registration_test.go"):str(probe)}}))
    for label in ("original", "missing", "incompatible"):
        values = json.loads(original)
        if label=="missing":
            values["tests"].pop()
        if label=="incompatible":
            next(t for t in values["tests"] if t["name"]=="guest_process")["command"][4]+="-other"
        source = capture if label=="original" else path/(label+".json")
        if source!=capture:
            source.write_text(json.dumps(values))
            try:
                native_oracles.configured_commands(values["tests"],preset)
            except ValueError:
                pass
            else:
                raise AssertionError("incumbent missed "+label)
        subprocess.run(["go","test","-mod=vendor","-buildvcs=false","-count=1","-overlay",overlay,
                        "-run","^TestRegistration$","./internal/ctestadmission"],cwd=ROOT/"tools",
                       env=os.environ|dict(CAPTURE=str(source),ROLE=preset,PRODUCTS=str(products),
                                           VALID="yes" if label=="original" else "no"),check=True,stdout=sys.stderr)
    assert original==capture.read_bytes()
    return dict(registered=len(rows),original_sha256=current.digest(original),argv=expected,
                rejected=["missing","incompatible"])


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as name:
        print(json.dumps({p:registration(Path(name).resolve(),p) for p in ("dev","sanitize","release")},indent=1))
