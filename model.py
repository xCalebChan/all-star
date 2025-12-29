import pandas as pd
import os
import re
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor

def normalize_name(name):
    """
    Normalize player names to handle suffixes, punctuation, and case sensitivity
    for better merging.
    """
    if pd.isna(name): return ""
    # Lowercase and strip
    clean = str(name).lower().strip()
    
    # Remove suffixes (Jr., Sr., III, etc.) using regex to ensure whole words only
    # \b matches word boundaries
    clean = re.sub(r'\b(jr\.?|sr\.?|iii|ii|iv)\b', '', clean)
    
    # Remove special characters (periods, apostrophes, etc)
    clean = re.sub(r'[^\w\s]', '', clean)
    
    # Remove extra whitespace
    clean = re.sub(r'\s+', ' ', clean).strip()
    
    return clean

def get_data(year):
    """
    Reads data for a specific All-Star year.
    year: The year of the All-Star game (e.g., 2025).
          This corresponds to the season starting in (year - 1).
    """
    # Define season string (e.g., for All-Star 2025, season is 2024-25)
    start_year = year - 1
    end_year_suffix = str(year)[-2:]
    season_str = f"{start_year}-{end_year_suffix}"
    
    # Construct file names
    # NOTE: Adjust these paths if your files are in subfolders
    stats_file = f'data/pre_allstar_stats_{season_str}.csv'
    votes_file = f'all_star_votes/nba_all_star_votes_{year}.csv'
    
    # Check if files exist before trying to read
    if not os.path.exists(stats_file):
        print(f"Stats file for {season_str} not found: {stats_file}")
        return None
    if not os.path.exists(votes_file):
        print(f"Votes file for {year} not found: {votes_file}")
        return None

    # Load data
    df_stats = pd.read_csv(stats_file)
    df_votes = pd.read_csv(votes_file)

    # Create merge_id
    df_stats['merge_id'] = df_stats['PLAYER_NAME'].apply(normalize_name)
    df_votes['merge_id'] = df_votes['Player'].apply(normalize_name)

    # Select relevant columns from votes
    cols_to_merge = ['merge_id']
    if 'isStarter' in df_votes.columns:
        cols_to_merge.append('isStarter')
    if 'isAllStar' in df_votes.columns:
        cols_to_merge.append('isAllStar')

    # Merge
    df_merged = pd.merge(
        df_stats, 
        df_votes[cols_to_merge], 
        on='merge_id', 
        how='left'
    )

    # Fill NaNs for boolean flags
    if 'isStarter' in df_merged.columns:
        df_merged['isStarter'] = df_merged['isStarter'].fillna(False).astype(bool)
    if 'isAllStar' in df_merged.columns:
        df_merged['isAllStar'] = df_merged['isAllStar'].fillna(False).astype(bool)

    # Add the year metadata
    df_merged['Year'] = year

    # Clean up
    df_merged.drop(columns=['merge_id'], inplace=True)

    return df_merged

def get_data_all(end_year):
    """
    Aggregates data for a range of years and attaches social media data.
    """
    all_years_data = []
    
    # Iterate through the range of years
    for y in range(2017, end_year + 1):
        print(f"Processing year {y}...")
        df = get_data(y)
        if df is not None:
            all_years_data.append(df)
    
    if not all_years_data:
        print("No data collected.")
        return pd.DataFrame()
        
    df_concat = pd.concat(all_years_data, ignore_index=True)

    # Attach Social Data
    if os.path.exists('nba_social.csv'):
        print("Attaching social media data...")
        df_social = pd.read_csv('nba_social.csv')
        
        # Normalize names for this merge as well
        df_concat['merge_id'] = df_concat['PLAYER_NAME'].apply(normalize_name)
        df_social['merge_id'] = df_social['Player'].apply(normalize_name)
        
        # Merge Country column
        df_final = pd.merge(
            df_concat, 
            df_social[['merge_id', 'Country']], 
            left_on='merge_id', 
            right_on='merge_id', 
            how='left'
        )
        
        df_final.drop(columns=['merge_id'], inplace=True)
        return df_final
    else:
        print("Social media file not found.")
        return df_concat

