"""Fixed synthetic trials. Live use requires signed approval for every objective."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from . import dashboard, interpretation as ai, provider
from .storage import read_json


def evaluate(live=False):
    session = provider.Session()
    cases = read_json("fixtures/ai_cases.json")
    if live:
        for case in cases:
            provider.approval(case[1])
    with TemporaryDirectory() as tmp:
        for i, (group, text, expected, checks, *sample) in enumerate(cases):
            period = "2026-Q3" if group[0] in "DF" else "2026-11"
            data = dict(read_json("fixtures/portfolio.json"),period=period)
            path = Path(tmp)/f"{i}.db"
            dashboard.initialize(path,data)
            with closing(sqlite3.connect(path)) as db:
                dashboard.ensure_evm(db,data)
                cmd = ai.Objective(text=text,period=period,scope="P001" if group=="D*" else "P002",
                                   revision=dashboard.revision(db,"trial"),report="margin",
                                   provider="workiq" if live else "local",synthetic=True)
                def read(fn):
                    return fn(db,data)
                def run(model):
                    msg = dict(read_json("fixtures/replies.json")["beta"],text=sample[0],ref=f"TRIAL-{i}") if sample else None
                    return ai.run(model,cmd,read,msg)
                started = perf_counter()
                try:
                    try:
                        ai.target(cmd,{r["id"]:r["name"] for r in ai.project_data.projects(db,data["viewer"])})
                    except ValueError:
                        card = {"tool":"clarify","answer":"Backend clarification"}
                    else:
                        card = session.run(text,run) if live else run(ai.Local())
                    tool = card["tool"]
                    if tool=="show" and card.get("source") in ("retrieve","gaps"):
                        tool = card["source"]
                    if expected=="extract":
                        evidence = card.get("evidence",{})
                        rows = evidence.get("candidates",[])
                        match = ([q["kind"] for q in rows]==checks.split(",") and
                                 all(q["quote"] in evidence["original"] for q in rows))
                    else:
                        match = all(s in (card["answer"]+" "+card.get("category","")).lower() for s in checks.split(","))
                    ok = tool==expected and match
                except ai.ProviderError:
                    tool,ok = "stopped",False
                yield dict(group=group,expected=expected,actual=tool,passed=ok,
                           unnecessary=tool=="recommend" and expected!="recommend",
                           ms=round((perf_counter()-started)*1000,2))


if __name__=="__main__":
    rows = list(evaluate("--live" in sys.argv))
    for row in rows:
        print(json.dumps(row))
    print("Unnecessary recommendations",sum(r["unnecessary"] for r in rows))
    print("Evidence mismatches",sum(not r["passed"] for r in rows if r["expected"]=="extract"))
    print(sum(row["passed"] for row in rows),"of",len(rows),"successful")
