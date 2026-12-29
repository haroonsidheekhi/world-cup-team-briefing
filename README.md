# World Cup 2026 — Team Briefing

A small Python and SQL project that turns match results into a brief for a football analyst. You can choose one or two teams and set a date. The brief shows only matches played **before** that date.

![Example: Spain vs Argentina before the final](examples/final-brief.png)

## Why this project?

Before a match, I want to see how both teams reached it without relying on the final score. A single report pulls together their match history, goals, clean sheets, group points and extra-time games. It does not try to predict the winner.

The idea was inspired by the daily briefing format featured on [GitHub Explore](https://github.com/explore) and [Trending](https://github.com/trending) on 26 December 2026, particularly [Horizon](https://github.com/Thysrael/Horizon). Football projects such as [Edd Webster's football analytics collection](https://github.com/eddwebster/football_analytics) and the [World Cup Viewer](https://github.com/ismayc/world-cup-viewer) helped identify useful open-data reporting approaches. This project has its own code and focus: date-limited team comparison, SQL summaries and explicit handling of extra time and shootouts.

## Run it

Python 3.10 or later. The main report uses only the standard library (including SQLite).

```bash
python briefing.py --team Spain --team Argentina --before 2026-07-19 --output examples/final-brief.html
```

Open the generated HTML in a browser. A matching CSV is also created. The supplied example is a replay of the day before the final, not a report that was actually published on that date.

```bash
python briefing.py --list-teams
python briefing.py --team Paraguay --before 2026-07-20 --output report.html
python -m unittest discover -s tests -v
```

Optional image:

```bash
python -m pip install matplotlib
python plot_preview.py --team Spain --team Argentina --before 2026-07-19 --output examples/final-brief.png
```

## Group stage and knockout comparison

The HTML report now separates group matches and knockout matches. It shows games played, goals scored and conceded per game, clean sheets, on-field results and shootout outcomes. This helps when comparing phases with different numbers of matches; the cutoff still applies to both. If a team has played no matches in a phase, rates are shown as a dash rather than zero. Knockout games include extra time, so these are per-game figures, not per-90 rates. The sample sizes are small and opponents differ.

## A small example

Before the final on 19 July, Spain had played seven matches, scored 13 goals and conceded one. Argentina had also played seven games, scored 19 and conceded seven. Spain kept six clean sheets, Argentina two. Argentina had played extra time twice; Spain had not.

Looking only at the four knockout games before the final, Spain averaged 2.00 goals scored and 0.25 conceded per game; Argentina averaged 2.75 scored and 1.50 conceded. These figures separate the knockout phase from the three group matches for each team.

These are score-based comparisons, not measures of which side was tactically better or which was going to win. The final itself is excluded from the report. Once the cutoff is changed to 20 July, Spain's extra-time goal in the final is included.

## Data and checks

- [OpenFootball World Cup 2026 JSON](https://github.com/openfootball/worldcup.json/blob/master/2026/worldcup.json) (CC0 public-domain data), downloaded 26 December 2026. The included snapshot has 104 matches, 48 teams, 12 groups and 72 group-stage games. The SHA-256 checksum is checked before processing.
- [FIFA final tournament standings](https://www.fifa.com/en/articles/final-tournament-standings) and [final match report](https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026/articles/spain-argentina-final-report-highlights) provide an independent check of the tournament and result.
- SQL creates two team views of each match, then filters by the exclusive local match date. Goal records are checked against the final on-field score. Goals in extra time are included; penalty shootout kicks are not. Shootout wins/losses are shown separately from on-field W/D/L.
- Group points use only group games. The comparison is descriptive; no xG, event data, player ratings or strength adjustments are inferred. Later data corrections can exist in the retrospective snapshot.

Sixteen automated tests check tournament coverage, scores, dates, shootouts, both CSV and HTML outputs, and the stage split against the source data for all 48 teams across four cutoff dates. The graphic is generated separately from the same Python/SQL summaries. Project prepared with AI assistance and reviewed against source data.

## Files

- `briefing.py` — command-line report generator and validation
- `queries.sql` — team-match SQL view
- `data/worldcup2026.json` — CC0 source snapshot
- `plot_preview.py` — optional static graphic
- `tests/test_briefing.py` — tests
- `examples/` — pre-final HTML, CSV and image
