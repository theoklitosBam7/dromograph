# Developing Dromograph

[`AGENTS.md`](../AGENTS.md) has the rules for changes. [Changing the viewers](viewers.md) has more for the window and the terminal viewer. The [reference](reference.md) describes the behavior that these files implement.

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
| `tries.blood` | The sweep over tries and pool sizes, and what to fix first |
| `change.blood` | Changes to one job, the comparison before and after, and the search for the best changes |
| `viewer.blood` | State, what-ifs, playback, wording and colors for both viewers |
| `terminal.blood`, `desktop.blood` | Layout and input for each viewer |
| `actions.blood` | The GitHub Actions import |
| `markdown.blood` | Names and tables for reports to paste into a pull request |
| `periods.blood` | The comparison of the runs before a day with those since |
| `github.blood` | The requests to GitHub through `gh` |
| `guide.blood` | The built-in example and the text of `help github` |
| `diagram.blood`, `protocol.blood`, `imports.blood` | SVG export, MCP tools and session inspection |

The scheduler moves a virtual clock to the next completion, timeout or cancellation, so results do not depend on the speed of the computer. It visits only the tasks that can start or end at that time, in file order. Attempts that end together are settled in file order too.

The sweep splits the 1,000 tries over the threads through Blood's `Tasks` effect and puts the results back in the order of the tries. This is why threaded and single-threaded output match. For each try, it starts with the largest pools, reuses scratch buffers and attempt-1 draws across pool sizes, and repeats a larger pool's result without a new simulation when the most workers and units that the try used at once still fit. The search for the best changes runs a baseline pass once, skips tries that a single change cannot alter, and tests the remaining tries in parallel across changes without cloning the workflow.

## Checks

`blood build` writes `./dromograph` in the repository and leaves an installed copy alone. The smoke tests need Python 3.

```sh
blood test
blood check
blood lint
blood build
python3 tests/smoke.py
```

Build before the smoke tests, because they run the built program.

GitHub Actions runs the same checks on each push, and on pull requests from forks to `main`, in `.github/workflows/checks.yml`. A run for a fork waits until the owner has read the change and approved the run. The workflow skips changes to only `docs/` and `AGENTS.md`. A change to `README.md` runs the checks, because the smoke tests compare its example with the program. The runner is a Mac with Apple Silicon, because the window and the installer need one. The workflow installs Blood from its release and checks the hash of the archive. When you change the Blood version in `package.blood`, change the version and the hash there too. For a release tag, the [release workflow](releasing.md) runs these checks and publishes the program that they built.

GitHub sometimes finds no Mac for a run, and cancels it after about 15 minutes. If no step ran, the result says nothing about the code, and you can ignore it when the checks passed on your Mac. Only the commit that you tag for a release needs a passed run. See [Releasing](releasing.md) to restart one.

Blood commands can warn that they ignore `.blood/` as a store. Blood 0.0.25 keeps its state in the user cache, so the warning is harmless.

## What the tests cover

| Evidence | What it covers |
| --- | --- |
| 200 sampled histories | Order, attempts, retries, capacity, budget, cancellation and final states of a three-task workflow |
| 128 enumerated inputs | The same rules for every input in a 7-bit set of three-task workflows |
| An 11-state abstract model | Both completion orders and cancellation around a task with two dependencies |
| 400 sampled histories with recorded attempts | The same rules when attempts wait for a runner, fail, or get no runner |
| 800 sampled histories, half with recorded attempts | The deciding chain covers every tick from zero to the finish |
| Summary of what to fix first | Exact failures, times and lines for one workflow with the version 1 draw, each reason in the text, exact equivalence between direct `survey` and event-based `study` across 8 sampled workflows with out-of-order needs, and for 12 sampled workflows that every try and every tick is counted. The smoke tests count the failures of two workflows separately |
| Changes to one job | Every replaced attempt worked out by hand, and a workflow in which only the tries without a runner change. The smoke tests calculate the pass count, median and p95 of two changed workflows separately, for `what-if` and the MCP tool, and check the refusals |
| The best change | The list of changes for one workflow, the time saved for tries worked out by hand, exact equivalence between `run_try_fast`/`run_override` and full simulation across 72 tasks (both bitset halves), and exact equivalence between fast `Search` and simulating every change from scratch, including pre-existing `made` edits, cancellation, tight budgets, and edits that introduce worker or unit contention. The smoke tests calculate the time saved and the share of tries that finish sooner separately for one change, for the command and the MCP tool, and check that `what_if` gives the same results for every change that the tool lists. They also check earlier changes in `made`: two to the same job, a new time, a second change to another job, and the refusals. For the commands, they check changes to several jobs, and run the printed command in a shell with a job name full of special characters |
| Timelines worked out by hand | Every event for a recorded pass, failure, missing runner, timeout and cancelled wait |
| Exact probabilities | Pass rates within 4.5 points for three independent tasks and for one task with a retry |
| Odds worked out by hand | Pass counts, median and p95 for one workflow with the version 1 draw |
| Threaded and inline sweeps | Identical results for one workflow |
| Pool map | Every pool size of 16 workflows matches its own 1,000 tries, simulated without the reuse of results |
| Headless viewer tests | What-ifs, playback, window buttons, keys and dragging, and the 80×24 terminal layout, also with waits for a runner and for an import with its repository name |
| Headless job change tests | Changes to two jobs in one what-if, the pool sizes after a change, steps back to the opened job, a click on a name in the chart, and a right column that fits with every control and 30 needs |
| Headless tests of the best changes | A click on a row opens a what-if with the results of that row, a second round with savings worked out by hand, a search that runs in parts and stops when the list closes, and the longest lists inside a 1240×800 window |
| Headless tooltip tests | A tooltip below its button that moves nothing, text that follows the state, and none on a control that the tour blocks |
| Headless tour tests | The Tour button, arrows and `Esc`, one highlighted and one dimmed control, a layout that does not move, and all five cards inside a 1240×800 window with a full chart |
| Time formats | Clock times and durations for an import, ticks for other workflows, and refusal of a `source` with control characters |
| GitHub command with a stand-in for `gh` | The exact requests, all of them reads, an import equal to the built-in example, the choice of a run without a rerun, a run chosen by its ID, the runs on each side of a day, 200 runs spread over a period with more, a second and third request after a server error, a file name with a space, private files, and refusals. It does not cover GitHub itself |
| Comparison of two periods | The number of runs, the days and the failed attempts of each period in the example, a pass rate near the one worked out by hand, jobs with attempts in one period only, a rerun on a later day, more than 200 attempts in each period, and the refusals |
| Pull request reports | The title, tables and lists of the three reports, and the same results as the plain text. Job names with backticks, `@`, `#` and a table separator stay code. The tests do not send a report to GitHub |
| Installer test | A build into a new directory with `CDPATH` set and an open `umask`, an update, a refusal to replace another file, and the installed program in an empty directory |
| Smoke tests | Saved traces of versions 1 and 2, the failure draw and the choice of recorded attempts against a separate Python version, trace files with six competing writers, MCP requests and limits, also with the largest workflow, reports, SVG export, the import of synthetic GitHub Actions runs with every kind of recorded attempt, its warnings and refusals, its repository name and what happens without one, errors on stderr with an empty stdout and the next command, `--help`, and the terminal viewer when its pseudo-terminal closes |

These tests do not prove the scheduler correct for every workflow. The abstract model checks its own rules, not the scheduler code. No automated test sends input to the live window or to a real terminal.
