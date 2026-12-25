"""Black-box checks for the built binary, using only disposable synthetic data."""
import fcntl
import os
import json
import pty
import select
import struct
import subprocess as sp
import tempfile
import termios
from pathlib import Path

demo = Path("examples/demo.json").read_bytes()
def cli(*args):
    return sp.run(["./dromograph", *args], capture_output=True, timeout=10)

def refused(p, reason):
    """Errors go to stderr only, so redirected output never contains them."""
    return p.returncode == 2 and p.stdout == b"" and reason in p.stderr

with tempfile.TemporaryDirectory() as root:
    source = Path(root, "flow")
    source.write_bytes(demo)
    other = Path(root, "other")
    other.write_bytes(b"keep")
    link = Path(root, "link")
    link.symlink_to(source)
    hard = Path(root, "hard")
    os.link(source, hard)
    for dest in (source, root + "/./flow", other, link, hard):
        assert refused(cli("run", source, dest), b"Cannot publish trace")
        assert source.read_bytes() == demo and other.read_bytes() == b"keep"
        assert link.is_symlink() and hard.samefile(source)
    out = Path(root, "trace")
    writers = [sp.Popen(["./dromograph", "run", source, out], stdout=sp.DEVNULL, stderr=sp.DEVNULL) for _ in range(6)]
    assert sorted(p.wait(timeout=10) for p in writers) == [0,2,2,2,2,2]
    assert out.stat().st_mode & 0o077 == 0
    assert cli("replay", out).stdout == cli("run", source).stdout
    trace = json.loads(out.read_bytes())
    assert trace["version"] == 2
    # Saved by the last program that wrote version 1. It must replay, but not as version 2.
    old = Path("tests/v1-trace.json")
    assert b"canary #1   failure" in cli("replay", old).stdout
    assert b"version 1 trace are correlated" in cli("fates", old).stdout
    renamed = Path(root, "renamed")
    renamed.write_text(json.dumps(dict(json.loads(old.read_bytes()), version=2)))
    assert refused(cli("replay", renamed), b"does not replay")
    invalid = Path(root, "invalid")
    invalid.write_text(json.dumps(dict(json.loads(demo), workers=0)))
    binary = Path(root, "binary")
    binary.write_bytes(b"\xff")
    for args, reason in [((), b"RUN is a saved trace"), (("unknown", source), b"RUN is a saved trace"),
                         (("run", root + "/missing"), b"File or terminal I/O error"),
                         (("run", "README.md"), b"Invalid JSON"), (("run", binary), b"Invalid text encoding"),
                         (("run", invalid), b"Invalid workflow"), (("explain", invalid), b"Invalid workflow")]:
        assert refused(cli(*args), reason), args
    for stdin in (sp.DEVNULL, sp.PIPE):
        p = sp.run(["./dromograph", "tui", source], stdin=stdin, capture_output=True, timeout=10)
        assert p.returncode == 1 and p.stdout == b"" and b"tui needs a terminal" in p.stderr
    # Closing our side of the pseudo-terminal takes the terminal away from a running viewer.
    ours, theirs = pty.openpty()
    fcntl.ioctl(theirs, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
    p = sp.Popen(["./dromograph", "tui", source], stdin=theirs, stdout=theirs, stderr=sp.PIPE, start_new_session=True)
    os.close(theirs)
    try:
        drawn = b""
        while b"DROMOGRAPH" not in drawn:
            assert select.select([ours], [], [], 10)[0], "The terminal viewer did not draw"
            drawn += os.read(ours, 65536)
        os.close(ours)
        _, errors = p.communicate(timeout=10)
    finally:
        p.kill()
    assert p.returncode == 1 and b"stopped after a terminal error" in errors
    print("Errors on stderr passed")
    print("No clobber, six writers, private mode and replay passed")

def request(i, method, **params):
    return dict(jsonrpc="2.0", id=i, method=method, params=params)

def call(i, name, args):
    return request(i, "tools/call", name=name, arguments=args)

flow = json.loads(demo)
init = request(1, "initialize", protocolVersion="2025-11-25", capabilities={},
               clientInfo={"name":"smoke", "version":"1"})
ready = dict(jsonrpc="2.0", method="notifications/initialized")
def rpc(messages):
    payload = "".join((m if isinstance(m, str) else json.dumps(m)) + "\n" for m in messages)
    p = sp.run(["./dromograph","mcp"], input=payload, text=True, capture_output=True, timeout=10)
    assert p.returncode == 0, p.stderr
    replies = [json.loads(s) for s in p.stdout.splitlines()]
    assert all(r["jsonrpc"] == "2.0" for r in replies)
    return {r.get("id"):r for r in replies}

r = rpc([init, ready, request(2,"tools/list"), call(3,"simulate",flow),
         call(4,"validate",flow), call(5,"replay",trace),
         call(6,"simulate",dict(flow,path="forbidden")),
         call(7,"validate",dict(flow,tasks=flow["tasks"]*9)),
         call(8,"validate",dict(flow,tasks=[dict(flow["tasks"][0],extra=True)])),
         call(9,"replay",dict(trace,version=3)), call(10,"explain",flow),
         call(11,"forecast",flow), call(12,"replay",json.loads(Path("tests/v1-trace.json").read_bytes())), "{"])
assert r[1]["result"]["protocolVersion"] == "2025-11-25"
assert {t["name"] for t in r[2]["result"]["tools"]} == {"validate","simulate","explain","forecast","replay"}
assert r[3]["result"]["structuredContent"] == trace
for i in (4,5,12):
    assert r[i]["result"]["structuredContent"]["valid"]
for i in (6,7,8,9):
    assert r[i]["result"]["isError"]
why = r[10]["result"]["structuredContent"]
assert [(s["task"], s["attempt"], s["start"], s["end"]) for s in why["steps"]] == [
    ("fetch",1,0,2), ("test",1,2,6), ("test",2,6,10), ("ship",1,10,11)]
odds = r[11]["result"]["structuredContent"]

def draw(seed, text):
    """The version 2 draw, from the xxHash64 specification for inputs of 4 to 7 bytes."""
    top = 2**64
    p1, p2, p3, p5 = 0x9E3779B185EBCA87, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9, 0x27D4EB2F165667C5
    turn = lambda x, bits: (x << bits | x >> 64 - bits) % top
    data = text.encode()
    assert 4 <= len(data) < 8
    h = (seed + p5 + len(data)) % top
    h = (turn(h ^ int.from_bytes(data[:4], "little") * p1 % top, 23) * p2 + p3) % top
    for byte in data[4:]:
        h = turn(h ^ byte * p5 % top, 11) * p1 % top
    h = (h ^ h >> 33) * p2 % top
    h = (h ^ h >> 29) * p3 % top
    return (h ^ h >> 32) % 100

# The test job fails below 55 and has one retry. Nothing else can fail.
doomed = [s for s in range(1000) if draw(s, "test#1") < 55 and draw(s, "test#2") < 55]
assert odds["fates"] == 1000 and odds["current"]["passed"] == 1000 - len(doomed)
assert odds["failing_seeds"] == doomed[:20]
assert r[None]["error"]["code"] == -32700
meta = {"io.modelcontextprotocol/protocolVersion":"2026-07-28",
        "io.modelcontextprotocol/clientCapabilities":{}}
modern = rpc([request(1,"server/discover",_meta=meta),request(2,"tools/list",_meta=meta),
              request(3,"tools/call",_meta=meta,name="simulate",arguments=flow)])
assert modern[3]["result"]["structuredContent"] == trace
assert rpc([]) == {}
assert rpc(["x"*131073])[None]["error"]["code"] == -32600
print("MCP handshake, modern calls, invalid requests, EOF and CLI parity passed")

import xml.etree.ElementTree as ET
with tempfile.TemporaryDirectory() as root:
    def diagram_for(f):
        src = Path(root,"flow")
        src.write_text(json.dumps(f))
        out = Path(root,"trace" + str(len(list(Path(root).iterdir()))))
        assert cli("run",src,out).returncode == 0
        return cli("diagram",out)
    for case, words in [(flow,["failure","retry","success","t+11"]),
                        (dict(flow,cancel=3),["cancelled","t+3"])]:
        svg = ET.fromstring(diagram_for(case).stdout)
        assert svg.tag == "{http://www.w3.org/2000/svg}svg"
        assert all(w in "".join(svg.itertext()) for w in words)
    job = flow["tasks"][0]
    svg = diagram_for(dict(flow,tasks=[dict(job,id="<script>;"+"A"*23)]))
    assert b"<script>" not in svg.stdout and ET.fromstring(svg.stdout) is not None
    assert refused(diagram_for(dict(flow,tasks=[dict(job,id=str(i)) for i in range(25)])), b"Diagram limit")
    bad = Path(root,"bad")
    bad.write_text(json.dumps(dict(trace,events=[])))
    # Viewers and reports open a workflow file directly, and refuse a tampered trace.
    assert b"retried after test #1 failed" in cli("explain","examples/demo.json").stdout
    assert f"{100 - len(doomed) / 10:.1f}% pass".encode() in cli("fates","examples/demo.json").stdout
    for command in ("replay","diagram","explain","fates","tui","gui"):
        assert refused(cli(command,bad), b"does not replay")

workflow = Path("examples/actions.yml").read_text()
listing = json.loads(Path("examples/actions-jobs.json").read_bytes())
with tempfile.TemporaryDirectory() as root:
    def imported(text=workflow, jobs=(), **fields):
        """Import the example with some jobs changed: {name: {field: value}}."""
        changed = [dict(j, **dict(jobs).get(j["name"], {})) for j in listing["jobs"]]
        yml, runs = Path(root, "ci.yml"), Path(root, "jobs.json")
        yml.write_text(text)
        runs.write_text(json.dumps({**listing, "jobs": changed, **fields}))
        return cli("actions", yml, runs)
    def tasks(p):
        assert p.returncode == 0, p.stderr
        return {t["id"]: (sorted(t["deps"]), t["ticks"]) for t in json.loads(p.stdout)["tasks"]}

    plain = imported()
    assert plain.stderr == b""
    # Browser tests needed the skipped docs job, which passes on its own need.
    assert tasks(plain) == {
        "changes": ([], 10), "Lint": ([], 70), "build": (["changes"], 123),
        "Test on ubuntu-latest": (["changes"], 124), "Test on windows-latest": (["changes"], 300),
        "Browser tests": (["build", "changes"], 207),
        "publish / upload": (["Browser tests", "Lint", "Test on ubuntu-latest", "Test on windows-latest"], 35)}
    saved = Path(root, "flow.json")
    saved.write_bytes(plain.stdout)
    assert cli("explain", saved).stdout.startswith(b"Every task passed by t+375\n")
    aliased = workflow.replace("needs: changes", "needs: &first changes", 1).replace("needs: changes", "needs: *first")
    assert "*first" in aliased and imported(aliased).stdout == plain.stdout

    failed = imported(jobs={"Browser tests": {"conclusion": "failure"}, "publish / upload": {"name": "publish", "conclusion": "skipped"}})
    assert "publish" not in tasks(failed) and "Browser tests" in tasks(failed)
    assert b"did not succeed. They pass in the simulation, with their recorded time: Browser tests\n" in failed.stderr
    assert b"are left out: publish\n" in failed.stderr
    slow = imported(jobs={"Test on windows-latest": {"started_at": "2026-01-05T12:03:00Z"}})
    assert b"Test on windows-latest (170 s)" in slow.stderr and slow.stdout.count(b'"ticks":300') == 1
    # Equal, long and unprintable names become valid, unique task names.
    odd = "Test on \x1b[2J" + "é" * 200
    renamed = tasks(imported(jobs={"Test on windows-latest": {"name": odd}, "Test on ubuntu-latest": {"name": odd}}))
    assert len(renamed) == 7 and max(map(len, renamed)) == 100 and all(n.isascii() and n.isprintable() for n in renamed)

    for p, reason in [
        (imported(jobs={"build": {"run_attempt": 2}}), b"attempt 2 of the run"),
        (imported(jobs={"build": {"name": "compile\x1b"}}), b'matches "compile?"'),
        (imported(jobs={"build": {"conclusion": None, "completed_at": None}}), b'"build" has not finished'),
        (imported(total_count=101), b"8 of the 101 jobs"),
        (imported(workflow.replace("needs: [build, docs]", "needs: lint")), b'needs of "Browser tests" do not fit'),
        (imported(workflow.replace("needs: [build, docs]", "needs: gone")), b'needs "gone", which is not'),
        (imported(workflow + "  Lint:\n    steps: []\n"), b'More than one job'),
        (imported("jobs: ["), b"not valid YAML"), (imported("name: CI"), b"has no jobs"),
        (cli("actions", "examples/actions.yml", "examples/demo.json"), b"not a job list"),
        (cli("actions", "examples/actions.yml"), b"RUN is a saved trace")]:
        assert refused(p, reason), (reason, p.stderr)
print("GitHub Actions import, warnings and refusals passed")
print("Explanations, forecasts and trace refusal passed")
print("SVG XML, retries, cancellation, labels, limits and invalid trace passed")
