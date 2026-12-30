# Local report viewer

The viewer provides a read-only workspace for report structure, aggregate
assembly metrics and provenance. It uses the existing report validator and
supports schemas 1.2 and 1.3.

From the repository root, run

~~~bash
python -m amr_sentinel.viewer
~~~

The viewer opens a browser at the local address printed in the terminal.
Use `--no-browser` to print the address without opening a browser, which can
be useful in WSL. Use `--port 8766` to select another port.

Choose a JSON report, drop it into the workspace, or open the illustrative
sample. Files must be nonempty and at most 10 MB. The browser sends the JSON
to the loopback server for validation. The viewer does not save uploaded
reports or send them to external services. Stop the server with Ctrl+C.

The viewer does not run external analysis tools or assess individual findings.
Its structure check does not establish scientific accuracy.
