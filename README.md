# Dromograph

Dromograph shows why a workflow took so long, how often it passes, and what changes with more or fewer workers. Give it a finished GitHub Actions run, or describe any workflow in a JSON file of tasks with dependencies, durations, costs and failure rates.

Everything is simulated. Dromograph never runs a command, an agent or a network request for a workflow.

It is written in [Blood](https://github.com/anomalyco/blood/tree/v0.0.23) and is also a showcase for the language. One executable holds the command line, a terminal viewer, a native macOS window and an MCP server. The name comes from an instrument that records blood circulation.

## Install on Apple Silicon

You need macOS 15 or later on Apple Silicon, Xcode Command Line Tools and [Blood 0.0.23](https://github.com/anomalyco/blood/releases/tag/v0.0.23). The first `blood pkg fetch` needs internet access. The built program works offline. Python 3 is needed only for the smoke tests and the MCP example.

From the repository root:

```sh
blood --version
blood pkg fetch
blood build
./dromograph --help
```

## Start with a GitHub Actions run

The repository has a workflow file and two job lists from an invented repository, `octo-org/shop`. Turn them into a file that Dromograph can simulate, then ask what decided the finish time:

```sh
FLOW=$(mktemp "${TMPDIR:-/tmp}/dromograph.XXXXXX")
./dromograph actions examples/actions.yml examples/actions-jobs.json examples/actions-history.json > "$FLOW"
./dromograph explain "$FLOW"
```

After a table of the recorded attempts and a warning, both on stderr, you see this:

```text
octo-org/shop · CI
Based on run 1001 and its history, 2026-01-05, branch feature/search

About 43% of simulated tries pass. Half of those finish within 6 min 13 s.
Shown: simulated try 0, failed after 15 min 11 s
Slowest step: build got no runner in 15 min 1 s
Shortest possible time 5 min 57 s

What decided the finish time:
  0:00 to 0:10   changes #1   passed   started at once, then waited 3 s for a runner
  0:10 to 15:11   build #1   failed   needed changes #1, then got no runner in 15 min 1 s
```

Read it from the top:

- The first two lines name the repository, the workflow and the run.
- The pass rate comes from 1,000 simulated tries. In each try, every job repeats one of its recorded attempts.
- `Shown` is one of those tries. The slowest step and the list at the end describe only that try. `#1` is the first attempt of a job.
- The shortest possible time is for the whole workflow: every job passes the first time, as fast as it ever did, and waits only for the jobs it needs.

To see the same try as a chart, open the file in a viewer:

```sh
./dromograph gui "$FLOW"      # native window
./dromograph tui "$FLOW"      # terminal; press q to leave
```

For your own repository, [save two files with `gh`](#github-actions-import).

`examples/release.json` shows a workflow written by hand: a release pipeline with a deadline at tick 40. It passes on try 27, which it opens with, but only about half of all tries pass. In either viewer, go to the next failing try, which is 28, then raise the units from 6 to 8. That try now passes in 38 ticks.

## Commands

`FLOW` is a workflow file, `TRACE` is a saved run and `RUN` is either one.

| Command | Result |
| --- | --- |
| `run FLOW [TRACE]` | Prints the events. With a second path, also saves a trace to that new file |
| `explain RUN` | Prints the attempts that decided the finish time, and why each one started when it did |
| `tries RUN` | Simulates 1,000 tries for each pool size, and prints pass rates and finish times |
| `tui RUN...` | Opens one or more runs in the terminal viewer |
| `gui RUN...` | Opens one or more runs in the macOS window |
| `replay TRACE` | Checks a trace and prints its events |
| `diagram RUN` | Writes a sequence diagram to stdout as SVG |
| `actions WORKFLOW JOBS [HISTORY...]` | Prints a workflow file made from a finished [GitHub Actions run](#github-actions-import). Job lists of more runs add recorded waits and failures |
| `mcp` | Serves the [MCP tools](#mcp-tools) on stdin and stdout |
| `pi FILE`, `codex FILE` | Lists [event categories](#session-inspection) from a session file |
| `help` | Prints the commands; `--help` and `-h` do the same |

Exit status 0 means the command worked, even if the simulated workflow failed. Status 2 means bad usage, an unreadable or invalid file, a trace that does not replay, a GitHub Actions run that cannot be imported, or a diagram over its limits. `tui` returns 1 if its input or output is not a terminal, or if a terminal error stops it. `mcp` returns 1 if the server fails.

Error messages go to stderr, so redirected output never contains them. They name the file, and where possible the command to run next. `tries` also writes its elapsed time to stderr.

## Viewing runs

New to the window? Press the Tour button or `?` for five short steps that explain the run on screen. The left and right arrows move between the steps, and `Esc` ends the tour. Only the highlighted controls respond until then. Changes you make in the last two steps stay as a what-if.

Both viewers open with the same lines as `explain`. A file that is not from GitHub Actions has no repository, so its file name is the title. Its times are in ticks, such as `t+34` for a point in time. An imported run uses hours, minutes and seconds.

Below that, the viewers draw one lane per task on the simulated clock:

- A heavy line is an attempt that decided the finish time. The window joins these attempts into one line from the start to the end.
- A thin line is an attempt that did not affect the finish time.
- An amber dotted line is time a task was ready but had to wait for a worker, units or a [runner](#several-runs). It is heavier where a wait for a runner decided the finish time.
- Red marks a failure, amber a timeout and blue a cancellation. The terminal also ends these attempts with `✗`, `!` and `/`, so it stays readable with `NO_COLOR`.
- Attempts that start after the playhead are dimmed.

Changing the workers, units or try simulates the workflow again as a what-if, on the same time scale as the opened run. The opened run never changes, and a new what-if replaces the last one. What-ifs are not saved. To keep one, copy its numbers into the workflow file.

| Action | Terminal | Window |
| --- | --- | --- |
| Play or pause | `space` | Play, or space |
| Step back or forward | `h` `l`, or left and right arrows | Previous and Next, or left and right arrows |
| Go to the start or end | `g` `G` | Start and End, or the Home and End keys |
| Go to any time | | Click or drag on the chart |
| Workers up or down | `w` `W` | + and − |
| Units up or down | `c` `C` | + and − |
| Next or previous try | `s` `S` | + and − |
| Next failing try | `n` | Show the next failing try |
| All tries and pool sizes | `f`, then click a try or a size | Always shown; click a try or a size |
| Undo the what-if | `0` | Undo changes |
| Next file, including the what-if | `r` | Next file |
| Start or end the tour | | Tour or `?`, then End tour or `Esc` |
| Quit | `q` | Close the window |

In the window, rest the pointer on a button, a try or a pool size to see what a click does, with its key if it has one. On a try or a pool size, the tooltip also shows the result.

Units move to the next capacity in the pool size table, which can be more than one unit away. An imported run has no real units, costs or budget, so Dromograph hides them. They appear if you give a task other `units` or another `cost` in the file, or set `capacity` below the number of tasks.

The terminal needs at least 80×24. If the tasks do not fit, the lanes follow the task at the cursor.

## Tries and pool sizes

A try is one simulated run of the workflow. Its number is the `seed` in the workflow file, and the same number always gives the same result. The `tries` command runs tries 0 to 999 for each pool size. The viewers draw the first 100, and their pass rates cover all 1,000.

A pool size is a number of workers and units. The command finds the most workers and units the workflow uses when neither is limited. It then simulates up to eight evenly spaced values of each, plus the current ones. Small workflows get every size in that range. Larger ones get a sample, so a size between two rows can be better than the reported best.

The best pool has the most passing tries, then the earliest time within which 95% of them finish, then the fewest workers, then the fewest units. Finish times cover passing tries only, so compare them between sizes with similar pass counts.

A pass rate is an estimate. For 95 of every 100 workflows it is within about 3 points of the exact rate for the simulated model. For example, three tasks that each fail 30% of the time pass together 34.3% of the time, and Dromograph reports about 34%. Every pool size uses the same tries, so a difference between two sizes comes from the pool and not from different draws.

The model assumes that failures are independent. Real failures often have a shared cause, such as a network outage, so a real pass rate can differ even if every `fail_pct` is correct.

On a 10-core Apple Silicon Mac, the 40,000 simulations for `examples/release.json` take about 10 ms, or 55 ms with `BLOOD_THREADS=1`. The output is identical.

## GitHub Actions import

`actions` turns one finished run into a workflow file with your real job times. The [first example](#start-with-a-github-actions-run) shows the result.

For your own run, save its job list and the workflow file from the same commit. Run this in the repository, with your run ID and the path of your workflow file:

```sh
RUN_ID=123456789
gh api "repos/{owner}/{repo}/actions/runs/$RUN_ID/jobs?per_page=100" > jobs.json
SHA=$(gh run view "$RUN_ID" --json headSha --jq .headSha)
gh api "repos/{owner}/{repo}/contents/.github/workflows/ci.yml?ref=$SHA" -H "Accept: application/vnd.github.raw" > ci.yml
dromograph actions ci.yml jobs.json > flow.json
dromograph gui flow.json
```

The shell replaces an existing file with each `>`. Dromograph itself makes no network request. The output from `gh run view --json jobs` does not work, because it leaves out the time when GitHub created each job.

The result holds the names of the repository, workflow, branch and jobs, so check it before you share it.

One tick is one second. Each job or matrix variant becomes a task, and `needs` becomes `deps`. A task lasts from the end of its last need to the end of the job, so it includes the wait for a runner. Workers and units start at the number of tasks, so nothing limits the run at first. Failure rates start at 0, because one run cannot show how often a job fails. For that, add [several runs](#several-runs).

- **Skipped jobs** have no task. The jobs after them take over their needs.
- **Failed and cancelled jobs** pass in the simulation, with their recorded time. A warning names them, and also names the jobs that were skipped after them.
- **Long waits** of more than 60 seconds give a warning. If all your runners were busy, a simulation with fewer workers counts that wait twice.
- **Reusable workflows** give one task for each job that ran, but the import does not read the dependencies between those jobs.

GitHub creates a job when its needs have ended. The import refuses a run if a job was created more than 5 seconds from that time, if a job name does not match the workflow file, or if the run is a rerun. A rerun mixes the times of several attempts, so save the first attempt from `runs/RUN_ID/attempts/1/jobs`.

The import accepts up to 100 jobs. Without changes, the simulated finish normally equals the real one. That shows that the import is consistent, not that a predicted change is correct. Job times also vary between runs, so one run can point at the wrong job.

### Several runs

One finished run hides long waits for a runner and jobs that never got one. Give more job lists after the first one, and each simulated attempt repeats one recorded attempt of the job with the same name: its wait, its duration and its result.

For your own runs, `filter=all` includes the reruns:

```sh
mkdir runs
for id in $(gh run list --workflow ci.yml --status completed --limit 60 --json databaseId --jq '.[].databaseId'); do
  gh api "repos/{owner}/{repo}/actions/runs/$id/jobs?per_page=100&filter=all" > "runs/$id.json"
done
dromograph actions ci.yml jobs.json runs/*.json > flow.json
```

The first job list still supplies the tasks and dependencies, so choose a run in which every job passed. Its own attempts count too. The order of the other files does not matter, and a job that appears twice counts once.

| Recorded attempt | Use |
| --- | --- |
| Passed | A pass, with its wait and duration |
| Dropped: cancelled after 15 minutes without a runner | A failure after that wait |
| Temporary: failed, then passed in a rerun of the same run | A failure |
| Defect: failed and never passed in that run | Left out, because it is probably not chance. If the job never passed, its defects count, so it always fails |
| Cancelled for another reason | Left out |
| Copied by GitHub into a partial rerun | Left out, because it is a duplicate |

A job with `continue-on-error` can fail without failing the run, so its temporary failures and defects count as passes, with their real duration. A warning names it. The setting can be an expression of the form `${{ matrix.os == 'windows-latest' }}`. It is checked for each variant, if the workflow file lists the values of `os` and the job name shows one of them. Any other expression counts as true for every variant. A dropped attempt still counts as a failure.

The import prints these counts for each job to stderr, with the middle and longest wait of the passes. It warns about jobs that never passed and jobs with fewer than 30 attempts to repeat, and uses at most the newest 200. The job list does not say why GitHub cancelled a job, so a drop is recognized by its missing runner and its time, 895 to 910 seconds.

Keep these limits in mind:

- **The period matters.** Runner shortages come and go, and old runs do not predict the next one. Import a recent period on its own to compare.
- **Attempts are independent here.** In a real shortage, a rerun is likely to wait too, so real results can be worse.
- **Retries start at 0.** A simulated retry starts at once, but on GitHub someone must restart the job after the run ends.
- **Rates can be too low.** Failures that nobody reran, and waits that someone cancelled, are left out.

A job holds its worker while it waits for a runner. To try a faster job, set its `history` to `[]` and change its `ticks`.

## Workflow semantics

[The demo](examples/demo.json) is a small complete workflow. Every field is required except `source` and `history`, unknown fields are rejected, and numbers are unsigned integers.

| Workflow field | Meaning |
| --- | --- |
| `source` | Optional. The GitHub Actions run behind the workflow: `repository`, `workflow`, `run`, `branch` and `date`. `actions` fills it in. With it, one tick is one second, and Dromograph shows times in hours, minutes and seconds |
| `seed` | The number of the try; selects the failure draws and recorded attempts |
| `workers` | Most attempts that can run at once; at least 1 |
| `capacity` | Most units that running attempts can use together; at least 1 |
| `budget` | Most that all attempts can cost together |
| `cancel` | Tick at which the run is cancelled; 0 means never |
| `tasks` | 1 to 128 tasks; when several are ready, the first in the file starts first |

| Task field | Meaning |
| --- | --- |
| `id` | Unique name of 1 to 100 printable ASCII characters; spaces are allowed, but not at the start or end. The viewers shorten the middle of long names |
| `deps` | IDs of the tasks that must succeed first, without repeats or cycles |
| `ticks` | Duration of an attempt, 1 to 1,000,000 |
| `timeout` | Longest an attempt can run; at least 1 |
| `units` | Units an attempt uses, from 1 to `capacity` |
| `cost` | Charge for each attempt; can be 0 |
| `retries` | Extra attempts after a failure or timeout, 0 to 16 |
| `fail_pct` | Failure threshold, 0 to 100 |
| `history` | Optional. Up to 200 recorded attempts, which replace `ticks` and `fail_pct` |

- **Timeouts:** an attempt times out when `ticks` is greater than `timeout`. If they are equal, it can still pass. For a recorded attempt, `run` counts and `wait` does not.
- **Failures:** an attempt fails if its draw is below `fail_pct`. The draw is the xxHash64 of the text `ID#ATTEMPT`, such as `test#1`, with `seed` as the hash seed, modulo 100. It does not depend on the position of the task in the file, so you can reorder tasks and keep the same failures.
- **Recorded attempts:** an entry such as `{"wait": 303, "run": 219, "passed": true}` waits 303 ticks for a runner and then runs for 219. If no runner came, `run` is 0 and `passed` is false. The attempt takes its worker and units, and is charged, when the wait starts. The same hash, modulo the number of entries, selects the entry.
- **Retries:** a failed attempt is queued again at once, but it can still wait for a worker or units.
- **Budget:** each attempt is charged when it starts, with no refunds. A task that is ready but costs more than the remaining budget fails.
- **Failed tasks:** a task that fails for good blocks every task that depends on it. Independent tasks continue.
- **Cancellation:** it happens before any attempt that would finish on the same tick.

In the demo, `test` and `lint` start together at tick 2. `test` fails at tick 6 with draw 54, passes on its second attempt, and `ship` finishes at tick 11 with 13 spent. Set `cancel` to 3 to interrupt both workers.

## Trace output policy

To save a trace and check it later:

```sh
RUN_DIR=$(mktemp -d "${TMPDIR:-/tmp}/dromograph.XXXXXX")
./dromograph run examples/demo.json "$RUN_DIR/demo.json"
./dromograph replay "$RUN_DIR/demo.json"
```

A trace holds the workflow and its events. Replay simulates the workflow again and compares every event. This detects changes, but it does not prove who wrote the file.

New traces have version 3, which added recorded attempts and the `wait` event. Traces of versions 1 and 2 still replay and open, but cannot have a `history`. What-ifs on a version 1 trace keep its draw: (seed mod 100 + 7 × task position + 41 × earlier attempts) mod 100, with positions counted from 0. Those failures are correlated, so the pass rates of a version 1 trace can be far too high or too low. For independent failures, run `tries` on the workflow file.

Choose a new path each time, outside temporary storage if you want to keep the trace. Dromograph refuses any path that exists, including symlinks and other names for the input file. It writes the trace to a staging file that only you can read, then publishes it with a hard link, so readers never see a partial trace. The filesystem must support hard links.

For a trace named `NAME`, you can find two other files beside it:

- `.NAME.lock` coordinates writers and stays after the run. Leave it in place. The lock does not recognize two names for the same path.
- `NAME.dromograph-part` is the staging file. It remains only if a run was interrupted, and it blocks new traces with that name. Choose another name, or delete it when no run is writing.

Use a directory you trust. This does not protect against hostile changes to the directory, or guarantee that a trace survives a power loss.

Blood commands can warn that they ignore `.blood/` as a store. Blood 0.0.23 keeps its state in the user cache, so the warning is harmless.

## MCP tools

`./dromograph mcp` serves newline-delimited JSON-RPC on stdin and stdout. It opens no network connection and reads or writes no files. All data is passed inline.

| Tool | Arguments | Result |
| --- | --- | --- |
| `validate` | A workflow | Whether the workflow is valid |
| `simulate` | A workflow | The complete trace |
| `explain` | A workflow | The attempts that decided the finish time, with reasons |
| `forecast` | A workflow | Pass counts out of 1,000 and finish times for each pool size, the best size, and the seeds of the first 20 tries that fail now |
| `replay` | A trace | Whether the trace replays |

The workflow or trace object is the arguments object itself. Results contain `structuredContent` and the same data as JSON text.

The limits are 131,072 bytes per input line and 32 tasks. `simulate`, `explain` and `replay` accept up to 256 events, and `simulate` returns up to 48,000 bytes of trace.

The server supports clients that use the 2025-06-18 and 2025-11-25 handshakes, and stateless 2026-07-28 requests. To add it to a client, set the command to the absolute path of the executable and the arguments to `["mcp"]`. You can also try it without a client:

```sh
python3 - <<'PY' | ./dromograph mcp
import json
from pathlib import Path

messages = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "demo", "version": "1"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
        "name": "simulate", "arguments": json.loads(Path("examples/demo.json").read_text())}},
]
for message in messages:
    print(json.dumps(message))
PY
```

Response 3 holds the trace in `result.structuredContent`. [The smoke test](tests/smoke.py) has requests for every tool.

## SVG export

```sh
./dromograph diagram examples/demo.json > demo.svg
```

The shell replaces an existing `demo.svg`, so choose a new name to keep the old one. The limits are 24 tasks and 256 events. Each task has a numbered lane. Punctuation in task names becomes an underscore, except for hyphens.

## Session inspection

```sh
./dromograph pi examples/pi.jsonl
./dromograph codex examples/codex.jsonl
```

These commands print the position and category of each record in a Pi or Codex session file, and never its content. Records they do not recognize appear as `unknown`. Sessions have no scheduling data, so they cannot be simulated or replayed. Use synthetic or sanitized files only. Dromograph never searches for session directories.

## How it is built

The source is in `src/`, with the Blood tests beside it. The smoke tests are in `tests/`.

| File | Role |
| --- | --- |
| `main.blood` | Commands and exit status |
| `model.blood` | Workflow and event types, validation, and how times are written |
| `engine.blood` | The scheduler and the failure draw |
| `trace.blood` | The trace format, its versions and replay |
| `publish.blood` | Safe trace writes |
| `insight.blood` | Attempts, waits and the chain that decided the finish time |
| `tries.blood` | The sweep over tries and pool sizes |
| `viewer.blood` | State, what-ifs, playback, wording and colors for both viewers |
| `terminal.blood`, `desktop.blood` | Layout and input for each viewer |
| `actions.blood` | The GitHub Actions import |
| `diagram.blood`, `protocol.blood`, `imports.blood` | SVG export, MCP tools and session inspection |

The scheduler moves a virtual clock to the next completion, timeout or cancellation, so results do not depend on the speed of the computer. It evaluates attempts that end together through Blood's `Tasks` effect, then commits their results in file order.

The sweep gives each thread a pool size and runs the same scheduler inline there, using Blood's deterministic `Tasks` layer. This is why threaded and single-threaded output match.

## Checks

```sh
blood test
blood check
blood lint
blood build
python3 tests/smoke.py
```

Build before the smoke tests, because they run the built program.

## Implementation and evidence

| Evidence | What it covers |
| --- | --- |
| 200 sampled histories | Order, attempts, retries, capacity, budget, cancellation and final states of a three-task workflow |
| 128 enumerated inputs | The same rules for every input in a 7-bit set of three-task workflows |
| An 11-state abstract model | Both completion orders and cancellation around a task with two dependencies |
| 400 sampled histories with recorded attempts | The same rules when attempts wait for a runner, fail, or get no runner |
| 800 sampled histories, half with recorded attempts | The deciding chain covers every tick from zero to the finish |
| Timelines worked out by hand | Every event for a recorded pass, failure, missing runner, timeout and cancelled wait |
| Exact probabilities | Pass rates within 4.5 points for three independent tasks and for one task with a retry |
| Odds worked out by hand | Pass counts, median and p95 for one workflow with the version 1 draw |
| Threaded and inline sweeps | Identical results for one workflow |
| Headless viewer tests | What-ifs, playback, window buttons, keys and dragging, and the 80×24 terminal layout, also with waits for a runner and for an import with its repository name |
| Headless tooltip tests | A tooltip below its button that moves nothing, text that follows the state, and none on a control that the tour blocks |
| Headless tour tests | The Tour button, arrows and `Esc`, one highlighted and one dimmed control, a layout that does not move, and all five cards inside a 1240×800 window with a full chart |
| Time formats | Clock times and durations for an import, ticks for other workflows, and refusal of a `source` with control characters |
| Smoke tests | Saved traces of versions 1 and 2, the failure draw and the choice of recorded attempts against a separate Python version, trace files with six competing writers, MCP requests and limits, reports, SVG export, the import of synthetic GitHub Actions runs with every kind of recorded attempt, its warnings and refusals, its repository name and what happens without one, errors on stderr with an empty stdout and the next command, `--help`, and the terminal viewer when its pseudo-terminal closes |

These tests do not prove the scheduler correct for every workflow. The abstract model checks its own rules, not the scheduler code. No automated test sends input to the live window or to a real terminal.

## Limits

This is an experimental tool. Blood is pre-alpha, with known ownership gaps and unaudited TLS and cryptography, so use small local files that you trust.

## License

[MIT](LICENSE)
