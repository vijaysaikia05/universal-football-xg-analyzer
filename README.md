# Universal Football xG & Interactive Tactical Pitch Analyzer

## Overview
An end-to-end football match analytics and Expected Goals (xG) telemetry tool built on **StatsBomb Open Data**, **Pandas**, **Matplotlib**, and **Plotly**. Selecting any match across global competitions (FIFA World Cup, UEFA Champions League, La Liga, etc.) generates automated passing/xG metrics, a static shot quality map, and an interactive green pitch dashboard with hover-activated player spatial heatmaps.

## Key Features
- **Multi-Competition Match Explorer:** Interactive CLI workflow querying live StatsBomb Open Data across competitions, seasons, and matches.
- **Expected Goals (xG) & Progressive Passing Telemetry:** Computes open-play progressive passes ($\ge 15\text{m}$ forward gain), shot volume, total xG, and xG/shot efficiency exported to CSV (`match_<id>_summary.csv`).
- **2D Tactical Shot & Goal Map:** Generates publication-style pitch plots (`match_<id>_shot_map.png`) scaling shot markers by StatsBomb xG and distinguishing goals from saved/missed attempts.
- **Interactive Green Pitch & Hover Player Heatmaps:** Launches a browser-based Plotly tactical pitch (`match_<id>_interactive_pitch.html`) plotting every player at their average match position—hovering or tapping any player dynamically overlays their 2D spatial heatmap and match statistics (`Touches`, `Passes`, `Progressive Passes`, `Shots`, `Goals`, `xG`).

## How to Run
```bash
pip install requests pandas matplotlib plotly
python analyzer.py