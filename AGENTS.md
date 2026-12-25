# Dromograph

Dromograph simulates workflows to explain how long they take and how often they pass. It is also a showcase for the Blood language, so prefer Blood's own packages and effects over outside tools.

Everything is **simulated**: a workflow never runs a command, an agent or a network request. The program is offline except for `dromograph github`. Label results as simulated wherever a user sees them.

## Blood

Source files are in `src/`, without subfolders, and each `*_tests.blood` file is beside the source it tests. The `.blood` files named below are in that folder. `package.blood` stays in the root.

Load the `blood` skill before editing `.blood` files. It describes 0.0.22 and this project pins 0.0.23, so confirm signatures with `blood map --sig 'NAME.*'` and topics with `blood guide`.

Every command warns that it ignores `.blood/` as a store. The warning is harmless. That directory holds the user's own traces and notes, so leave it in place.

## Invariants

**Replay.** A saved trace replays only if `simulate` returns identical events for its version. A change to event order, event fields or the failure draw therefore needs a new `VERSION`, with every older version still replayable. `tests/v1-trace.json` and `tests/v2-trace.json` were saved by the programs of those versions, so never regenerate them. Read [flow files](docs/reference.md#flow-files) before changing `model.blood`, `engine.blood` or `trace.blood`.

**Tries.** Pass rates are estimates from seeds 0 to 999, so present them as estimates. Failures must stay independent across tasks and attempts. All pool sizes use the same seeds, which keeps comparisons between sizes fair.

**Deciding chain.** The chain from `study` accounts for every tick from zero to the finish, and each attempt starts when the one before it ends. The wait for a runner is part of an attempt, from `start` to `launch`. Any other new reason to wait in the scheduler needs a matching `Cause` in `insight.blood`.

**What to fix first.** `survey` adds up the deciding chains of all passing tries, so the `held` ticks of all tasks equal the total finish time. Every failing try counts for a task that failed for good, or else in `over_budget` or `cancelled`. It is a summary of all tries, so keep it apart from lines about the try on screen.

**Changed jobs.** Each try selects a recorded attempt by its position. `changed_job` in `change.blood` therefore replaces attempts in place, and keeps their number and order. Then a try differs only because of the change. The pool map depends on the changed jobs, so `ensure_atlas` compares the edits of the what-if.

**Determinism.** Threaded and inline runs give byte-identical stdout. Send host timing and error messages to stderr.

**Opened runs.** Viewers never modify an opened run. Changes go into the single what-if, which is always last in `readings`.

**Limits.** Costs, units and budgets may be close to the `u64` maximum. Divide before multiplying, or use saturating arithmetic.

**Network.** Only `github.blood` starts a program, and only through `ask`: `gh`, with a fixed set of reads, each argument on its own, a time limit and a size limit. The user must ask for it with `dromograph github`. Leave the sign-in to `gh`. `std.sys.Process` stays out of the `needs` of everything else except `cli` and `github` in `main.blood`, above all `serve`, because an agent controls the MCP input.

## Where changes reach

- **Workflow or trace fields:** `protocol.blood` holds hand-written JSON schemas. Update them with the structs in `model.blood` and `trace.blood`.
- **Viewers:** put state, wording and colors in `viewer.blood`, and only layout in `terminal.blood` and `desktop.blood`. Give each terminal color a matching shape or word, because `NO_COLOR` removes the color.
- **Words on screen:** the reader is new to Dromograph. Say "try" where the code says `seed`. A "flow file" is Dromograph's JSON and a "workflow file" is GitHub's YAML, in messages and docs alike. Put the title, origin and pass rate first in both viewers, `explain` and `tries`, then `fix_lines` where it is shown. Write every time with `at_time`, `duration` or `cell_time` from `model.blood`, which give clock times for a flow with a `source` and ticks for any other. Show units, costs and the budget only when `only_time` is false.
- **Job changes:** `what-if`, the window and the MCP tool `what_if` all use `changed_job`. The command and the tool refuse useless changes with `check_edit`; the window hides their controls instead. The terminal viewer has no controls for them by choice.
- **Tour:** its text is `tour_text` in `viewer.blood`. When you add, move or rename a control in the window, update the step that explains it, and add each new `Nav` to `responds` if a step needs it. `draw_tour` hangs the card from the section it explains, so keep the card free of fixed coordinates.
- **Tooltips:** draw a new window button with `press`, or with `note_hover` and `tip` in a row, and give its `Nav` a text in `hint` in `viewer.blood`. Texts in the right column must fit in `RAIL`, 316 points. The column is full at 800 points with a large pool map, so after you add a part to it, update the heights in `need_rows`.
- **First steps:** an installed program has no repository beside it, so its messages must not point to `examples/`, the README or `docs/`. `guide.blood` holds the built-in example and the GitHub commands; in that text, indent commands only. After a change to the example files or the import, replace `EXAMPLE` with the new output of `actions`. The version is in both `package.blood` and `main.blood`.
- **Desktop chart:** draw with `paint_rect` and `paint_text`. `v.canvas` drops everything past 256 strokes, and a 128-task run needs more.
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
3. For a viewer change, you looked at a render of each state you changed, and at an 80×24 terminal.
4. The docs match the new behavior. `docs/reference.md` owns the details, and `docs/development.md` says what each test covers and what it does not prove. `README.md` stays a short start for a new user. It holds the exact output of `explain example`, which the smoke tests compare, and `docs/assets/window.png` shows that example in the window.

### Rendering the viewers

- **Terminal:** run it in `tmux`. Agent shells often set `NO_COLOR`, so start it with `env -u NO_COLOR BLOOD_TERM_TRUECOLOR=1 ./dromograph tui FILE` to see colors.
- **Window:** the process also owns a blank 500×500 helper window. Select the 1240×800 window by size before you capture it.
- **Window input:** test it headlessly with `ui.Scene`, as `viewer_tests.blood` does. To test the live window, queue events from inside the process, as below.

### Sending input to the live window

macOS silently drops events posted from another process, such as with `CGEvent.postToPid`, when the app that runs your commands has no Accessibility permission. `CGPreflightPostEventAccess()` returns false in that case. Work without the permission, because it lets that app control every other app.

Events queued inside Dromograph need no permission:

1. Under `.amp/in/`, write a small Objective-C library with a constructor that uses `dispatch_after` on the main queue to wait about two seconds for the window.
2. In that block, find the 1240×800 window in `NSApp.windows`. Create each `NSEvent` with its `windowNumber` and send it with `[NSApp postEvent:event atStart:NO]`. Send a down and an up event for each key or click. Set both `keyCode` and `characters` for keys. Mouse locations start at the bottom left.
3. Build it with `clang -fobjc-arc -dynamiclib -framework AppKit`, then start the viewer with `DYLD_INSERT_LIBRARIES=/absolute/path/inject.dylib ./dromograph gui FILE`.
4. Capture the window and confirm that the state changed. Then delete the library.

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) for the subject line, such as `feat: add workflow import` or `fix: keep the cursor in range`.