def train_and_evaluate(year):
    # 1. Get Training Data (History)
    df_train = get_data_all(year)
    
    # 2. Get Testing Data (Current Season - 2025)
    # Ensure this file exists and matches your naming convention
    test_file = 'data/pre_allstar_stats_2025-26.csv'
    if not os.path.exists(test_file):
        print(f"Error: {test_file} not found.")
        return
        
    df_test = pd.read_csv(test_file)
    
    # Merge Country into Test Data (since it's not in the raw stats file)
    df_social = pd.read_csv('nba_social.csv')
    df_test['merge_id'] = df_test['PLAYER_NAME'].apply(normalize_name)
    df_social['merge_id'] = df_social['Player'].apply(normalize_name)
    
    df_test = pd.merge(df_test, df_social[['merge_id', 'Country']], on='merge_id', how='left')
    df_test['Country'] = df_test['Country'].fillna('Unknown')

    # 3. Calculate Z-Scores for Test Data (same as Train)
    numeric_cols = df_test.select_dtypes(include=['number']).columns
    exclude = ['PLAYER_ID', 'TEAM_ID', 'AGE', 'GP']
    cols_to_z = [c for c in numeric_cols if c not in exclude and 'RANK' not in c and not c.startswith('Z_')]
    
    for c in cols_to_z:
        if df_test[c].std() != 0:
            df_test[f'Z_{c}'] = (df_test[c] - df_test[c].mean()) / df_test[c].std()

    # 4. Define Features
    features = ["Z_W", 'Z_FGM', 'Z_FTA', 'Z_MIN', 'Z_PTS', 'Z_REB', 'Z_AST', 'Z_STL', 'Z_BLK', 'Z_NBA_FANTASY_PTS',]
    # Filter features that exist in both
    features = [f for f in features if f in df_train.columns and f in df_test.columns]

    # 5. Train Model
    print(f"Training on {len(df_train)} players...")
    rf = RandomForestRegressor(n_estimators=200, random_state=42)
    rf.fit(df_train[features].fillna(0), df_train['isAllStar'])

    # 6. Predict
    print("Predicting 2025...")
    probs = rf.predict(df_test[features].fillna(0))
    df_test['PROBABILITY'] = probs

    # 7. Generate "Important Features" Text
    # We look at the top 3 features for the MODEL, and check if the PLAYER is elite in them
    importances = pd.Series(rf.feature_importances_, index=features).sort_values(ascending=False)
    # Filter out Fantasy Points
    filtered_importances = importances[~importances.index.str.contains('FANTASY_PTS', case=False)]
    
    # Take Top 5 from the filtered list
    top_5_feats = filtered_importances.head(5).index.tolist()
    
    def analyze_player(row):
        strengths = []
        weaknesses = []
        
        for feat in top_5_feats:
            val = row.get(feat, 0)
            clean_name = feat.replace('Z_', '')
            
            if feat == 'Followers':
                if val > 5_000_000: strengths.append("Superstar Fame")
                elif val < 500_000: weaknesses.append("Low Fan Support")
            else:
                # Stats Logic
                if val > 1.5: strengths.append(f"Elite {clean_name}")
                elif val > 1.0: strengths.append(f"Strong {clean_name}")
                
                # Weakness Logic (Relative to All-Star Standard)
                elif val < 0.0: weaknesses.append(f"Below Avg {clean_name}")
                elif val < 0.5: weaknesses.append(f"Lacking {clean_name}")

        pro_str = ", ".join(strengths) if strengths else "Role Player Stats"
        con_str = ", ".join(weaknesses) if weaknesses else "No Major Weakness"
        return pro_str, con_str
    
    analysis = df_test.apply(analyze_player, axis=1)
    df_test['STRENGTHS'] = [x[0] for x in analysis]
    df_test['WEAKNESSES'] = [x[1] for x in analysis]

    # 8. Output
    output_cols = ['PLAYER_NAME', 'PROBABILITY', 'STRENGTHS', 'WEAKNESSES', 'Country']
    final_df = df_test.sort_values('PROBABILITY', ascending=False)[output_cols]
    
    out_filename = 'nba_all_star_predictions_2025_4.csv'
    final_df.to_csv(out_filename, index=False)
    
    print(f"Done! Saved to {out_filename}")
    print(final_df.head(10))

train_and_evaluate(2025)