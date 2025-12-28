import pandas as pd
import os
import time
import random
from nba_api.stats.endpoints import leaguedashplayerstats

# 1. Setup the output directory
output_folder = 'data'
if not os.path.exists(output_folder):
    os.makedirs(output_folder)

# 2. Define the Years (2000-01 to 2023-24)
start_year = 2025
current_year = 2025  # This will get the 2023-24 season

# 3. Define Conference Mapping
# Note: Added historical teams (SEA, VAN, NOH) to ensure accuracy for older data
west_teams = [
    'DEN', 'MIN', 'OKC', 'LAC', 'DAL', 'PHX', 'NOP', 'LAL', 'SAC', 'GSW', 'HOU', 'UTA', 'MEM', 'POR', 'SAS',
    'SEA', 'VAN', 'NOH', 'NOK' # Historical West teams
]

print(f"Starting batch fetch from {start_year} to {current_year}...")

for year in range(start_year, current_year + 1):
    # Format the season string: 2000 -> '2000-01'
    season_str = f"{year}-{str(year + 1)[-2:]}"
    
    print(f"\n[{season_str}] Fetching data...")

    try:
        # Retry logic: The API often times out on "Pre All-Star" queries
        # We try 3 times before giving up on a season
        df = pd.DataFrame()
        for attempt in range(3):
            try:
                stats_endpoint = leaguedashplayerstats.LeagueDashPlayerStats(
                    season=season_str,
                    season_type_all_star='Regular Season',
                    season_segment_nullable='Pre All-Star',
                    # starter_bench_nullable='Starters',  <-- REMOVED: We want bench players too!
                    measure_type_detailed_defense='Base',
                    per_mode_detailed='PerGame',
                    last_n_games=0,
                    timeout=60 # Increased timeout to prevent crashes
                )
                df = stats_endpoint.get_data_frames()[0]
                break # Success! Exit retry loop
            except Exception as e:
                print(f"   - Attempt {attempt+1} failed ({e}). Retrying in 5s...")
                time.sleep(5)

        if df.empty:
            print(f"   - SKIPPING {season_str} (Could not fetch data).")
            continue

        # Map Conference
        # We look at the TEAM_ABBREVIATION column
        df['CONFERENCE'] = df['TEAM_ABBREVIATION'].apply(
            lambda x: 'West' if x in west_teams else 'East'
        )

        # --- B. ADD Z-SCORES ---
        # 1. Identify all numeric columns
        numeric_cols = df.select_dtypes(include=['number']).columns.tolist()

        # 2. Filter out columns we DO NOT want to Z-score (IDs, Ranks, etc.)
        #    We keep everything else (PTS, AST, REB, PCTs, etc.)
        cols_to_zscore = [
            col for col in numeric_cols 
            if 'ID' not in col             # Exclude PLAYER_ID, TEAM_ID
            and 'RANK' not in col          # Exclude GP_RANK, PTS_RANK, etc.
            and 'TEAM_COUNT' not in col    # Exclude internal team counter
            and 'AGE' not in col           # Exclude Age (usually not Z-scored for performance)
        ]

        # 3. Calculate Z-Scores
        #    Formula: (Value - Mean) / StdDev
        for col in cols_to_zscore:
            col_mean = df[col].mean()
            col_std = df[col].std()
            
            # Handle edge case where std is 0 (all values are the same) to avoid division by zero
            if col_std != 0:
                df[f'Z_{col}'] = (df[col] - col_mean) / col_std
            else:
                df[f'Z_{col}'] = 0.0

        # Save to CSV
        filename = f"pre_allstar_stats_{season_str}.csv"
        filepath = os.path.join(output_folder, filename)
        
        df.to_csv(filepath, index=False)
        print(f"   - Saved {filename} ({len(df)} rows)")

        # Sleep to respect API rate limits (Random 2-5 seconds)
        sleep_time = random.uniform(2, 5)
        time.sleep(sleep_time)

    except Exception as e:
        print(f"   - CRITICAL ERROR on {season_str}: {e}")

print("\nJob Complete! Check the 'data' folder.")