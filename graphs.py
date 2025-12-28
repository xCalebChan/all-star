import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import os
import re
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier

# ==========================================
# CONFIGURATION
# ==========================================
DATA_FOLDER = 'data'      
ALL_STAR_VOTES_FOLDER = 'all_star_votes'
OUTPUT_FOLDER = 'graphs'  
SOCIAL_FILE = 'nba_social.csv'

# ==========================================
# HELPER FUNCTIONS
# ==========================================
def normalize_name(name):
    """Standardizes names (e.g., 'Luka Dončić' -> 'luka doncic')"""
    if pd.isna(name): return ""
    clean = str(name)
    clean = re.sub(r'\[.*?\]', '', clean) # Remove wiki footnotes [INJ]
    clean = clean.replace('Jr.', '').replace('Sr.', '').replace('III', '').replace('II', '')
    clean = clean.replace('.', '').replace('-', ' ').lower().strip()
    return clean

def parse_followers(value):
    """Converts '10.8M' string to float 10800000"""
    if pd.isna(value): return 0
    if isinstance(value, (int, float)): return value
    
    val = str(value).upper().replace(',', '')
    multiplier = 1
    if 'M' in val:
        multiplier = 1_000_000
        val = val.replace('M', '')
    elif 'K' in val:
        multiplier = 1_000
        val = val.replace('K', '')
    
    try:
        return float(val) * multiplier
    except:
        return 0

# ==========================================
# GRAPH GENERATION LOGIC
# ==========================================
def generate_graphs_for_year(year, df, output_dir):
    """
    Generates all analysis graphs for a single season.
    """
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    print(f"  > Generating graphs for {year} in {output_dir}...")

    # 1. Identify Features (Z-Scores + Social + Win%)
    z_cols = [c for c in df.columns if c.startswith('Z_')]
    features = z_cols + ['Followers', 'W_PCT']
    # Filter to ensure columns exist
    features = [c for c in features if c in df.columns]

    # --- PART A: All-Star Classification (Binary) ---
    # What separates an All-Star from a regular player?
    if 'isAllStar' in df.columns and df['isAllStar'].sum() > 0:
        X = df[features].fillna(0)
        y = df['isAllStar']
        
        # 1. Feature Importance
        rf = RandomForestClassifier(n_estimators=100, random_state=42)
        rf.fit(X, y)
        
        importances = pd.DataFrame({
            'Feature': features,
            'Importance': rf.feature_importances_
        }).sort_values(by='Importance', ascending=False)
        
        plt.figure(figsize=(10, 8))
        sns.barplot(x='Importance', y='Feature', data=importances.head(15), palette='viridis')
        plt.title(f'{year} All-Star Predictors (Feature Importance)')
        plt.tight_layout()
        plt.savefig(os.path.join(output_dir, f'{year}_importance_allstar_binary.png'))
        plt.close()

        # 2. Box Plots (Top 5 Features)
        top_features = importances['Feature'].head(5).tolist()
        for feat in top_features:
            plt.figure(figsize=(6, 5))
            sns.boxplot(x='isAllStar', y=feat, data=df, palette='coolwarm')
            plt.title(f'{feat} Gap: All-Star vs Rest ({year})')
            plt.xticks([0, 1], ['No', 'Yes'])
            plt.tight_layout()
            plt.savefig(os.path.join(output_dir, f'{year}_boxplot_{feat}.png'))
            plt.close()

    # --- PART B: Voting Breakdown (Linear Regression) ---
    # Analyze Fan vs Player vs Media voting drivers (Linear)
    vote_types = ['Fan Votes', 'Player Votes', 'Media Votes']
    
    for vote_col in vote_types:
        if vote_col in df.columns and df[vote_col].sum() > 0:
            
            # 1. Scatter Plot
            # For Fan votes, we look at Followers. For others, we look at Performance (Z_PTS).
            x_metric = 'Followers' if vote_col == 'Fan Votes' else 'Z_PTS'
            if x_metric not in df.columns and 'PTS' in df.columns: x_metric = 'PTS'
            
            plt.figure(figsize=(10, 6))
            sns.scatterplot(x=x_metric, y=vote_col, hue='isAllStar', style='isStarter', 
                            data=df, palette='deep', alpha=0.8)
            
            if vote_col == 'Fan Votes':
                plt.xscale('log')
                plt.yscale('log')
            
            plt.title(f'{x_metric} vs {vote_col} ({year})')
            plt.tight_layout()
            plt.savefig(os.path.join(output_dir, f'{year}_scatter_{vote_col.replace(" ", "_")}.png'))
            plt.close()
            
            # 2. What drives this specific vote? (Regression Importance)
            # Only run if we have enough non-zero data
            if len(df[df[vote_col] > 0]) > 20:
                target_y = df[vote_col]
                # Log transform votes for regression stability if highly skewed
                if vote_col == 'Fan Votes':
                    target_y = np.log1p(target_y)
                    
                rf_reg = RandomForestRegressor(n_estimators=100, random_state=42)
                rf_reg.fit(df[features].fillna(0), target_y)
                
                reg_importances = pd.DataFrame({
                    'Feature': features,
                    'Importance': rf_reg.feature_importances_
                }).sort_values(by='Importance', ascending=False)
                
                plt.figure(figsize=(10, 8))
                sns.barplot(x='Importance', y='Feature', data=reg_importances.head(10), palette='magma')
                plt.title(f'What Drives {vote_col}? ({year})')
                plt.tight_layout()
                plt.savefig(os.path.join(output_dir, f'{year}_importance_{vote_col.replace(" ", "_")}.png'))
                plt.close()

