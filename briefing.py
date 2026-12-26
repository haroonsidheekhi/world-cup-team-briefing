"""Generate an offline, date-limited World Cup 2026 scouting brief."""
import argparse
import csv
import hashlib
import html
import json
import sqlite3
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "data/worldcup2026.json"
SNAPSHOT_HASH = "0ae2c18109b5aa86bc11928b43586ca430c234804d5bbf808d2c3bf2051ecfca"
STAGES = ("Round of 32", "Round of 16", "Quarter-final", "Semi-final", "Match for third place", "Final")
SOURCE_URL = "https://github.com/openfootball/worldcup.json/blob/master/2026/worldcup.json"
FIFA_URL = "https://www.fifa.com/en/articles/final-tournament-standings"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def score_pair(value):
    require(isinstance(value, list) and len(value) == 2 and
            all(type(v) is int and v >= 0 for v in value), "Invalid score pair")
    return value

def load_database(path=SOURCE):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == SNAPSHOT_HASH, "Snapshot differs from the verified data")
    source = json.loads(raw)
    matches = source["matches"]
    require(len(matches) == 104, "Expected 104 World Cup matches")
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE matches(
       id INTEGER PRIMARY KEY, date TEXT NOT NULL, stage TEXT NOT NULL, group_name TEXT,
       team1 TEXT NOT NULL, team2 TEXT NOT NULL,
       goals1 INTEGER NOT NULL, goals2 INTEGER NOT NULL, p1 INTEGER, p2 INTEGER,
       extra_time INTEGER NOT NULL, UNIQUE(date,team1,team2))""")
    for id_, match in enumerate(matches, 1):
        d = date.fromisoformat(match["date"]).isoformat()
        a, b = match["team1"], match["team2"]
        require(a != b and bool(a.strip()) and bool(b.strip()), "Invalid teams")
        group = match.get("group")
        stage = "Group stage" if group else match["round"]
        require(group in {f"Group {g}" for g in "ABCDEFGHIJKL"} if group else stage in STAGES, "Unknown stage/group")
        s = match["score"]
        ft, ht = score_pair(s["ft"]), score_pair(s["ht"])
        require(all(x <= y for x,y in zip(ht,ft)), "Half-time exceeds regulation")
        et = score_pair(s["et"]) if "et" in s else ft
        require(all(x <= y for x,y in zip(ft,et)), "Extra-time score below regulation")
        p = score_pair(s["p"]) if "p" in s else [None,None]
        require(not group or ("et" not in s and "p" not in s), "Group match with extra time")
        if "et" in s:
            require(ft[0] == ft[1], "Extra time despite non-draw")
        if "p" in s:
            require(et[0] == et[1] and p[0] != p[1], "Invalid shootout")
        if not group:
            require(et[0] != et[1] or p[0] is not None, "Unresolved knockout")
        require(len(match.get("goals1",[])) == et[0] and len(match.get("goals2",[])) == et[1],
                "Goal records and score disagree")
        db.execute("INSERT INTO matches VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (id_,d,stage,group,a,b,*et,*p,int("et" in s)))
    db.executescript((ROOT/"queries.sql").read_text())
    require(db.execute("SELECT COUNT(DISTINCT team) FROM team_matches").fetchone()[0] == 48, "Expected 48 teams")
    groups = db.execute("SELECT group_name,COUNT(*) n FROM matches WHERE group_name IS NOT NULL GROUP BY group_name").fetchall()
    require(len(groups)==12 and all(r["n"]==6 for r in groups), "Expected 12 six-match groups")
    group_teams = db.execute("SELECT group_name,team,COUNT(*) n FROM team_matches WHERE group_name IS NOT NULL GROUP BY group_name,team").fetchall()
    require(len(group_teams)==48 and all(r["n"]==3 for r in group_teams), "Expected three group games per team")
    require(db.execute("SELECT COUNT(*) FROM team_matches").fetchone()[0]==208, "Expected two views per match")
    return db

def summarize(db, team, cutoff):
    """cutoff is exclusive: match dates strictly before the selected date."""
    cutoff = date.fromisoformat(cutoff).isoformat()
    require(db.execute("SELECT 1 FROM team_matches WHERE team=? LIMIT 1",(team,)).fetchone() is not None,
            f"Unknown team {team!r}; use --list-teams")
    rows = db.execute("""SELECT * FROM team_matches WHERE team=? AND date<?
                         ORDER BY date,id""",(team,cutoff)).fetchall()
    totals = db.execute("""SELECT COUNT(*) AS played, COALESCE(SUM(goals_for),0) AS gf,
         COALESCE(SUM(goals_against),0) AS ga,
         COALESCE(SUM(goals_for>goals_against),0) AS wins,
         COALESCE(SUM(goals_for=goals_against),0) AS draws,
         COALESCE(SUM(goals_for<goals_against),0) AS losses,
         COALESCE(SUM(goals_against=0),0) AS clean_sheets,
         COALESCE(SUM(CASE WHEN group_name IS NOT NULL THEN
             CASE WHEN goals_for>goals_against THEN 3 WHEN goals_for=goals_against THEN 1 ELSE 0 END ELSE 0 END),0) AS group_points,
         COALESCE(SUM(extra_time),0) AS extra_time_games,
         COALESCE(SUM(result='W (pens)'),0) AS shootouts_won,
         COALESCE(SUM(result='L (pens)'),0) AS shootouts_lost
         FROM team_matches WHERE team=? AND date<?""",(team,cutoff)).fetchone()
    return dict(totals), rows

def render_report(db, teams, cutoff):
    esc = html.escape
    compiled = [(t,*summarize(db,t,cutoff)) for t in teams]
    palette = ["#2a7b6f","#a65e32"]
    metrics = [("Matches","played"),("Goals scored","gf"),("Goals conceded","ga"),("Clean sheets","clean_sheets"),
               ("Group points","group_points"),("Extra-time matches","extra_time_games")]
    chart = []
    for label,key in metrics:
        maxval=max(1, *(v[key] for _,v,_ in compiled))
        bars = []
        for i,(t,tot,_) in enumerate(compiled):
            v=tot[key]
            bars.append(f'<div class="barline"><span>{esc(t)}</span><div class="track"><div class="bar" style="width:{100*v/maxval:.2f}%;background:{palette[i]}"></div></div><strong>{v}</strong></div>')
        chart.append(f'<div class="metric"><h3>{label}</h3>{"".join(bars)}</div>')
    columns=[]
    for i,(team,tot,rows) in enumerate(compiled):
        records=[]
        for row in rows:
            score=f'{row["goals_for"]}–{row["goals_against"]}'
            if row["extra_time"]: score+=" aet"
            if row["shootout_for"] is not None: score+=f' ({row["shootout_for"]}–{row["shootout_against"]} pens)'
            records.append(f'<tr><td>{esc(row["date"][5:])}</td><td>{esc(row["stage"])}</td><td>{esc(row["opponent"])}</td><td class="score">{score}</td><td><span class="result {row["result"][0].lower()}">{esc(row["result"])}</span></td></tr>')
        if not records: records=['<tr><td colspan="5">No completed matches before cutoff.</td></tr>']
        columns.append(f'<section class="team"><h2 style="border-color:{palette[i]}">{esc(team)}</h2><div class="record"><strong>{tot["wins"]}W · {tot["draws"]}D · {tot["losses"]}L</strong><span>Goal difference {tot["gf"]-tot["ga"]:+d} · Shootouts {tot["shootouts_won"]}W/{tot["shootouts_lost"]}L</span></div><table><thead><tr><th>Date</th><th>Stage</th><th>Opponent</th><th>Score</th><th>Result</th></tr></thead><tbody>{"".join(records)}</tbody></table></section>')
    total=db.execute("SELECT COUNT(*) FROM matches WHERE date<?",(cutoff,)).fetchone()[0]
    title=" vs ".join(teams)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(title)} | World Cup brief</title>
<style>
*{{box-sizing:border-box}}body{{background:#f1f3f0;color:#172d2c;font:15px/1.5 system-ui,sans-serif;margin:0}}main{{max-width:1160px;margin:0 auto;padding:32px 22px 50px}}header{{background:#172e2c;color:#fff;border-radius:18px;padding:32px}}.eyebrow{{font-size:12px;font-weight:800;letter-spacing:2px;color:#b2dfcc;text-transform:uppercase}}h1{{font-size:clamp(30px,5vw,56px);line-height:1.03;margin:12px 0}}header p{{margin:8px 0;color:#d8e7df}}h2{{font-size:21px;margin:0 0 12px}}h3{{font-size:14px;margin:0 0 6px}}.small{{font-size:13px;color:#506664}}.metrics{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}}.metric,.team,.foot{{background:#fff;border:1px solid #dce4db;border-radius:12px;padding:16px}}.barline{{display:grid;grid-template-columns:92px 1fr 26px;gap:8px;align-items:center;font-size:12px;margin:5px 0}}.track{{height:12px;background:#e5ebe5;border-radius:5px;overflow:hidden}}.bar{{height:100%;border-radius:5px}}.teamgrid{{display:grid;grid-template-columns:repeat({len(teams)},minmax(0,1fr));gap:14px}}.team h2{{border-left:5px solid;padding-left:10px}}.record{{display:flex;flex-direction:column;background:#f5f7f4;padding:11px;margin-bottom:14px;border-radius:8px}}.record span{{font-size:12px;color:#51605e}}table{{width:100%;border-collapse:collapse;font-size:13px;text-align:left}}td,th{{padding:8px 4px;border-bottom:1px solid #e5e9e5;vertical-align:top}}th{{font-size:11px;color:#5d6e69;text-transform:uppercase}}.score{{font-weight:700;white-space:nowrap}}.result{{font-weight:700;font-size:12px;white-space:nowrap}}.w{{color:#19744b}}.d{{color:#94640e}}.l{{color:#a33d3c}}.foot{{margin-top:16px;font-size:13px}}a{{color:#196b65}}.sectiontitle{{margin:24px 0 9px}}@media(max-width:760px){{.metrics{{grid-template-columns:repeat(2,minmax(0,1fr))}}.teamgrid{{grid-template-columns:1fr}}}}@media(max-width:430px){{.metrics{{grid-template-columns:1fr}}main{{padding:12px}}header{{padding:22px}}td,th{{font-size:11px}}}}@media print{{body{{background:white}}main{{padding:0}}.metric,.team,.foot{{break-inside:avoid}}}}
</style></head><body><main>
<header><div class="eyebrow">World Cup 2026 · Team briefing</div><h1>{esc(title)}</h1><p>Results before {esc(cutoff)} · {total} tournament matches in scope</p><p>Historical replay | Score-based comparison, not a prediction</p></header>
<h2 class="sectiontitle">The numbers</h2><p class="small">Each bar pair uses its own scale. Goals include extra time but exclude penalty shootouts.</p><div class="metrics">{"".join(chart)}</div>
<h2 class="sectiontitle">Road through the tournament</h2><div class="teamgrid">{"".join(columns)}</div>
<div class="foot"><b>Reading this report.</b> W/D/L in the summary describes goals scored on the field, including extra time. A shootout draw is a draw here; the match list separately shows the shootout winner. Group points are from group games only. Compare totals alongside games played: more knockout rounds give more opportunities. No shots, possession or strength of opposition are available from these scores. The cutoff excludes every match on or after that local fixture date.<br><br>Data: <a href="{SOURCE_URL}">OpenFootball World Cup JSON (CC0)</a>, snapshot 26 December 2026. Cross-check: <a href="{FIFA_URL}">FIFA final tournament standings</a>. Retrospective source; not a claim about which corrections were available on the historical date.</div></main></body></html>"""

