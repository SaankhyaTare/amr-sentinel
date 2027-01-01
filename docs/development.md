# Development checks

From the repository root, run

~~~bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
node --test tests/viewer_workspace.test.mjs
~~~

The JavaScript checks require Node.js. The viewer does not require Node.js
at runtime. Python 3.12 is used by the automated checks.

GitHub Actions runs the Python and JavaScript suites on pushes to main and
pull requests. The workflow can also be started manually. External analysis
tools are not installed by the workflow. Unit tests use simulated responses
where appropriate.

The viewer stores report summaries in memory by default. See
[the viewer guide](report_viewer.md) for optional local history and privacy
details. See [research interpretation](research_interpretation.md) for
scientific limitations.