# ==========================================
# MAIN LOOP
# ==========================================
if __name__ == "__main__":
    if not os.path.exists(OUTPUT_FOLDER):
        os.makedirs(OUTPUT_FOLDER)

    # 1. Load Social Data
    if os.path.exists(SOCIAL_FILE):
        social_df = pd.read_csv(SOCIAL_FILE)
        social_df['clean_follow'] = social_df['Followers'].apply(parse_followers)
        social_df['merge_id'] = social_df['Player'].apply(normalize_name)
        social_map = social_df.set_index('merge_id')['clean_follow'].to_dict()
    else:
        print(f"Warning: {SOCIAL_FILE} not found. Social features will be 0.")
        social_map = {}

    # 2. Iterate Files
    files = [f for f in os.listdir(DATA_FOLDER) if f.endswith('.csv')]
    
    for filename in files:
        if filename.startswith('pre_allstar_stats_'):
            try:
                # Parse Year: pre_allstar_stats_2023-24.csv -> 2024
                season_part = filename.replace('pre_allstar_stats_', '').replace('.csv', '')
                if '-' in season_part:
                    year_end = int(season_part.split('-')[0]) + 1
                else:
                    # Skip files without clear year
                    continue 

                # Define matching votes file
                votes_file = f"nba_all_star_votes_{year_end}.csv"
                votes_path = os.path.join(ALL_STAR_VOTES_FOLDER, votes_file)
                stats_path = os.path.join(DATA_FOLDER, filename)

                if not os.path.exists(votes_path):
                    print(f"Skipping {year_end}: Votes file not found.")
                    continue

                print(f"\nProcessing {year_end} Season...")

                # 3. Merge Data
                df_stats = pd.read_csv(stats_path)
                df_votes = pd.read_csv(votes_path)

                df_stats['merge_id'] = df_stats['PLAYER_NAME'].apply(normalize_name)
                df_votes['merge_id'] = df_votes['Player'].apply(normalize_name)

                # Merge columns: Fan, Player, Media votes + Labels
                vote_cols = ['merge_id', 'Fan Votes', 'isAllStar', 'isStarter']
                if 'Player Votes' in df_votes.columns: vote_cols.append('Player Votes')
                if 'Media Votes' in df_votes.columns: vote_cols.append('Media Votes')

                df = pd.merge(df_stats, df_votes[vote_cols], on='merge_id', how='left')
                df['Followers'] = df['merge_id'].map(social_map).fillna(0)

                # Fill NAs
                for c in ['Fan Votes', 'Player Votes', 'Media Votes']:
                    if c in df.columns: df[c] = df[c].fillna(0)
                df['isAllStar'] = df['isAllStar'].fillna(False).astype(int)
                df['isStarter'] = df['isStarter'].fillna(False).astype(int)

                # 4. Calculate Z-Scores (if missing in CSV)
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                exclude = ['PLAYER_ID', 'TEAM_ID', 'AGE', 'GP', 'Followers'] + vote_cols
                stats_to_z = [c for c in numeric_cols if c not in exclude and 'RANK' not in c and not c.startswith('Z_')]

                for col in stats_to_z:
                    if df[col].std() != 0:
                        df[f'Z_{col}'] = (df[col] - df[col].mean()) / df[col].std()

                # 5. Generate Graphs
                # This creates graphs/2024/, graphs/2023/, etc.
                generate_graphs_for_year(year_end, df, os.path.join(OUTPUT_FOLDER, str(year_end)))

            except Exception as e:
                print(f"Error processing {filename}: {e}")

    print("\nJob Complete!")