def write_csv(db, teams, cutoff, path):
    columns=["date","stage","group_name","team","opponent","goals_for","goals_against","shootout_for","shootout_against","result","extra_time"]
    with Path(path).open("w",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(columns)
        for t in teams:
            _,rows=summarize(db,t,cutoff)
            w.writerows([row[c] for c in columns] for row in rows)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--team",action="append",help="One or two exact team names")
    parser.add_argument("--before",default="2026-07-20",help="Exclusive local fixture date (YYYY-MM-DD)")
    parser.add_argument("--output",type=Path,default=ROOT/"report.html")
    parser.add_argument("--list-teams",action="store_true")
    args=parser.parse_args()
    try:
        db=load_database()
        if args.list_teams:
            print("\n".join(r[0] for r in db.execute("SELECT DISTINCT team FROM team_matches ORDER BY team")));return
        teams=args.team or ["Spain","Argentina"]
        require(1<=len(teams)<=2 and len(set(teams))==len(teams),"Select one or two distinct teams")
        cutoff=date.fromisoformat(args.before).isoformat()
        report=render_report(db,teams,cutoff)
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(report,encoding="utf-8")
        write_csv(db,teams,cutoff,args.output.with_suffix(".csv"))
        print(f"Saved {args.output} and {args.output.with_suffix('.csv')}")
    except (OSError,ValueError,KeyError,sqlite3.Error) as e:
        parser.error(str(e))
if __name__=="__main__":
    main()
