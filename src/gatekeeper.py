"""Plays Agent Gatekeeper's scenarios in Python with the exact SQL the demo uses (read straight out of index.html).
Run: python src/gatekeeper.py           (a normal window, then the four attacks and the month-end sync)
Needs: pip install duckdb
"""
import os, re
import duckdb

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCENARIOS = ["stolen_token", "hijack", "loop", "probe", "month_end"]

def sql(name):
    with open(os.path.join(ROOT, "index.html")) as f: html = f.read()
    return re.search(rf'<script type="text/x-sql" id="sql-{name}">([\s\S]*?)</script>', html).group(1)

def action(name):
    part = [p for p in sql("actions").split("-- name: ") if p.startswith(name + "\n")][0]
    return part[len(name) + 1:].strip()

def fill(text, **p):
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(p[m.group(1)]), text)

def run_script(con, text):
    for part in re.split(r";\s*\n", text):
        part = re.sub(r"^(\s*--[^\n]*\n)+", "", part).strip()
        if part and not part.startswith("--"): con.execute(part)

class Platform:
    def __init__(self, auto=True):
        self.con = duckdb.connect(); self.win = 0; self.auto = auto
        s = lambda n: os.path.join(ROOT, "sample", n)
        run_script(self.con, fill(sql("load"), AGENTS=s("agents.csv"), TOOLS=s("allowed_tools.csv"), TOKENS=s("tokens.csv"), TRAFFIC=s("traffic.csv")))
        run_script(self.con, sql("reset"))
        self.play("")
    def play(self, scenario):
        self.win += 1; w = self.win
        run_script(self.con, fill(sql("run-window"), WIN=w, SCENARIO=scenario or "none"))
        run_script(self.con, fill(sql("detect"), WIN=w))
        run_script(self.con, fill(sql("respond"), WIN=w, AUTO="TRUE" if self.auto else "FALSE"))
        return self.rows(f"SELECT * FROM alerts WHERE win = {w} ORDER BY alert_id")
    def do(self, name, **p): run_script(self.con, fill(action(name), **p))
    def rows(self, q):
        cur = self.con.execute(q); cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    def status(self, agent): return self.rows(f"SELECT status FROM agents WHERE agent_id = '{agent}'")[0]["status"]
    def incident(self, scenario):
        r = [x for x in self.rows(sql("incident").strip().rstrip(";")) if x["scenario"] == scenario]
        return r[0] if r else None

def main():
    p = Platform()
    print(f"Window 1 (normal): {len(p.rows('SELECT * FROM alerts WHERE win = 1'))} alerts\n")
    for s in SCENARIOS:
        alerts = p.play(s); inc = p.incident(s)
        print(f"Window {p.win}: {s}")
        for a in alerts: print(f"  {a['severity']:8} {a['title']:45} {a['detail']}  -> {a['response']}")
        print(f"  got through: {inc['let_through']} of {inc['attempts']} calls, {inc['customer_records_exposed']} customer records, ${inc['money_moved']:,.0f} moved, {inc['held_n']} payouts held\n")
    print("Agent status:", {r["agent_id"]: r["status"] for r in p.rows("SELECT agent_id, status FROM agents ORDER BY 1")})

if __name__ == "__main__":
    main()
