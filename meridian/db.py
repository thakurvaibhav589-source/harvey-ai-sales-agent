"""Isolated, additive SQLite persistence for Meridian's product/evidence data."""
import hashlib, json, os, sqlite3
from pathlib import Path
from contextlib import contextmanager
PROJECT_ROOT=Path(__file__).resolve().parents[1]
_database=Path(os.getenv("MERIDIAN_DATABASE", "data/meridian.db"))
DB_PATH=_database if _database.is_absolute() else PROJECT_ROOT/_database
def discovery_db_path():
    configured=os.getenv("MERIDIAN_DISCOVERY_DATABASE", "").strip()
    if not configured:return DB_PATH.with_name("meridian_discovery.db")
    path=Path(configured)
    return path if path.is_absolute() else PROJECT_ROOT/path

def initialize():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(DB_PATH,timeout=5) as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
        c.execute("PRAGMA busy_timeout=5000")
        c.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS business (id INTEGER PRIMARY KEY CHECK(id=1), profile TEXT NOT NULL DEFAULT '{}', created_at TEXT DEFAULT CURRENT_TIMESTAMP, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
        INSERT OR IGNORE INTO business(id) VALUES(1);
        CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL, features TEXT NOT NULL DEFAULT '[]', value_prop TEXT NOT NULL DEFAULT '', target_industries TEXT NOT NULL DEFAULT '[]', problems_solved TEXT NOT NULL DEFAULT '[]', sales_context TEXT NOT NULL DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS icps (id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE, content TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS prospects (id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id), name TEXT NOT NULL, company TEXT NOT NULL DEFAULT '', title TEXT NOT NULL DEFAULT '', website TEXT NOT NULL DEFAULT '', company_size TEXT NOT NULL DEFAULT '', industry TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS evidence (id INTEGER PRIMARY KEY, prospect_id INTEGER NOT NULL REFERENCES prospects(id) ON DELETE CASCADE, url TEXT NOT NULL, excerpt TEXT NOT NULL, verified INTEGER NOT NULL DEFAULT 0, source TEXT NOT NULL DEFAULT 'user supplied', researched_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS analyses (id INTEGER PRIMARY KEY, prospect_id INTEGER REFERENCES prospects(id) ON DELETE CASCADE, product_id INTEGER REFERENCES products(id) ON DELETE CASCADE, task TEXT NOT NULL, content TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL, endpoint TEXT NOT NULL DEFAULT '', duration_ms INTEGER NOT NULL, success INTEGER NOT NULL, error TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, task TEXT NOT NULL, prospect_id INTEGER, product_id INTEGER, status TEXT NOT NULL, error TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, finished_at TEXT);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS ix_prospect_product ON prospects(product_id);
        CREATE INDEX IF NOT EXISTS ix_prospect_product_website ON prospects(product_id,website);
        CREATE INDEX IF NOT EXISTS ix_prospect_product_company ON prospects(product_id,company);
        CREATE INDEX IF NOT EXISTS ix_icps_product_id ON icps(product_id,id DESC);
        CREATE INDEX IF NOT EXISTS ix_evidence_prospect ON evidence(prospect_id,id DESC);
        CREATE INDEX IF NOT EXISTS ix_analysis_created ON analyses(created_at);
        """)
        # Additive provenance field for the sanitized local Ollama endpoint.
        analysis_columns={row[1] for row in c.execute("PRAGMA table_info(analyses)")}
        if "endpoint" not in analysis_columns:
            c.execute("ALTER TABLE analyses ADD COLUMN endpoint TEXT NOT NULL DEFAULT ''")
        evidence_columns={row[1] for row in c.execute("PRAGMA table_info(evidence)")}
        if "title" not in evidence_columns:
            c.execute("ALTER TABLE evidence ADD COLUMN title TEXT NOT NULL DEFAULT ''")
        # Additive company migration: id=1 adopts the existing singleton business
        # row so existing products and histories retain their legacy ownership.
        had_companies=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='companies'").fetchone() is not None
        c.execute("""CREATE TABLE IF NOT EXISTS companies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name_key TEXT NOT NULL UNIQUE,
            profile TEXT NOT NULL,
            generated_profile TEXT,
            generated_context_hash TEXT,
            generated_at TEXT,
            generation_duration_ms INTEGER,
            generation_model TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        legacy=c.execute("SELECT profile,created_at,updated_at FROM business WHERE id=1").fetchone()
        legacy_profile={}
        if legacy:
            try:legacy_profile=json.loads(legacy[0])
            except (ValueError,TypeError):legacy_profile={}
        company_name=str(legacy_profile.get("company_name","")).strip()
        company_key=company_name.casefold() or "legacy-company-1"
        if not had_companies:
            c.execute("INSERT OR IGNORE INTO companies(id,company_name_key,profile,created_at,updated_at) VALUES(1,?,?,?,?)",(company_key,json.dumps(legacy_profile,ensure_ascii=False),legacy[1] if legacy else None,legacy[2] if legacy else None))
        for table,delete_action in (("products","RESTRICT"),("analyses","CASCADE"),("tasks","CASCADE")):
            columns={row[1] for row in c.execute(f"PRAGMA table_info({table})")}
            if "company_id" not in columns:
                c.execute(f"ALTER TABLE {table} ADD COLUMN company_id INTEGER REFERENCES companies(id) ON DELETE {delete_action}")
        c.execute("UPDATE products SET company_id=1 WHERE company_id IS NULL")
        c.execute("UPDATE analyses SET company_id=(SELECT company_id FROM products WHERE products.id=analyses.product_id) WHERE company_id IS NULL AND product_id IS NOT NULL")
        c.execute("UPDATE analyses SET company_id=1 WHERE company_id IS NULL AND task='business_profile'")
        c.execute("UPDATE tasks SET company_id=(SELECT company_id FROM products WHERE products.id=tasks.product_id) WHERE company_id IS NULL AND product_id IS NOT NULL")
        c.execute("UPDATE tasks SET company_id=1 WHERE company_id IS NULL AND task='business_profile'")
        c.execute("CREATE INDEX IF NOT EXISTS ix_products_company ON products(company_id,id DESC)")
        c.execute("CREATE INDEX IF NOT EXISTS ix_analyses_company ON analyses(company_id,id DESC)")
        c.execute("CREATE INDEX IF NOT EXISTS ix_tasks_company ON tasks(company_id,id DESC)")
        c.execute("""CREATE TABLE IF NOT EXISTS deferred_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
            product_id INTEGER REFERENCES products(id) ON DELETE CASCADE,
            prospect_id INTEGER REFERENCES prospects(id) ON DELETE CASCADE,
            kind TEXT NOT NULL,
            task TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            request_hash TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            attempts INTEGER NOT NULL DEFAULT 0,
            error TEXT,
            result_task_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        c.execute("CREATE INDEX IF NOT EXISTS ix_deferred_company_status ON deferred_tasks(company_id,status,id DESC)")
        company=c.execute("SELECT generated_profile FROM companies WHERE id=1").fetchone()
        if not had_companies and company and not company[0]:
            old=c.execute("SELECT content,model,duration_ms,created_at FROM analyses WHERE task='business_profile' AND success=1 AND company_id=1 ORDER BY id DESC LIMIT 1").fetchone()
            if old:
                try:generated=json.loads(old[0])
                except (ValueError,TypeError):generated={}
                matching=all(generated.get(k)==legacy_profile.get(k) for k in ("industry","offerings","value_proposition","target_market","challenges","sales_positioning")) and company_name and company_name in str(generated.get("overview",""))
                context=json.dumps(legacy_profile,ensure_ascii=False,sort_keys=True,separators=(",",":"))
                fingerprint=hashlib.sha256(context.encode("utf-8")).hexdigest() if matching else None
                c.execute("UPDATE companies SET generated_profile=?,generated_context_hash=?,generated_at=?,generation_duration_ms=?,generation_model=? WHERE id=1",(old[0],fingerprint,old[3],old[2],old[1]))

@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB_PATH,timeout=5); c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON"); c.execute("PRAGMA busy_timeout=5000"); c.execute("PRAGMA synchronous=NORMAL")
    try: yield c; c.commit()
    finally: c.close()

def all_rows(sql,args=()):
    with connect() as c: return [dict(r) for r in c.execute(sql,args).fetchall()]
def row(sql,args=()):
    with connect() as c:
        r=c.execute(sql,args).fetchone(); return dict(r) if r else None
def begin_task(task, product_id, prospect_id, company_id=None):
    with connect() as c:
        cur=c.execute("INSERT INTO tasks(task,prospect_id,product_id,company_id,status) VALUES(?,?,?,?,'running')",(task,prospect_id,product_id,company_id)); return cur.lastrowid
def finish_task(task_id, task, product_id, prospect_id, result=None, error=None, model="", duration_ms=0, company_id=None, endpoint=""):
    ok=result is not None
    with connect() as c:
        c.execute("UPDATE tasks SET status=?,error=?,finished_at=CURRENT_TIMESTAMP WHERE id=?",("completed" if ok else "failed",error,task_id))
        c.execute("INSERT INTO analyses(prospect_id,product_id,task,content,provider,model,endpoint,duration_ms,success,error,company_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(prospect_id,product_id,task,result.get("content","") if result else "","Ollama (local)",result.get("model",model) if result else model,result.get("endpoint","") if result else endpoint,result.get("duration_ms",duration_ms) if result else duration_ms,int(ok),error,company_id))
    return task_id
