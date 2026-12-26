# Changing the viewers

These rules add to [`AGENTS.md`](../AGENTS.md), which has the rules for words on screen, opened runs and job changes.

## Rules

- **Files:** put state, wording and colors in `viewer.blood`, and only layout in `terminal.blood` and `desktop.blood`. Give each terminal color a matching shape or word, because `NO_COLOR` removes the color.
- **Tour:** its text is `tour_text` in `viewer.blood`. When you add, move or rename a control in the window, update the step that explains it, and add each new `Nav` to `responds` if a step needs it. `draw_tour` hangs the card from the section it explains, so keep the card free of fixed coordinates.
- **Tooltips:** draw a new window button with `press`, or with `note_hover` and `tip` in a row, and give its `Nav` a text in `hint` in `viewer.blood`. Texts in the right column must fit in `RAIL`, 316 points. The column is full at 800 points with a large pool map, so after you add a part to it, update the heights in `need_rows`.
- **Best changes:** the list takes the place of the chart and of everything about one try. `test_more` tests 32 changes for each message, so that the window stays responsive. `try_flow` closes the list, because its results belong to the run that was on screen.
- **Desktop chart:** draw with `paint_rect` and `paint_text`. `v.canvas` drops everything past 256 strokes, and a 128-task run needs more.

## Rendering

- **Terminal:** run it in `tmux`. Agent shells often set `NO_COLOR`, so start it with `env -u NO_COLOR BLOOD_TERM_TRUECOLOR=1 ./dromograph tui FILE` to see colors.
- **Window:** the process also owns a blank 500×500 helper window. Select the 1240×800 window by size before you capture it.
- **Window input:** test it headlessly with `ui.Scene`, as `viewer_tests.blood` does. To test the live window, queue events from inside the process, as below.

## Sending input to the live window

macOS silently drops events posted from another process, such as with `CGEvent.postToPid`, when the app that runs your commands has no Accessibility permission. `CGPreflightPostEventAccess()` returns false in that case. Work without the permission, because it lets that app control every other app.

Events queued inside Dromograph need no permission:

1. Under `.amp/in/`, write a small Objective-C library with a constructor that uses `dispatch_after` on the main queue to wait about two seconds for the window.
2. In that block, find the 1240×800 window in `NSApp.windows`. Create each `NSEvent` with its `windowNumber` and send it with `[NSApp postEvent:event atStart:NO]`. Send a down and an up event for each key or click. Set both `keyCode` and `characters` for keys. Mouse locations start at the bottom left.
3. Build it with `clang -fobjc-arc -dynamiclib -framework AppKit`, then start the viewer with `DYLD_INSERT_LIBRARIES=/absolute/path/inject.dylib ./dromograph gui FILE`.
4. Capture the window and confirm that the state changed. Then delete the library.
