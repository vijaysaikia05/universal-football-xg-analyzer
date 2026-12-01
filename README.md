# Cross-Competition Football Shot Quality (xG) & Tactical Progression Analyzer

## Research Question
Does dominating total pass volume produce higher Expected Goals (xG) per shot across elite football competitions, or does direct progressive efficiency create higher-quality scoring chances?

## Methodology
- **Hierarchical Data Pipeline:** Dynamically queries the [StatsBomb Open Data](https://github.com/statsbomb/open-data) API (`competitions.json` -> `matches` -> `events`) across any supported competition and season.
- **Tactical Feature Engineering:** Filters open-play events (`period < 5`), identifies progressive passes ($\Delta x \ge 15\text{m}$ toward the opponent's goal on a $120 \times 80$ pitch), and computes cumulative xG and mean xG per shot.
- **Spatial Visualization:** Generates 2D pitch shot maps with marker sizes scaled by StatsBomb xG probability, distinguishing goals (`★`) from non-goal shots (`●`).

## Experimental Results: UEFA Champions League Final (2018/19)
| Team | Total Passes | Progressive Passes | Total Shots | Goals | Total xG | xG / Shot |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Liverpool** | 326 | 124 | 14 | 2 | **1.203** | **0.086** |
| **Tottenham Hotspur** | 564 | 137 | 16 | 0 | 0.924 | 0.058 |

**Key Finding:** Despite completing **42% fewer passes** (`326` vs. `564`), Liverpool generated **30% higher cumulative xG** (`1.203` vs. `0.924`) and **48% higher xG per shot** (`0.086` vs. `0.058`), demonstrating that shot location and progressive efficiency outweigh raw possession volume.

![Champions League Final Shot Map](match_22912_shot_map.png)

## How to Run
```bash
pip install pandas matplotlib requests
python analyzer.py