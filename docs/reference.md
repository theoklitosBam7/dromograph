# Dromograph reference

The [README](../README.md) shows how to install Dromograph and read a result. This page has the details. Commands with a path in `examples/` need a copy of the repository, and run from its root.

- [Commands](#commands)
- [Viewing runs](#viewing-runs)
- [Tries and pool sizes](#tries-and-pool-sizes)
- [What to fix first](#what-to-fix-first)
- [Change one job](#change-one-job)
- [Find the best change](#find-the-best-change)
- [Pull request reports](#pull-request-reports)
- [GitHub Actions import](#github-actions-import)
- [Flow files](#flow-files)
- [Trace output policy](#trace-output-policy)
- [MCP tools](#mcp-tools)
- [SVG export](#svg-export)
- [Session inspection](#session-inspection)

## Commands

`FLOW` is a [flow file](#flow-files), `TRACE` is a saved run and `RUN` is either one. `FLOW` and `RUN` can also be the word `example`. If you have a file with that name, write `./example`.

| Command | Result |
| --- | --- |
| `run FLOW [TRACE]` | Prints the events. With a second path, also saves a trace to that new file |
| `explain RUN` | Prints [what to fix first](#what-to-fix-first), then the attempts that decided the finish time, and why each one started when it did |
| `tries RUN` | Simulates 1,000 tries for each pool size, and prints pass rates and finish times |
| `improve RUN [JOB CHANGE...]...` | Tests changes to every job, one at a time, and [lists those that help most](#find-the-best-change), on top of the changes you give |
| `what-if RUN JOB CHANGE... [JOB CHANGE...]...` | [Changes one job](#change-one-job) or [several](#change-several-jobs), and compares all 1,000 tries before and after |
| `tui RUN...` | Opens one or more runs in the terminal viewer |
| `gui RUN...` | Opens one or more runs in the macOS window |
| `replay TRACE` | Checks a trace and prints its events |
| `diagram RUN` | Writes a sequence diagram to stdout as SVG |
| `github` | Lists the workflows of the repository you are in |
| `github NAME [FILE]` | Reads the recent runs of that workflow, or of the workflow of a run if `NAME` is a run ID, and opens them in the window. With `FILE`, saves a flow file there instead. See [GitHub Actions import](#github-actions-import) |
| `github NAME since=DAY` | [Compares the runs](#compare-two-periods) before a day with the runs since. `actions` takes `since=DAY` as its last argument |
| `actions WORKFLOW JOBS [HISTORY...]` | Prints a flow file made from a finished [GitHub Actions run](#github-actions-import). Job lists of more runs add recorded waits and failures |
| `mcp` | Serves the [MCP tools](#mcp-tools) on stdin and stdout |
| `pi FILE`, `codex FILE` | Lists [event categories](#session-inspection) from a session file |
| `example` | Prints the built-in example, to save and edit it |
| `help` | Prints the commands; `--help` and `-h` do the same |
| `help github` | Prints how to import your own GitHub Actions runs, also step by step |
| `version` | Prints the version; `--version` does the same |

Exit status 0 means the command worked, even if the simulated workflow failed. Status 2 means bad usage, an unreadable or invalid file, a trace that does not replay, a GitHub Actions run that cannot be imported, or a diagram over its limits. `tui` returns 1 if its input or output is not a terminal, or if a terminal error stops it. `mcp` returns 1 if the server fails.

Error messages go to stderr, so redirected output never contains them. They name the file, and where possible the command to run next. `tries` also writes its elapsed time to stderr.

## Viewing runs

The Tour button or `?` starts five short steps that explain the run in the window. The left and right arrows move between the steps, and `Esc` ends the tour. Only the highlighted controls respond until then. Changes you make in the last two steps stay as a what-if.

Both viewers open with the same lines as `explain`. A terminal with fewer than 28 rows leaves out the `Then` line, which you can see with `f`. A file that is not from GitHub Actions has no repository, so its file name is the title. Its times are in ticks, such as `t+34` for a point in time. An imported run uses hours, minutes and seconds.

Below that, the viewers draw one lane per task on the simulated clock:

- A heavy line is an attempt that decided the finish time. The window joins these attempts into one line from the start to the end.
- A thin line is an attempt that did not affect the finish time.
- An amber dotted line is time a task was ready but had to wait for a worker, units or a [runner](#recorded-attempts). It is heavier where a wait for a runner decided the finish time.
- Red marks a failure, amber a timeout and blue a cancellation. The terminal also ends these attempts with `✗`, `!` and `/`, so it stays readable with `NO_COLOR`.
- Attempts that start after the playhead are dimmed.

Changing the workers, units, try or [one job](#change-one-job) simulates the workflow again as a what-if, on the same time scale as the opened run. The opened run never changes. Further changes add to the same what-if, and undo removes all of them. When a what-if changes the workers, units or a job, the window compares the results of all 1,000 tries before and after. What-ifs are not saved.

| Action | Terminal | Window |
| --- | --- | --- |
| Play or pause | `space` | Play, or space |
| Step back or forward | `h` `l`, or left and right arrows | Previous and Next, or left and right arrows |
| Go to the start or end | `g` `G` | Start and End, or the Home and End keys |
| Go to any time | | Click or drag on the chart |
| Workers up or down | `w` `W` | + and − |
| Units up or down | `c` `C` | + and − |
| Next or previous try | `s` `S` | + and − |
| Choose a job to change | | Click its name beside the chart |
| Change the time, runner, failures or needs of that job | Use `what-if` | The controls below "Change a job" |
| Next failing try | `n` | Show the next failing try |
| All tries and pool sizes | `f`, then click a try or a size | Always shown; click a try or a size |
| List the changes that help most | Use `improve` | Best changes, then click a change. Back to the chart or `Esc` closes the list |
| Undo the what-if | `0` | Undo changes |
| Next file, including the what-if | `r` | Next file |
| Start or end the tour | | Tour or `?`, then End tour or `Esc` |
| Quit | `q` | Close the window |

In the window, rest the pointer on a button, a try or a pool size to see what a click does, with its key if it has one. On a try or a pool size, the tooltip also shows the result.

Units move to the next capacity in the pool size table, which can be more than one unit away. An imported run has no real units, costs or budget, so Dromograph hides them. They appear if you give a task other `units` or another `cost` in the file, or set `capacity` below the number of tasks.

The terminal needs at least 80×24. If the tasks do not fit, the lanes follow the task at the cursor.

## Tries and pool sizes

A try is one simulated run of the workflow. Its number is the `seed` in the flow file, and the same number always gives the same result. The `tries` command runs tries 0 to 999 for each pool size. The viewers draw the first 100, and their pass rates cover all 1,000.

A pool size is a number of workers and units. The command finds the most workers and units the workflow uses when neither is limited. It then simulates up to eight evenly spaced values of each, plus the current ones. Small workflows get every size in that range. Larger ones get a sample, so a size between two rows can be better than the reported best.

The best pool has the most passing tries, then the earliest time within which 95% of them finish, then the fewest workers, then the fewest units. Finish times cover passing tries only, so compare them between sizes with similar pass counts.

A pass rate is an estimate. For 95 of every 100 workflows it is within about 3 points of the exact rate for the simulated model. For example, three tasks that each fail 30% of the time pass together 34.3% of the time, and Dromograph reports about 34%. Every pool size uses the same tries, so a difference between two sizes comes from the pool and not from different draws.

The model assumes that failures are independent. Real failures often have a shared cause, such as a network outage, so a real pass rate can differ even if every `fail_pct` is correct.

On a 10-core Apple Silicon Mac, the 1,000 tries at 40 pool sizes for `examples/release.json` take 1 to 2 ms, or about 5 ms with `BLOOD_THREADS=1`. The output is identical.

## What to fix first

`explain`, both viewers and the MCP tool `forecast` summarize all 1,000 tries in two lines:

- **Fix first** names the job that fails in the most failing tries. A failure that a retry repairs does not count. The reason `no runner` or `timeout` appears if it explains more than half of those failures. If most failing tries end at the `cancel` time or run out of budget, the line says that instead.
- **Then** names the job that takes the most time in the tries that pass. It counts only time that decided the finish, together with waits for a runner and retries. The average is over all passing tries, so it can differ from the time within which half of them finish.

If every try passes, `Fix first` names the slowest job. If none pass, there is no `Then` line.

`explain` ends with a table of the jobs that fail a try or decide a finish time. Several jobs can fail in the same try, so the `fails` column can add up to more than 100%. The times add up to the average finish time, apart from rounding. In the window, and in a terminal with at least 28 rows, a line below the chart gives the same counts for the job at the cursor.

The table shows where time and failures are, not what a change saves. When you make the slowest job faster, another job can take its place. [Change that job](#change-one-job) in the simulation first.

## Change one job

`what-if` changes one job and compares all 1,000 tries before and after:

```sh
dromograph what-if example build runner=at-once
```

```text
What if build gets a runner at once?

                     now           changed
tries that pass      42.5%         65.1%
half finish within   6 min 13 s    6 min 10 s
95% finish within    10 min 15 s   6 min 15 s
```

Below that, it prints [what to fix first](#what-to-fix-first) after the change. A part of the job name is enough if only one job matches, in upper or lower case. You can give several changes for the job:

| Change | Example in real life | What the simulation does |
| --- | --- | --- |
| `time=50%` | Add a cache, split the tests or use a faster machine | Scales the run time of every attempt, from 10% to 200%. Waits stay the same |
| `runner=at-once` | Use another type of runner | Removes the waits. An attempt that got no runner repeats a passing one |
| `failures=none` | Repair a flaky test | An attempt that failed on a runner repeats a passing one. Without recorded attempts, `fail_pct` becomes 0 |
| `skip="JOB"` | Remove a line from `needs` | The job no longer waits for that job, and still runs if that job fails. Use it again to skip another need |

If the job never passed, the replaced attempts pass with its `ticks` as their run time. A change that cannot do anything is refused, such as `runner=at-once` for a job without recorded waits.

The window has the same changes below "Change a job". It starts with the job from `Fix first`, or from `Then` if most failing tries end at the `cancel` time or run out of budget. Click a name beside the chart to choose another job. Changes to several jobs add up. The runner and failure controls appear only if the job has such attempts. If a job has more needs than fit, the window shows the first ones, and `what-if` accepts all of them.

Test a change this way instead of editing `history`. Each try selects a recorded attempt by its position, so a shorter `history` gives the tries different attempts, and an empty one also removes the failures and waits. `what-if` replaces attempts in place, so the difference comes from your change.

The result is an estimate from past runs. It assumes that a faster job is faster by the same share in every attempt, and it does not show the cost of a change. For example, a job that no longer needs the tests also uses runner time when the tests fail.

### Change several jobs

Write each job with its changes after it:

```sh
dromograph what-if example build runner=at-once windows failures=none
```

In the example, all 1,000 tries then pass. The results compare the workflow with all changes to the workflow without any. A word that is not a change starts the next job, so put quotes around a job name with spaces. If you name a job twice, its changes combine, and a new time replaces the earlier one.

## Find the best change

`improve` tests every single change and lists up to five in each of two lists:

```sh
dromograph improve example
```

```text
More tries pass:
    pass    saved   sooner     half      95%   change
   42.5%        -        -     6:13    10:15   now
   65.1%     1:48     100%     6:10     6:15   build gets a runner at once
   64.4%        -        -     6:13    10:15   Test on windows-latest never fails on a runner
```

To look for the best second change, give the first one to `improve`, in the same form as for [`what-if`](#change-several-jobs):

```sh
dromograph improve example build runner=at-once
```

The first row then has the results with your changes, and each other row adds one change to them. The last line of the output is this command, ready to run, for the first change in the lists.

The second list, `Passing tries finish sooner`, has the same columns. It leaves out changes that lower the pass rate.

For each job, it tests `time=50%`, `runner=at-once` if the job has recorded waits, `failures=none` if it can fail on a runner, and `skip` for each need. These are the changes of [`what-if`](#change-one-job), and `pass`, `half` and `95%` are the same results. The other two columns compare each try with itself, and count only tries that pass before and after the change:

- `saved` is the average time saved, and orders the second list. A change that saves less than half a second or half a tick on average does not count as sooner.
- `sooner` is the share of those tries that finish sooner. A large `saved` with a small `sooner` comes from a few slow tries. In the runs of one real project, a single wait of 65 minutes put a job at the top of the list, but only 5% of tries finished sooner.

In the window, **Best changes** shows the same two lists in place of the chart, with the same results. A click on a change opens it as a what-if. If a what-if is already open, the list starts from it: the first row has the results with your changes, and a click adds to them. In this way you can look for the best second change after the first. Any other change closes the list, because its results no longer fit. A long search runs in parts, so you can close it before it ends.

Read the lists as a place to start:

- **Half the time is a test value.** Dromograph does not know which jobs you can make faster, or by how much. Use `what-if` with a time that you expect.
- **A need can have a good reason.** The job can use files from the other job, or it must not start before the tests pass, such as a release. A job that only collects results must wait for the others.
- **The savings do not add up.** Each change is tested alone. After you make one, another job can take its place, so run `improve` again with that change.

The command simulates 1,000 tries for each change. A workflow with 77 jobs and 229 changes takes about 1 second. Thousands of needs can take 20 seconds.

## Pull request reports

Write `format=markdown` as the last argument to get a report that you can paste into a pull request or an issue. It works with three commands:

```sh
dromograph improve flow.json format=markdown
dromograph what-if flow.json build runner=at-once format=markdown
dromograph github "CI" since=2026-12-22 format=markdown
```

Use `improve` in an issue, to discuss which change to make. Use `what-if` in the pull request that makes a change, to show what you expect from it. Use `since=DAY` after the merge, with the day of the merge, to show what happened. `actions` accepts it too, after [`since=DAY`](#compare-two-periods).

The report has the same results as the plain text, with tables. For `improve`, it leaves out the commands to run next, because they contain the path of your file. Its title says that they are simulated. Dromograph only prints it, so copy it with `| pbcopy`, or post it yourself with `| gh pr comment --body-file -` or `| gh issue create --title "TITLE" --body-file -`. It names your repository, branch and jobs, so check it before you share it.

Job and branch names are shown as code. GitHub therefore notifies nobody if a name contains `@someone`, and makes no link from `#12`.

## GitHub Actions import

`dromograph github NAME` needs [`gh`](https://cli.github.com), signed in, and a clone of your repository. It takes the newest run of that workflow that passed without a rerun, adds the recorded waits and failures of the 60 most recent runs, and opens the window. The flow file is temporary, so give a file name to keep it: `dromograph github "CI" flow.json` saves the file and does not open the window.

To choose the run yourself, give its ID in place of the name. `gh run list` shows the IDs, and the ID is also the number in the address of the run on GitHub. The simulation then has the jobs and dependencies of that run. If the run has reruns, Dromograph reads its first attempt.

The flow file holds the names of the repository, workflow, branch and jobs, so check it before you share it.

### What `dromograph github` can access

- It runs `gh`, which owns your sign-in. Dromograph never asks for your token and does not store it.
- It only reads: the list of workflows, the list of runs, one run, its workflow file and the job lists. It changes nothing on GitHub and uploads nothing.
- It starts `gh` directly and not through a shell, so a workflow or file name cannot run a command. Each request stops after 60 seconds or 8 MB. If GitHub has a server error, Dromograph asks for a job list, or for the runs of a day, up to three times.
- It runs the first `gh` in your `PATH`, as your shell does.
- The other commands and the [MCP server](#mcp-tools) use no network and start no program.

### How a run becomes tasks

One tick is one second. Each job or matrix variant becomes a task, and `needs` becomes `deps`. A task lasts from the end of its last need to the end of the job, so it includes the wait for a runner. Workers and units start at the number of tasks, so nothing limits the run at first. `fail_pct` is 0, because failures come from the [recorded attempts](#recorded-attempts). If you import one run without a history, every job passes, because one run cannot show how often a job fails.

- **Skipped jobs** have no task. The jobs after them take over their needs.
- **Failed and cancelled jobs** in the chosen run keep their task and repeat their recorded attempts, like any other job. If none of those attempts can be used, or there is no history, the job **passes in the simulation** with its recorded time. A warning names it, and also names the jobs that were skipped after it.
- **Long waits** of more than 60 seconds give a warning if the job has no recorded attempts to repeat. If all your runners were busy, a simulation with fewer workers counts that wait twice.
- **Reusable workflows** give one task for each job that ran, but the import does not read the dependencies between those jobs.

GitHub creates a job when its needs have ended. The import refuses a run if a job was created more than 5 seconds from that time, if a job name does not match the workflow file, or if the run is a rerun. A rerun mixes the times of several attempts, so `dromograph github` reads the first attempt. By hand, save it from `runs/RUN_ID/attempts/1/jobs`.

The import accepts up to 100 jobs. Without changes, the simulated finish normally equals the real one. That shows that the import is consistent, not that a predicted change is correct. Job times also vary between runs, so one run can point at the wrong job.

### Recorded attempts

One finished run hides long waits for a runner and jobs that never got one. The import therefore reads the job lists of more runs, and each simulated attempt repeats one recorded attempt of the job with the same name: its wait, its duration and its result.

The built-in example has run 1001, then run 1002 with its rerun.

| Recorded attempt | Use |
| --- | --- |
| Passed | A pass, with its wait and duration |
| Dropped: cancelled after 15 minutes without a runner | A failure after that wait |
| Temporary: failed, then passed in a rerun of the same run | A failure |
| Defect: failed and never passed in that run | Left out, because it is probably not chance. If the job never passed, its defects count, so it always fails |
| Cancelled for another reason | Left out |
| Copied by GitHub into a partial rerun | Left out, because it is a duplicate |

A job with `continue-on-error` can fail without failing the run, so its temporary failures and defects count as passes, with their real duration. A warning names it. The setting can be an expression of the form `${{ matrix.os == 'windows-latest' }}`. It is checked for each variant, if the YAML file lists the values of `os` and the job name shows one of them. Any other expression counts as true for every variant. A dropped attempt still counts as a failure.

The import prints these counts for each job to stderr, with the middle and longest wait of the passes. It warns about jobs that never passed and jobs with fewer than 30 attempts to repeat, and uses at most the newest 200, or the newest 200 of each period in a [comparison](#compare-two-periods). The job list does not say why GitHub cancelled a job, so a drop is recognized by its missing runner and its time, 895 to 910 seconds.

Keep these limits in mind:

- **The period matters.** Runner shortages come and go, and old runs do not predict the next one. [Compare two periods](#compare-two-periods) to see a change.
- **Attempts are independent here.** In a real shortage, a rerun is likely to wait too, so real results can be worse.
- **Retries start at 0.** A simulated retry starts at once, but on GitHub someone must restart the job after the run ends.
- **Rates can be too low.** Failures that nobody reran, and waits that someone cancelled, are left out.

A job holds its worker while it waits for a runner. To test a faster job or another runner, [change the job](#change-one-job) and leave its `history` as it is.

### Compare two periods

`since=DAY` compares the runs that started before a day with those that started on that day or later. It prints a report, and does not open the window or save a flow file:

```sh
dromograph github "CI" since=2026-12-22
dromograph actions ci.yml jobs.json runs/*.json since=2026-12-22
```

The report starts with the pass rate of each period and the number of recorded runs behind it. Then it gives the finish times, the days on which the first and last runs started, what to fix first in each period, and the recorded attempts that failed.

`github` reads up to 200 completed runs for each period. If a period has more, it chooses them like this and says so:

- **Before the day**, it spreads 200 runs over the last 14 days. If the newest 200 already go back at least that far, it takes those.
- **Since the day**, it spreads 200 runs over all days until the newest run.

A day with more runs gives more of the 200. GitHub lists at most 1,000 runs for one search, so Dromograph searches each day separately. If more than 14 days have passed since the day, it searches 14 equal parts of that time. A part with more than 1,000 runs gives only its newest 1,000 to choose from.

The row `runs started` shows the days. The largest download is about 700 requests and can take a few minutes. GitHub normally permits 5,000 requests in an hour.

- **Both periods simulate the same run.** Its jobs and needs stay the same, and only the recorded attempts differ. The comparison does not show the effect of a job that you added, removed or renamed.
- **A run belongs to the day on which it started**, in UTC. A rerun on a later day stays with its run.
- **A run counts if at least one of its attempts can be used.** A job can have fewer attempts than its period has runs, so look at the counts for each job too.
- **Each job uses at most its newest 200 attempts from each period.** Reruns count too, and a warning names the jobs that had more.
- **A job with attempts in one period only** uses all of them in both. Without attempts it would always pass, and its period would look better than it was. The report names these jobs.
- **Few runs give uncertain rates.** Below 30 runs in a period, the report says that a difference can be chance. More runs do not prove the cause of a difference either.

A flow file does not keep the days of its attempts, so you cannot compare the periods of a saved file.

### Import by hand

`dromograph help github` prints each step as `gh` commands that you can paste. They save the workflow's YAML file and the job lists. `actions` then turns those files into a flow file, and makes no network request itself.

- The first job list supplies the tasks and dependencies, so choose a run in which every job passed. Its own attempts count too.
- The order of the other job lists does not matter, and a job that appears twice counts once. Save them with `filter=all`, which includes the reruns.
- The output from `gh run view --json jobs` does not work, because it leaves out the time when GitHub created each job.

## Flow files

A flow file is JSON that describes one workflow for Dromograph. It is not the YAML file that GitHub runs. `dromograph github` and `actions` write flow files, and you can also write one by hand. Start from one that works, such as `dromograph example > flow.json`.

[The demo](../examples/demo.json) is a small complete flow file. Every field is required except `source` and `history`, unknown fields are rejected, and numbers are unsigned integers.

| Field of the file | Meaning |
| --- | --- |
| `source` | Optional. The GitHub Actions run behind the workflow: `repository`, `workflow`, `run`, `branch` and `date`. `actions` fills it in. With it, one tick is one second, and Dromograph shows times in hours, minutes and seconds |
| `seed` | The number of the try; selects the failure draws and recorded attempts |
| `workers` | Most attempts that can run at once; at least 1 |
| `capacity` | Most units that running attempts can use together; at least 1 |
| `budget` | Most that all attempts can cost together |
| `cancel` | Tick at which the run is cancelled; 0 means never |
| `tasks` | 1 to 128 tasks; when several are ready, the first in the file starts first |

| Field of a task | Meaning |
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

[`examples/release.json`](../examples/release.json) is a release pipeline with a deadline at tick 40. It passes on try 27, which it opens with, but only about half of all tries pass. In either viewer, go to the next failing try, which is 28, then raise the units from 6 to 8. That try now passes in 38 ticks.

## Trace output policy

To save a trace and check it later:

```sh
RUN_DIR=$(mktemp -d "${TMPDIR:-/tmp}/dromograph.XXXXXX")
dromograph run examples/demo.json "$RUN_DIR/demo.json"
dromograph replay "$RUN_DIR/demo.json"
```

A trace holds the flow and its events. Replay simulates the workflow again and compares every event. This detects changes, but it does not prove who wrote the file.

New traces have version 3, which added recorded attempts and the `wait` event. Traces of versions 1 and 2 still replay and open, but cannot have a `history`. What-ifs on a version 1 trace keep its draw: (seed mod 100 + 7 × task position + 41 × earlier attempts) mod 100, with positions counted from 0. Those failures are correlated, so the pass rates of a version 1 trace can be far too high or too low. For independent failures, run `tries` on the flow file.

Choose a new path each time, outside temporary storage if you want to keep the trace. Dromograph refuses any path that exists, including symlinks and other names for the input file. It writes the trace to a staging file that only you can read, then publishes it with a hard link, so readers never see a partial trace. The filesystem must support hard links.

For a trace named `NAME`, you can find two other files beside it:

- `.NAME.lock` coordinates writers and stays after the run. Leave it in place. The lock does not recognize two names for the same path.
- `NAME.dromograph-part` is the staging file. It remains only if a run was interrupted, and it blocks new traces with that name. Choose another name, or delete it when no run is writing.

Use a directory you trust. This does not protect against hostile changes to the directory, or guarantee that a trace survives a power loss.

## MCP tools

`dromograph mcp` serves newline-delimited JSON-RPC on stdin and stdout. It opens no network connection, starts no program, and reads or writes no files. All data is passed inline.

| Tool | Arguments | Result |
| --- | --- | --- |
| `validate` | A workflow | Whether the workflow is valid |
| `simulate` | A workflow | The complete trace |
| `explain` | A workflow | The attempts that decided the finish time, with reasons |
| `forecast` | A workflow | Pass counts out of 1,000 and finish times for each pool size, the best size, the seeds of the first 20 tries that fail now, and [what to fix first](#what-to-fix-first) with the counts for each job |
| `improve` | `flow`, and optionally `made` | [The best changes](#find-the-best-change): up to five that make more tries pass (`more_pass`) and up to five that save the most time (`finish_sooner`). Each has the results after it, and a `change` for `what_if` or `made` |
| `what_if` | `flow`, `job` and at least one of `time`, `at_once`, `no_failures` and `skip`, and optionally `made` | The results of 1,000 tries before and after [the change](#change-one-job), and what to fix first after it |
| `replay` | A trace | Whether the trace replays |

The arguments object is the content of a [flow file](#flow-files) or a trace, except for `improve` and `what_if`. There, `flow` holds the flow file, and `job` and the list `skip` need complete names. `time` is a number from 10 to 200, and `at_once` and `no_failures` are true or false. Results contain `structuredContent` and the same data as JSON text.

The optional list `made` holds changes that are already chosen, to one or more jobs. Each entry has a `job` and the same fields as a change in `what_if`:

```json
{
  "flow": {},
  "made": [{"job": "build", "at_once": true}],
  "job": "Test on windows-latest",
  "no_failures": true
}
```

Put the content of the flow file in `flow`. In both tools, `before` includes the changes in `made`. `what_if` then tests one more change, and `improve` looks for the best next one. To add changes one after another, put the `change` of a result in `made` and call `improve` again. Changes to the same job combine. A new `time` replaces the earlier one and always counts from the recorded time, so 50 and then 80 gives 80%. To go back to the recorded time, leave the earlier `time` out of `made`. A change that `made` already has is refused.

The tools accept the same workflows as the commands, with up to 128 tasks. These limits also apply:

- An input line can have up to 1,048,576 bytes. That is enough for 128 tasks with 200 recorded attempts each, if the JSON has no extra spaces.
- `simulate`, `explain` and `replay` accept up to 1,024 events.
- `simulate` returns up to 48,000 bytes. A trace repeats the workflow with its recorded attempts, so an imported run is often too large. Use `explain` or `forecast` for it.
- `improve` tests up to 2,000 changes, because the server answers one call at a time. Only a workflow with more than 1,600 needs has more. Use `what_if` for single changes, or the `improve` command, which has no such limit. The command also reads the file itself, so an agent that can run commands does not have to send a large workflow.

The server supports clients that use the 2025-06-18 and 2025-11-25 handshakes, and stateless 2026-07-28 requests. To add it to a client, set the command to the absolute path of the program, such as `/Users/you/.local/bin/dromograph`, and the arguments to `["mcp"]`. You can also try it without a client:

```sh
python3 - <<'PY' | dromograph mcp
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

Response 3 holds the trace in `result.structuredContent`. [The smoke test](../tests/smoke.py) has requests for every tool.

## SVG export

```sh
dromograph diagram examples/demo.json > demo.svg
```

The shell replaces an existing `demo.svg`, so choose a new name to keep the old one. The limits are 24 tasks and 256 events. Each task has a numbered lane. Punctuation in task names becomes an underscore, except for hyphens.

## Session inspection

```sh
dromograph pi examples/pi.jsonl
dromograph codex examples/codex.jsonl
```

These commands print the position and category of each record in a Pi or Codex session file, and never its content. Records they do not recognize appear as `unknown`. Sessions have no scheduling data, so they cannot be simulated or replayed. Use synthetic or sanitized files only. Dromograph never searches for session directories.
