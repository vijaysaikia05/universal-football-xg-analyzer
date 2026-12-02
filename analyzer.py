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

    unique_comps = comps[["competition_id", "competition_name", "country_name", "competition_gender"]].drop_duplicates()
    print("\n=== Available Competitions ===")
    for _, row in unique_comps.iterrows():
        print(f"[{row['competition_id']:>3}] {row['competition_name']} ({row['country_name']} - {row['competition_gender']})")

    comp_id = int(input("\nEnter Competition ID (e.g., 16 for Champions League, 43 for World Cup, 11 for La Liga): "))

    seasons = comps[comps["competition_id"] == comp_id]
    print("\n=== Available Seasons ===")
    for _, row in seasons.iterrows():
        print(f"[{row['season_id']:>3}] {row['season_name']}")

    season_id = int(input("\nEnter Season ID: "))

    matches = get_json(f"matches/{comp_id}/{season_id}.json")
    print(f"\n=== Matches Found ({len(matches)}) ===")
    for m in matches:
        home = m["home_team"]["home_team_name"]
        away = m["away_team"]["away_team_name"]
        stage = m.get("competition_stage", {}).get("name", "")
        print(f"[{m['match_id']}] {home} {m['home_score']} - {m['away_score']} {away} ({stage})")

    match_id = int(input("\nEnter Match ID to analyze: "))
    selected = next(m for m in matches if m["match_id"] == match_id)
    return match_id, selected

def draw_pitch(ax):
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

def extract_match_metadata(match_meta):
    home_team = match_meta["home_team"]["home_team_name"]
    away_team = match_meta["away_team"]["away_team_name"]
    home_score = match_meta.get("home_score", 0)
    away_score = match_meta.get("away_score", 0)

    home_mgrs = ", ".join(m["name"] for m in match_meta["home_team"].get("managers", [])) or "N/A"
    away_mgrs = ", ".join(m["name"] for m in match_meta["away_team"].get("managers", [])) or "N/A"

    stadium_obj = match_meta.get("stadium", {}) or {}
    stadium_name = stadium_obj.get("name", "N/A")
    stadium_country = stadium_obj.get("country", {}).get("name", "")
    stadium_full = f"{stadium_name} ({stadium_country})" if stadium_country else stadium_name

    referee_name = (match_meta.get("referee") or {}).get("name", "N/A")
    comp_name = match_meta.get("competition", {}).get("competition_name", "")
    season_name = match_meta.get("season", {}).get("season_name", "")
    stage_name = match_meta.get("competition_stage", {}).get("name", "")
    match_date = match_meta.get("match_date", "N/A")
    kick_off = match_meta.get("kick_off", "")[:5] if match_meta.get("kick_off") else ""

    return {
        "home_team": home_team,
        "away_team": away_team,
        "home_score": home_score,
        "away_score": away_score,
        "home_manager": home_mgrs,
        "away_manager": away_mgrs,
        "stadium": stadium_full,
        "referee": referee_name,
        "competition": f"{comp_name} {season_name}".strip(),
        "stage": stage_name or "Regular Season",
        "date_time": f"{match_date} {kick_off}".strip(),
        "title": f"{home_team} {home_score} - {away_score} {away_team} ({comp_name} {season_name})"
    }

