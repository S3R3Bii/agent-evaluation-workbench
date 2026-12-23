"""Build the original offline report's interactive companion from replayed evidence."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aew import development, orchestration, replay, workflows, paired_view, release_replay


def snapshot():
    demo = orchestration.demo()
    methods = demo["methods"]
    for method in methods.values():
        method["steps"] = [{k: demo["calls"][i].get(k) for k in ("role", "verdict", "answer")}
                           for i in method["calls"]]
        # Mock execution latency would be meaningless next to live timings.
        del method["transport_seconds"]
    dev = development.replay()
    del dev["gpt_raw_available"]
    return dict(v4=replay.v4(), v5=replay.v5c(), dev=dev, methods=methods,
                exercises=workflows.demo(), paired=paired_view.snapshot(), routing=release_replay.audit())


def build():
    assets = ROOT / "dashboard"
    data = json.dumps(snapshot(), ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    css = (assets / "style.css").read_text("utf8")
    js = (assets / "explorer.js").read_text("utf8")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Agent Evaluation Workbench · Decision lab</title><style>{css}</style></head>
<body><main id="lab"><noscript>Enable JavaScript for local interaction. No network access is required.</noscript></main>
<script>{js}
mountWorkbench(document.querySelector('#lab'),{data})
</script></body></html>
"""


if __name__ == "__main__":
    (ROOT / "dashboard" / "index.html").write_bytes(build().encode())
