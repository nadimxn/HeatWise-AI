# Contributing to HeatWise AI

Thank you for your interest. HeatWise AI is a small research demonstrator, so the process is light.

## Set up

```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

On macOS or Linux, run `source .venv/bin/activate` first and use `pip` and `python` directly.

## Run the app and the tests

```bash
python -m streamlit run app.py
python -m pytest -q
```

All tests must pass before a change is merged. The suite covers the optimiser, the independent validator, the
data checks, the explanations, the user interface and the wording of the documents.

## Ground rules

1. **No safety claims.** HeatWise never labels a schedule "safe", "approved" or "compliant". Documents and the interface
   are tested for this, so keep new wording qualified.
2. **Synthetic data only.** Do not add real worker, site or medical data.
3. **Keep the optimiser honest.** Hard constraints are never relaxed. A change to `src/optimizer.py`, `src/validator.py`
   or `src/planning_score.py` needs a matching test.
4. **Interface changes.** Styling lives in `assets/heatwise.css`. Hook onto stable `data-testid` attributes, never onto
   generated class names, and do not set `font-family` (it breaks the icon font). Run `python scripts/verify_ui.py`
   when you change layout.
5. **Plain writing.** Prefer short, direct sentences in documents and interface text.

## Pull requests

Keep each pull request focused on one change and describe what you checked. Use the pull request template.
