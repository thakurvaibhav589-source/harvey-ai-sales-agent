"""Meridian API contract tests. Model calls are mocked here, never reported as live inference."""
import json
import sqlite3
import tempfile
import unittest
import httpx
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from meridian import db, inference
from meridian.api import _ground_business_profile, _ground_research_summary, _normalize_buying_signals, _normalize_problem_statements, _sanitize_personalized_email
from meridian.main import app

class MeridianTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.previous=db.DB_PATH; self.previous_discovery=db.discovery_db_path; self.previous_model=inference.MODEL; self.previous_retries=inference.MAX_RETRIES
        db.DB_PATH=Path(self.temp.name)/"meridian.db"
        db.discovery_db_path=lambda: Path(self.temp.name)/"meridian_discovery.db"
        self.client=TestClient(app); self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None,None,None); db.DB_PATH=self.previous; db.discovery_db_path=self.previous_discovery; inference.MODEL=self.previous_model; inference.MAX_RETRIES=self.previous_retries; self.temp.cleanup()
    def product(self,name="Product One",industry="dentistry"):
        return self.client.post("/api/products",json={"name":name,"description":"Appointment platform","features":["online scheduling"],"value_prop":"Reduce phone scheduling","target_industries":[industry],"problems_solved":["missed appointments"]}).json()
    def prospect(self,product_id,name="Alex",company="Example Clinic"):
        return self.client.post("/api/prospects",json={"product_id":product_id,"name":name,"company":company,"title":"Practice Manager","website":"https://example.org","industry":"dentistry","notes":"Clinic reports missed appointments"}).json()
    def test_business_product_prospect_persistence_and_isolation(self):
        b={"company_name":"Meridian Demo Co","industry":"Software","offerings":"Sales analytics","value_proposition":"Faster research","target_market":"SMBs","challenges":"Long research cycles","sales_positioning":"Evidence first"}
        self.assertEqual(self.client.put("/api/business",json=b).json(),b)
        self.assertEqual(self.client.get("/api/business").json(),b)
        p1=self.product(); p2=self.product("Product Two","manufacturing")
        a=self.prospect(p1["id"]); z=self.prospect(p2["id"],"Sam","Factory")
        self.assertEqual([x["company"] for x in self.client.get(f"/api/prospects?product_id={p1['id']}").json()],["Example Clinic"])
        mismatch=self.client.post("/api/workflows/run",json={"task":"personalized_email","product_id":p2["id"],"prospect_id":a["id"]})
        self.assertEqual(mismatch.status_code,422)
        self.assertNotEqual(a["product_id"],z["product_id"])
        updated={**b,"industry":"Updated software"}
        self.assertEqual(self.client.put("/api/business",json=updated).status_code,200)
        self.assertEqual(self.client.get("/api/business").json(),updated)
        self.assertEqual(len(self.client.get("/api/products").json()),2)
        self.assertEqual(len(self.client.get("/api/prospects").json()),2)
    def test_business_generation_uses_saved_facts_and_persists_structured_profile(self):
        business={"company_name":"Known Co","industry":"Industrial software","offerings":"Inventory forecasting","value_proposition":"Reduce stockouts","target_market":"Regional distributors","challenges":"Manual replenishment","sales_positioning":"Fast setup"}
        self.client.put("/api/business",json=business)
        captured={}
        def fake(task,prompt,**kwargs):
            captured.update(task=task,prompt=prompt,kwargs=kwargs)
            return {"provider":"Ollama (local)","endpoint":"http://127.0.0.1:11434","model":"qwen3:4b","duration_ms":4,"content":json.dumps({"summary":"Inventory planning software for distributors.","main_capabilities":["Inventory forecasting"],"customer_help":"Helps reduce stockouts.","ideal_customer_characteristics":"Regional distributors.","operational_problems":"Manual replenishment.","key_messaging":"Plan inventory with less manual work."})}
        with patch.object(inference,"generate",side_effect=fake):
            result=self.client.post("/api/business/generate")
        self.assertEqual(result.status_code,200,result.text)
        profile=json.loads(result.json()["content"])
        self.assertEqual(captured["task"],"business_profile")
        self.assertLessEqual(captured["kwargs"]["max_tokens"],128)
        self.assertLessEqual(captured["kwargs"]["max_tokens"],128)
        for key in ("industry","offerings","value_proposition","target_market","challenges","sales_positioning"):
            self.assertEqual(profile[key],business[key])
            self.assertIn(business[key],captured["prompt"])
        self.assertEqual(profile["summary"],"Inventory planning software for distributors.")
        self.assertIn("Known Co",profile["overview"])
        self.assertIn("_generation_time_ms",profile)
        restored=self.client.get("/api/business/generate").json()
        self.assertEqual(json.loads(restored["content"])["summary"],profile["summary"])
        self.assertEqual(restored["model"],"qwen3:4b")
        saved_log=next(a for a in self.client.get("/api/logs").json()["analyses"] if a["task"]=="business_profile")
        self.assertEqual(saved_log["endpoint"],"http://127.0.0.1:11434")
        self.assertFalse(restored["outdated"])
        self.client.put("/api/business",json={**business,"industry":"New industry"})
        self.assertTrue(self.client.get("/api/business/generate").json()["outdated"])

    def test_incomplete_business_profile_uses_unknown_without_losing_saved_facts(self):
        business={"company_name":"Known Co","industry":"Software","offerings":"Scheduling","value_proposition":"Save time","target_market":"Small clinics","challenges":"Phone booking","sales_positioning":"Simple setup"}
        normalized=_ground_business_profile({"summary":"Clinic scheduling software."},business)
        self.assertEqual(normalized["industry"],business["industry"])
        self.assertEqual(normalized["offerings"],business["offerings"])
        self.assertEqual(normalized["summary"],"Clinic scheduling software.")
        self.assertEqual(normalized["customer_help"],"Unknown")
        self.assertEqual(normalized["main_capabilities"],["Scheduling"])
        self.assertEqual(_ground_business_profile({},{} )["company_name"],"Not provided")

    def test_invalid_business_json_fails_without_repair_or_context_loss(self):
        business={"company_name":"Preserved Co","industry":"Software"}
        self.client.put("/api/business",json=business)
        from unittest.mock import AsyncMock
        fake=AsyncMock(return_value={"provider":"Ollama (local)","model":"qwen3:4b","duration_ms":30,"content":"not-json"})
        with patch.object(inference,"generate_async",fake):
            response=self.client.post("/api/business/generate")
        self.assertEqual(response.status_code,502)
        self.assertIn("invalid JSON",response.json()["detail"])
        fake.assert_awaited_once()
        self.assertEqual(self.client.get("/api/business").json()["company_name"],"Preserved Co")
        self.assertIsNone(self.client.get("/api/business/generate").json()["content"])

    def test_multi_company_isolation_freshness_failure_and_safe_delete(self):
        nexora={"company_name":"Nexora Technologies","industry":"Software","offerings":"Workflow Automation, CRM Integration","value_proposition":"Connect tools and automate work","target_market":"Growing SMBs","challenges":"Disconnected systems","sales_positioning":"Operations automation"}
        second={"company_name":"Northstar Fabrication","industry":"Manufacturing","offerings":"Precision machining; Assembly","value_proposition":"Build custom metal components","target_market":"Industrial OEMs","challenges":"Long lead times","sales_positioning":"Reliable production partner"}
        h1={"X-Company-ID":"1"}
        self.assertEqual(self.client.put("/api/business",json=nexora,headers=h1).status_code,200)
        created=self.client.post("/api/companies",json=second)
        self.assertEqual(created.status_code,201,created.text)
        cid=created.json()["id"];h2={"X-Company-ID":str(cid)}
        duplicate=self.client.post("/api/companies",json={**second,"company_name":"  northstar fabrication "})
        self.assertEqual(duplicate.status_code,409)
        self.assertEqual(self.client.get("/api/business",headers=h1).json(),nexora)
        self.assertEqual(self.client.get("/api/business",headers=h2).json(),second)
        p1=self.client.post("/api/products",headers=h1,json={"name":"Nexora Automations","description":"Automation toolkit","features":["workflow builder"],"value_prop":"Fewer manual tasks","target_industries":["software"],"problems_solved":["manual work"]}).json()
        p2=self.client.post("/api/products",headers=h2,json={"name":"Northstar CNC","description":"Machining service","features":["precision cutting"],"value_prop":"Custom parts","target_industries":["manufacturing"],"problems_solved":["long lead times"]}).json()
        self.assertEqual([x["id"] for x in self.client.get("/api/products",headers=h1).json()],[p1["id"]])
        self.assertEqual([x["id"] for x in self.client.get("/api/products",headers=h2).json()],[p2["id"]])
        self.assertEqual(self.client.get(f"/api/products/{p1['id']}/icps",headers=h2).status_code,404)
        prospect1=self.client.post("/api/prospects",headers=h1,json={"product_id":p1["id"],"name":"Casey","company":"Example Co"}).json()
        prospect2=self.client.post("/api/prospects",headers=h2,json={"product_id":p2["id"],"name":"Jordan","company":"Foundry Co"}).json()
        self.client.post(f"/api/prospects/{prospect1['id']}/evidence",headers=h1,json={"url":"https://example.org/a","excerpt":"Nexora source"})
        self.client.post(f"/api/prospects/{prospect2['id']}/evidence",headers=h2,json={"url":"https://example.org/b","excerpt":"Northstar source"})
        self.assertEqual([x["id"] for x in self.client.get("/api/prospects",headers=h1).json()],[prospect1["id"]])
        self.assertEqual([x["id"] for x in self.client.get("/api/prospects",headers=h2).json()],[prospect2["id"]])
        self.assertEqual(self.client.get("/api/dashboard",headers=h1).json()["company"]["id"],1)
        self.assertEqual(self.client.get("/api/dashboard",headers=h2).json()["products"][0]["id"],p2["id"])
        cross_company=self.client.post("/api/workflows/run",headers=h2,json={"task":"personalized_email","product_id":p1["id"],"prospect_id":prospect1["id"]})
        self.assertEqual(cross_company.status_code,404)
        fake_profile={"summary":"A concise factual company summary.","customer_help":"Helps the stated market using the supplied offering.","key_messaging":"A fact-based message."}
        fake_icp={"target_industries":["manufacturing"],"company_size":"Unknown","buyer_personas":[],"decision_makers":[],"business_needs":[],"pain_points":[],"qualification_criteria":[],"exclusion_criteria":[]}
        def fake(task,prompt,**kwargs):
            return {"provider":"Ollama (local)","model":"qwen3:4b","duration_ms":8,"content":json.dumps(fake_icp if task=="icp" else fake_profile)}
        with patch.object(inference,"generate",side_effect=fake):
            self.assertEqual(self.client.post(f"/api/products/{p1['id']}/icp",headers=h1).status_code,200)
            self.assertEqual(self.client.post(f"/api/products/{p2['id']}/icp",headers=h2).status_code,200)
            self.assertEqual(self.client.post("/api/business/generate",headers=h1).status_code,200)
            self.assertEqual(self.client.post("/api/business/generate",headers=h2).status_code,200)
        saved1=json.loads(self.client.get("/api/business/generate",headers=h1).json()["content"])
        saved2=json.loads(self.client.get("/api/business/generate",headers=h2).json()["content"])
        self.assertEqual(saved1["company_name"],nexora["company_name"])
        self.assertEqual(saved2["company_name"],second["company_name"])
        self.assertEqual(self.client.get("/api/icps",headers=h1).json()[0]["product_id"],p1["id"])
        self.assertEqual(self.client.get("/api/icps",headers=h2).json()[0]["product_id"],p2["id"])
        self.assertFalse(self.client.get("/api/business/generate",headers=h1).json()["outdated"])
        self.client.put(f"/api/companies/{cid}/business",headers=h2,json={**second,"industry":"Advanced manufacturing"})
        self.assertFalse(self.client.get("/api/business/generate",headers=h1).json()["outdated"])
        saved_before=json.loads(self.client.get("/api/business/generate",headers=h2).json()["content"])
        state=self.client.get("/api/business/generate",headers=h2).json()
        self.assertTrue(state["outdated"])
        with patch.object(inference,"generate",side_effect=RuntimeError("local Qwen unavailable")):
            failed=self.client.post("/api/business/generate",headers=h2)
        self.assertEqual(failed.status_code,202)
        self.assertTrue(failed.json()["queued"])
        self.assertEqual(json.loads(self.client.get("/api/business/generate",headers=h2).json()["content"]),saved_before)
        self.assertEqual(self.client.request("DELETE",f"/api/companies/{cid}",json={"confirm":False}).status_code,400)
        deleted=self.client.request("DELETE",f"/api/companies/{cid}",json={"confirm":True})
        self.assertEqual(deleted.status_code,200,deleted.text)
        self.assertEqual(deleted.json()["related_records"],{"products":1,"prospects":1,"icps":1,"evidence":1})
        self.assertEqual(self.client.get("/api/products",headers=h1).json()[0]["id"],p1["id"])
        self.assertEqual(self.client.get("/api/business",headers=h1).json(),nexora)
        self.assertEqual(self.client.get("/api/companies").json(),[{"id":1,"company_name":"Nexora Technologies","industry":"Software","generated_at":self.client.get("/api/business/generate",headers=h1).json()["generated_at"],"has_generated_profile":True}])
        self.assertEqual(self.client.request("DELETE","/api/companies/1",json={"confirm":True}).status_code,409)

    def test_additive_legacy_migration_preserves_nexora_rows_and_history(self):
        legacy_path=Path(self.temp.name)/"legacy-upgrade.db"
        business={"company_name":"Nexora Technologies","industry":"Software / SaaS","offerings":"Workflow automation","value_proposition":"Connect tools","target_market":"Growing teams","challenges":"Manual work","sales_positioning":"Practical automation"}
        history={"overview":"Known business context: Nexora Technologies; industry: Software / SaaS; offerings: Workflow automation; target market: Growing teams",**{k:v for k,v in business.items() if k!="company_name"}}
        previous=db.DB_PATH
        try:
            with sqlite3.connect(legacy_path) as c:
                c.execute("CREATE TABLE business (id INTEGER PRIMARY KEY CHECK(id=1),profile TEXT NOT NULL DEFAULT '{}',created_at TEXT DEFAULT CURRENT_TIMESTAMP,updated_at TEXT DEFAULT CURRENT_TIMESTAMP)")
                c.execute("INSERT INTO business(id,profile) VALUES(1,?)",(json.dumps(business),))
                c.execute("CREATE TABLE products (id INTEGER PRIMARY KEY,name TEXT NOT NULL,description TEXT NOT NULL,features TEXT NOT NULL DEFAULT '[]',value_prop TEXT NOT NULL DEFAULT '',target_industries TEXT NOT NULL DEFAULT '[]',problems_solved TEXT NOT NULL DEFAULT '[]',sales_context TEXT NOT NULL DEFAULT '',created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
                c.execute("INSERT INTO products(id,name,description) VALUES(77,'Existing Nexora product','Preserve me')")
                c.execute("CREATE TABLE analyses (id INTEGER PRIMARY KEY,prospect_id INTEGER,product_id INTEGER,task TEXT NOT NULL,content TEXT NOT NULL,provider TEXT NOT NULL,model TEXT NOT NULL,duration_ms INTEGER NOT NULL,success INTEGER NOT NULL,error TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
                c.execute("INSERT INTO analyses(id,task,content,provider,model,duration_ms,success) VALUES(91,'business_profile',?,'Ollama (local)','qwen3:4b',1234,1)",(json.dumps(history),))
            db.DB_PATH=legacy_path
            db.initialize();db.initialize()
            self.assertEqual(db.row("SELECT company_id FROM products WHERE id=77")["company_id"],1)
            company=db.row("SELECT profile,generated_profile,generated_context_hash FROM companies WHERE id=1")
            self.assertEqual(json.loads(company["profile"]),business)
            self.assertEqual(json.loads(company["generated_profile"]),history)
            self.assertTrue(company["generated_context_hash"])
            self.assertEqual(db.row("SELECT company_id FROM analyses WHERE id=91")["company_id"],1)
            self.assertEqual(db.row("SELECT COUNT(*) AS n FROM products")["n"],1)
        finally:db.DB_PATH=previous

    def test_research_verification_is_grounded_in_saved_evidence_flags(self):
        evidence=[{"url":"https://source.example.org/a","excerpt":"A source claim.","verified":False}]
        result=_ground_research_summary({"verified_facts":["model invented fact"],"unverified_information":[],"missing_information":[],"sources":[],"summary":"model summary"},evidence)
        self.assertEqual(result["verified_facts"],[])
        self.assertEqual(result["unverified_information"],["A source claim."])
        self.assertEqual(result["sources"][0]["verification"],"unverified")

    def test_buying_signal_requires_matching_stored_quote_and_url(self):
        evidence=[{"url":"https://source.example.org/a","excerpt":"Hiring a new operations lead.","verified":False}]
        result=_normalize_buying_signals([{"evidence_quote":"Hiring a new operations lead.","source_url":"https://source.example.org/a","relevance":0.8,"confidence":0.7},{"evidence_quote":"Raised funding.","source_url":"https://wrong.example/","relevance":1,"confidence":1}],evidence)
        self.assertEqual(len(result),1)
        self.assertFalse(result[0]["verified"])
        placeholder=[{"url":"https://example.com/","excerpt":"This domain is for documentation examples; avoid relying on it for testing."}]
        generic=_normalize_buying_signals([{"category":"Unverified evidence","evidence_quote":placeholder[0]["excerpt"],"source_url":placeholder[0]["url"],"relevance":0,"urgency":0,"confidence":0}],placeholder)
        self.assertEqual(generic,[])

    def test_problem_statements_need_two_specific_terms_in_the_cited_source(self):
        evidence=[{"url":"https://example.com/","excerpt":"This domain is for documentation examples. Avoid relying on it for testing."}]
        fabricated=[{"statement":"The company has disconnected business applications and manual operations.","evidence_urls":[evidence[0]["url"]],"confidence":0.9}]
        self.assertEqual(_normalize_problem_statements(fabricated,evidence),[])
        supported=[{"statement":"The clinic reports missed appointments during online scheduling.","evidence_urls":["https://source.example/appointments"],"confidence":0.8}]
        evidence.append({"url":"https://source.example/appointments","excerpt":"The clinic reports missed appointments during online scheduling."})
        result=_normalize_problem_statements(supported,evidence)
        self.assertEqual(len(result),1);self.assertEqual(result[0]["evidence_urls"],["https://source.example/appointments"])

    def test_email_guard_removes_unsupported_metrics_and_social_proof(self):
        context={"research_evidence":[{"url":"https://source.example.org/a","excerpt":"Manual booking takes time."}]}
        result=_sanitize_personalized_email({"subject":"ClinicFlow scheduling","body":"Given your focus on operational efficiency and integration needs. Clinics like yours improve by 70%. Manual booking takes time.","evidence_used":["Manual booking takes time.","https://wrong.example/"]},context)
        self.assertEqual(result["body"],"Manual booking takes time.")
        self.assertEqual(result["evidence_used"],["Manual booking takes time."])

    def test_legacy_email_log_is_sanitized_for_display_without_mutating_history(self):
        product=self.product();lead=self.prospect(product["id"])
        self.client.post(f"/api/prospects/{lead['id']}/evidence",json={"url":"https://example.org/about","excerpt":"The public page describes the product category."})
        raw={"subject":"Efficiency gains","body":"Given your focus on operational efficiency and integration needs. We have helped companies like yours grow by 40%.","evidence_used":[]}
        with db.connect() as c:c.execute("INSERT INTO analyses(prospect_id,product_id,task,content,provider,model,duration_ms,success,company_id) VALUES(?,?,?,?,?,?,0,1,1)",(lead["id"],product["id"],"personalized_email",json.dumps(raw),"Ollama (local)","qwen3:4b"))
        response=self.client.get("/api/logs").json()
        saved=next(item for item in response["analyses"] if item["task"]=="personalized_email")
        content=json.loads(saved["content"])
        self.assertIn("presentation_error",content)
        self.assertEqual(json.loads(db.row("SELECT content FROM analyses WHERE task='personalized_email'")["content"]),raw)

    def test_dashboard_snapshot_batches_primary_data(self):
        p=self.product(); lead=self.prospect(p["id"])
        self.client.post(f"/api/prospects/{lead['id']}/evidence",json={"url":"https://example.org/about","excerpt":"A sourced fact."})
        snapshot=self.client.get("/api/dashboard")
        self.assertEqual(snapshot.status_code,200)
        self.assertEqual(snapshot.json()["products"][0]["id"],p["id"])
        self.assertEqual(snapshot.json()["prospects"][0]["evidence"][0]["excerpt"],"A sourced fact.")

    def test_embedding_input_limit_has_plain_error_message(self):
        response=self.client.post("/api/embeddings",json={"texts":["valid"]*65})
        self.assertEqual(response.status_code,422)
        self.assertIn("1-64",response.json()["detail"])

    def test_all_eight_workflows_record_execution(self):
        self.client.put("/api/business",json={"company_name":"Demo","industry":"Software"})
        p=self.product(); lead=self.prospect(p["id"])
        self.client.post(f"/api/prospects/{lead['id']}/evidence",json={"url":"https://example.org/about","excerpt":"The clinic is hiring an operations coordinator and reports missed appointments.","verified":True})
        def fake(task,prompt,**kwargs):
            content={"prospect_research":'{"verified_facts":[],"unverified_information":[],"missing_information":[],"sources":[],"summary":"test"}',"buying_signals":"[]","problem_statements":"[]","personalized_email":'{"subject":"Test","body":"Test","evidence_used":[]}',"reply_classification":'{"category":"Interested","explanation":"test","confidence":0.8}'}.get(task,'{"result":"test response"}')
            return {"provider":"Ollama (local)","model":"qwen3:4b","duration_ms":8,"content":content}
        with patch.object(inference,"generate",side_effect=fake):
            self.assertEqual(self.client.post("/api/business/generate").status_code,200)
            self.assertEqual(self.client.post(f"/api/products/{p['id']}/icp").status_code,200)
            self.assertEqual(len(self.client.get(f"/api/products/{p['id']}/icps").json()),1)
            for task in ("prospect_research","buying_signals","problem_statements","personalized_email"):
                r=self.client.post("/api/workflows/run",json={"task":task,"product_id":p["id"],"prospect_id":lead["id"]})
                self.assertEqual(r.status_code,200,task)
            reply=self.client.post("/api/workflows/run",json={"task":"reply_classification","text":"Could you send more information?"})
            self.assertEqual(reply.status_code,200)
        score=self.client.post(f"/api/prospects/{lead['id']}/score")
        self.assertEqual(score.status_code,200);self.assertIn("weights",score.json()["explanation"])
        logs=self.client.get("/api/logs").json()
        self.assertGreaterEqual(len(logs["tasks"]),7)
        self.assertTrue(all(x["success"] for x in logs["analyses"] if x["task"]!="prospect_score"))
        self.assertIn("prospect_research",[x["task"] for x in logs["analyses"]])
        generated=next(x for x in logs["analyses"] if x["task"]=="business_profile")
        self.assertTrue(json.loads(generated["content"])["industry"] == "Software")
        self.assertTrue(generated["success"])
    def test_csv_validation_and_public_research_input_validation(self):
        p=self.product()
        good=f"name,company,product_id,website\nMorgan,Clinic,{p['id']},https://example.org\n"
        result=self.client.post("/api/prospects/import",content=good,headers={"Content-Type":"text/csv"})
        self.assertEqual(result.status_code,200); self.assertEqual(result.json()["imported"],1)
        bad=self.client.post("/api/prospects/import",content="company\nClinic\n")
        self.assertEqual(bad.status_code,400)
    def test_local_provider_failure_is_explicit_and_task_can_be_retried_from_queue(self):
        old=inference.OLLAMA_URL;inference.OLLAMA_URL="http://127.0.0.1:1";inference.invalidate_status_cache()
        try:
            r=self.client.post("/api/business/generate")
            self.assertEqual(r.status_code,422) # no saved profile; inference is not attempted
            self.client.put("/api/business",json={"company_name":"Demo"})
            r=self.client.post("/api/business/generate")
            self.assertEqual(r.status_code,202,r.text)
            queued=r.json();self.assertTrue(queued["queued"]);self.assertEqual(queued["status"],"queued")
            logs=self.client.get("/api/logs").json()
            self.assertTrue(logs["tasks"]);self.assertEqual(logs["tasks"][0]["status"],"failed")
            self.assertFalse(logs["analyses"][0]["success"])
            self.assertEqual(logs["queued_tasks"][0]["status"],"queued")
            self.assertEqual(self.client.get("/api/business").json()["company_name"],"Demo")
            async def fake_generate(*args,**kwargs):
                return {"provider":"Ollama (local)","endpoint":"http://127.0.0.1:1","model":"qwen3:4b","duration_ms":12,"content":"{}"}
            with patch.object(inference,"generate_async",side_effect=fake_generate):
                retried=self.client.post(f"/api/tasks/queue/{queued['queue_id']}/retry")
            self.assertEqual(retried.status_code,200,retried.text)
            self.assertEqual(retried.json()["status"],"completed")
            self.assertTrue(retried.json()["result"]["task_id"])
            queue=self.client.get("/api/tasks/queue").json()
            self.assertEqual(queue[0]["status"],"completed")
        finally:
            inference.OLLAMA_URL=old;inference.invalidate_status_cache()
    def test_missing_local_model_is_detected_before_generate_request(self):
        health={"available":True,"model_available":False,"model":"qwen3:4b","error":"model missing"}
        with patch.object(inference,"status",return_value=health), patch.object(inference.httpx,"Client") as client:
            with self.assertRaises(inference.InferenceFailure) as failure:inference.generate("unit_test","{}");
            self.assertEqual(failure.exception.code,"model_missing")
            client.assert_not_called()
    def test_qwen_chat_disables_thinking_and_reports_ollama_timings(self):
        captured={}
        class Response:
            def raise_for_status(self):pass
            def json(self):return {"message":{"content":"{\"ok\":true}"},"total_duration":2_500_000_000,"load_duration":500_000_000,"prompt_eval_count":31,"eval_count":17}
        class Client:
            def __init__(self,**kwargs):captured["timeout"]=kwargs["timeout"]
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def post(self,url,json):captured.update(url=url,payload=json);return Response()
        health={"available":True,"model_available":True,"model":"qwen3:4b"}
        with patch.object(inference,"status",return_value=health),patch.object(inference.httpx,"Client",Client):
            result=inference.generate("business_profile","{}",max_tokens=256)
        payload=captured["payload"]
        self.assertTrue(captured["url"].endswith("/api/chat"))
        self.assertFalse(payload["think"])
        self.assertEqual(payload["keep_alive"],inference.MODEL_KEEP_ALIVE)
        self.assertEqual(payload["options"]["num_predict"],256)
        self.assertEqual(result["duration_ms"],2500)
        self.assertEqual(result["load_duration_ms"],500)
        self.assertEqual(result["eval_count"],17)

    def test_local_inference_retries_transient_connection_failures(self):
        inference.MODEL="qwen3:4b"; inference.MAX_RETRIES=2
        health={"available":True,"model_available":True,"model":"qwen3:4b","error":None}
        calls={"n":0}
        class Response:
            def raise_for_status(self):pass
            def json(self):return {"message":{"content":"{\"ok\":true}"}}
        class Client:
            def __init__(self,**kwargs):pass
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def post(self,*args,**kwargs):
                calls["n"]+=1
                if calls["n"]<3:raise httpx.ConnectError("temporary local connection error")
                return Response()
        with patch.object(inference,"status",return_value=health), patch.object(inference.httpx,"Client",Client), patch.object(inference.time,"sleep"):
            result=inference.generate("unit_test","{}")
        self.assertEqual(calls["n"],3);self.assertEqual(result["attempts"],3)
    def test_invalid_inputs_and_empty_database(self):
        self.assertEqual(self.client.get("/api/products").json(),[])
        self.assertEqual(self.client.get("/api/prospects").json(),[])
        self.assertEqual(self.client.post("/api/products",json={"name":"","description":""}).status_code,422)
        self.assertEqual(self.client.post("/api/workflows/run",json={"task":"personalized_email"}).status_code,422)
    def test_status_force_refresh_reports_loaded_and_installed_separately(self):
        value={"available":True,"model_available":True,"model_loaded":False,"model":"qwen3:4b","models":["qwen3:4b"],"hardware":{},"embeddings":{},"offline_ready":True}
        with patch.object(inference,"status",return_value=value) as status:
            response=self.client.get("/api/status?refresh=true")
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.json()["model_available"])
        self.assertFalse(response.json()["model_loaded"])
        status.assert_called_once_with(force_refresh=True)

    def test_frontend_business_profile_is_structured_persisted_and_responsive(self):
        script=self.client.get("/assets/app.js").text
        html=self.client.get("/").text
        css=self.client.get("/assets/app.css").text
        for heading in ("Business Overview","Products & Services","Value Proposition","Target Audience","Business Challenges","Sales Positioning"):
            self.assertIn(heading,script)
        self.assertIn("JSON.parse(content)",script)
        self.assertIn("loadGeneratedBusinessProfile()",script)
        self.assertIn("Generating your business profile...",script)
        self.assertIn("businessGenerationTimer",script)
        self.assertIn("main_capabilities",script)
        self.assertIn("grid-template-columns:1fr",css)
        self.assertIn("business-profile-grid",html)
        self.assertNotIn("<pre class=\"output\">${esc(content)}",script)

    def test_frontend_initialization_has_independent_fallbacks_and_business_fields(self):
        script=self.client.get("/assets/app.js").text
        html=self.client.get("/").text
        for field in ("company_name","industry","offerings","value_proposition","target_market","challenges","sales_positioning"):
            self.assertIn(field,script)
            self.assertIn(f'name="{field}"',html)
        self.assertIn("loadBusiness()",script)
        self.assertIn("loadWorkspaceFallback(error,epoch,companyId)",script)
        self.assertIn("X-Company-ID",script)
        self.assertIn("meridian-company",script)
        self.assertIn("/api/companies",script)
        self.assertIn("Promise.allSettled([loadBusiness({epoch,companyId}), loadStatus(), loadGeneratedBusinessProfile({epoch,companyId}), loadLogs(true)])",script)
        self.assertIn("Saved business details were not changed",script)
        self.assertIn("return 370000",script)
        self.assertIn("Could not load saved business details",script)

    def test_dashboard_assets_model_selection_and_remote_url_rejection(self):
        page=self.client.get("/")
        self.assertEqual(page.status_code,200);self.assertIn("Meridian",page.text);self.assertIn("Products & ICPs",page.text)
        self.assertEqual(self.client.get("/assets/app.js").status_code,200)
        self.assertEqual(self.client.get("/docs").status_code,404)
        selected=self.client.put("/api/settings/model",json={"model":"qwen3:8b"})
        self.assertEqual(selected.status_code,200);self.assertEqual(self.client.get("/api/status").json()["model"],"qwen3:8b")
        invalid=self.client.put("/api/settings/model",json={"model":"--remote-api"})
        self.assertEqual(invalid.status_code,422)
        self.client.put("/api/business",json={"company_name":"Demo"})
        old=inference.OLLAMA_URL;inference.OLLAMA_URL="https://api.example.com";inference.invalidate_status_cache()
        try:self.assertEqual(self.client.post("/api/business/generate").status_code,503)
        finally:inference.OLLAMA_URL=old;inference.invalidate_status_cache()
    def test_public_discovery_uses_existing_module_and_reports_provider_results(self):
        p=self.product()
        class Report:
            def as_dict(self):return {"provider":"osm","found":0,"new_companies":0,"run_id":"","errors":["fixture: no provider call made"],"estimated_cost":0.0}
        async def fake_run(*args,**kwargs):return Report()
        with patch("sellbird.collectors.discover.run_discovery",side_effect=fake_run):
            response=self.client.post("/api/discover",json={"product_id":p["id"],"industry":"dentistry","location":"Austin, Texas"})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["provider"],"osm")
        self.assertEqual(response.json()["saved_to_meridian"],0)


    def test_osm_categories_and_unsupported_category(self):
        from sellbird.collectors.discover import OpenStreetMap
        osm=OpenStreetMap()
        self.assertIn("office=it",osm._tags("IT services companies"))
        self.assertIn("shop=computer",osm._tags("Computer repair"))
        p=self.product()
        response=self.client.post("/api/discover",json={"product_id":p["id"],"industry":"quantum consulting","location":"Noida"})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["status"],"unsupported_category")
        self.assertIn("computer repair",response.json()["suggestions"])

    def test_url_normalization_accepts_public_websites_and_ssrf_ips_are_rejected(self):
        from meridian.api import _normalize_public_website
        from sellbird.public_http import _public_address
        self.assertEqual(_normalize_public_website(" https://example.com "), "https://example.com/")
        self.assertEqual(_normalize_public_website("example.com"), "https://example.com/")
        with self.assertRaises(ValueError):_normalize_public_website("javascript:alert(1)")
        with self.assertRaises(ValueError):_public_address("127.0.0.1")
        with self.assertRaises(ValueError):_public_address("10.0.0.1")

    def test_csv_import_reports_rows_and_skips_existing_duplicates(self):
        p=self.product()
        self.prospect(p["id"],"Morgan","Clinic")
        payload="\n".join(["name,company,product_id,website","Morgan,Clinic,"+str(p["id"])+",https://example.org","Alex,Other,"+str(p["id"])+",https://other.example",",Missing,"+str(p["id"])+",","Bad,Product,999,",",,,"])+"\n"
        result=self.client.post("/api/prospects/import",content=payload,headers={"Content-Type":"text/csv"})
        self.assertEqual(result.status_code,200,result.text)
        data=result.json()
        self.assertEqual((data["imported"],data["skipped"],data["rejected"]),(1,2,2))
        self.assertEqual([x["status"] for x in data["rows"]],["skipped","imported","rejected","rejected","skipped"])
        names=[x["name"] for x in self.client.get("/api/prospects").json()]
        self.assertEqual(names.count("Morgan"),1);self.assertIn("Alex",names)

    def test_score_matches_partial_industry_phrase_conservatively(self):
        product=self.product(industry="IT & Software")
        lead=self.client.post("/api/prospects",json={"product_id":product["id"],"name":"Test Contact","company":"Example","industry":"Software / SaaS"}).json()
        result=self.client.post(f"/api/prospects/{lead['id']}/score").json()
        self.assertEqual(result["icp_fit"],100)
        self.assertIn("it & software",result["explanation"]["fit_matches"])
        self.assertEqual(result["buying_intent"],0)

    def test_scoring_ignores_unverified_note_buying_signals(self):
        p=self.product();lead=self.prospect(p["id"])
        with db.connect() as c:c.execute("UPDATE prospects SET notes='hiring expansion funding' WHERE id=?",(lead["id"],))
        first=self.client.post(f"/api/prospects/{lead['id']}/score").json()
        second=self.client.post(f"/api/prospects/{lead['id']}/score").json()
        self.assertEqual(first,second)
        self.assertEqual(first["buying_intent"],0)
        self.assertEqual(first["business_relevance"],0)
        self.assertEqual(first["evidence_quality"],0)
        self.assertIn("No research evidence is saved.",first["explanation"]["missing_information"])
        self.assertIn("not an AI prediction",first["method"])
        self.client.post(f"/api/prospects/{lead['id']}/evidence",json={"url":"https://example.org/hiring","title":"Hiring","excerpt":"The company is hiring an operations manager.","verified":True})
        verified=self.client.post(f"/api/prospects/{lead['id']}/score").json()
        self.assertGreater(verified["buying_intent"],0)
        self.assertEqual(verified["explanation"]["verified_evidence_count"],1)

    def test_research_persists_title_and_retry_is_idempotent(self):
        p=self.product();lead=self.prospect(p["id"])
        class Page:
            status_code=200
            url=httpx.URL("https://example.org/")
            content=b"<html><head><title>Example Company</title></head><body><h1>Example public page</h1></body></html>"
            text=content.decode()
            def raise_for_status(self):pass
        class MissingRobots:
            status_code=404
        class Client:
            async def __aenter__(self):return self
            async def __aexit__(self,*args):pass
            async def get(self,url,**kwargs):return MissingRobots() if str(url).endswith("/robots.txt") else Page()
        with patch("sellbird.public_http.public_http_client",return_value=Client()):
            first=self.client.post(f"/api/prospects/{lead['id']}/research")
            second=self.client.post(f"/api/prospects/{lead['id']}/research")
        self.assertEqual(first.status_code,200,first.text)
        self.assertEqual(first.json()["title"],"Example Company")
        self.assertTrue(first.json()["created"]);self.assertFalse(second.json()["created"])
        saved=self.client.get("/api/prospects").json()[0]["evidence"]
        self.assertEqual(len(saved),1);self.assertFalse(saved[0]["verified"])

    def test_discovery_failure_is_distinct_from_zero_results(self):
        from unittest.mock import AsyncMock
        p=self.product()
        class Report:
            run_id=""
            def as_dict(self):return {"run_id":"","found":0,"errors":["Every public Overpass mirror is unavailable."],"estimated_cost":0}
        with patch("sellbird.collectors.discover.run_discovery",new=AsyncMock(return_value=Report())):
            response=self.client.post("/api/discover",json={"product_id":p["id"],"industry":"computer repair","location":"Noida"})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["status"],"provider_error")
        self.assertIn("Overpass",response.json()["errors"][0])

    def test_frontend_structured_results_and_status_containers(self):
        script=self.client.get("/assets/app.js").text
        html=self.client.get("/").text
        for label in ("Target industries","Buyer roles","Qualification criteria","Exclusion criteria","Pain points","Buying triggers","Product capabilities"):
            self.assertIn(label,script)
        self.assertIn("renderWorkflowResult",script);self.assertIn("evidence_status",script)
        self.assertIn("researchStatus",html);self.assertIn("csvImportOutput",html)
        self.assertNotIn("JSON.stringify(result.explanation",script)
        self.assertIn("grid-template-columns:1fr",self.client.get("/assets/app.css").text)

    def test_frontend_restores_saved_workflow_outputs_and_scoped_selections(self):
        script=self.client.get("/assets/app.js").text
        self.assertIn("restoreSavedResults",script)
        self.assertIn("meridian-prospect-selection",script)
        research_slice=script[script.index("function renderProspects"):script.index("function chooseResearch")]
        self.assertIn("populateProspects('#researchProspect');",research_slice)
        self.assertIn("selector==='#researchProspect'?0",script)
        selection_slice=script[script.index("function chooseResearch(id)"):script.index("function chooseOutreach(id)")]
        self.assertIn("rememberProspectSelection('#researchProspect',0)",selection_slice)
        self.assertIn("rememberProspectSelection",script[script.index("function chooseResearch(id)"):script.index("function chooseOutreach(id)")])
        self.assertIn("if (id) rememberProspectSelection",script[script.index("async function researchSelected"):script.index("async function synthesizeStoredResearch")])
        self.assertIn("$('#researchProspect').value=String(prospect.id);",script[script.index("async function synthesizeStoredResearch"):script.index("async function saveEvidence")])
        self.assertIn("latestAnalyses=items",script)
        self.assertIn("item.prospect_id===prospectId",script)
        self.assertNotIn("renderWorkflowResult('icp',",script)
        self.assertNotIn("</a> ? ",script)
        self.assertNotIn("weight ? ",script)
        self.assertIn("latestAnalyses.find((item)=>item.success&&['buying_signals','problem_statements','personalized_email'].includes(item.task)",script)
        self.assertIn("120000",script)
        self.assertIn("meridian-product-' + (selectedCompanyId ?? 'draft')",script)

    def test_prospect_website_can_be_added_for_research_and_is_company_scoped(self):
        product=self.product();lead=self.prospect(product["id"])
        response=self.client.put(f"/api/prospects/{lead['id']}/website",json={"website":"  example.com  "})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["website"],"https://example.com/")
        invalid=self.client.put(f"/api/prospects/{lead['id']}/website",json={"website":"http://127.0.0.1/admin"})
        self.assertEqual(invalid.status_code,422)
        second=self.client.post("/api/companies",json={"company_name":"Other Company"}).json()
        hidden=self.client.put(f"/api/prospects/{lead['id']}/website",headers={"X-Company-ID":str(second['id'])},json={"website":"other.example"})
        self.assertEqual(hidden.status_code,404)

    def test_evidence_review_is_explicit_scoped_and_drives_explained_score(self):
        product=self.product();lead=self.prospect(product["id"])
        with db.connect() as c:c.execute("INSERT INTO icps(product_id,content) VALUES(?,?)",(product["id"],json.dumps({"target_industries":["dentistry","enterprise hospitals"],"buyer_personas":["Practice Manager"]})))
        evidence=self.client.post(f"/api/prospects/{lead['id']}/evidence",json={"url":"https://example.org/jobs","title":"Careers","excerpt":"The clinic is hiring an operations manager and uses online scheduling."}).json()
        before=self.client.post(f"/api/prospects/{lead['id']}/score").json()
        self.assertEqual(before["buying_intent"],0);self.assertEqual(before["business_relevance"],0)
        self.assertEqual(before["explanation"]["unverified_evidence_count"],1)
        self.assertIn("dentistry",before["explanation"]["fit_matches"])
        self.assertIn("enterprise hospitals",before["explanation"]["fit_not_established"])
        self.assertIn("unknown, not proof",before["explanation"]["unmatched_icp_note"])
        self.assertEqual(round(sum(f["weighted_points"] for f in before["factor_breakdown"])),before["overall"])
        missing=self.client.patch(f"/api/prospects/{lead['id']}/evidence/9999",json={"verified":True})
        self.assertEqual(missing.status_code,404)
        reviewed=self.client.patch(f"/api/prospects/{lead['id']}/evidence/{evidence['id']}",json={"verified":True})
        self.assertEqual(reviewed.status_code,200);self.assertTrue(reviewed.json()["verified"])
        after=self.client.post(f"/api/prospects/{lead['id']}/score").json()
        self.assertGreater(after["buying_intent"],0);self.assertGreater(after["business_relevance"],0)
        reverted=self.client.patch(f"/api/prospects/{lead['id']}/evidence/{evidence['id']}",json={"verified":False})
        self.assertEqual(reverted.status_code,200);self.assertFalse(reverted.json()["verified"])

    def test_research_empty_website_has_add_website_help_and_provider_error_is_distinct(self):
        product=self.product()
        lead=self.client.post("/api/prospects",json={"product_id":product["id"],"name":"Casey","company":"No Website"}).json()
        response=self.client.post(f"/api/prospects/{lead['id']}/research")
        self.assertEqual(response.status_code,422)
        self.assertIn("Add the prospect's public website",response.json()["detail"])
        script=self.client.get("/assets/app.js").text
        self.assertIn("Add website",script);self.assertIn("A public website is required",script)
        self.assertIn("research collection failed",script.lower())
        self.assertEqual(self.client.put(f"/api/prospects/{lead['id']}/website",json={"website":"https://example.com"}).status_code,200)

    def test_scoring_ui_explains_weights_and_does_not_render_raw_json(self):
        script=self.client.get("/assets/app.js").text
        self.assertIn("weighted_points",script);self.assertIn("ICP criteria not established",script)
        self.assertIn("unknown, not proof",script);self.assertNotIn("</a> ? ",script)

    def test_frontend_scopes_inflight_company_loads_and_ignores_stale_logs(self):
        script=self.client.get("/assets/app.js").text
        self.assertIn("businessLoadPromises.get(companyId)",script)
        self.assertIn("businessGeneratedLoadPromises.get(companyId)",script)
        self.assertIn("logsPromise.companyId===requestCompanyId",script)
        self.assertIn("requestEpoch!==companyEpoch||requestCompanyId!==selectedCompanyId",script)

if __name__=="__main__":unittest.main()