def build_interactive_dashboard(df, open_play, match_id, meta, summary_df):
    home_team = meta["home_team"]
    away_team = meta["away_team"]

    # 1. Extract Starting XI, Jersey Numbers, and Tactical Shifts from Events
    jersey_map = {}
    starting_xi = set()
    for _, row in df[df["type.name"].isin(["Starting XI", "Tactical Shift"])].iterrows():
        lineup = row.get("tactics.lineup", [])
        if isinstance(lineup, list):
            for p in lineup:
                p_name = p.get("player", {}).get("name")
                j_num = p.get("jersey_number")
                if p_name:
                    if j_num is not None:
                        jersey_map[p_name] = str(j_num)
                    if row["type.name"] == "Starting XI":
                        starting_xi.add(p_name)

    # Extract Substitution info (who came on, who went off, minute)
    sub_info = {}
    for _, row in open_play[open_play["type.name"] == "Substitution"].iterrows():
        sub_on = row.get("substitution.replacement.name")
        sub_off = row.get("player.name")
        minute = int(row.get("minute", 0))
        if isinstance(sub_on, str):
            sub_info[sub_on] = {"minute": minute, "replaced": sub_off or "Teammate"}

    # 2. Extract Goalkeeper Saves across all open-play GK events
    save_types = {
        "Shot Saved", "Shot Saved Off Target", "Shot Saved to Post",
        "Penalty Saved", "Penalty Saved to Post"
    }
    gk_events = open_play[open_play["type.name"] == "Goal Keeper"].copy()
    saves_by_player = {}
    if not gk_events.empty and "goalkeeper.type.name" in gk_events.columns:
        saved_rows = gk_events[gk_events["goalkeeper.type.name"].isin(save_types)]
        saves_by_player = saved_rows.groupby("player.name").size().to_dict()

    # 3. Orient Coordinates (Home: Left->Right 0->120 | Away: Right->Left 120->0)
    valid = open_play[open_play["location"].apply(lambda l: isinstance(l, list) and len(l) >= 2)].copy()
    valid["raw_x"] = valid["location"].apply(lambda l: float(l[0]))
    valid["raw_y"] = valid["location"].apply(lambda l: float(l[1]))
    is_away = valid["team.name"] == away_team
    valid["pitch_x"] = valid["raw_x"].where(~is_away, 120.0 - valid["raw_x"])
    valid["pitch_y"] = valid["raw_y"].where(~is_away, 80.0 - valid["raw_y"])

    # 4. Aggregate Complete Per-Player Match Telemetry
    all_players = []
    all_player_names = df["player.name"].dropna().unique()

    for player in all_player_names:
        p_all = df[df["player.name"] == player]
        team = p_all["team.name"].dropna().iloc[0]
        p_loc = valid[valid["player.name"] == player]
        p_events = open_play[open_play["player.name"] == player]

        touches = len(p_loc)
        p_passes = p_events[p_events["type.name"] == "Pass"]
        prog_passes = 0
        if not p_passes.empty:
            sx = p_passes["location"].apply(lambda l: l[0] if isinstance(l, list) else 0)
            ex = p_passes["pass.end_location"].apply(lambda l: l[0] if isinstance(l, list) else 0)
            prog_passes = int(((ex - sx) >= 15).sum())

        p_shots = p_events[p_events["type.name"] == "Shot"]
        goals = int((p_shots["shot.outcome.name"] == "Goal").sum()) if not p_shots.empty else 0
        xg = float(p_shots["shot.statsbomb_xg"].fillna(0).sum()) if not p_shots.empty else 0.0
        saves = int(saves_by_player.get(player, 0))

        pos_series = p_all["position.name"].dropna()
        pos_name = pos_series.mode().iloc[0] if not pos_series.empty else "Substitute"
        is_gk = "Goalkeeper" in pos_name
        is_starter = player in starting_xi

        # Clean display surname + jersey number
        parts = player.split()
        short_name = parts[-1] if len(parts[-1]) > 2 or len(parts) == 1 else " ".join(parts[-2:])
        jersey = jersey_map.get(player, "•")

        avg_x = round(float(p_loc["pitch_x"].mean()), 2) if touches > 0 else (8.0 if team == home_team else 112.0)
        avg_y = round(float(p_loc["pitch_y"].mean()), 2) if touches > 0 else 40.0

        all_players.append({
            "player": player,
            "short_name": short_name,
            "jersey": jersey,
            "team": team,
            "side": "Home" if team == home_team else "Away",
            "role": "Starter" if is_starter else "Substitute",
            "sub_detail": f"{sub_info[player]['minute']}' (for {sub_info[player]['replaced']})" if player in sub_info else "Starting XI",
            "position": pos_name,
            "is_gk": is_gk,
            "avg_x": avg_x,
            "avg_y": avg_y,
            "touches": touches,
            "passes": len(p_passes),
            "prog_passes": prog_passes,
            "shots": len(p_shots),
            "goals": goals,
            "xg": round(xg, 2),
            "saves": saves,
            "xs": [round(v, 1) for v in p_loc["pitch_x"].tolist()],
            "ys": [round(v, 1) for v in p_loc["pitch_y"].tolist()],
        })

    starters = [p for p in all_players if p["role"] == "Starter"]
    substitutes = sorted([p for p in all_players if p["role"] == "Substitute"], key=lambda x: (x["side"] != "Home", x["sub_detail"]))

    # 5. Build Plotly Green Pitch Figure (Starting XI on pitch so badges stay crisp & readable)
    fig = go.Figure()

    # Trace 0: Dynamic Player Heatmap
    fig.add_trace(go.Histogram2dContour(
        x=[],
        y=[],
        xbins=dict(start=0, end=120, size=10),
        ybins=dict(start=0, end=80, size=10),
        colorscale=[
            [0.0, "rgba(0,0,0,0)"],
            [0.25, "rgba(255, 235, 59, 0.35)"],
            [0.6, "rgba(255, 152, 0, 0.68)"],
            [1.0, "rgba(244, 67, 54, 0.90)"]
        ],
        showscale=False,
        contours=dict(coloring="fill", showlines=False),
        hoverinfo="skip",
        name="Player Heatmap"
    ))

    for team_name, outfield_color, gk_color in [
        (home_team, "#1565c0", "#f9a825"),
        (away_team, "#c62828", "#ef6c00"),
    ]:
        t_starters = [p for p in starters if p["team"] == team_name]
        hover_texts = []
        for p in t_starters:
            gk_line = f"<br>🧤 <b>Total Saves: {p['saves']}</b>" if p["is_gk"] else ""
            hover_texts.append(
                f"<b>#{p['jersey']} {p['player']}</b><br>"
                f"{p['team']} • {p['position']}{gk_line}<br>"
                f"Touches: <b>{p['touches']}</b> | Passes: <b>{p['passes']}</b> (Prog: {p['prog_passes']})<br>"
                f"Shots: <b>{p['shots']}</b> | Goals: <b>{p['goals']}</b> | xG: <b>{p['xg']:.2f}</b>"
            )

        # Circle badge with jersey number inside
        fig.add_trace(go.Scatter(
            x=[p["avg_x"] for p in t_starters],
            y=[p["avg_y"] for p in t_starters],
            mode="markers+text",
            name=team_name,
            text=[p["jersey"] for p in t_starters],
            textposition="middle center",
            textfont=dict(color="white", size=12, family="Arial Black"),
            marker=dict(
                size=[32 if p["is_gk"] else 28 for p in t_starters],
                color=[gk_color if p["is_gk"] else outfield_color for p in t_starters],
                line=dict(width=2.5, color="#ffffff"),
                opacity=0.97
            ),
            customdata=t_starters,
            hovertemplate="%{hovertext}<extra></extra>",
            hovertext=hover_texts,
        ))

        # Player Name Pill Label directly below each jersey circle
        fig.add_trace(go.Scatter(
            x=[p["avg_x"] for p in t_starters],
            y=[max(2.0, p["avg_y"] - 3.3) for p in t_starters],
            mode="text",
            text=[f"<b>{p['short_name']}</b>" for p in t_starters],
            textposition="bottom center",
            textfont=dict(color="#ffffff", size=10.5, family="Segoe UI, Arial"),
            hoverinfo="skip",
            showlegend=False
        ))

    # Striped Grass & Crisp White Pitch Lines
    shapes = []
    for i in range(12):
        shapes.append(dict(
            type="rect", x0=i * 10, y0=0, x1=(i + 1) * 10, y1=80,
            fillcolor="#246b29" if i % 2 == 0 else "#2e7d32",
            line=dict(width=0), layer="below"
        ))

    line_style = dict(color="rgba(255,255,255,0.94)", width=2.2)
    for x0, y0, x1, y1 in [
        (0, 0, 120, 80), (0, 18, 18, 62), (102, 18, 120, 62),
        (0, 30, 6, 50), (114, 30, 120, 50), (-2, 36, 0, 44), (120, 36, 122, 44)
    ]:
        shapes.append(dict(type="rect", x0=x0, y0=y0, x1=x1, y1=y1, line=line_style, fillcolor="rgba(0,0,0,0)", layer="below"))

    shapes.append(dict(type="line", x0=60, y0=0, x1=60, y1=80, line=line_style, layer="below"))
    shapes.append(dict(type="circle", x0=50.85, y0=30.85, x1=69.15, y1=49.15, line=line_style, fillcolor="rgba(0,0,0,0)", layer="below"))
    for sx, sy in [(12, 40), (60, 40), (108, 40)]:
        shapes.append(dict(type="circle", x0=sx - 0.5, y0=sy - 0.5, x1=sx + 0.5, y1=sy + 0.5, fillcolor="white", line=dict(width=0), layer="below"))

    fig.update_layout(
        paper_bgcolor="#0f1712",
        plot_bgcolor="#246b29",
        shapes=shapes,
        xaxis=dict(range=[-3, 123], showgrid=False, zeroline=False, showticklabels=False, fixedrange=True),
        yaxis=dict(range=[-3, 83], showgrid=False, zeroline=False, showticklabels=False, scaleanchor="x", scaleratio=1, fixedrange=True),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1, font=dict(color="white", size=13)),
        margin=dict(l=15, r=15, t=45, b=15),
        height=640,
        hovermode="closest"
    )

    pitch_html = fig.to_html(full_html=False, include_plotlyjs="cdn", div_id="pitch-plot")

    # 6. Build Match Details, Team Summary, and Interactive Substitutes + Squad Tables
    home_stats = summary_df.loc[home_team] if home_team in summary_df.index else pd.Series(dtype=float)
    away_stats = summary_df.loc[away_team] if away_team in summary_df.index else pd.Series(dtype=float)

    players_json = json.dumps({p["player"]: p for p in all_players})

    def render_player_rows(player_list, include_sub_col=False):
        rows_html = []
        for p in player_list:
            badge_bg = "#1565c0" if p["side"] == "Home" else "#c62828"
            gk_badge = f"<span class='gk-pill'>🧤 {p['saves']} Saves</span>" if p["is_gk"] else "-"
            sub_cell = f"<td>{p['sub_detail']}</td>" if include_sub_col else ""
            safe_name = p["player"].replace("'", "\\'")
            rows_html.append(f"""
            <tr class="player-row" onclick="selectPlayerFromTable('{safe_name}')" title="Click to view {p['player']}'s heatmap on the pitch">
                <td><span class="jersey-pill" style="background:{badge_bg};">#{p['jersey']}</span></td>
                <td><strong>{p['player']}</strong></td>
                <td>{p['team']}</td>
                <td>{p['position']}</td>
                {sub_cell}
                <td>{p['touches']}</td>
                <td>{p['passes']} ({p['prog_passes']})</td>
                <td>{p['shots']}</td>
                <td>{p['goals']}</td>
                <td><strong>{p['xg']:.2f}</strong></td>
                <td>{gk_badge}</td>
            </tr>
            """)
        return "\n".join(rows_html) if rows_html else "<tr><td colspan='11' style='text-align:center;color:#90a4ae;'>No players recorded</td></tr>"

    subs_rows_html = render_player_rows(substitutes, include_sub_col=True)
    starters_rows_html = render_player_rows(sorted(starters, key=lambda x: (x["side"] != "Home", x["player"])), include_sub_col=False)

    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{meta['title']} — Tactical & xG Pitch Report</title>
