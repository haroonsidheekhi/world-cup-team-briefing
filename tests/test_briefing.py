import csv
import json
import tempfile
import unittest
from pathlib import Path
import briefing

class BriefTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db=briefing.load_database()
    def test_coverage(self):
        db=self.db
        self.assertEqual(db.execute("SELECT count(*) FROM matches").fetchone()[0], 104)
        self.assertEqual(db.execute("SELECT count(*) FROM matches WHERE group_name IS NOT NULL").fetchone()[0],72)
        self.assertEqual(db.execute("SELECT count(distinct team) FROM team_matches").fetchone()[0],48)
    def test_total_goals_balance(self):
        a,b=self.db.execute("SELECT sum(goals_for),sum(goals_against) FROM team_matches").fetchone()
        self.assertEqual(a,b)
        self.assertEqual(a,self.db.execute("SELECT sum(goals1+goals2) FROM matches").fetchone()[0])
    def test_every_team(self):
        teams=[r[0] for r in self.db.execute("SELECT DISTINCT team FROM team_matches")]
        for team in teams:
            with self.subTest(team=team):
                t,rows=briefing.summarize(self.db,team,"2026-07-20")
                self.assertEqual(t["played"],len(rows))
                self.assertEqual(t["wins"]+t["draws"]+t["losses"],t["played"])
                self.assertIn(t["played"],[3,4,5,6,8])
                self.assertEqual(sum(r["goals_for"] for r in rows),t["gf"])
                self.assertEqual(sum(r["goals_against"] for r in rows),t["ga"])
    def test_final_excluded(self):
        t,rs=briefing.summarize(self.db,"Spain","2026-07-19")
        self.assertEqual((t["played"],t["gf"],t["ga"],t["clean_sheets"]),(7,13,1,6))
        self.assertTrue(all(r["date"]<"2026-07-19" for r in rs))
        self.assertFalse(any(r["stage"]=="Final" for r in rs))
        a,_=briefing.summarize(self.db,"Argentina","2026-07-19")
        self.assertEqual((a["played"],a["gf"],a["ga"]),(7,19,7))
    def test_extra_time_goal_included(self):
        t,rs=briefing.summarize(self.db,"Spain","2026-07-20")
        self.assertEqual((t["played"],t["gf"],t["ga"]),(8,14,1))
        self.assertEqual(rs[-1]["stage"],"Final")
        self.assertEqual(rs[-1]["goals_for"],1)
    def test_shootout_separate(self):
        r=self.db.execute("SELECT * FROM team_matches WHERE team='Paraguay' AND opponent='Germany' AND stage='Round of 32'").fetchone()
        self.assertEqual((r["goals_for"],r["goals_against"]),(1,1))
        self.assertEqual((r["shootout_for"],r["shootout_against"],r["result"]),(4,3,"W (pens)"))
    def test_no_match_before_tournament(self):
        t,rows=briefing.summarize(self.db,"Spain","2026-06-11")
        self.assertEqual(t["played"],0)
        self.assertFalse(rows)
        self.assertIn("No completed matches",briefing.render_report(self.db,["Spain"],"2026-06-11"))
    def test_stage_summary_before_final(self):
        g,k=briefing.stage_summary(self.db,"Spain","2026-07-19")
        self.assertEqual((g["played"],g["gf"],g["ga"]),(3,5,0))
        self.assertEqual((k["played"],k["gf"],k["ga"]),(4,8,1))
        self.assertEqual((k["gf_per_game"],k["ga_per_game"]),(2.0,0.25))
        g,k=briefing.stage_summary(self.db,"Argentina","2026-07-19")
        self.assertEqual((g["played"],g["gf"],g["ga"]),(3,8,1))
        self.assertEqual((k["played"],k["gf"],k["ga"]),(4,11,6))
        self.assertEqual((k["gf_per_game"],k["ga_per_game"]),(2.75,1.5))
    def test_stage_summary_no_games(self):
        for r in briefing.stage_summary(self.db,"Spain","2026-06-11"):
            self.assertEqual(r["played"],0)
            self.assertIsNone(r["gf_per_game"])
            self.assertIsNone(r["ga_per_game"])
        g,k=briefing.stage_summary(self.db,"Spain","2026-06-28")
        self.assertGreater(g["played"],0)
        self.assertEqual(k["played"],0)
        self.assertIsNone(k["gf_per_game"])
        self.assertIn("—",briefing.render_stage_split(self.db,["Spain"],"2026-06-28"))
    def test_stage_summary_shootouts_and_extra_time(self):
        _,k=briefing.stage_summary(self.db,"Paraguay","2026-07-20")
        self.assertEqual((k["played"],k["gf"],k["ga"],k["shootouts_won"],k["draws"]),(2,1,2,1,1))
        _,k=briefing.stage_summary(self.db,"Spain","2026-07-20")
        self.assertEqual((k["played"],k["gf"],k["ga"]),(5,9,1))
    def test_stage_summary_independent_source_check(self):
        matches=json.loads(briefing.SOURCE.read_text())["matches"]
        teams={m[t] for m in matches for t in ("team1","team2")}
        for cutoff in ("2026-06-11","2026-06-28","2026-07-19","2026-07-20"):
            for team in teams:
                for r in briefing.stage_summary(self.db,team,cutoff):
                    with self.subTest(team=team,cutoff=cutoff,phase=r["phase"]):
                        picked=[m for m in matches if m["date"]<cutoff
                                and team in (m["team1"],m["team2"])
                                and bool(m.get("group"))==(r["phase"]=="Group stage")]
                        scores=[(m["score"].get("et",m["score"]["ft"]),
                                 0 if m["team1"]==team else 1) for m in picked]
                        gf=sum(pair[i] for pair,i in scores)
                        ga=sum(pair[1-i] for pair,i in scores)
                        self.assertEqual((r["played"],r["gf"],r["ga"]),(len(picked),gf,ga))
                        self.assertEqual(r["wins"]+r["draws"]+r["losses"],len(picked))
                        self.assertEqual(r["clean_sheets"],sum(pair[1-i]==0 for pair,i in scores))
                        self.assertEqual(r["gf_per_game"],gf/len(picked) if picked else None)
                        self.assertEqual(r["ga_per_game"],ga/len(picked) if picked else None)
    def test_stage_summary_unknown_team(self):
        with self.assertRaises(ValueError): briefing.stage_summary(self.db,"Not a team","2026-07-19")
    def test_stage_split_rendered(self):
        report=briefing.render_report(self.db,["Spain","Argentina"],"2026-07-19")
        self.assertIn("Group stage vs knockout",report)
        self.assertIn("<td>2.75</td><td>1.50</td>",report)
        self.assertIn("<td>2.00</td><td>0.25</td>",report)
        self.assertIn("Small samples and different opponents",report)
    def test_unknown_team(self):
        with self.assertRaises(ValueError): briefing.summarize(self.db,"Not a team","2026-07-19")
    def test_snapshot_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.json";p.write_text("{}")
            with self.assertRaises(ValueError): briefing.load_database(p)
    def test_report_and_csv(self):
        html=briefing.render_report(self.db,["Spain","Argentina"],"2026-07-19")
        self.assertIn("103 tournament matches in scope",html)
        self.assertIn("Historical replay",html)
        self.assertNotIn("<td>07-19</td>",html)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"report.csv";briefing.write_csv(self.db,["Spain","Argentina"],"2026-07-19",p)
            with p.open() as f: rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),14)
            self.assertTrue(all(r["date"]<"2026-07-19" for r in rows))

if __name__=="__main__": unittest.main()
