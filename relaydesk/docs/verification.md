# Verification performed before packaging

- Python unit and API integration suite: 18 tests passing, including all 28 labeled offline regression cases.
- Offline evaluation: 28/28 routes, 100% exact field F1, 100% source-span integrity, 6/6 safety escalations. First-mention baseline: 13/28 routes, 97.0% exact field F1, 0/6 safety escalations.
- JavaScript parsed successfully with Node's syntax checker.
- FastAPI test client served the HTML, CSS and JS assets. Tests also exercised input validation, persisted cases, source offsets, approval/rejection, stale versions, provider response parsing and fallback.
- The Python wheel was built and its data and static assets inspected for inclusion.
- Optional live browser smoke test is supplied in `tests/browser_smoke.py`, but the execution environment did not contain a working Chromium binary, so it was not completed.
- No real language model endpoint was called; provider behavior was mocked. Docker and hosted GitHub Actions were not run here.

Run the documented commands on your own machine before publishing, then use the browser smoke test if Playwright is installed.
