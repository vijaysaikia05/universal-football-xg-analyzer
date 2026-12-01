import requests
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Arc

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
    title = f"{selected['home_team']['home_team_name']} vs {selected['away_team']['away_team_name']} ({selected['competition']['competition_name']} {selected['season']['season_name']})"
    return match_id, title

def draw_pitch(ax):
    # Standard StatsBomb 120x80 pitch dimensions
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

def analyze_match(match_id, match_title):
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
    
    # 3. Generate 2D Tactical Shot Map
    fig, ax = plt.subplots(figsize=(11, 7))
    draw_pitch(ax)
    
    colors = ["#1f77b4", "#d62728"]
    for idx, (team, group) in enumerate(shots.groupby("team.name")):
        color = colors[idx % len(colors)]
        # Flip coordinates for the second team so both attack opposite goals clearly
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
    print(f"\nSaved visual chart: {output_img}")
    print(f"Saved metrics table: match_{match_id}_summary.csv")

if __name__ == "__main__":
    m_id, m_title = select_match_interactively()
    analyze_match(m_id, m_title)