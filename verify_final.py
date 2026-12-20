"""Rebuild, scan and clean-install the final student release. Run from the source root."""
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, build_opener, ProxyHandler
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
ZIP = ROOT/"FPT-PMO-Prototype-v18.zip"
PREFIX = "FPT PMO Agent/"
FILES = """docs/MICROSOFT_COPILOT.md docs/V18.md tests/test_refinements.py docs/screenshots/v18-after.png docs/screenshots/v18-before.png
docs/screenshots/v18-beta.png docs/screenshots/v18-gamma.png
app/charts.py app/web/charts.js tests/test_charts.py docs/V17.md
docs/screenshots/v17-indices.png docs/screenshots/v17-hours.png docs/screenshots/v17-margins.png
README.md requirements.txt .gitignore examples/generate.py templates/margin.json
app/evm.py templates/evm.json fixtures/evm.json fixtures/evm_close.csv tests/test_evm.py docs/EVM.md
app/orgchart.py fixtures/org_chart.csv fixtures/routing.json fixtures/evm_bundle.json
tests/test_collection.py docs/AGENT_FEATURES.md
app/periods.py app/financial_history.py app/project_data.py fixtures/projects.json
fixtures/financial_history.csv fixtures/monitoring.csv docs/PROJECT_DATA.md
tests/test_periods.py tests/test_period_chat.py tests/test_period_reports.py tests/test_views.py
app/requirements.py app/supplementary.py app/management.py templates/comprehensive.json
fixtures/supplementary.json tests/test_supplementary.py tests/test_management.py docs/COMPREHENSIVE_REPORTING.md
app/__init__.py app/agent.py app/collection.py app/copilot.py app/dashboard.py app/demo.py
app/margin.py app/planner.py app/recommendation.py app/portfolio.py app/report.py app/report_output.py app/reports.py
app/storage.py app/workflow.py app/workiq.py
app/web/index.html app/web/app.css app/web/app.js app/web/mark.svg
fixtures/demo.json fixtures/portfolio.json fixtures/replies.json fixtures/copilot.json
fixtures/close.csv fixtures/gamma-approval.csv
tests/test_browser.py tests/test_copilot.py tests/test_dashboard.py tests/test_foundation.py
tests/test_portfolio.py tests/test_reports.py tests/test_workflow.py
docs/DEMO.md docs/HANDOVER.md docs/EVALUATION.md docs/microsoft-future.md
app/evaluate_ai.py app/interpretation.py app/provider.py app/screen.py
app/web/assistant.js app/web/dialogue.js app/web/base.js app/web/collection.js app/web/finance.js app/web/forms.js app/web/views.js
fixtures/ai_cases.json tests/test_ai.py tests/test_standalone.py tests/test_parity.py tests/test_final.py tests/test_review_ui.py tests/test_conversation.py tests/test_recommendation.py tests/test_evidence_ui.py
docs/EVIDENCE_REVIEW.md docs/screenshots/m16-abstention.png docs/screenshots/m16-recommended.png
docs/screenshots/m15-summary.png docs/screenshots/m15-details.png docs/screenshots/m15-request.png
docs/screenshots/m14-before.png docs/screenshots/m14-after.png docs/screenshots/m14-help.png docs/screenshots/m14-request.png
docs/WORKSPACE_UI.md docs/AI_INTEGRATION.md docs/FINAL_DEMO.md docs/FINAL_EVALUATION.md
docs/screenshots/assistant.png docs/screenshots/beta-worklogs.png docs/screenshots/bundle.png
docs/screenshots/evm.png docs/screenshots/incomplete-finance.png docs/screenshots/management.png
docs/screenshots/overview.png docs/screenshots/review.png docs/screenshots/untrusted-image.png
requirements-ocr.txt build_demo.py standalone.js verify_final.py demo/FPT_PMO_Final_Prototype.html""".split()
SECRET = re.compile(rb"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY|Bearer [a-z0-9._-]{24,}|eyJ[a-z0-9_-]{18,}\.|(?:password|client_secret|api_key|access_token)\s*[:=]\s*['\x22][a-zA-Z0-9+_./=-]{20,}|[A-Z]:\\Users\\[a-z0-9._-]+\\|sk-[A-Za-z0-9_-]{28,}|AKIA[A-Z0-9]{16}|ghp_[a-zA-Z0-9]{32,})")


