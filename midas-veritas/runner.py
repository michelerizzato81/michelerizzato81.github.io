#!/usr/bin/env python3
"""MIDAS VERITAS v0.1.0: reproduce an exact, pinned synthetic benchmark.
Python 3.12+ and Git. Network access only for optional public source retrieval.
The Python socket guard is a test control, not a security sandbox.
"""
import argparse, datetime, hashlib, io, json, os, pathlib, re, subprocess, sys, tarfile, tempfile
import suite

ROOT=pathlib.Path(__file__).resolve().parent
VERSION="0.1.0"
GUARD=r"""
import socket, ipaddress
_real_connect=socket.socket.connect
_real_connect_ex=socket.socket.connect_ex
_real_resolve=socket.getaddrinfo
_real_create=socket.create_connection
def check(host):
    if host in ("localhost",None):return
    if isinstance(host,bytes):host=host.decode("ascii")
    try:
        if ipaddress.ip_address(host.split("%")[0]).is_loopback:return
    except (ValueError,AttributeError):pass
    raise RuntimeError("External networking blocked during test")
def connect(sock,addr):
    if sock.family in (socket.AF_INET,socket.AF_INET6):check(addr[0])
    return _real_connect(sock,addr)
def connect_ex(sock,addr):
    if sock.family in (socket.AF_INET,socket.AF_INET6):check(addr[0])
    return _real_connect_ex(sock,addr)
def resolve(host,*a,**k):
    check(host)
    return _real_resolve(host,*a,**k)
def create(addr,*a,**k):
    check(addr[0])
    return _real_create(addr,*a,**k)
socket.socket.connect=connect
socket.socket.connect_ex=connect_ex
socket.getaddrinfo=resolve
socket.create_connection=create
"""
def run(args,cwd,env,timeout=60):
    return subprocess.run(args,cwd=cwd,env=env,capture_output=True,timeout=timeout,check=True)
def source_archive(repo,sha,src_root,base,env):
    if src_root is None:
        src=base/("source-"+repo);src.mkdir()
        run(["git","init","-q"],src,env)
        run(["git","-c","credential.helper=","fetch","--depth=1","--no-tags","https://github.com/michelerizzato81/"+repo+".git",sha],src,env,120)
        actual=run(["git","rev-parse","FETCH_HEAD"],src,env).stdout.decode().strip()
    else:
        src=src_root/repo
        actual=run(["git","rev-parse",sha+"^{commit}"],src,env).stdout.decode().strip()
    if actual!=sha:raise RuntimeError("Pinned source mismatch: "+repo)
    return run(["git","archive",sha],src,env).stdout
def execute(project,dest,env):
    p=run([sys.executable,str(ROOT/"suite.py"),"--child",project],dest/suite.PINS[project][2],env)
    r=json.loads(p.stdout);r.update(passed_groups=sum(x["pass"] for x in r["cases"]),total_groups=len(r["cases"]),passed_samples=sum(x["passed_samples"] for x in r["cases"]),total_samples=sum(x["samples"] for x in r["cases"]))
    return r
def regression(project,dest,env):
    p=subprocess.run([sys.executable,"-m","unittest","discover","-v"],cwd=dest/suite.PINS[project][2],env=env,capture_output=True,timeout=60,text=True)
    m=re.search(r"Ran (\d+) tests?",p.stderr)
    return {"exit_code":p.returncode,"tests":int(m.group(1)) if m else None,"passed":p.returncode==0 and m is not None}
def main():
    a=argparse.ArgumentParser(description=__doc__)
    mode=a.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fetch",action="store_true",help="Fetch the five exact public source commits, without credentials")
    mode.add_argument("--sources",type=pathlib.Path,help="Existing directory of five local Git repositories; no fetch")
    a.add_argument("--output",type=pathlib.Path,required=True,help="New JSON report path")
    args=a.parse_args()
    if sys.version_info<(3,12):a.error("Python 3.12+ required")
    if args.output.exists():a.error("Output already exists")
    src_root=args.sources.resolve() if args.sources else None
    report={"version":VERSION,"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"seed":suite.SEED,"scope":"Pinned code; synthetic evidence only. Exact original and patched archives. No live RPC, API calls or wallet actions. Network guard on test processes is not an OS sandbox.","projects":[]}
    with tempfile.TemporaryDirectory(prefix="midas-veritas-") as tmp:
        base=pathlib.Path(tmp);home=base/"home";home.mkdir();guard=base/"guard";guard.mkdir();(guard/"sitecustomize.py").write_text(GUARD)
        env={"PATH":os.defpath+os.pathsep+"/usr/local/bin","HOME":str(home),"PYTHONPATH":str(guard),"PYTHONDONTWRITEBYTECODE":"1","LANG":"C.UTF-8","GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":os.devnull,"GIT_TERMINAL_PROMPT":"0","GIT_CONFIG_COUNT":"1","GIT_CONFIG_KEY_0":"credential.helper","GIT_CONFIG_VALUE_0":""}
        for project,(repo,sha,cwd) in suite.PINS.items():
            dest=base/project;dest.mkdir();archive=source_archive(repo,sha,src_root,base,env)
            with tarfile.open(fileobj=io.BytesIO(archive)) as tar:tar.extractall(dest,filter="data")
            before=execute(project,dest,env)
            patch=ROOT/"patches"/("review-"+project+".patch")
            if patch.exists():
                run(["git","apply","--check",str(patch)],dest,env)
                run(["git","apply",str(patch)],dest,env)
            after=execute(project,dest,env);reg=regression(project,dest,env)
            report["projects"].append({"project":project,"repo":repo,"commit":sha,"patch_sha256":hashlib.sha256(patch.read_bytes()).hexdigest() if patch.exists() else None,"before":before,"after":after,"regression":reg})
            print(project,before["passed_samples"],"/",before["total_samples"],"->",after["passed_samples"],"/",after["total_samples"],"; regression",reg["tests"],reg["passed"],flush=True)
    for stage in ("before","after"):
        report[stage]={key:sum(p[stage][key] for p in report["projects"]) for key in ("passed_groups","total_groups","passed_samples","total_samples")}
    report["regression"]={"tests":sum(p["regression"]["tests"] or 0 for p in report["projects"]),"all_projects_pass":all(p["regression"]["passed"] for p in report["projects"])}
    expected=json.loads((ROOT/"evidence"/"PATCH_REVIEW_REPORT.json").read_text())
    report["matches_recorded_counts"]=all(report[k]==expected[k] for k in ("before","after","regression"))
    report["matches_recorded_case_outcomes"]=all(
        [[(x["case"],x["samples"],x["passed_samples"],x["errors"]) for x in p[s]["cases"]] for p in report["projects"]]
        == [[(x["case"],x["samples"],x["passed_samples"],x["errors"]) for x in p[s]["cases"]] for p in expected["projects"]] for s in ("before","after"))
    with args.output.open("x") as f:json.dump(report,f,indent=2);f.write("\n")
    print("RESULT",json.dumps({k:report[k] for k in ("before","after","regression","matches_recorded_counts","matches_recorded_case_outcomes")}),flush=True)
    return 0 if report["matches_recorded_counts"] and report["matches_recorded_case_outcomes"] and report["regression"]["all_projects_pass"] else 2
if __name__=="__main__":raise SystemExit(main())
