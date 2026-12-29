# Working in this repository

- The records are in `xml/`. Edit them there. `_site/` is generated and not committed.
- Run `python3 tools/check.py` after changing `xml/` or `tools/tei_json.py`. It must report 0 problems.
- Never change an `xml:id`: cross-references between people and to footnotes depend on it.
- Keep Greek, Hebrew, Arabic and Iranian text exactly as it is unless the task is to correct it.
- The scripts use only the Python standard library, and the page has no build step or framework.