<style>
    body {{
        margin: 0; padding: 0; background: #0b110d; color: #eceff1;
        font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    }}
    .header {{
        background: linear-gradient(135deg, #102016 0%, #1b3324 100%);
        padding: 20px 32px; border-bottom: 1px solid #2e4d38; text-align: center;
    }}
    .header h1 {{ margin: 0; font-size: 26px; letter-spacing: 0.5px; color: #ffffff; }}
    .header .sub {{ margin-top: 6px; font-size: 14px; color: #a5d6a7; }}
    .container {{ max-width: 1280px; margin: 0 auto; padding: 20px; }}
    .active-banner {{
        background: #16241b; border: 1px solid #2e7d32; border-radius: 8px;
        padding: 12px 18px; margin-bottom: 14px; display: flex; justify-content: space-between; align-items: center;
    }}
    .pitch-card {{
        background: #0f1712; border: 1px solid #26382c; border-radius: 12px;
        padding: 10px; box-shadow: 0 8px 24px rgba(0,0,0,0.45);
    }}
    .meta-grid {{
        display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
        gap: 14px; margin-top: 22px;
    }}
    .meta-box {{
        background: #141f18; border: 1px solid #26382c; border-radius: 10px; padding: 14px 18px;
    }}
    .meta-box .label {{ font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: #81c784; }}
    .meta-box .val {{ font-size: 15px; font-weight: 600; margin-top: 5px; color: #ffffff; }}
    .team-compare {{
        display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 18px;
    }}
    .team-card {{
        background: #141f18; border-radius: 10px; padding: 16px 20px; border-left: 5px solid #1565c0;
    }}
    .team-card.away {{ border-left-color: #c62828; }}
    .team-card h3 {{ margin: 0 0 10px 0; font-size: 17px; }}
    .stat-pills {{ display: flex; flex-wrap: wrap; gap: 10px; }}
    .stat-pill {{ background: #1e2d24; padding: 6px 12px; border-radius: 6px; font-size: 13px; }}
    h2.section-title {{
        margin: 28px 0 12px 0; font-size: 18px; color: #a5d6a7;
        border-bottom: 1px solid #26382c; padding-bottom: 6px;
    }}
    table {{
        width: 100%; border-collapse: collapse; background: #141f18;
        border-radius: 10px; overflow: hidden; font-size: 13.5px;
    }}
    th {{
        background: #1b2b21; color: #a5d6a7; text-align: left;
        padding: 11px 12px; font-weight: 600; border-bottom: 1px solid #2e4d38;
    }}
    td {{ padding: 10px 12px; border-bottom: 1px solid #1f2e25; }}
    tr.player-row {{ cursor: pointer; transition: background 0.15s; }}
    tr.player-row:hover {{ background: #22382a; }}
    .jersey-pill {{
        display: inline-block; padding: 3px 8px; border-radius: 12px;
        color: #fff; font-weight: 700; font-size: 12px;
    }}
    .gk-pill {{
        background: #f9a825; color: #111; font-weight: 700;
        padding: 3px 8px; border-radius: 6px; font-size: 12px;
    }}
</style>
</head>
<body>
<div class="header">
    <h1>{meta['home_team']} {meta['home_score']} – {meta['away_score']} {meta['away_team']}</h1>
    <div class="sub">{meta['competition']} • {meta['stage']} • Hover or click any player on the pitch or tables below to display their spatial heatmap</div>
</div>

<div class="container">
    <div class="active-banner" id="active-player-banner">
        <span>🎯 <strong>Active Heatmap:</strong> Hover over any player badge on the pitch (or click any row in the tables below) to inspect their movement zones.</span>
        <span style="font-size:12px;color:#a5d6a7;">Blue: {home_team} (→) | Red: {away_team} (←) | Gold/Orange: Goalkeepers</span>
    </div>

    <div class="pitch-card">
        {pitch_html}
    </div>

    <h2 class="section-title">📋 Match Details & Officials</h2>
    <div class="meta-grid">
        <div class="meta-box"><div class="label">Stadium & Venue</div><div class="val">🏟️ {meta['stadium']}</div></div>
        <div class="meta-box"><div class="label">Date & Kickoff</div><div class="val">📅 {meta['date_time']}</div></div>
        <div class="meta-box"><div class="label">Referee</div><div class="val">🟨 {meta['referee']}</div></div>
        <div class="meta-box"><div class="label">{home_team} Coach</div><div class="val">👔 {meta['home_manager']}</div></div>
        <div class="meta-box"><div class="label">{away_team} Coach</div><div class="val">👔 {meta['away_manager']}</div></div>
    </div>

    <div class="team-compare">
        <div class="team-card">
            <h3>🔵 {home_team} — Team Telemetry</h3>
            <div class="stat-pills">
                <span class="stat-pill">Goals: <strong>{int(home_stats.get('goals', 0))}</strong></span>
                <span class="stat-pill">Total xG: <strong>{home_stats.get('total_xg', 0):.2f}</strong></span>
                <span class="stat-pill">Shots: <strong>{int(home_stats.get('total_shots', 0))}</strong></span>
                <span class="stat-pill">Passes: <strong>{int(home_stats.get('total_passes', 0))}</strong></span>
                <span class="stat-pill">Progressive Passes: <strong>{int(home_stats.get('progressive_passes', 0))}</strong></span>
            </div>
        </div>
        <div class="team-card away">
            <h3>🔴 {away_team} — Team Telemetry</h3>
            <div class="stat-pills">
                <span class="stat-pill">Goals: <strong>{int(away_stats.get('goals', 0))}</strong></span>
                <span class="stat-pill">Total xG: <strong>{away_stats.get('total_xg', 0):.2f}</strong></span>
                <span class="stat-pill">Shots: <strong>{int(away_stats.get('total_shots', 0))}</strong></span>
                <span class="stat-pill">Passes: <strong>{int(away_stats.get('total_passes', 0))}</strong></span>
                <span class="stat-pill">Progressive Passes: <strong>{int(away_stats.get('progressive_passes', 0))}</strong></span>
            </div>
        </div>
    </div>

    <h2 class="section-title">🔄 Substitutes Used (Click Any Substitute to View Their Heatmap on the Pitch)</h2>
    <table>
        <thead>
            <tr>
                <th>No.</th><th>Player</th><th>Team</th><th>Position</th><th>Subbed On</th>
                <th>Touches</th><th>Passes (Prog)</th><th>Shots</th><th>Goals</th><th>xG</th><th>GK Saves</th>
            </tr>
        </thead>
        <tbody>
            {subs_rows_html}
        </tbody>
    </table>

    <h2 class="section-title">⚽ Starting XI Full Match Telemetry (Click Any Player to View Heatmap)</h2>
    <table>
        <thead>
            <tr>
                <th>No.</th><th>Player</th><th>Team</th><th>Position</th>
                <th>Touches</th><th>Passes (Prog)</th><th>Shots</th><th>Goals</th><th>xG</th><th>GK Saves</th>
            </tr>
        </thead>
        <tbody>
            {starters_rows_html}
        </tbody>
    </table>
</div>

<script>
var PLAYERS_DB = {players_json};
var gd = document.getElementById('pitch-plot');

function updatePitchHeatmap(p) {{
    if (!p || !gd) return;
    Plotly.restyle(gd, {{ x: [p.xs], y: [p.ys] }}, [0]);
    var gkText = p.is_gk ? (' | 🧤 Saves: <strong>' + p.saves + '</strong>') : '';
    document.getElementById('active-player-banner').innerHTML =
        '<span>🔥 <strong>#' + p.jersey + ' ' + p.player + '</strong> (' + p.team + ' • ' + p.position + ' • ' + p.role + ')' +
        ' — Touches: <strong>' + p.touches + '</strong> | Passes: <strong>' + p.passes + '</strong> (Prog: ' + p.prog_passes + ')' +
        ' | Shots: <strong>' + p.shots + '</strong> | Goals: <strong>' + p.goals + '</strong> | xG: <strong>' + p.xg.toFixed(2) + '</strong>' + gkText + '</span>';
}}

function selectPlayerFromTable(playerName) {{
    var p = PLAYERS_DB[playerName];
    if (p) {{
        updatePitchHeatmap(p);
        window.scrollTo({{ top: 0, behavior: 'smooth' }});
    }}
}}

gd.on('plotly_hover', function(data) {{
    if (!data || !data.points || !data.points.length) return;
    var pt = data.points[0];
    if (pt.customdata) updatePitchHeatmap(pt.customdata);
}});
gd.on('plotly_click', function(data) {{
    if (!data || !data.points || !data.points.length) return;
    var pt = data.points[0];
    if (pt.customdata) updatePitchHeatmap(pt.customdata);
}});
</script>
</body>
</html>
"""

    output_html = f"match_{match_id}_interactive_pitch.html"
    with open(output_html, "w", encoding="utf-8") as f:
        f.write(full_html)
    print(f"Saved interactive tactical pitch & match dashboard: {output_html}")
    webbrowser.open("file://" + os.path.abspath(output_html))

def analyze_match(match_id, selected_match):
    meta = extract_match_metadata(selected_match)
    match_title = meta["title"]
    print(f"\nDownloading event stream for Match {match_id}...")
    events = get_json(f"events/{match_id}.json")
    df = pd.json_normalize(events)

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

    # 3. Generate Static 2D Tactical Shot Map (Original feature kept intact)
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

    # 4. Build & Open Complete Interactive Pitch + Match Details + Substitutes Dashboard
    build_interactive_dashboard(df, open_play, match_id, meta, summary)

if __name__ == "__main__":
    m_id, selected_m = select_match_interactively()
    analyze_match(m_id, selected_m)