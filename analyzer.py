import json
import os
import webbrowser
import requests
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Arc
import plotly.graph_objects as go

BASE_URL = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"

def get_json(endpoint):
    resp = requests.get(f"{BASE_URL}/{endpoint}", timeout=15)
    resp.raise_for_status()
    return resp.json()

def select_match_interactively():
    print("Fetching all available competitions from StatsBomb Open Data...")
    comps = pd.DataFrame(get_json("competitions.json"))

    # Display unique competitions
    unique_comps = comps[["competition_id", "competition_name", "country_name", "competition_gender"]].drop_duplicates()
    print("\n=== Available Competitions ===")
    for _, row in unique_comps.iterrows():
        print(f"[{row['competition_id']:>3}] {row['competition_name']} ({row['country_name']} - {row['competition_gender']})")

    comp_id = int(input("\nEnter Competition ID (e.g., 16 for Champions League, 43 for World Cup, 11 for La Liga): "))

    # Display available seasons for chosen competition
    seasons = comps[comps["competition_id"] == comp_id]
    print("\n=== Available Seasons ===")
    for _, row in seasons.iterrows():
        print(f"[{row['season_id']:>3}] {row['season_name']}")

    season_id = int(input("\nEnter Season ID: "))

    # Fetch matches for competition + season
    matches = get_json(f"matches/{comp_id}/{season_id}.json")
    print(f"\n=== Matches Found ({len(matches)}) ===")
    for m in matches:
        home = m["home_team"]["home_team_name"]
        away = m["away_team"]["away_team_name"]
        stage = m.get("competition_stage", {}).get("name", "")
        print(f"[{m['match_id']}] {home} {m['home_score']} - {m['away_score']} {away} ({stage})")

    match_id = int(input("\nEnter Match ID to analyze: "))
    selected = next(m for m in matches if m["match_id"] == match_id)
    home_team = selected["home_team"]["home_team_name"]
    away_team = selected["away_team"]["away_team_name"]
    title = f"{home_team} {selected['home_score']} - {selected['away_score']} {away_team} ({selected['competition']['competition_name']} {selected['season']['season_name']})"
    return match_id, title, home_team, away_team

def draw_pitch(ax):
    # Standard StatsBomb 120x80 pitch dimensions (for static shot map)
    ax.add_patch(Rectangle((0, 0), 120, 80, fill=False, edgecolor="black", lw=2))
    ax.add_patch(Rectangle((0, 18), 18, 44, fill=False, edgecolor="black", lw=1.5))
    ax.add_patch(Rectangle((102, 18), 18, 44, fill=False, edgecolor="black", lw=1.5))
    ax.add_patch(Rectangle((0, 30), 6, 20, fill=False, edgecolor="black", lw=1.5))
    ax.add_patch(Rectangle((114, 30), 6, 20, fill=False, edgecolor="black", lw=1.5))
    ax.plot([60, 60], [0, 80], color="black", lw=1.5)
    ax.add_patch(plt.Circle((60, 40), 9.15, fill=False, edgecolor="black", lw=1.5))
    ax.add_patch(Arc((12, 40), 18.3, 18.3, angle=0, theta1=308, theta2=52, color="black", lw=1.5))
    ax.add_patch(Arc((108, 40), 18.3, 18.3, angle=0, theta1=128, theta2=232, color="black", lw=1.5))
    ax.set_xlim(-2, 122)
    ax.set_ylim(-2, 82)
    ax.axis("off")