def require(ok,reason):
    if not ok:
        raise SystemExit(reason)


def source(name):
    path = ROOT/name
    require(not path.is_symlink() and path.resolve().is_relative_to(ROOT),name)
    raw = path.read_bytes()
    require(not SECRET.search(raw),"Review possible credential or personal path in "+name)
    return raw


def verify(z):
    require(z.testzip() is None and len(set(FILES))==len(FILES),"ZIP integrity")
    require(z.namelist()==[PREFIX+n for n in FILES],"Unexpected archive entry")
    for n in FILES:
        raw = z.read(PREFIX+n)
        require(raw==source(n) and not SECRET.search(raw),"Mismatch or suspicious content in "+n)
    print("Archive and allowlist verified",len(FILES),"files",ZIP.stat().st_size,
          "bytes SHA256",hashlib.sha256(ZIP.read_bytes()).hexdigest(),flush=True)


def smoke(folder,python,env):
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        port=s.getsockname()[1]
    env["PMO_PORT"]=str(port)
    proc=subprocess.Popen([python,"-m","app.dashboard"],cwd=folder,env=env)
    try:
        opener=build_opener(ProxyHandler({}))
        def call(path,body=None):
            req=Request(f"http://127.0.0.1:{port}/"+path,json.dumps(body).encode() if body else None,
                        headers={"X-PMO":"local","Content-Type":"application/json"})
            with opener.open(req,timeout=10) as r:
                return r.read()
        for _ in range(100):
            try:
                if b"PMO Workspace" in call(""):
                    break
            except OSError:
                time.sleep(.15)
        else:
            raise SystemExit("Workspace did not launch")
        require(proc.poll() is None,"Dashboard failed to start")
        def state():
            w=json.loads(call("api/workspace"))
            require((w["margin"]["summary"]["resolved"],w["evm"]["summary"]["resolved"])==(4,9),"Initial readiness")
            require(w["diagnostics"]["copilot"]["last_success"] is None,"Unexpected live configuration")
            return w["margin"]
        a=state()
        call("api/action",dict(action="draft",scope="P002",field="actual_cost",revision=a["revision"]))
        b=state()
        require(b["requests"],"No request")
        call("api/action",dict(action="reset",confirm=True,revision=b["revision"]))
        c=state()
        require(a["token"]!=c["token"] and not c["requests"],"Reset failed")
        print("Fresh core launch, SQLite initialization, offline draft and reset verified",flush=True)
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def fresh(z):
    with tempfile.TemporaryDirectory(prefix="PMO-final-") as tmp:
        z.extractall(tmp)
        folder=Path(tmp)/"FPT PMO Agent"
        require(not (folder/"data").exists(),"Unexpected runtime directory")
        env={k:v for k,v in os.environ.items() if not k.startswith(("PMO_","PYTHONPATH","VIRTUAL_ENV"))}
        subprocess.run([sys.executable,"-m","venv",".venv"],cwd=folder,env=env,check=True)
        python=str(folder/".venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python"))
        def run(*args):
            subprocess.run([python,*args],cwd=folder,env=env,check=True)
        def install(*args):
            run("-m","pip","--disable-pip-version-check","install","--retries","1","-q",*args)
            run("-m","pip","check")
        install("-r","requirements.txt")
        smoke(folder,python,env)
        install("playwright==1.66.0")
        if os.name=="nt":
            install("-r","requirements-ocr.txt")
            env["PMO_OCR"]="windows"
            run("-c","from app.screen import status; print('Fresh OCR:',status())")
        run("-m","pytest","-q","--tb=short")


if __name__=="__main__":
    if "build" in sys.argv:
        require(ZIP.name=="FPT-PMO-Prototype-v18.zip","Unexpected destination")
        for n in FILES:
            source(n)
        with ZipFile(ZIP,"w",compression=ZIP_DEFLATED) as z:
            for n in FILES:
                z.writestr(PREFIX+n,source(n))
    with ZipFile(ZIP) as z:
        verify(z)
        if "fresh" in sys.argv:
            fresh(z)
