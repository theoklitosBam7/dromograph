# Dromograph

Dromograph simulates workflows to explain how long they take and how often they pass. It is also a showcase for the Blood language, so prefer Blood's own packages and effects over outside tools.

Everything is **simulated**: a workflow never runs a command, an agent or a network request. The program is offline except for `dromograph github`. Label results as simulated wherever a user sees them.

## Blood

The `.blood` files named below are in `src/`. Keep that folder flat, with each `*_tests.blood` file beside the source it tests.

Load the `blood` skill before editing `.blood` files. It describes 0.0.25, the version that this project pins. Its text can be newer than the release, so confirm signatures with `blood map --sig 'NAME.*'` and topics with `blood guide`.

Every command warns that it ignores `.blood/` as a store, which is harmless. That directory holds the user's own traces and notes, so leave it in place.

## Invariants

**Replay.** A saved trace replays only if `simulate` returns identical events for its version. A change to event order, event fields or the failure draw therefore needs a new `VERSION`, with every older version still replayable. `tests/v1-trace.json` and `tests/v2-trace.json` were saved by the programs of those versions, so never regenerate them. Read [flow files](docs/reference.md#flow-files) before changing `model.blood`, `engine.blood` or `trace.blood`.

**Tries.** Pass rates are estimates from seeds 0 to 999, so present them as estimates. Failures must stay independent across tasks and attempts. All pool sizes use the same seeds, which keeps comparisons between sizes fair.

**Deciding chain.** The chain from `study` accounts for every tick from zero to the finish, and each attempt starts when the one before it ends. The wait for a runner is part of an attempt, from `start` to `launch`. Any other new reason to wait in the scheduler needs a matching `Cause` in `insight.blood`.

**What to fix first.** `survey` adds up the deciding chains of all passing tries, so the `held` ticks of all tasks equal the total finish time. Every failing try counts for a task that failed for good, or else in `over_budget` or `cancelled`. It is a summary of all tries, so keep it apart from lines about the try on screen.

**Changed jobs.** Each try selects a recorded attempt by its position. `changed_job` in `change.blood` therefore replaces attempts in place, and keeps their number and order. Then a try differs only because of the change. The pool map depends on the changed jobs, so `ensure_atlas` compares the edits of the what-if.

**Determinism.** Threaded and inline runs give byte-identical stdout. Send host timing and error messages to stderr.

**Threads.** Use `Tasks` to split the 1,000 tries in `tries.blood`, and keep each try on one thread. One failure draw is too little work to hand over: `par_map` inside the old scheduler made `explain` up to twice as slow.

**Pool map.** `same_try` in `tries.blood` reuses the result of a larger pool when the most workers and units that the try used at once still fit. If the pool size starts to affect a try in any other way, `same_try` must check that too.

**Opened runs.** Viewers never modify an opened run. Changes go into the single what-if, which is always last in `readings`.

**Limits.** Costs, units and budgets may be close to the `u64` maximum. Divide before multiplying, or use saturating arithmetic. A flow has at most 128 tasks, and `Members` in `engine.blood` has one bit for each, so raise both limits together, with `maxItems` in the schemas in `protocol.blood`.

**Network.** Only `github.blood` starts a program, and only through `ask`: `gh`, with a fixed set of reads, each argument on its own, a time limit and a size limit. The user must ask for it with `dromograph github`. Leave the sign-in to `gh`. `std.sys.Process` stays out of the `needs` of everything else except `cli` and `github` in `main.blood`, above all `serve`, because an agent controls the MCP input.

## Where changes reach

- **Workflow or trace fields:** `protocol.blood` holds hand-written JSON schemas. Update them with the structs in `model.blood` and `trace.blood`.
- **Viewers:** read [Changing the viewers](docs/viewers.md) before you edit `viewer.blood`, `terminal.blood` or `desktop.blood`, and before you render, capture or send input to a viewer.
- **Words on screen:** the reader is new to Dromograph. Say "try" where the code says `seed`. A "flow file" is Dromograph's JSON and a "workflow file" is GitHub's YAML, in messages and docs alike. Put the title, origin and pass rate first in both viewers, `explain` and `tries`, then `fix_lines` where it is shown. Write every time with `at_time`, `duration` or `cell_time` from `model.blood`, which give clock times for a flow with a `source` and ticks for any other. Show units, costs and the budget only when `only_time` is false.
- **Job changes:** `what-if`, the window and the MCP tool `what_if` all use `changed_job`. The command and the tool refuse useless changes with `check_edit`; the window hides their controls instead. The terminal viewer has no controls for them by choice. `improve`, the window's Best changes and the MCP tool `improve` share `Search`, which tests them one at a time: when you add a kind of change, add it to `single_edits`, `merged`, `parse_edits` and `edit_words`, and to `Question`, `Change` and `CHANGE_FIELDS` in `protocol.blood`.
- **Pull request reports:** names come from other people's files, so put each one in `code_span`, and build table rows with `markdown_row`. `marked_flow` is only for writing sentences. Never simulate it, because names are part of the draws.
- **First steps:** an installed program has no repository beside it, so its messages must not point to `examples/`, the README or `docs/`. `guide.blood` holds the built-in example and the GitHub commands; in that text, indent commands only. After a change to the example files or the import, replace `EXAMPLE` with the new output of `actions`.
- **Version of the program:** it is in both `package.blood` and `main.blood`, and a release tag must match both. It is separate from the trace `VERSION`. Read [Releasing](docs/releasing.md) before you change it, and never push a tag without the user's approval.
- **Writing files:** all trace writes go through `publish.blood`, which refuses existing paths and aliases. Read the [trace output policy](docs/reference.md#trace-output-policy) before changing it.
- **MCP tools:** accept bounded inline data only, with no paths or file access. The limits are in [MCP tools](docs/reference.md#mcp-tools).
- **GitHub Actions import:** refuse a run instead of guessing its dependencies. The check against each job's `created_at` time is what catches a wrong workflow file. Pass every name from the files through `clean` before you print it. Only attempts that say something about chance go into a task's `history`; the table in [Recorded attempts](docs/reference.md#recorded-attempts) says which.
- **Session imports:** print only allowlisted event categories, never payloads. Use synthetic or sanitized fixtures.

## Verify

Run `blood test` while you edit. A code change is done when all of these hold:

1. This passes from the repository root. The smoke tests use the built binary, so build first.

   ```sh
   blood test && blood check && blood lint && blood build && python3 tests/smoke.py
   ```

2. You ran the changed command or viewer on `examples/release.json` and `examples/demo.json`. Write any traces to a new temporary directory.
3. For a viewer change, you looked at a render of each state you changed, and at an 80×24 terminal. [Rendering](docs/viewers.md#rendering) says how.
4. The docs match the new behavior. `docs/reference.md` owns the details, and `docs/development.md` says what each test covers and what it does not prove. `README.md` stays a short start for a new user. It holds the exact output of `explain example`, which the smoke tests compare, and `docs/assets/window.png` shows that example in the window.

If a CI run on a push found no Mac, so no step ran, do not restart it, unless you will tag that commit for a release. A run that started and then failed is a real result. [Checks](docs/development.md#checks) explains why.

## Commits

Use Conventional Commits for the subject line, such as `fix: keep the cursor in range`.
