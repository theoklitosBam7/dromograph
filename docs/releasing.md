# Releasing

A release starts when you push a tag such as `v0.1.0` on a commit in `main`. The [release workflow](../.github/workflows/release.yml) then:

1. Checks that the tag has a message, matches the version in `package.blood` and is on a commit in `main`.
2. Runs all [checks](development.md#checks) on a Mac, and packs the program that it tested, with its licences.
3. Creates a GitHub Release with the archive and its SHA-256 hash. The message of the tag becomes the release notes.

## Release a version

1. Set the new version in `package.blood` and in `PROGRAM_VERSION` in `src/main.blood`. Run the checks, commit the change and push it to `main`. Wait until the checks pass there.

2. Draft the release notes with [git-cliff](https://git-cliff.org). It lists the features, fixes, performance changes and breaking changes since the last tag that change the program or its installation:

   ```sh
   uvx git-cliff@2.14.2 --unreleased --strip all > .git/RELEASE_NOTES.md
   ```

3. Create a signed tag from the draft. Git opens the draft in an editor. Write a first line that sums up the release, then rewrite the entries for users. For each breaking change, say what a user must do:

   ```sh
   git tag -s v0.2.0 -e -F .git/RELEASE_NOTES.md
   git push origin v0.2.0
   ```

   Git removes lines that start with `#` from the message, so use bold labels and not headings.

4. Wait for the workflow, then follow the download steps in the [README](../README.md#install) and run `dromograph version`.

5. Update the Homebrew formula. The [tap](https://github.com/theoklitosBam7/homebrew-tap) looks for a new release each day, but you can start the check at once:

   ```sh
   gh workflow run update-dromograph.yml --repo theoklitosBam7/homebrew-tap
   ```

   Wait until it passes, then check that the tap has a new commit, "Update dromograph to X.Y.Z". If GitHub stopped the daily check, first run `gh workflow enable` with the same arguments.

GitHub can cancel the Mac job if it finds no runner in about 15 minutes. Then run only the jobs that did not finish, with the ID from `gh run list --workflow Release`:

```sh
gh run rerun RUN_ID --failed
```

If a release is wrong, fix it in a new patch version. Do not move or reuse a published tag.

The program has no Apple Developer signature. macOS can block a copy that was downloaded with a browser, so the README uses `curl`.
