# Local report workspace

The workspace provides an overview, searchable report library, detail pages,
aggregate comparisons, summary exports and appearance settings. It supports
report schemas 1.2 and 1.3 through the existing validator.

From the repository root, run

~~~bash
python -m amr_sentinel.viewer
~~~

Use `--no-browser` to print the loopback address without opening a browser.
This can be useful in WSL. Use `--port 8766` to select another port.
Stop the server with Ctrl+C.

Import multiple JSON files with the import button or drag and drop them into
the workspace. Each file can be up to 10 MB, and the workspace holds up to
100 summaries. The sample workspace contains illustrative reports.

Search and filter the library, select two to four reports for comparison, or
open a report for its aggregate metrics and provenance. CSV exports reflect
the current library filter or comparison selection. Detail exports contain
the workspace summary as JSON.

## Local storage

By default, report summaries exist only in the current page session. Enable
Remember report summaries in Settings to retain summaries in this browser's
local IndexedDB storage. Original report JSON is never stored by the viewer.
Turning history off or clearing saved history removes the stored summaries
while keeping the current session open. Clear library removes session and
saved summaries. Browser preferences are stored locally when available.

The browser sends selected JSON to the loopback server for validation. The
server does not write report data or send it to external services. The viewer
does not execute analysis tools or assess individual findings. Structure
checks do not establish scientific accuracy.

## Developer checks

Run the Python test suite as usual. If Node.js is available, the workspace's
pure JavaScript helpers can also be tested with

~~~bash
node --test tests/viewer_workspace.test.mjs
~~~
