"""Real Ollama-only acceptance run. This process blocks every non-loopback DNS/socket request."""
from __future__ import annotations
import argparse, io, json, logging, os, re, socket, sqlite3, tempfile, time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from ipaddress import ip_address

WORKFLOWS=[
 ("Business profile","POST /api/business/generate","Structured profile from saved business fields"),
 ("Product-specific ICP","POST /api/products/{id}/icp","Product-scoped ICP; saved to that product"),
 ("Stored prospect research","POST /api/workflows/run task=prospect_research","Synthesis preserves stored evidence status and source URL"),
 ("Buying-signal classification","POST /api/workflows/run task=buying_signals","Evidence-grounded labels and source citations"),
 ("Problem statements","POST /api/workflows/run task=problem_statements","Hypotheses separated from supported evidence"),
 ("Personalized email","POST /api/workflows/run task=personalized_email","Draft uses only selected product, prospect, ICP, and sourced evidence"),
 ("Prospect scoring","POST /api/prospects/{id}/score","Persisted deterministic rubric with component explanation"),
 ("Reply classification","POST /api/workflows/run task=reply_classification","JSON intent classification grounded in reply text"),
]

def offline_guard():
    old_dns=socket.getaddrinfo; old_connect=socket.socket.connect
    def dns(host,*args,**kwargs):
        if host not in {"localhost","127.0.0.1","::1"}:
            raise OSError(f"Offline acceptance blocked external DNS lookup: {host}")
        return old_dns(host,*args,**kwargs)
    def connect(sock,address):
        host=address[0] if isinstance(address,tuple) and address else address
        try: local=ip_address(host).is_loopback
        except (ValueError,TypeError): local=host=="localhost"
        if not local: raise OSError(f"Offline acceptance blocked non-loopback socket: {host}")
        return old_connect(sock,address)
    socket.getaddrinfo=dns; socket.socket.connect=connect
    return lambda: (setattr(socket,"getaddrinfo",old_dns),setattr(socket.socket,"connect",old_connect))

def md_table(rows):
    lines=["| Workflow | Input | Expected result | Actual result | Status | Model | Execution time | Completed at (UTC) | Evidence |","|---|---|---|---|---|---|---:|---|---|"]
    for r in rows:
        vals=[r.get(k,"") for k in ("name","input","expected","actual","status","model","duration","timestamp","evidence")]
        lines.append("| "+" | ".join(str(x).replace("|","/").replace("\n"," ") for x in vals)+" |")
    return "\n".join(lines)

def write_report(path,rows,setup,guard="not started",log_examples=""):
    text="# Meridian Offline Acceptance Results\n\nGenerated: "+datetime.now(timezone.utc).isoformat()+"\n\n"
    text+="Network policy during acceptance: "+guard+". Ollama loopback and cached local models only.\n\n"
    text+="Setup check: "+setup+"\n\n"+md_table(rows)+"\n\n"
    text+="A workflow is marked PASS only after a real response from the configured local model and persistence checks. A missing service/model or cached embedding is BLOCKED. Fresh public web research is not run offline; stored source excerpts are used.\n"
    if log_examples:
        text+="\n## Captured local inference log evidence\n\n```text\n"+log_examples.strip()+"\n```\n"
        text+="Logs contain only task names, local endpoint/model, timing, token counts, and success/error type; prompts and input data are not logged.\n"
    Path(path).write_text(text,encoding="utf-8")