def build_interactive_green_pitch(open_play, match_id, match_title, home_team, away_team):
    """Builds an interactive green pitch HTML where hovering/touching any player shows their heatmap & match stats."""
    valid = open_play[open_play["location"].apply(lambda l: isinstance(l, list) and len(l) >= 2)].copy()
    valid["raw_x"] = valid["location"].apply(lambda l: float(l[0]))
    valid["raw_y"] = valid["location"].apply(lambda l: float(l[1]))

    # Orient Home team Left->Right (0->120) and Away team Right->Left (120->0) on full pitch
    is_away = valid["team.name"] == away_team
    valid["pitch_x"] = valid["raw_x"].where(~is_away, 120.0 - valid["raw_x"])
    valid["pitch_y"] = valid["raw_y"].where(~is_away, 80.0 - valid["raw_y"])

    # Extract jersey numbers from Starting XI lineups if available
    jersey_map = {}
    for _, row in open_play[open_play["type.name"] == "Starting XI"].iterrows():
        lineup = row.get("tactics.lineup", [])
        if isinstance(lineup, list):
            for p in lineup:
                p_name = p.get("player", {}).get("name")
                j_num = p.get("jersey_number")
                if p_name and j_num is not None:
                    jersey_map[p_name] = str(j_num)

    player_events = valid[valid["player.name"].notna()].copy()
    players_data = []

    for (team, player), grp in player_events.groupby(["team.name", "player.name"]):
        total_touches = len(grp)
        if total_touches < 3:
            continue

        p_passes = grp[grp["type.name"] == "Pass"]
        prog_passes = 0
        if not p_passes.empty:
            sx = p_passes["location"].apply(lambda l: l[0] if isinstance(l, list) else 0)
            ex = p_passes["pass.end_location"].apply(lambda l: l[0] if isinstance(l, list) else 0)
            prog_passes = int(((ex - sx) >= 15).sum())

        p_shots = grp[grp["type.name"] == "Shot"]
        goals = int((p_shots["shot.outcome.name"] == "Goal").sum()) if not p_shots.empty else 0
        xg = float(p_shots["shot.statsbomb_xg"].fillna(0).sum()) if not p_shots.empty else 0.0
        pos = grp["position.name"].dropna().mode()
        pos_name = pos.iloc[0] if not pos.empty else "Player"
        short_name = player.split()[-1]
        badge = jersey_map.get(player, short_name[:3].upper())

        players_data.append({
            "player": player,
            "short_name": short_name,
            "badge": badge,
            "team": team,
            "side": "Home" if team == home_team else "Away",
            "position": pos_name,
            "avg_x": round(float(grp["pitch_x"].mean()), 2),
            "avg_y": round(float(grp["pitch_y"].mean()), 2),
            "touches": total_touches,
            "passes": len(p_passes),
            "prog_passes": prog_passes,
            "shots": len(p_shots),
            "goals": goals,
            "xg": round(xg, 2),
            "xs": [round(v, 1) for v in grp["pitch_x"].tolist()],
            "ys": [round(v, 1) for v in grp["pitch_y"].tolist()],
        })

    fig = go.Figure()

    # 1. Dynamic Player Heatmap Trace (Index 0 - updated dynamically when hovering/tapping a player)
    fig.add_trace(go.Histogram2dContour(
        x=[],
        y=[],
        xbins=dict(start=0, end=120, size=10),
        ybins=dict(start=0, end=80, size=10),
        colorscale=[
            [0.0, "rgba(0,0,0,0)"],
            [0.25, "rgba(255, 235, 59, 0.35)"],
            [0.6, "rgba(255, 152, 0, 0.65)"],
            [1.0, "rgba(244, 67, 54, 0.88)"]
        ],
        showscale=False,
        contours=dict(coloring="fill", showlines=False),
        hoverinfo="skip",
        name="Player Heatmap"
    ))

    # 2. Home & Away Players Average Position Markers
    for team_name, marker_color, border_color in [
        (home_team, "#1e88e5", "#ffffff"),
        (away_team, "#e53935", "#ffffff"),
    ]:
        t_players = [p for p in players_data if p["team"] == team_name]
        hover_texts = [
            (
                f"<b>{p['player']}</b> (#{p['badge']} • {p['position']})<br>"
                f"Team: {p['team']}<br>"
                f"Touches: <b>{p['touches']}</b> | Passes: <b>{p['passes']}</b> (Prog: {p['prog_passes']})<br>"
                f"Shots: <b>{p['shots']}</b> | Goals: <b>{p['goals']}</b> | xG: <b>{p['xg']:.2f}</b>"
            )
            for p in t_players
        ]
        fig.add_trace(go.Scatter(
            x=[p["avg_x"] for p in t_players],
            y=[p["avg_y"] for p in t_players],
            mode="markers+text",
            name=team_name,
            text=[p["badge"] for p in t_players],
            textposition="middle center",
            textfont=dict(color="white", size=11, family="Arial Black"),
            marker=dict(
                size=[min(38, max(22, 16 + p["touches"] * 0.22)) for p in t_players],
                color=marker_color,
                line=dict(width=2.2, color=border_color),
                opacity=0.95
            ),
            customdata=t_players,
            hovertemplate="%{hovertext}<extra></extra>",
            hovertext=hover_texts,
        ))

    # 3. Draw Realistic Green Pitch with Striped Grass & Crisp White Lines
    shapes = []
    for i in range(12):
        shapes.append(dict(
            type="rect", x0=i * 10, y0=0, x1=(i + 1) * 10, y1=80,
            fillcolor="#2e7d32" if i % 2 == 0 else "#388e3c",
            line=dict(width=0), layer="below"
        ))

    line_style = dict(color="rgba(255,255,255,0.92)", width=2.2)
    pitch_boxes = [
        (0, 0, 120, 80),      # Outer touchline
        (0, 18, 18, 62),      # Left penalty area
        (102, 18, 120, 62),   # Right penalty area
        (0, 30, 6, 50),       # Left 6-yard box
        (114, 30, 120, 50),   # Right 6-yard box
        (-2, 36, 0, 44),      # Left goal
        (120, 36, 122, 44),   # Right goal
    ]
    for x0, y0, x1, y1 in pitch_boxes:
        shapes.append(dict(type="rect", x0=x0, y0=y0, x1=x1, y1=y1, line=line_style, fillcolor="rgba(0,0,0,0)", layer="below"))

    # Halfway line, center circle & penalty spots
    shapes.append(dict(type="line", x0=60, y0=0, x1=60, y1=80, line=line_style, layer="below"))
    shapes.append(dict(type="circle", x0=50.85, y0=30.85, x1=69.15, y1=49.15, line=line_style, fillcolor="rgba(0,0,0,0)", layer="below"))
    for spot_x, spot_y in [(12, 40), (60, 40), (108, 40)]:
        shapes.append(dict(type="circle", x0=spot_x - 0.5, y0=spot_y - 0.5, x1=spot_x + 0.5, y1=spot_y + 0.5, fillcolor="white", line=dict(width=0), layer="below"))

    fig.update_layout(
        title=dict(
            text=f"<b>{match_title}</b><br><span style='font-size:13px;color:#cfd8dc;'>Hover or tap any player badge to reveal their match heatmap & stats (Blue: {home_team} → | Red: ← {away_team})</span>",
            x=0.5, font=dict(size=17, color="white")
        ),
        paper_bgcolor="#121a14",
        plot_bgcolor="#2e7d32",
        shapes=shapes,
        xaxis=dict(range=[-3, 123], showgrid=False, zeroline=False, showticklabels=False, fixedrange=True),
        yaxis=dict(range=[-3, 83], showgrid=False, zeroline=False, showticklabels=False, scaleanchor="x", scaleratio=1, fixedrange=True),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(color="white", size=12)),
        margin=dict(l=20, r=20, t=90, b=30),
        height=680,
        hovermode="closest"
    )

    # Inject lightweight JS hook so hovering/clicking any player dynamically renders their heatmap on Trace 0
    post_script = """
    var gd = document.getElementsByClassName('plotly-graph-div')[0];
    function showPlayerHeatmap(data) {
        if (!data || !data.points || !data.points.length) return;
        var pt = data.points[0];
        if (!pt.customdata || !pt.customdata.xs) return;
        Plotly.restyle(gd, {
            x: [pt.customdata.xs],
            y: [pt.customdata.ys]
        }, [0]);
    }
    gd.on('plotly_hover', showPlayerHeatmap);
    gd.on('plotly_click', showPlayerHeatmap);
    """

    output_html = f"match_{match_id}_interactive_pitch.html"
    fig.write_html(output_html, include_plotlyjs="cdn", post_script=post_script)
    print(f"Saved interactive green pitch & player heatmaps: {output_html}")
    webbrowser.open("file://" + os.path.abspath(output_html))

