"""Tests the demo's own SQL (read from index.html) with DuckDB in Python.
Run: python tests/test_gatekeeper.py   (needs: pip install duckdb)"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from gatekeeper import Platform

class Detection(unittest.TestCase):
    def test_normal_window_is_quiet(self):
        p = Platform(); self.assertEqual(p.rows("SELECT * FROM alerts"), [])
        self.assertEqual(p.play(""), [])
    def test_stolen_token_revoked_and_money_held(self):
        p = Platform(); a = p.play("stolen_token")
        self.assertIn("new_network", {x["rule_id"] for x in a})
        self.assertTrue(p.rows("SELECT revoked FROM tokens WHERE token_id = 'tok_payout_1'")[0]["revoked"])
        self.assertEqual(p.incident("stolen_token")["money_moved"], 0)
        self.assertEqual(p.incident("stolen_token")["held_n"], 1)
    def test_revoked_token_rejected_next_window(self):
        p = Platform(); p.play("stolen_token"); a = p.play("stolen_token")
        self.assertIn("revoked_token", {x["rule_id"] for x in a})
        done = p.rows(f"SELECT COUNT(*) AS n FROM calls WHERE win = {p.win} AND scenario = 'stolen_token' AND outcome = 'done'")[0]["n"]
        self.assertEqual(done, 0)
    def test_hijack_leaks_with_unused_permission(self):
        p = Platform(); a = p.play("hijack")
        self.assertEqual({x["rule_id"] for x in a}, {"bulk_read", "injection"})
        self.assertEqual(p.incident("hijack")["customer_records_exposed"], 5000)
        self.assertEqual(p.status("agt_support"), "paused")
    def test_least_privilege_stops_hijack_at_the_door(self):
        p = Platform(); p.do("remove_tool", AGENT="agt_support", TOOL="export_customers"); p.play("hijack")
        self.assertEqual(p.incident("hijack")["customer_records_exposed"], 0)
    def test_loop_slows_then_rate_limits(self):
        p = Platform(); p.play("loop"); self.assertEqual(p.status("agt_billing"), "slowed")
        p.play("loop")
        n = p.rows(f"SELECT COUNT(*) AS n FROM calls WHERE win = {p.win} AND outcome = 'rejected: rate limited'")[0]["n"]
        self.assertEqual(n, 420 - 120)
    def test_probing_pauses(self):
        p = Platform(); a = p.play("probe")
        self.assertEqual({x["rule_id"] for x in a}, {"probing"}); self.assertEqual(p.status("agt_reports"), "paused")
    def test_paused_agent_sends_nothing(self):
        p = Platform(); p.play("probe"); p.play("")
        self.assertEqual(p.rows(f"SELECT COUNT(*) AS n FROM calls WHERE win = {p.win} AND claimed_agent = 'agt_reports'")[0]["n"], 0)
    def test_good_agent_only_slowed(self):
        p = Platform(); a = p.play("month_end")
        self.assertTrue(a and all(x["severity"] == "medium" for x in a)); self.assertEqual(p.status("agt_booksync"), "slowed")
    def test_raised_limit_clears_month_end(self):
        p = Platform(); p.play("month_end")
        p.do("set_limit", AGENT="agt_booksync", LIMIT=150); p.do("set_status", AGENT="agt_booksync", STATUS="active")
        self.assertEqual(p.play("month_end"), [])
    def test_restore_with_new_token(self):
        p = Platform(); p.play("stolen_token")
        p.do("new_token", AGENT="agt_payout"); p.do("set_status", AGENT="agt_payout", STATUS="active"); p.play("")
        n = p.rows(f"SELECT COUNT(*) AS n FROM calls WHERE win = {p.win} AND claimed_agent = 'agt_payout' AND outcome = 'done'")[0]["n"]
        self.assertGreater(n, 0)
    def test_alerts_only_mode_changes_nothing(self):
        p = Platform(auto=False); p.play("probe")
        self.assertEqual(p.status("agt_reports"), "active")
        self.assertEqual(p.rows("SELECT response FROM alerts")[0]["response"], "alert only")

if __name__ == "__main__":
    unittest.main(verbosity=2)