def main():
    parser=argparse.ArgumentParser();parser.add_argument("--report",default="OFFLINE_ACCEPTANCE_RESULTS.md"); args=parser.parse_args()
    os.environ["MERIDIAN_OFFLINE"]="1"
    temporary=tempfile.TemporaryDirectory(prefix="meridian-offline-acceptance-",ignore_cleanup_errors=True)
    temp_root=Path(temporary.name)
    os.environ["MERIDIAN_DATABASE"]=str(temp_root/"meridian.db")
    os.environ["MERIDIAN_DISCOVERY_DATABASE"]=str(temp_root/"meridian-discovery.db")
    log_buffer=io.StringIO(); log_handler=logging.StreamHandler(log_buffer); logger=logging.getLogger("meridian.inference"); old_level=logger.level; logger.setLevel(logging.INFO); logger.addHandler(log_handler)
    rows=[{"name":n,"input":"Prepared local synthetic business/product/prospect data","expected":e,"actual":"Not run: setup or an earlier workflow is blocked","status":"BLOCKED","model":"","duration":"","evidence":"No real output; see setup check"} for n,_,e in WORKFLOWS]
    # Block external DNS/socket traffic for every action in this process.
    restore=offline_guard()
    try:
        from fastapi.testclient import TestClient
        from meridian.main import app
        from meridian import db, inference
        health=inference.status()
        if not health["available"] or not health["model_available"]:
            import shutil
            detail=("Ollama executable not found; "+str(health.get("error") or "local Ollama health unavailable")) if not shutil.which("ollama") else (health.get("error") or f"Ollama is running but {health['model']} is not pulled")
            if not health.get("embeddings",{}).get("offline_ready"):detail+="; embedding package or cached weights are unavailable"
            for row in rows:row["input"]="Not executed: provider preflight blocked before sample setup"
            write_report(args.report,rows,"BLOCKED: "+detail,"non-loopback DNS/socket requests rejected")
            print("BLOCKED: "+detail)
            return 2
        if not health.get("embeddings",{}).get("offline_ready"):
            detail="Embedding package/model are not both installed and cached; offline embed cannot be verified."
            write_report(args.report,rows,"BLOCKED: "+detail,"non-loopback DNS/socket requests rejected")
            print("BLOCKED: "+detail)
            return 2
        model=health["model"]
        client=TestClient(app)
        with client:
            b={"company_name":"Northstar Demo","industry":"Business software","offerings":"Appointment scheduling","value_proposition":"Reduce manual booking work","target_market":"Independent clinics","challenges":"Phone-based scheduling","sales_positioning":"Evidence-led workflow"}
            assert client.put("/api/business",json=b).status_code==200
            p1=client.post("/api/products",json={"name":"ClinicFlow","description":"Appointment scheduling for clinics","features":["online scheduling"],"value_prop":"Reduce phone calls","target_industries":["clinic"],"problems_solved":["manual booking"]}).json()
            p2=client.post("/api/products",json={"name":"FactoryFlow","description":"Production scheduling","features":["capacity planning"],"value_prop":"Improve planning","target_industries":["manufacturing"],"problems_solved":["production delays"]}).json()
            created=[]
            def run(name,call,expected,evidence):
                start=time.perf_counter(); response=call(); elapsed=round((time.perf_counter()-start)*1000)
                if response.status_code!=200: raise RuntimeError(f"{name}: HTTP {response.status_code}: {response.text}")
                data=response.json(); actual=str(data.get("content",data))
                if name!="Prospect scoring":
                    parsed=json.loads(data["content"])
                    if not isinstance(parsed,(dict,list)): raise RuntimeError(f"{name}: output was not JSON object/list")
                row={"name":name,"input":evidence[0],"expected":expected,"actual":actual[:400],"status":"PASS","model":data.get("model","deterministic rubric"),"duration":f"{data.get('duration_ms',elapsed)} ms","timestamp":datetime.now(timezone.utc).isoformat(timespec="seconds"),"evidence":evidence[1]}
                created.append(row);return data
            run("Business profile",lambda:client.post("/api/business/generate"),"Structured JSON based on saved business data; analysis persisted",("Business profile fields saved to temporary SQLite acceptance DB","analysis row queried below"))
            icp1=run("Product-specific ICP",lambda:client.post(f"/api/products/{p1['id']}/icp"),"Product 1 ICP stored with its product id",("ClinicFlow product fields","icp row queried below"))
            icp2=run("Product-specific ICP",lambda:client.post(f"/api/products/{p2['id']}/icp"),"Product 2 ICP stored separately",("FactoryFlow product fields","separate product_id in SQLite"))
            created[-1]["input"]="FactoryFlow product fields"
            lead=client.post("/api/prospects",json={"product_id":p1["id"],"name":"Taylor Demo","company":"Northstar Clinic","title":"Operations lead","website":"https://example.invalid","industry":"clinic","notes":"Synthetic acceptance data"}).json()
            ev=client.post(f"/api/prospects/{lead['id']}/evidence",json={"url":"https://source.example.invalid/clinic","excerpt":"Synthetic saved evidence: the clinic reports manual booking work and is evaluating scheduling improvements.","verified":False,"source":"acceptance fixture; synthetic, unverified"})
            assert ev.status_code==200
            args0={"product_id":p1["id"],"prospect_id":lead["id"]}
            for name,task,expected in [("Stored prospect research","prospect_research","JSON synthesis identifies unverified synthetic excerpt, missing fields, and original source URL"),("Buying-signal classification","buying_signals","Only supported signals are returned and marked unverified"),("Problem statements","problem_statements","Potential statements separated from source facts"),("Personalized email","personalized_email","Draft cites stored excerpt tentatively")]:
                run(name,lambda task=task:client.post("/api/workflows/run",json={"task":task,**args0}),expected,(f"Prospect {lead['id']} stored evidence excerpt and URL; no fresh web request","analysis row queried below"))
            run("Prospect scoring",lambda:client.post(f"/api/prospects/{lead['id']}/score",json={}),"Deterministic component scores and explanation persisted",("Stored product ICP terms and prospect evidence","provider must be deterministic rubric"))
            reply=run("Reply classification",lambda:client.post("/api/workflows/run",json={"task":"reply_classification","product_id":p1["id"],"prospect_id":lead["id"],"text":"Could you send details about scheduling improvements?"}),"JSON category, explanation, confidence; Ollama analysis persisted",("Synthetic reply and selected ClinicFlow business context","analysis row queried below"))
            embed=client.post("/api/embeddings",json={"texts":["cached local offline acceptance embedding"]})
            if embed.status_code!=200 or not embed.json().get("vectors"):raise RuntimeError(f"Local embedding failed: {embed.text}")
            # Verify cross-product rejection and persistence with the same temporary DB.
            mismatch=client.post("/api/workflows/run",json={"task":"personalized_email","product_id":p2["id"],"prospect_id":lead["id"]})
            if mismatch.status_code!=422:raise RuntimeError("Cross-product isolation assertion failed")
            db_path=db.DB_PATH
        with closing(sqlite3.connect(db_path)) as c, c:
            analyses=c.execute("SELECT task,provider,model,duration_ms,success FROM analyses ORDER BY id").fetchall()
            icps=c.execute("SELECT product_id,content FROM icps ORDER BY id").fetchall()
            if len(icps)!=2 or icps[0][0]==icps[1][0]:raise RuntimeError("Product ICP persistence/isolation assertion failed")
            failed=[x for x in analyses if not x[4]]
            if failed:raise RuntimeError(f"Failed persistence rows: {failed}")
            for name,_,_ in WORKFLOWS:
                matching=[x for x in analyses if x[0]=={"Business profile":"business_profile","Product-specific ICP":"icp","Stored prospect research":"prospect_research","Buying-signal classification":"buying_signals","Problem statements":"problem_statements","Personalized email":"personalized_email","Prospect scoring":"prospect_score","Reply classification":"reply_classification"}[name]]
                if not matching:raise RuntimeError(f"No persisted analysis for {name}")
                if name!="Prospect scoring" and any(x[1]!="Ollama (local)" or not x[2] or x[3]<=0 for x in matching):raise RuntimeError(f"Invalid inference provenance/timing for {name}: {matching}")
            if any(x[1]!="Ollama (local)" for x in analyses if x[0]!="prospect_score"):raise RuntimeError("Non-Ollama generation provider found")
        # ICP appears twice but the assignment matrix has one product ICP row.
        rows=[next(r for r in created if r["name"]==n) for n,_,_ in WORKFLOWS]
        second_icp=next(r for r in created if r["name"]=="Product-specific ICP" and r["input"].startswith("FactoryFlow"))
        rows[1]["actual"]="Two distinct ICPs generated; both product ids verified separately"
        rows[1]["model"]=f"{rows[1]['model']} and {second_icp['model']}"
        rows[1]["duration"]=f"{rows[1]['duration']} + {second_icp['duration']}"
        rows[1]["timestamp"]=f"{rows[1]['timestamp']} ; {second_icp['timestamp']}"
        rows[1]["evidence"]="SQLite icps table contains separate product_id rows for ClinicFlow and FactoryFlow"
        captured_logs=log_buffer.getvalue()
        safe_lines=[line for line in captured_logs.splitlines() if "provider=ollama" in line]
        if not safe_lines or not any(f"endpoint={health['endpoint']}" in line and f"model={model}" in line for line in safe_lines):
            raise RuntimeError("No genuine inference log showed the configured local Ollama endpoint and model")
        if re.search(r"(?i)(bearer\s+|api[_ -]?key|sk-[a-z0-9]{16,}|gh[pousr]_[a-z0-9]{20,})",captured_logs):
            raise RuntimeError("A credential-like value appeared in inference logs")
        examples="\n".join(safe_lines[:8])
        write_report(args.report,rows,"PASS: local Ollama model and cached embedding model available; all eight workflow persistence and isolation checks passed","non-loopback DNS/socket requests rejected",examples)
        print(f"PASS: 8 local workflows under Python non-loopback guard (not full OS offline acceptance); model={model}; embeddings={embed.json()['model']}; report={args.report}")
        return 0
    except Exception as exc:
        actual=locals().get("created",[])
        for row in rows:
            done=next((r for r in actual if r["name"]==row["name"]),None)
            if done:row.update(done)
        write_report(args.report,rows,"BLOCKED/FAILED: "+repr(exc),"non-loopback DNS/socket requests rejected",log_buffer.getvalue())
        print("BLOCKED/FAILED: "+repr(exc))
        return 1
    finally:
        restore()
        logger.removeHandler(log_handler); logger.setLevel(old_level); log_handler.close()
        temporary.cleanup()

if __name__=="__main__": raise SystemExit(main())
