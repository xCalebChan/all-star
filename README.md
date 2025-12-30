NBA All-Star Predictor
A Machine Learning pipeline that uses historical performance data, voting trends, and social media footprints to predict NBA All-Star selections. Unlike simple stat-trackers, this project uses Z-Scores to compare players across different eras and Random Forest classifiers to model the complex relationship between Fan, Media, and Player voting blocks.

Key Features
Era-Adjusted Analysis: Uses Z-Scores (Standard Deviations from the mean) to fairly compare stats from the "Dead Ball" era (early 2000s) with today's high-scoring explosions.

Explainable AI: The model outputs a Probability Score (0-100%) and generates plain-English "Key Factors" (e.g., "Elite Scoring, High Popularity" vs. "Role Player Stats") so you know why a player is selected.

Visual Analytics: Automatically generates folder-organized graphs for every season, showing Feature Importance, Box Plots of All-Star thresholds, and "Social vs. Vote" scatter plots.

```text
📂 Project Root
├── data/
│   ├── pre_allstar_stats_2023-24.csv    # Historical Performance Data
│   ├── nba_all_star_votes_2024.csv      # Historical Voting Labels (Ground Truth)
│   ├── nba_social.csv                   # Social Media Snapshot (Followers/Country)
│   └── ...
├── graphs/                              # Generated Visualizations
│   ├── 2024/                            # Year-specific analysis
│   └── ...
├── model.py                             # Main Training & Prediction Logic
├── graphs.py                            # Graph Generation Script
├── requirements.txt                     # Python Dependencies
└── README.md                            # Project Documentation
```

Installation & Usage
1. Prerequisites
Ensure you have Python installed along with the required libraries:

Bash

pip install pandas numpy scikit-learn matplotlib seaborn

2. Generating Predictions
To train the model on all historical data and predict the current season's All-Stars:

Bash

python model.py
Input: Reads all pre_allstar_stats_*.csv files in the data/ folder.

Output: Generates nba_all_star_predictions_2025.csv sorted by probability.

3. Visualizing the Data
To generate year-by-year analysis graphs:

Bash

python graphs.py
Output: Creates feature importance charts and "Social vs. Votes" scatter plots in the graphs/ directory.

📊 Methodology
1. Data Cleaning
Name Normalization: Robust string matching handles inconsistencies like "Luka Dončić" vs. "Luka Doncic" or "J.J. Redick" vs. "JJ Redick" to seamlessly merge Stats, Votes, and Social data.

2. Feature Engineering
We rely on Z-Scores rather than raw stats.

Why? 25 PPG in 2004 was a league-leading number. In 2025, 25 PPG is common.

A Z-Score of +2.0 in Points means "Top 5% of Scorers" regardless of the year, allowing the model to train on 20 years of history without bias.

3. The Model
Algorithm: Random Forest Classifier (Balanced Class Weights).

Inputs: Z_PTS, Z_AST, Z_REB, Z_W_PCT (Winning %)

Logic: The model learns the "All-Star Threshold" for each stat and how much Winning and Popularity compensate for lower stats (and vice versa).

Future Roadmap & Potential Additions
1. Social Impact Analysis
The "Viral Multiplier": Quantify exactly how much 1 Million Instagram followers is worth in terms of "Points Per Game." (e.g., Does having 10M followers offset scoring 5 fewer PPG?)

Market Size Bias: Integrate "Market Size" (New York vs. Oklahoma City) to see how playing in a media hub affects the "Media Vote" (25% weight).

2. "The Snub Detector" (Historical Validation) 
Time Machine Mode: Run the model on controversial past seasons (e.g., 2011, 2015) to see if the AI agrees with the historic "Snubs."

Reserve vs. Starter Logic: Build two separate pipelines—one for Starters (heavily weighted by Fans) and one for Reserves (heavily weighted by Coaches/Winning/Efficiency) to improve accuracy for the bottom of the roster.

3. Advanced Metrics Integration 
Defensive Impact: Currently, defense is hard to capture with box-score stats (STL, BLK). Integrating advanced stats like Defensive Rating or D-LEBRON could help predict the "Rudy Gobert" type All-Stars who make it on defense alone.

Availability Filter: Add logic to automatically flag players with low GP (Games Played) who might technically qualify statistically but are ineligible due to the NBA's 65-game rule.

4. Live Data Scraping 🌐
Build a scraper (using BeautifulSoup or nba_api) to pull live stats from Basketball-Reference daily, allowing for real-time "All-Star Probability" tracking throughout the season.
