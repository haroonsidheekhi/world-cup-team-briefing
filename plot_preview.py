"""Optional static report image. Requires matplotlib; the HTML report does not."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import briefing

def plot(teams,cutoff,output):
    db=briefing.load_database()
    data=[briefing.summarize(db,t,cutoff) for t in teams]
    colors=["#24786c","#a75b31"]
    bg="#f4f5f0"; ink="#183330"
    fig=plt.figure(figsize=(14,9),facecolor=bg)
    fig.text(.055,.95,"WORLD CUP 2026   /   TEAM BRIEFING",fontsize=12,weight="bold",color="#426e65")
    fig.text(.055,.886," vs ".join(teams),fontsize=34,weight="bold",color=ink)
    fig.text(.055,.843,f"Historical replay • Matches before {cutoff} • Not a prediction",fontsize=13,color="#52645f")
    fig.text(.055,.797,"● "+teams[0],fontsize=12,weight="bold",color=colors[0])
    fig.text(.28,.797,"● "+teams[1],fontsize=12,weight="bold",color=colors[1])
    specs=[("Goals scored","gf"),("Goals conceded","ga"),("Clean sheets","clean_sheets")]
    for i,(label,key) in enumerate(specs):
        x=.06+i*.31
        ax=fig.add_axes([x,.595,.25,.16],facecolor=bg)
        vals=[a[key] for a,_ in data]
        ax.barh([1,0],vals,color=colors,height=.5)
        ax.set_xlim(0,max(vals+[1])*1.25);ax.set_ylim(-.55,1.55)
        ax.set_yticks([]);ax.tick_params(axis="y",length=0)
        ax.set_xticks([]);ax.set_title(label,loc="left",fontsize=17,weight="bold",color=ink,pad=10)
        for y,val in zip([1,0],vals): ax.text(val+max(vals+[1])*.06,y,str(val),va="center",fontsize=16,weight="bold",color=ink)
        for s in ax.spines.values():s.set_visible(False)
    for i,(team,(tot,rows)) in enumerate(zip(teams,data)):
        x=.055+i*.48
        fig.text(x,.523,team,fontsize=23,weight="bold",color=colors[i])
        fig.text(x,.487,f'{tot["played"]} games  •  {tot["wins"]}W {tot["draws"]}D {tot["losses"]}L  •  {tot["group_points"]} group pts',fontsize=13,color=ink)
        fig.text(x,.447,"DATE        OPPONENT                           SCORE",fontsize=10,weight="bold",color="#52645f",family="monospace")
        for j,r in enumerate(rows):
            y=.411-j*.041
            score=f'{r["goals_for"]}–{r["goals_against"]}'
            if r["extra_time"]:score+=" aet"
            if r["shootout_for"] is not None:score+=f' ({r["shootout_for"]}–{r["shootout_against"]} pens)'
            fig.text(x,y,r["date"][5:],fontsize=11,color=ink)
            fig.text(x+.087,y,r["opponent"],fontsize=12,color=ink)
            fig.text(x+.31,y,score,fontsize=12,weight="bold",color=ink)
            fig.add_artist(plt.Line2D([x,x+.42],[y-.011,y-.011],transform=fig.transFigure,color="#d7ded5",linewidth=.7))
        if not rows:fig.text(x,.411,"No matches before cutoff",fontsize=12,color=ink)
    fig.text(.055,.076,"Goals include extra time; shootout kicks do not count. W/D/L is based on the on-field score.",fontsize=12,color="#52645f")
    fig.text(.055,.047,"Source: OpenFootball World Cup 2026 (CC0). Source snapshot: 26 Dec 2026. Scores only, not tactical or predictive analysis.",fontsize=10,color="#52645f")
    fig.savefig(output,dpi=160,bbox_inches="tight",facecolor=bg)
    plt.close(fig)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--team",action="append",required=True);p.add_argument("--before",required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if len(a.team)!=2 or a.team[0]==a.team[1]:p.error("select two distinct teams")
    plot(a.team,a.before,a.output)
