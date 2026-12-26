-- Every match has two team views, but shootout kicks are deliberately separate.
CREATE VIEW team_matches AS
SELECT id, date, stage, group_name, team1 AS team, team2 AS opponent,
       goals1 AS goals_for, goals2 AS goals_against, p1 AS shootout_for, p2 AS shootout_against,
       CASE WHEN p1 IS NOT NULL THEN CASE WHEN p1>p2 THEN 'W (pens)' ELSE 'L (pens)' END
            WHEN goals1>goals2 THEN 'W' WHEN goals1<goals2 THEN 'L' ELSE 'D' END AS result,
       extra_time
FROM matches
UNION ALL
SELECT id, date, stage, group_name, team2, team1,
       goals2, goals1, p2, p1,
       CASE WHEN p2 IS NOT NULL THEN CASE WHEN p2>p1 THEN 'W (pens)' ELSE 'L (pens)' END
            WHEN goals2>goals1 THEN 'W' WHEN goals2<goals1 THEN 'L' ELSE 'D' END,
       extra_time
FROM matches;