def analyze_match(match_id, match_title, home_team, away_team):
    print(f"\nDownloading event stream for Match {match_id}...")
    events = get_json(f"events/{match_id}.json")
    df = pd.json_normalize(events)

    # Exclude penalty shootouts (period 5)
    open_play = df[df["period"] < 5].copy()

    # 1. Passing & Progressive Metrics
    passes = open_play[open_play["type.name"] == "Pass"].copy()
    passes["start_x"] = passes["location"].apply(lambda l: l[0] if isinstance(l, list) else 0)
    passes["end_x"] = passes["pass.end_location"].apply(lambda l: l[0] if isinstance(l, list) else 0)
    passes["progressive"] = (passes["end_x"] - passes["start_x"]) >= 15

    pass_stats = passes.groupby("team.name").agg(
        total_passes=("id", "count"),
        progressive_passes=("progressive", "sum")
    )

    # 2. Shot & Expected Goals (xG) Metrics
    shots = open_play[open_play["type.name"] == "Shot"].copy()
    shots["is_goal"] = shots["shot.outcome.name"] == "Goal"

    shot_stats = shots.groupby("team.name").agg(
        total_shots=("id", "count"),
        goals=("is_goal", "sum"),
        total_xg=("shot.statsbomb_xg", "sum"),
        xg_per_shot=("shot.statsbomb_xg", "mean")
    )

    summary = pass_stats.join(shot_stats, how="outer").fillna(0).round(3)
    summary.to_csv(f"match_{match_id}_summary.csv")

    print(f"\n=== Tactical & xG Report: {match_title} ===")
    print(summary.to_string())

    # 3. Generate 2D Tactical Shot Map (Original static PNG kept intact)
    fig, ax = plt.subplots(figsize=(11, 7))
    draw_pitch(ax)

    colors = ["#1f77b4", "#d62728"]
    for idx, (team, group) in enumerate(shots.groupby("team.name")):
        color = colors[idx % len(colors)]
        x = group["location"].apply(lambda loc: loc[0] if idx == 0 else 120 - loc[0])
        y = group["location"].apply(lambda loc: loc[1] if idx == 0 else 80 - loc[1])
        sizes = group["shot.statsbomb_xg"] * 650 + 50

        goals_df = group[group["is_goal"]]
        misses_df = group[~group["is_goal"]]

        ax.scatter(
            x.loc[misses_df.index], y.loc[misses_df.index],
            s=sizes.loc[misses_df.index], color=color, alpha=0.45,
            edgecolors=color, linewidth=1.5, label=f"{team} (Shot)"
        )
        ax.scatter(
            x.loc[goals_df.index], y.loc[goals_df.index],
            s=sizes.loc[goals_df.index], color=color, alpha=0.95,
            marker="*", edgecolors="black", linewidth=1.2, label=f"{team} (Goal)"
        )

    ax.set_title(f"Shot Quality (xG) & Goal Map\n{match_title}", fontsize=13, fontweight="bold")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=2, frameon=False)
    output_img = f"match_{match_id}_shot_map.png"
    plt.savefig(output_img, dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved visual chart: {output_img}")
    print(f"Saved metrics table: match_{match_id}_summary.csv")

    # 4. Launch Interactive Green Pitch with Player Hover Heatmaps & Match Stats
    build_interactive_green_pitch(open_play, match_id, match_title, home_team, away_team)

if __name__ == "__main__":
    m_id, m_title, h_team, a_team = select_match_interactively()
    analyze_match(m_id, m_title, h_team, a_team)