import cProfile, json, os, pathlib, platform, pstats, resource, subprocess, sys, time, unittest
root=pathlib.Path(sys.argv[1]).resolve()
workload=sys.argv[2]
output=pathlib.Path(sys.argv[3])
mode=sys.argv[4] if len(sys.argv)>4 else "plain"
sys.path.insert(0,str(root / "tests/differential"))
os.chdir(root)
counts={"subprocesses":0,"opens":0,"git":{},"files":{},"source_operations":{}}
active=False
def audit(event,args):
    if not active: return
    if event=="subprocess.Popen":
        counts["subprocesses"]+=1
        command=args[1]
        if command and str(command[0]).endswith("git"):
            key=" ".join(str(x) for x in command[:4])
            counts["git"][key]=counts["git"].get(key,0)+1
    elif event=="open" and isinstance(args[0],(str,bytes)):
        counts["opens"]+=1
        path=str(args[0])
        counts["files"][path]=counts["files"].get(path,0)+1
if mode!="plain":sys.addaudithook(audit)
profile=cProfile.Profile()
started=time.perf_counter()
active=True
if mode=="profile":profile.enable()
result=None
if workload.startswith("accounting"):
    suite=unittest.defaultTestLoader.loadTestsFromName("test_qualification" if workload=="accounting" else "test_qualification.ObservationContractTests.test_unchanged_contract_accepts_applicable_fresh_evidence")
    result=unittest.TextTestRunner(verbosity=0).run(suite)
elif workload in {"structural", "full"}:
    import qualification as q, qualification_evidence as e
    cases,metadata=(e.load_catalog() if workload=="structural" else e.load_cases("HEAD"))
    result=q.evaluate(q.read_json(q.ASSOCIATIONS),cases,e.CONFIGURATIONS,q.read_json(q.BASELINE))
if mode=="profile":profile.disable()
active=False
elapsed=time.perf_counter()-started
payload={"workload":workload,"instrumentation":mode,"duration_seconds":elapsed,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"child_peak_rss_kib":resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,"counts":counts,"host":{"platform":platform.platform(),"python":sys.version,"cpu_count":os.cpu_count()},"source_revision":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),"working_changes":subprocess.check_output(["git","status","--short"],text=True)}
if workload.startswith("accounting"):payload.update(tests=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped))
else:payload.update(report_bytes=len(json.dumps(result).encode()),statuses={row["id"]:row["status"] for row in result["forms"]})
output.write_text(json.dumps(payload,indent=2)+"\n")
if mode=="profile":
    profile.dump_stats(str(output)+".prof")
    with open(str(output)+".profile.txt","w") as stream:pstats.Stats(profile,stream=stream).sort_stats("cumulative").print_stats(45)
print(json.dumps({key:payload[key] for key in ("workload","duration_seconds","peak_rss_kib","child_peak_rss_kib")},sort_keys=True))
