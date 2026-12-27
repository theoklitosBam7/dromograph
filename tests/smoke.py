"""Black-box checks for the built binary, using only disposable synthetic data."""
import fcntl
import os
import json
import pty
import re
import select
import struct
import subprocess as sp
import sys
import tempfile
import termios
from pathlib import Path

# Seconds before a command counts as stuck. A small CI runner needs more than 10 for the largest request.
PATIENCE = 60
demo = Path("examples/demo.json").read_bytes()
def cli(*args):
    return sp.run(["./dromograph", *args], capture_output=True, timeout=PATIENCE)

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
    assert sorted(p.wait(timeout=PATIENCE) for p in writers) == [0,2,2,2,2,2]
    assert out.stat().st_mode & 0o077 == 0
    assert cli("replay", out).stdout == cli("run", source).stdout
    trace = json.loads(out.read_bytes())
    assert trace["version"] == 3
    # Saved by the last program that wrote version 1. It must replay, but not as version 2.
    old = Path("tests/v1-trace.json")
    assert b"canary #1   failure" in cli("replay", old).stdout
    assert b"version 1 trace are correlated" in cli("tries", old).stdout
    # Saved by the last program that wrote version 2.
    second = Path("tests/v2-trace.json")
    assert b"unit-tests #3   failure" in cli("replay", second).stdout
    renamed = Path(root, "renamed")
    renamed.write_text(json.dumps(dict(json.loads(old.read_bytes()), version=2)))
    assert refused(cli("replay", renamed), b"does not replay")
    invalid = Path(root, "invalid")
    invalid.write_text(json.dumps(dict(json.loads(demo), workers=0)))
    binary = Path(root, "binary")
    binary.write_bytes(b"\xff")
    for args, reason in [((), b"RUN is a flow file or a saved trace"), ((source,), b"dromograph explain " + str(source).encode()),
                         (("explain", "examples/actions-jobs.json"), b"dromograph actions WORKFLOW examples/actions-jobs.json"),
                         (("gui", "examples/actions.yml"), b"dromograph actions examples/actions.yml JOBS"), (("unknown", source), b"RUN is a flow file or a saved trace"),
                         (("run", root + "/missing"), b"/missing. Check that the file exists"),
                         (("run", "README.md"), b"README.md is not a flow file or a saved trace. Line 1"), (("run", binary), b"is not a text file"),
                         (("run", invalid), b"Invalid workflow"), (("explain", invalid), b"Invalid workflow")]:
        assert refused(cli(*args), reason), args
    helped = cli("--help")
    assert helped.returncode == 0 and b"dromograph gui example" in helped.stdout and helped.stderr == b""
    package = Path("package.blood").read_text()
    assert cli("--version").stdout.decode() == "dromograph " + package.split('version: "')[1].split('"')[0] + "\n"
    # The built-in example is the import of the example files, and every report accepts it.
    example = cli("example")
    assert example.stdout == cli("actions", "examples/actions.yml", "examples/actions-jobs.json", "examples/actions-history.json").stdout
    assert cli("explain", "example").stdout.decode() in Path("README.md").read_text()
    assert all(cli(command, "example").returncode == 0 for command in ("run", "improve", "tries", "diagram"))
    assert b'dromograph github "CI"' in cli("help", "github").stdout
    # An installed program needs nothing from the repository.
    bin_dir = Path(root, "my bin")
    # CDPATH must not send the relative directory elsewhere, and umask must not open the program to others.
    Path(root, "decoy", "my bin").mkdir(parents=True)
    install = lambda: sp.run([Path("install.sh").absolute(), "my bin"], cwd=root, env=dict(os.environ, CDPATH=root + "/decoy"),
                             umask=0, capture_output=True, timeout=300)
    assert install().returncode == 0 and install().returncode == 0
    assert [entry.name for entry in bin_dir.iterdir()] == ["dromograph"]
    assert (bin_dir / "dromograph").stat().st_mode & 0o777 == 0o755
    empty = Path(root, "empty")
    empty.mkdir()
    p = sp.run([bin_dir / "dromograph", "explain", "example"], cwd=empty, env={}, capture_output=True, timeout=PATIENCE)
    assert p.returncode == 0 and p.stdout == cli("explain", "example").stdout and p.stderr == b""
    (bin_dir / "dromograph").write_bytes(b"other program")
    p = install()
    assert p.returncode == 1 and b"is not Dromograph" in p.stderr and (bin_dir / "dromograph").read_bytes() == b"other program"
    print("Installer, built-in example and printed commands passed")
    # A stand-in for gh records each request and answers from the example files.
    fake = Path(root, "fake")
    fake.mkdir()
    asked = Path(root, "asked")
    Path(fake, "gh").write_text(f'''#!{sys.executable}
import json, os, sys
from datetime import date, timedelta
from pathlib import Path
a = sys.argv[1:]
with open({str(asked)!r}, "a") as log: log.write(json.dumps(a) + "\\n")
if os.environ.get("BROKEN"): sys.exit("HTTP 401: Bad\\x1b[31m credentials")
files = Path({str(Path("examples").absolute())!r})
runs = [{{"databaseId": run, "attempt": attempt, "createdAt": day + "T09:00:00Z"}} for run, attempt, day in ((1003, 2, "2026-01-07"), (1001, 1, "2026-01-05"), (1002, 2, "2026-01-06"))]
if a[0] == "workflow" and os.environ.get("NONE"): sys.exit()
elif a[0] == "workflow":
    print(json.dumps([{{"name": "CI", "path": ".github/workflows/my ci.yml"}}, {{"name": "Bot", "path": "dynamic/bot"}}]))
elif "--created" in a and "MANY" in os.environ:
    # A busy project: a number of runs for each day from 1 January. The ID holds the day and the place in it.
    counts, limit = json.loads(os.environ["MANY"]), int(a[a.index("--limit") + 1])
    first, last = a[-1].split("..") if ".." in a[-1] else ("", "9") if a[-1] == "" else (a[-1][2:], "9") if a[-1][0] == ">" else ("", a[-1][1:])
    many = [{{"databaseId": 10000 * (d + 1) + k, "attempt": 1, "createdAt": str(date(2026, 1, 1) + timedelta(d)) + "T09:00:00Z"}} for d in range(len(counts)) for k in range(counts[d])]
    print(json.dumps([one for one in reversed(many) if first <= one["createdAt"][:10] and (one["createdAt"][:10] <= last if ".." in a[-1] else one["createdAt"][:10] < last)][:limit]))
elif "/jobs" in a[3] and int(a[3].split("/")[5]) >= 10000:
    run = int(a[3].split("/")[5])
    job = json.loads((files / "actions-history.json").read_text())["jobs"][0]
    job = {{k: v.replace("2026-01-06", str(date(2026, 1, 1) + timedelta(run // 10000 - 1))) if isinstance(v, str) else v for k, v in job.items()}}
    print(json.dumps(dict(total_count=1, jobs=[dict(job, id=run, run_id=run)])))
elif "--created" in a: print(json.dumps(runs[1:2] if a[-1] == "<2026-01-06" else runs[2:] if a[-1] == ">=2026-01-06" else []))
elif a[0] == "run": print(json.dumps(runs[:1] if "Rerun" in a else runs[1:] if "completed" in a else runs))
elif "runs/404" in a[3]: sys.exit("gh: Not Found (HTTP 404)")
elif a[3].endswith("runs/1001"): print(json.dumps({{"path": ".github/workflows/my ci.yml", "head_sha": "abc123", "workflow_id": 55}}))
elif "/contents/" in a[3]: print((files / "actions.yml").read_text())
elif "runs/1002/" in a[3] and os.environ.get("BUSY") and Path({str(asked)!r}).read_text().count("runs/1002/") <= int(os.environ["BUSY"]): sys.exit("gh: Server Error (HTTP 502)")
elif "runs/1002/" in a[3]: print((files / "actions-history.json").read_text())
elif "runs/1001/" in a[3]: print((files / "actions-jobs.json").read_text())
else: sys.exit("unknown request")
''')
    Path(fake, "gh").chmod(0o755)
    github = lambda *args, **env: sp.run(["./dromograph", "github", *args], env={"PATH": str(fake), **env}, capture_output=True, timeout=PATIENCE)
    assert github().stdout == b"CI\n" and refused(github(NONE="1"), b"This repository has no workflows.")
    asked.unlink()
    kept = Path(root, "kept.json")
    hostile = "C$(touch x); `I`"
    assert github(hostile, kept).returncode == 0 and kept.read_bytes() == example.stdout
    assert kept.stat().st_mode & 0o077 == 0
    api = ["api", "--method", "GET"]
    listed = ["--json", "databaseId,attempt,createdAt"]
    place = "repos/{owner}/{repo}/"
    requests = [json.loads(line) for line in asked.read_text().splitlines()]
    assert sorted(requests) == sorted([
        ["run", "list", "--workflow", hostile, "--status", "success", "--limit", "100", *listed],
        ["run", "list", "--workflow", "55", "--status", "completed", "--limit", "60", *listed],
        [*api, place + "actions/runs/1001"], [*api, place + "actions/runs/1001/attempts/1/jobs?per_page=100"],
        [*api, place + "contents/.github/workflows/my%20ci.yml?ref=abc123", "-H", "Accept: application/vnd.github.raw"],
        [*api, place + "actions/runs/1001/jobs?per_page=100&filter=all"], [*api, place + "actions/runs/1002/jobs?per_page=100&filter=all"]])
    asked.unlink()
    # A run ID needs no search for a run, and asks the same otherwise.
    chosen = Path(root, "chosen.json")
    assert github("1001", chosen).returncode == 0 and chosen.read_bytes() == example.stdout
    assert sorted(map(json.loads, asked.read_text().splitlines())) == sorted(one for one in requests if "success" not in one)
    asked.unlink()
    # With a day, it asks for the runs on each side of it, and prints the comparison of the example files.
    p = github("1001", "since=2026-01-06")
    assert p.returncode == 0 and p.stdout == cli("actions", "examples/actions.yml", "examples/actions-jobs.json", "examples/actions-history.json", "since=2026-01-06").stdout
    completed = ["run", "list", "--workflow", "55", "--status", "completed", "--limit", "200", *listed]
    assert sorted(map(json.loads, asked.read_text().splitlines())) == sorted(
        [one for one in requests if one[0] == "api"] + [[*completed, "--created", "<2026-01-06"], [*completed, "--created", ">=2026-01-06"]])
    asked.unlink()
    # A busy project, with 20 runs on each January day but 90 on the 25th, and 9 on each February day.
    # The newest 200 would start on 25 January and 7 February, so both periods get runs from all their days.
    def reads(counts):
        p = github("1001", "since=2026-02-01", MANY=json.dumps(counts))
        assert p.returncode == 0, p.stderr
        calls = [json.loads(line) for line in asked.read_text().splitlines()]
        asked.unlink()
        ids = [int(c[3].split("/")[5]) for c in calls if "/jobs?per_page=100&filter=all" in c[-1]]
        assert len(ids) == len(set(ids))
        perday = [sum(i // 10000 == d + 1 for i in ids) for d in range(len(counts))]
        return p, perday, sorted(c[-1] for c in calls if ".." in c[-1])
    january = [20] * 24 + [90] + [20] * 6
    busy, perday, spans = reads(january + [9] * 28)
    assert len(spans) == 28 and spans[0] == "2026-01-18..2026-01-18" and spans[13] == "2026-01-31..2026-01-31"
    assert spans[14] == "2026-02-01..2026-02-02" and spans[27] == "2026-02-27..2026-02-28"
    assert sum(perday[:17]) == 0 and sum(perday[17:31]) == sum(perday[31:]) == 200
    # Each day keeps its share of the runs: 200 of 350 before the day, and 200 of 252 since.
    assert all(abs(n - january[d] * 200 / 350) <= 1 for d, n in enumerate(perday[:31]) if d >= 17), perday
    assert all(5 <= n <= 9 for n in perday[31:]), perday
    assert busy.stderr.count(b"so this reads 200 spread over that time") == 2
    assert re.search(rb"runs started +2026-01-05 to 2026-01-31 +2026-02-01 to 2026-02-28\n", busy.stdout), busy.stdout
    # The newest 200 already go back 14 days or more, and the other period has fewer: no search by day.
    busy, perday, spans = reads([10] * 31 + [7] * 28)
    assert not spans and perday == [0] * 11 + [10] * 20 + [7] * 28 and b"spread" not in busy.stderr
    # GitHub fails to answer now and then, so a job list gets three requests before the command stops.
    assert github("1001", "since=2026-01-06", BUSY="2").stdout == p.stdout
    asked.unlink()
    assert refused(github("1001", "since=2026-01-06", BUSY="3"), b"HTTP 502") and asked.read_text().count("runs/1002/") == 3
    asked.unlink()
    assert refused(github("1001", "since=2026-02-30"), b"is not a day") and not asked.exists()
    p = github("404", root + "/no")
    assert refused(p, b"Not Found (HTTP 404)") and b"Check the run ID" in p.stderr
    asked.unlink()
    assert refused(github("CI", kept), b"exists. Choose a new file") and refused(github("--repo=x", root + "/no"), b"is not the name of a workflow")
    assert not asked.exists()
    assert refused(github("Rerun", root + "/no"), b"passed without a rerun")
    p = github("CI", root + "/no", BROKEN="1")
    assert refused(p, b"HTTP 401: Bad?[31m credentials") and b"\x1b" not in p.stderr
    assert refused(github("CI", root + "/no", PATH=root), b"needs gh") and not Path(root, "no").exists()
    print("GitHub command passed")
    for stdin in (sp.DEVNULL, sp.PIPE):
        p = sp.run(["./dromograph", "tui", source], stdin=stdin, capture_output=True, timeout=PATIENCE)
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
        _, errors = p.communicate(timeout=PATIENCE)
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
    p = sp.run(["./dromograph","mcp"], input=payload, text=True, capture_output=True, timeout=PATIENCE)
    assert p.returncode == 0, p.stderr
    replies = [json.loads(s) for s in p.stdout.splitlines()]
    assert all(r["jsonrpc"] == "2.0" for r in replies)
    return {r.get("id"):r for r in replies}

# The test job repeats one of three recorded attempts, and the last one failed.
past = [dict(wait=0, run=4, passed=True), dict(wait=3, run=2, passed=True), dict(wait=9, run=0, passed=False)]
history = dict(flow, tasks=[dict(t, history=past) if t["id"] == "test" else t for t in flow["tasks"]])

def wide(jobs, needs=0, **fields):
    """A workflow with many jobs, each of which needs up to `needs` jobs before it."""
    return dict(flow, workers=jobs, capacity=jobs, budget=10**9, tasks=[
        dict(dict(flow["tasks"][0], id=f"job {i}", units=1, deps=[f"job {k}" for k in range(max(0, i - needs), i)]), **fields) for i in range(jobs)])

r = rpc([init, ready, request(2,"tools/list"), call(3,"simulate",flow),
         call(4,"validate",flow), call(5,"replay",trace),
         call(6,"simulate",dict(flow,path="forbidden")),
         call(7,"validate",wide(129)),
         call(8,"validate",dict(flow,tasks=[dict(flow["tasks"][0],extra=True)])),
         call(9,"replay",dict(trace,version=4)), call(10,"explain",flow),
         call(11,"forecast",flow), call(12,"replay",json.loads(Path("tests/v1-trace.json").read_bytes())),
         call(13,"replay",json.loads(Path("tests/v2-trace.json").read_bytes())), call(14,"forecast",history),
         call(15,"replay",dict(trace,version=2,flow=history)),
         call(16,"validate",dict(flow,tasks=[dict(flow["tasks"][0],history=[dict(past[0],extra=1)])])),
         call(17,"what_if",dict(flow=history,job="test",time=50,at_once=True)),
         call(18,"what_if",dict(flow=history,job="test",time=50)),
         call(19,"what_if",dict(flow=history,job="tes",time=50)), call(20,"what_if",dict(flow=history,job="test")),
         call(21,"what_if",dict(flow=history,job="test",time=5)), call(22,"what_if",dict(flow=history,job="test",skip=["lint"])),
         call(23,"what_if",dict(flow=history,job="lint",at_once=True)), call(24,"what_if",dict(flow=history,job="test",time=50,path="x")),
         call(25,"what_if",dict(flow=dict(flow,workers=0),job="test",time=50)),
         call(26,"improve",dict(flow=history)), call(27,"improve",dict(flow=dict(flow,workers=0))), call(28,"improve",dict(flow=flow,path="x")),
         call(29,"improve",dict(flow=wide(129))), "{"])
assert r[1]["result"]["serverInfo"] == dict(name="dromograph", version=cli("--version").stdout.decode().split()[1])
assert r[1]["result"]["protocolVersion"] == "2025-11-25"
assert {t["name"] for t in r[2]["result"]["tools"]} == {"validate","simulate","explain","forecast","improve","what_if","replay"}
assert r[3]["result"]["structuredContent"] == trace
for i in (4,5,12,13):
    assert r[i]["result"]["structuredContent"]["valid"]
for i in (6,7,8,9,15,16,*range(19,26),27,28,29):
    assert r[i]["result"]["isError"]
why = r[10]["result"]["structuredContent"]
assert [(s["task"], s["attempt"], s["start"], s["end"]) for s in why["steps"]] == [
    ("fetch",1,0,2), ("test",1,2,6), ("test",2,6,10), ("ship",1,10,11)]
odds = r[11]["result"]["structuredContent"]

def draw(seed, text):
    """The hash behind the draws since version 2, from the xxHash64 specification for inputs of 4 to 7 bytes."""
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
    return h ^ h >> 32

# The test job fails below 55 and has one retry. Nothing else can fail.
doomed = [s for s in range(1000) if draw(s, "test#1") % 100 < 55 and draw(s, "test#2") % 100 < 55]
assert odds["tries"] == 1000 and odds["current"]["passed"] == 1000 - len(doomed)
assert odds["failing_seeds"] == doomed[:20]
fix = odds["fix_first"]
assert fix["summary"][0] == "Fix first: test fails in all failing tries" and fix["cancelled"] == fix["over_budget"] == 0
assert {job["task"]: job["fails"] for job in fix["jobs"]} == {"fetch": 0, "test": len(doomed), "lint": 0, "ship": 0}
unlucky = [s for s in range(1000) if draw(s, "test#1") % 3 == 2 and draw(s, "test#2") % 3 == 2]
repeated = r[14]["result"]["structuredContent"]
assert 0 < len(unlucky) and repeated["current"]["passed"] == 1000 - len(unlucky)
assert repeated["failing_seeds"] == unlucky[:20]
assert [job["no_runner"] for job in repeated["fix_first"]["jobs"] if job["task"] == "test"] == [len(unlucky)]

def finishes(entries):
    """The finish of each try of the history flow, or None if it fails.

    The test job starts at 2 beside lint, which takes 3. Then ship takes 1. A failed attempt has one retry."""
    result = []
    for s in range(1000):
        spent, finish = 0, None
        for text in ("test#1", "test#2"):
            wait, run, passed = entries[draw(s, text) % len(entries)]
            spent += wait + run
            if passed:
                finish = 2 + max(spent, 3) + 1
                break
        result.append(finish)
    return result

def expected(entries):
    """Pass count, median and p95 of the history flow, with these attempts of the test job."""
    passes = sorted(finish for finish in finishes(entries) if finish)
    rank = lambda share: passes[-(-len(passes) * share // 100) - 1]
    return len(passes), rank(50), rank(95)

for i, entries in [(17, [(0,2,True), (0,1,True), (0,2,True)]), (18, [(0,2,True), (3,1,True), (9,0,False)])]:
    found = r[i]["result"]["structuredContent"]
    got = lambda o: (o["passed"], o["median"], o["p95"])
    assert got(found["before"]) == expected([(0,4,True), (3,2,True), (9,0,False)])
    assert got(found["after"]) == expected(entries), (i, found["after"], expected(entries))
    assert found["tries"] == 1000 and found["question"].startswith("What if test takes 50% of its time")
# The best changes: one counted here, try by try, and each accepted by what_if with the same results.
best = r[26]["result"]["structuredContent"]
now, then = finishes([(0,4,True), (3,2,True), (9,0,False)]), finishes([(0,4,True), (0,2,True), (0,4,True)])
both = [(a, b) for a, b in zip(now, then) if a and b]
assert best["tries"] == 1000 and best["tested"] == 9 and got(best["before"]) == expected([(0,4,True), (3,2,True), (9,0,False)])
assert [(one["change"], one["both"], one["sooner"], one["saved"]) for one in best["more_pass"]] == [
    (dict(job="test", at_once=True), len(both), sum(b < a for a, b in both), round(sum(a - b for a, b in both) / len(both)))]
listed = best["more_pass"] + best["finish_sooner"]
again = rpc([init, ready, *(call(i + 2, "what_if", dict(one["change"], flow=history)) for i, one in enumerate(listed))])
assert len(best["finish_sooner"]) == 5 and {key for one in listed for key in one["change"]} == {"job", "time", "at_once", "skip"}
for i, one in enumerate(listed):
    tested = again[i + 2]["result"]["structuredContent"]
    assert tested["after"] == one["after"] and tested["question"] == f"What if {one['summary']}?"
# Changes in made count before the new one. For the same job they combine, and a new time replaces the old one.
half, at_once = dict(job="test", time=50), dict(job="test", at_once=True)
example = json.loads(cli("example").stdout)
runner = dict(job="build", at_once=True)
bad = [[dict(half, job="tes")], [half, half], [dict(half, time=5)], [dict(half, path="x")], [dict(job="test")]]
more = rpc([init, ready, call(2,"what_if",dict(at_once, flow=history, made=[half])), call(3,"what_if",dict(half, time=125, flow=history, made=[half])),
            call(4,"improve",dict(flow=history, made=[at_once])), call(5,"improve",dict(flow=example, made=[runner])),
            call(6,"what_if",dict(job="Test on windows-latest", no_failures=True, flow=example, made=[runner])),
            call(7,"what_if",dict(half, flow=history, made=[half])), call(8,"what_if",dict(half, time=100, at_once=True, flow=history, made=[half])),
            *(call(10 + i, "improve", dict(flow=history, made=made)) for i, made in enumerate(bad))])
for i, entries in [(2, [(0,2,True), (0,1,True), (0,2,True)]), (3, [(0,5,True), (3,2,True), (9,0,False)])]:
    found = more[i]["result"]["structuredContent"]
    assert got(found["before"]) == expected([(0,2,True), (3,1,True), (9,0,False)]) and got(found["after"]) == expected(entries), i
later = more[4]["result"]["structuredContent"]
assert later["tested"] == 8 and got(later["before"]) == expected([(0,4,True), (0,2,True), (0,4,True)])
# The best second change to the example repairs every try.
second, both_made = more[5]["result"]["structuredContent"], more[6]["result"]["structuredContent"]
assert second["more_pass"][0]["change"] == dict(job="Test on windows-latest", no_failures=True)
assert second["before"] == both_made["before"] and second["more_pass"][0]["after"] == both_made["after"] and both_made["after"]["passed"] == 1000
for i in (7, 8, *range(10, 15)):
    assert more[i]["result"]["isError"], i
assert "more than 128 tasks" in r[7]["result"]["content"][0]["text"]
# The largest workflow, with as many recorded attempts as a flow file can have.
full = wide(128, history=[dict(wait=300 + i, run=1000 + i, passed=True) for i in range(200)])
assert 900000 < len(json.dumps(full, separators=(",", ":"))) < 2**20
largest = rpc([init, ready, *(json.dumps(call(i, name, args), separators=(",", ":")) for i, name, args in [
    (2,"validate",full), (3,"forecast",full), (4,"explain",full), (5,"what_if",dict(flow=full, job="job 127", time=50)), (6,"improve",dict(flow=full)),
    # 128 times and 1,800 needs are within 2,000 changes. 128 times and 2,023 needs are not.
    (7,"improve",dict(flow=wide(128, 15))), (8,"improve",dict(flow=wide(128, 17))), (9,"what_if",dict(flow=wide(128, 17), job="job 127", time=50)),
    # Every job fails 17 times, which gives far more than 1,024 events.
    (10,"explain",wide(128, fail_pct=100, retries=16))])])
for i in (2, 3, 4, 5, 6, 7, 9):
    assert "isError" not in largest[i]["result"] or not largest[i]["result"]["isError"], i
assert len(largest[3]["result"]["structuredContent"]["fix_first"]["jobs"]) == 128
assert largest[7]["result"]["structuredContent"]["tested"] == 128 + sum(min(i, 15) for i in range(128))
assert largest[8]["result"]["isError"] and "at most 2000" in largest[8]["result"]["content"][0]["text"]
assert largest[10]["result"]["isError"] and "1024 events" in largest[10]["result"]["content"][0]["text"]
assert r[None]["error"]["code"] == -32700
meta = {"io.modelcontextprotocol/protocolVersion":"2026-07-28",
        "io.modelcontextprotocol/clientCapabilities":{}}
modern = rpc([request(1,"server/discover",_meta=meta),request(2,"tools/list",_meta=meta),
              request(3,"tools/call",_meta=meta,name="simulate",arguments=flow)])
assert modern[3]["result"]["structuredContent"] == trace
assert rpc([]) == {}
assert rpc(["x"*(2**20 + 1)])[None]["error"]["code"] == -32600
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
    # Viewers and reports open a flow file directly, and refuse a tampered trace.
    assert b"retried after test #1 failed" in cli("explain","examples/demo.json").stdout
    assert f"{100 - len(doomed) / 10:.1f}% pass".encode() in cli("tries","examples/demo.json").stdout
    # One changed job, with part of its name in any case. The file stays the same.
    waits = Path(root,"waits")
    waits.write_text(json.dumps(history))
    kept = waits.read_bytes()
    asked = cli("what-if",waits,"TES","runner=at-once","time=50%")
    n, median, p95 = expected([(0,2,True), (0,1,True), (0,2,True)])
    words = asked.stdout.decode()
    assert asked.returncode == 0 and "What if test takes 50% of its time and gets a runner at once?" in words
    row = {line[:20].strip(): line.split()[-2:] for line in words.splitlines()}
    assert row["95% finish within"] == [str(p95),"ticks"] and row["half finish within"] == [str(median),"ticks"]
    assert row["tries that pass"] == [f"{100 - len(unlucky) / 10:.1f}%", f"{n / 10:.1f}%"]
    assert b"does not alter these results" in cli("what-if",waits,"fetch","time=110%").stdout
    assert b'does not need fetch?' in cli("what-if",waits,"test","skip=FET").stdout and waits.read_bytes() == kept
    # Every single change, ranked. Count one of them here, try by try: test gets a runner at once.
    ranked = cli("improve",waits)
    lists = ranked.stdout.decode().split("\n\n")
    assert ranked.returncode == 0 and "Tested 9 changes, one at a time." in lists[1]
    now, then = finishes([(0,4,True), (3,2,True), (9,0,False)]), finishes([(0,4,True), (0,2,True), (0,4,True)])
    both = [(a,b) for a, b in zip(now, then) if a and b]
    saved = round(sum(a - b for a, b in both) / len(both))
    sooner = round(100 * sum(b < a for a, b in both) / len(both))
    assert saved > 0 and lists[2].splitlines()[0] == "More tries pass:"
    assert [line.split()[:3] + line.split()[5:] for line in lists[2].splitlines()[3:]] == [["100.0%", str(saved), f"{sooner}%", *"test gets a runner at once".split()]]
    assert lists[3].splitlines()[0] == "Passing tries finish sooner:" and waits.read_bytes() == kept
    # Several jobs: the first list of improve starts from the given changes, as the MCP tool does.
    shop = Path(root,"my shop.json")
    shop.write_text(json.dumps(example))
    pair = cli("what-if",shop,"build","runner=at-once","windows","failures=none").stdout.decode()
    assert "What if build gets a runner at once; Test on windows-latest never fails on a runner?" in pair
    assert "42.5%         100.0%" in pair and "After these changes:" in pair
    onward = cli("improve",shop,"build","runner=at-once").stdout.decode()
    rows = [line.split("   ")[-1] for line in onward.splitlines() if line.endswith("with your changes") or "% " in line and ":" in line and line.startswith("  ")]
    named = [one["summary"] for one in second["more_pass"] + second["finish_sooner"]]
    assert [row for row in rows if row != "with your changes"] == named and rows.count("with your changes") == 2, rows
    # The last line is a command that adds the first change. A shell must read hostile names as text.
    hostile = "it's $(touch hacked) `x` \"!\" \\\\ *"
    odd = dict(example, tasks=[dict(t, id=hostile if t["id"] == "build" else t["id"], deps=[hostile if d == "build" else d for d in t["deps"]]) for t in example["tasks"]])
    shop.write_text(json.dumps(odd))
    command = cli("improve",shop,hostile,"runner=at-once").stdout.decode().splitlines()[-1]
    ran = sp.run(["sh","-c",command], cwd=root, env=dict(os.environ, PATH=os.getcwd() + ":" + os.environ["PATH"]), capture_output=True, timeout=PATIENCE)
    assert ran.returncode == 0 and not Path(root,"hacked").exists(), (command, ran.stderr)
    assert f"includes your changes: {hostile} gets a runner at once; " in ran.stdout.decode()
    # For a pull request. Every name is in a code span, where GitHub notifies nobody and links nothing.
    p = cli("what-if","example","build","runner=at-once","format=markdown").stdout.decode()
    assert p.startswith("### `octo-org/shop · CI`, simulated\n\nBased on run 1001 and its history, 2026-01-05, branch `feature/search`. ") and "ran no jobs" in p
    assert "\n|  | now | changed |\n| --- | --- | --- |\n| tries that pass | 42.5% | 65.1% |\n" in p and "\n- Fix first: `Test on windows-latest` fails" in p
    name = "@me `` #1 `"
    odd = json.loads(json.dumps(example).replace('"build"', json.dumps(name)))
    odd["source"]["branch"] = "@me"
    shop.write_text(json.dumps(odd))
    plain, p = (cli("what-if",shop,name,"runner=at-once","Browser","skip=@me",*last).stdout.decode() for last in ((), ("format=markdown",)))
    assert f"What if ``` {name} ``` gets a runner at once; `Browser tests` does not need ``` {name} ```?" in p and "branch `@me`." in p
    # The names are part of the draws, so the marks must not change a result.
    assert re.findall(r"\d+\.\d%|\d+ min", plain) == re.findall(r"\d+\.\d%|\d+ min", p)
    # The lists of improve, for an issue: the rows of the plain text, without the path of the file.
    for made in ((), (name,"runner=at-once","skip=changes")):
        plain, p = (cli("improve",shop,*made,*last).stdout.decode() for last in ((), ("format=markdown",)))
        rows = [line.strip("| ").split(" | ") for line in p.splitlines() if re.match(r"\| (\d|pass)", line)]
        texts = [re.split(" {2,}", line.strip()) for line in plain.splitlines() if re.match(r" +(\d+\.\d% |pass  )", line)]
        assert len(rows) > 5 and [row[:5] for row in rows] == [text[:5] for text in texts], p
        assert [row[5].replace("``` ", "").replace(" ```", "").replace("`", "").replace("these changes", "your changes") for row in rows] == [text[5].replace("`", "") for text in texts], p
        assert f"| ``` {name} ``` takes 50% of its time |\n" in p and f"| `Browser tests` does not need ``` {name} ``` |\n" in p
        assert "my shop" not in p and "dromograph " not in p and "\n| ---: | ---: | ---: | ---: | ---: | --- |\n" in p
    assert f"This includes these changes: ``` {name} ``` gets a runner at once and does not need `changes`.\n" in p
    for args in (("explain","example"), ("tries","example"), ("github","CI"), ("run",)):
        assert refused(cli(*args,"format=markdown"), b"works only with what-if, improve and since=DAY"), args
    for args, reason in [(("build",), b"Nothing changes in build"), (("build","time=50%","Lint"), b"Nothing changes in Lint"),
                         (("build","runer=at-once"), b"not a change, and no job matches"), (("build","time=50%","test on"), b"More than one job")]:
        for command in ("improve","what-if"):
            if command == "improve" or len(args) > 1:
                assert refused(cli(command,"example",*args), reason), (command, args)
    for args, reason in [((), b"at least one change. For example"), (("t",), b"at least one change. For example"),
                         (("t","time=50%"), b"More than one job"), (("gone\x1b","time=50%"), b'No job matches "gone?"'),
                         (("test","time=5%"), b"from 10% to 200%"), (("test","time=x"), b"is not a time"),
                         (("test","faster"), b"is not a change"), (("lint","runner=at-once"), b"no recorded waits"),
                         (("test","failures=none"), b"no failures on a runner"), (("test","time=100%"), b"Nothing changes"),
                         (("fetch","skip=test"), b"There are none")]:
        assert refused(cli("what-if",waits,*args), reason), (args, cli("what-if",waits,*args).stderr)
    for command in ("replay","diagram","explain","improve","tries","tui","gui"):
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
    assert json.loads(plain.stdout)["source"] == {
        "repository": "octo-org/shop", "workflow": "CI", "run": 1001, "branch": "feature/search", "date": "2026-01-05"}
    explained = cli("explain", saved).stdout.decode()
    assert explained.startswith("octo-org/shop · CI\nBased on run 1001, 2026-01-05, branch feature/search\n\nAll 1000 simulated tries pass.")
    assert "passed in 6 min 15 s" in explained and "cost" not in explained
    assert "octo-org/shop · CI" in cli("tries", saved).stdout.decode()
    # Job lists without this data still import, with ticks and the file name.
    bare = imported(jobs={j["name"]: {"html_url": None} for j in listing["jobs"]})
    assert "source" not in json.loads(bare.stdout) and tasks(bare) == tasks(plain)
    odd_source = json.loads(imported(jobs={"changes": {"workflow_name": "C\x1bI", "head_branch": None}}).stdout)["source"]
    assert odd_source["workflow"] == "C?I" and odd_source["branch"] == ""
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

    # The history file has one run and its rerun, with every kind of attempt.
    recorded = Path("examples/actions-history.json")
    example = ("actions", "examples/actions.yml", "examples/actions-jobs.json")
    def histories(p):
        assert p.returncode == 0, p.stderr
        return {t["id"]: [(h["wait"], h["run"], h["passed"]) for h in t.get("history", [])] for t in json.loads(p.stdout)["tasks"]}
    def counts(p):
        return {line[:40].strip(): line[40:].split() for line in p.stderr.decode().splitlines()[3:10]}
    more = cli(*example, recorded)
    assert tasks(more) == tasks(plain)
    windows = "Test on windows-latest"
    assert histories(more) == {
        "changes": [(3, 7, True), (2, 7, True)], "Lint": [(4, 66, True)],
        "build": [(3, 120, True), (901, 0, False), (240, 125, True)],
        "Test on ubuntu-latest": [(3, 120, True), (3, 118, True)],
        windows: [(9, 290, True), (5, 240, False), (6, 274, True)],
        "Browser tests": [(6, 200, True)], "publish / upload": [(4, 30, True)]}
    # Passed, dropped, temporary, defect, cancelled, copied, middle wait, longest wait.
    assert counts(more) == {
        "changes": "2 0 0 0 0 1 2 3".split(), "Lint": "1 0 0 2 0 0 4 4".split(),
        "build": "2 1 0 0 0 0 3 240".split(), "Test on ubuntu-latest": "2 0 0 0 0 1 3 3".split(),
        windows: "2 0 1 0 0 0 6 9".split(), "Browser tests": "1 0 0 0 1 0 6 6".split(),
        "publish / upload": "1 0 0 0 0 0 4 4".split()}
    assert b"fewer than 30 recorded attempts" in more.stderr
    # The order of the files and repeated files change nothing.
    assert cli(*example, recorded, "examples/actions-jobs.json", recorded).stdout == more.stdout
    saved.write_bytes(more.stdout)
    assert b"then waited" in cli("explain", saved).stdout
    rerun = json.loads(recorded.read_bytes())
    # Two periods: the run of 5 January, and the run of 6 January with its rerun. The second passes
    # when both the build and the Windows job repeat the passing one of their two attempts.
    p = cli(*example, recorded, "since=2026-01-06")
    assert p.returncode == 0, p.stderr
    rates = re.search(rb"tries that pass +100\.0% from 1 run +(\d+\.\d)% from 1 run\n", p.stdout)
    assert rates and 20 < float(rates[1]) < 30, p.stdout
    assert b"runs started         2026-01-05 to 2026-01-05   2026-01-06 to 2026-01-06\n" in p.stdout
    assert b"      0 of 1      1 of 2   build\n" in p.stdout and b"fewer than 30 runs" in p.stdout
    assert b"both periods use all of them: Lint, Browser tests, publish / upload\n" in p.stdout
    # The same for a pull request, with a job name that could end a table cell and notify a person.
    named = []
    for file in (*example[1:], recorded):
        named.append(Path(root, "named-" + Path(file).name))
        named[-1].write_text(Path(file).read_text().replace("Test on ", "T|`@me` "))
    text = cli("actions", *named, "since=2026-01-06", "format=markdown").stdout.decode()
    assert "\n| before | since | job |\n| --- | --- | --- |\n| 0 of 1 | 1 of 2 | `build` |\n| 0 of 1 | 1 of 2 | `` T\\|`@me` windows-latest `` |\n" in text, text
    assert "\n|  | before 2026-01-06 | since 2026-01-06 |\n" in text and "use all of them: `Lint`, `Browser tests`, `publish / upload`\n" in text
    # A rerun on a later day belongs to the day on which its run started.
    later = Path(root, "later.json")
    later.write_text(json.dumps(dict(rerun, jobs=[{k: v.replace("2026-01-06", "2026-01-07") if j["run_attempt"] == 2 and isinstance(v, str) else v
                                                   for k, v in j.items()} for j in rerun["jobs"]])))
    assert b"1 of 2   build\n" in cli(*example, later, "since=2026-01-06").stdout
    for day, message in (("2026-01-07", b"No recorded run started since 2026-01-07. The runs are from 2026-01-05 to 2026-01-06."),
                         ("2026-01-05", b"No recorded run started before 2026-01-05."), ("2026-02-30", b"is not a day"), ("26-1-1", b"is not a day")):
        assert refused(cli(*example, later, "since=" + day), message), day
    assert refused(cli(*example, "since=2026-01-06"), b"no recorded runs to compare")
    # Without its rerun, the run to simulate cannot show that a failure was temporary.
    first = Path(root, "first.json")
    jobs = [j for j in rerun["jobs"] if j["run_attempt"] == 1]
    first.write_text(json.dumps(dict(total_count=len(jobs), jobs=jobs)))
    alone = cli("actions", "examples/actions.yml", first, recorded)
    assert histories(alone)[windows] == [(5, 240, False), (6, 274, True)]
    # Lint never passed, so its defects count and it always fails.
    assert histories(alone)["Lint"] == [(3, 60, False), (4, 56, False)]
    assert b"so they always fail in the simulation: Lint\n" in alone.stderr
    assert b"with their recorded time" not in alone.stderr
    saved.write_bytes(alone.stdout)
    assert b" 0.0% pass" in cli("tries", saved).stdout
    # Jobs that may fail: Lint has only defects, and Windows failed once and then passed.
    def allowed(value):
        path = Path(root, "allowed.yml")
        path.write_text("".join(line + (f"    continue-on-error: {value}\n" if line in ("  lint:\n", "  test:\n", "  build:\n") else "")
                                for line in workflow.splitlines(True)))
        return cli("actions", path, first, recorded)
    for value in ("true", "${{ matrix.os == 'windows-latest' }}"):
        kind = allowed(value)
        assert histories(kind)["Lint"] == [(3, 60, True), (4, 56, True)]
        assert histories(kind)[windows] == [(5, 240, True), (6, 274, True)]
        # No runner came for the build, which is not a failure of the job itself.
        assert histories(kind)["build"] == [(901, 0, False), (240, 125, True)]
        assert counts(kind)["Lint"][:5] == "0 0 0 2 0".split()
        assert b"shows the value: Lint, Test on windows-latest\n" in kind.stderr and b"always fail" not in kind.stderr
    assert allowed("false").stdout == alone.stdout and allowed("false").stderr == alone.stderr
    # A condition on the matrix holds for some variants only: (matrix, title, condition, job name, can fail).
    systems, both = "os: [mac, win]", "node: [20, 22], os: [mac, win]"
    is_win = "${{ matrix.os == 'win' }}"
    for matrix, title, condition, name, expected in [
        (systems, None, is_win, "t (win)", True), (systems, None, is_win, "t (mac)", False),
        (systems, None, "${{matrix.os=='WIN'}}", "t (win)", True), (systems, "Unit", is_win, "Unit (mac)", False),
        (both, None, is_win, "t (22, mac)", False), (both, None, is_win, "t (22, win)", True),
        (both, None, "${{ matrix.node == '22' }}", "t (20, win)", False),
        # The same value on another axis must not count.
        ("host: [mac, win], os: [mac, win]", None, is_win, "t (win, mac)", False),
        ("include: [{os: win, x: 1}], os: [mac, win]", None, is_win, "t (mac)", False),
        (systems, "On ${{ matrix.os }}", is_win, "On mac", False), (systems, "On ${{matrix.os}}", is_win, "On win", True),
        ("os: [win, win-arm]", "On ${{ matrix.os }}", is_win, "On win-arm", False),
        # Unclear cases keep the old rule: no value in the name, an unlisted value, or two that fit.
        (both, "Node ${{ matrix.node }}", is_win, "Node 22", True), (systems, None, is_win, "t (linux)", True),
        ("os: [m, mac], x: [ac1, 1]", "${{ matrix.os }}${{ matrix.x }}", is_win, "mac1", True),
        ("os: '${{ fromJSON(needs.a.outputs.b) }}'", None, is_win, "t (mac)", True),
        (systems, None, "${{ matrix.os != 'win' }}", "t (win)", True), (systems, None, "${{ matrix.os }}", "t (mac)", True),
        (systems, None, "${{ matrix.os == 'win' || matrix.os == 'x' }}", "t (mac)", True)]:
        path, runs = Path(root, "matrix.yml"), Path(root, "matrix.json")
        path.write_text(f"jobs:\n  t:\n    name: {json.dumps(title or 't')}\n    continue-on-error: {condition}\n"
                        f"    strategy:\n      matrix: {{{matrix}}}\n")
        broken = next(j for j in rerun["jobs"] if j["name"] == "Lint")
        runs.write_text(json.dumps(dict(total_count=1, jobs=[dict(broken, name=name)])))
        p = cli("actions", path, runs, runs)
        assert histories(p)[name] == [(3, 60, expected)], (matrix, title, condition, name)
        assert (b"continue-on-error" in p.stderr) == expected == (b"always fail" not in p.stderr)
    # One run cannot show that a job always fails, and a cancelled job says nothing.
    single = cli("actions", "examples/actions.yml", first)
    assert histories(single)["Lint"] == [] and b"with their recorded time:" in single.stderr
    stopped = Path(root, "stopped.json")
    stopped.write_text(json.dumps(dict(total_count=len(jobs), jobs=[dict(j, conclusion="cancelled") if j["name"] == "Lint" else j for j in jobs])))
    halted = cli("actions", "examples/actions.yml", stopped, stopped)
    assert histories(halted)["Lint"] == [] and b"with their recorded time: Lint\n" in halted.stderr
    def with_history(**fields):
        path = Path(root, "history.json")
        path.write_text(json.dumps({**rerun, **fields}))
        return cli(*example, path)
    assert with_history(jobs=[], total_count=0).returncode == 0
    part = with_history(total_count=17)
    assert b"only part of a run: 1." in part.stderr and histories(part)["build"] == [(3, 120, True)]
    def edited(**fields):
        return with_history(jobs=[dict(j, **fields) if j["id"] == 205 else j for j in rerun["jobs"]])
    # A push or a person cancelled it, or its runner had already started.
    for change in ({"completed_at": "2026-01-06T09:12:00Z"}, {"runner_name": "GitHub Actions 8"}):
        assert counts(edited(**change))["build"][:5] == "2 0 0 0 1".split()
    stranger = edited(name="old\x1b job")
    assert b"are not in the run to simulate, so they are left out: old? job\n" in stranger.stderr
    many = with_history(total_count=250, jobs=[dict(rerun["jobs"][0], id=1000 + i) for i in range(250)])
    assert len(histories(many)["changes"]) == 200 and b"newest 200 recorded attempts are used for: changes" in many.stderr
    # In a comparison, each period keeps its own newest 200: here 250 builds without a runner, then 250 that pass.
    halves = []
    for start, day, build in ((1000, "2026-01-06", 205), (2000, "2026-01-08", 215)):
        one = next(j for j in rerun["jobs"] if j["id"] == build)
        one = {k: v.replace("2026-01-06", day) if isinstance(v, str) else v for k, v in one.items()}
        halves.append(Path(root, f"half-{start}.json"))
        halves[-1].write_text(json.dumps(dict(total_count=250, jobs=[dict(one, id=start + i, run_id=start + i) for i in range(250)])))
    p = cli(*example, *halves, "since=2026-01-08")
    assert b"  200 of 200    0 of 200   build\n" in p.stdout, p.stdout + p.stderr
    assert b"0.0% from 200 runs" in p.stdout and b"newest 200 recorded attempts of each period are used for: build" in p.stderr

    for p, reason in [
        (cli(*example, "examples/demo.json"), b"History file 1 is not a job list"),
        (imported(jobs={"build": {"run_attempt": 2}}), b"attempt 2 of the run"),
        (imported(jobs={"build": {"name": "compile\x1b"}}), b'matches "compile?"'),
        (imported(jobs={"build": {"conclusion": None, "completed_at": None}}), b'"build" has not finished'),
        (imported(total_count=101), b"8 of the 101 jobs"),
        (imported(workflow.replace("needs: [build, docs]", "needs: lint")), b'needs of "Browser tests" do not fit'),
        (imported(workflow.replace("needs: [build, docs]", "needs: gone")), b'needs "gone", which is not'),
        (imported(workflow + "  Lint:\n    steps: []\n"), b'More than one job'),
        (imported("jobs: ["), b"not valid YAML"), (imported("name: CI"), b"has no jobs"),
        (cli("actions", "examples/actions.yml", "examples/demo.json"), b"not a job list"),
        (cli("actions", "examples/actions.yml"), b"RUN is a flow file or a saved trace")]:
        assert refused(p, reason), (reason, p.stderr)
print("GitHub Actions import, warnings and refusals passed")
print("Explanations, forecasts and trace refusal passed")
print("SVG XML, retries, cancellation, labels, limits and invalid trace passed")
