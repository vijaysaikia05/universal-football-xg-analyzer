# Universal Football xG & Interactive Tactical Pitch Analyzer

## Overview
An end-to-end football match analytics and Expected Goals (xG) telemetry dashboard built on **StatsBomb Open Data**, **Pandas**, **Matplotlib**, and **Plotly**. Selecting any match across global competitions (FIFA World Cup, UEFA Champions League, La Liga, etc.) generates automated passing/xG metrics, a static shot quality map, and an interactive browser-based green pitch dashboard with dynamic player heatmaps and full squad telemetry.

## Key Features
- **Multi-Competition Match Explorer:** Interactive CLI workflow querying live StatsBomb Open Data across competitions, seasons, and matches.
- **Expected Goals (xG) & Progressive Passing Telemetry:** Computes open-play progressive passes ($\ge 15\text{m}$ forward gain), shot volume, total xG, and xG/shot efficiency exported to CSV (`match_<id>_summary.csv`).
- **Interactive Green Pitch & Hover/Click Player Heatmaps:** Plots the Starting XI at their average match positions with jersey numbers, player names, and gold/orange goalkeeper badges—hovering over any badge or clicking any row in the Starting XI or Substitutes tables dynamically overlays that player's 2D spatial heatmap on the pitch.
- **Complete Match & Squad Telemetry:** Extracts stadium/venue details, match officials, team managers, goalkeeper saves, and substitution logs (`minute` and replaced player) with per-player touches, progressive passes, shots, goals, and xG.

## How to Run
```bash
pip install requests pandas matplotlib plotly
python analyzer.py