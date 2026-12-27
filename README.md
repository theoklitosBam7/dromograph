# Dromograph

Dromograph shows why a GitHub Actions run took so long, how often the workflow passes, and what a change would do. It reads your finished runs and simulates the workflow 1,000 times. It never runs your jobs.

![The Dromograph window with the built-in example: 43% of simulated tries pass, and the build job waited 15 minutes for a runner](docs/assets/window.png)

## Install

You need macOS 15 or later on Apple Silicon. With [Homebrew](https://brew.sh):

```sh
brew install theoklitosbam7/tap/dromograph
```

To update, run `brew upgrade dromograph`. Homebrew can get a new version up to a day after its release.

### Without Homebrew

Download the program, check it and copy it to `~/.local/bin`:

```sh
cd "$(mktemp -d)"
curl -fsSLO https://github.com/theoklitosBam7/dromograph/releases/latest/download/dromograph-macos-arm64.tar.gz
curl -fsSLO https://github.com/theoklitosBam7/dromograph/releases/latest/download/dromograph-macos-arm64.tar.gz.sha256
shasum -a 256 -c dromograph-macos-arm64.tar.gz.sha256 && tar -xzf dromograph-macos-arm64.tar.gz
mkdir -p ~/.local/bin && mv dromograph ~/.local/bin/
```

If your shell then does not find `dromograph`, add `export PATH="$HOME/.local/bin:$PATH"` to `~/.zshrc` and open a new terminal. To update, do the same steps again. To uninstall, delete the program.

macOS can block a copy that you download with a browser, because the program has no Apple Developer signature.

### Build it yourself

You also need Xcode Command Line Tools and [Blood 0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25). From a copy of this repository:

```sh
./install.sh
```

This builds one program and copies it to `~/.local/bin/dromograph`. If your shell does not look there, the script prints the line to add to `~/.zshrc`. To use another directory, run `./install.sh DIRECTORY`.

The first build needs internet access, to fetch Blood's packages. The installed program then works in any directory, without the repository or Blood. Run the script again to update.

## See an example

The example is built into the program. It comes from an invented repository, `octo-org/shop`.

```sh
dromograph gui example        # window
dromograph tui example        # terminal; press q to leave
dromograph explain example    # plain text
```

In the window, press the Tour button for five short steps through the run. `explain` prints this:

```text
octo-org/shop · CI
Based on run 1001 and its history, 2026-01-05, branch feature/search

About 43% of simulated tries pass. Half of those finish within 6 min 13 s.
Fix first: build fails in 62% of failing tries (no runner)
Then: build takes 3 min 50 s of the average 8 min

Shown: simulated try 0, failed after 15 min 11 s
Slowest step: build got no runner in 15 min 1 s
Shortest possible time 5 min 57 s

What decided the finish time:
  0:00 to 0:10   changes #1   passed   started at once, then waited 3 s for a runner
  0:10 to 15:11   build #1   failed   needed changes #1, then got no runner in 15 min 1 s

Over all 1000 simulated tries:
  fails: share of the failing tries in which the job fails
  decides: share of the passing tries in which it decides the finish time
  time: its average part of that finish time

  fails   decides     time   job
      -      100%     0:09   changes
    62%      100%     3:50   build
    61%         -        -   Test on windows-latest
      -      100%     3:26   Browser tests
      -      100%     0:34   publish / upload
```

- The pass rate covers 1,000 simulated tries. In each try, every job repeats one of its recorded attempts.
- `Fix first` names the job that fails the most tries, and why. `Then` names the job that takes the most time in the tries that pass. Both cover all 1,000 tries, and so does the table at the end.
- `Shown` is one of those tries. The slowest step and the list below it describe only that try. `#1` is the first attempt of a job.
- The shortest possible time is for a run in which every job passes the first time, as fast as it ever did, and waits only for the jobs it needs.

## Use your own runs

You need [`gh`](https://cli.github.com), signed in. In a clone of your repository, list the workflows, then give the name of one in place of `CI`:

```sh
dromograph github
dromograph github "CI"
```

The second command starts from the newest run that passed without a rerun, adds the waits and failures of the 60 most recent runs, and opens the window. To choose the first run yourself, give a run ID from `gh run list` in place of the name. To keep the result, add a file name, such as `dromograph github "CI" flow.json`. The saved file is a flow file, which the other commands can open.

To see whether the workflow became worse, or whether a change to it helped, give a day. This compares the runs before that day with the runs since, and shows the number of runs beside each pass rate:

```sh
dromograph github "CI" since=2026-12-22
```

This is the only command that uses the network. It only reads from GitHub, and `gh` keeps your sign-in. See [what it can access](docs/reference.md#what-dromograph-github-can-access).

## Decide what to change

| What you see | What to do |
| --- | --- |
| `Fix first` and `Then` | Start with these jobs. `no runner` means that the job failed because it waited too long for a runner, not because of its code |
| A long amber dotted line: the job was ready, but waited for a runner or a worker | Look at your runners. Faster code does not shorten this wait |
| A heavy line: the job decided the finish time of this try | Make this job faster first. A faster job on a thin line usually does not make this try end sooner |
| Fewer workers with the same pass rate and times | You probably do not need that many jobs at the same time |

The colored lines show one try, and another job can be the slowest in the next one.

To see which changes help most, let Dromograph test changes to every job, one at a time. It lists the changes that make more tries pass, and those that save the most time:

```sh
dromograph improve example
```

The last line of the result is a command that adds the first change and looks for the next one. In the window, press **Best changes** for the same lists. Click a change to see it in the chart, then press the button again to find the next one.

Before you change the real workflow, test the change with your own values. In the window, click the name of a job beside the chart, then use the controls below "Change a job". Or use `what-if`, which prints the pass rate and times before and after:

```sh
dromograph what-if example build runner=at-once
```

You can also change the time of a job, remove its failures, or skip a job it needs. To change several jobs, write each one with its changes. See [Change one job](docs/reference.md#change-one-job).

To show the result in a pull request, add `format=markdown` at the end and paste the output there. This also works with `improve`, for example for an issue, and after `since=2026-12-22`:

```sh
dromograph what-if example build runner=at-once format=markdown | pbcopy
```

## Main commands

| Command | Result |
| --- | --- |
| `dromograph github` | Lists your workflows, reads the runs of one, or compares its runs before and since a day |
| `dromograph gui FILE` | Opens a flow file in the window |
| `dromograph tui FILE` | Opens it in the terminal |
| `dromograph explain FILE` | Prints what to fix first, and what decided the finish time |
| `dromograph improve FILE` | Tests changes to every job, and lists those that help most |
| `dromograph what-if FILE JOB CHANGE` | Changes one or more jobs, and compares the results before and after |
| `dromograph tries FILE` | Compares pass rates and times for different numbers of workers |

`dromograph help` prints all commands.

## Limits

- A pass rate is an estimate from past runs. It assumes that failures are independent, but a real outage can fail many jobs together.
- If a job failed in the run you chose and has no recorded attempt to repeat, it passes in the simulation. A warning names it.
- Dromograph is experimental. It is written in [Blood](https://github.com/anomalyco/blood/tree/v0.0.25), which is pre-alpha and has known ownership gaps and unaudited cryptography. Use it only with repositories and files that you trust.

## More

- [Reference](docs/reference.md): all commands and keys, import rules, flow files, saved traces and the MCP server
- [Development](docs/development.md): the source files, the checks and what the tests cover
- [Releasing](docs/releasing.md): how to publish a new version

Dromograph is also a showcase for Blood. Its name comes from an instrument that records blood circulation.

[MIT license](LICENSE)
