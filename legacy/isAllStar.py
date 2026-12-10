import pandas as pd
import requests
import os
import time
import random
from bs4 import BeautifulSoup
from unidecode import unidecode

# ==========================================
# CONFIGURATION
# ==========================================
# Path to the folder containing your CSVs
DATA_FOLDER = 'all_star_votes' 
# naming convention: nba_all_star_votes_{YEAR}.csv

# Years to process (adjust as needed)
START_YEAR = 2000
END_YEAR = 2025

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# ==========================================
# HELPER FUNCTIONS
# ==========================================

def normalize_name(name):
    """
    Standardizes names to ensure CSV matches Wikipedia.
    Ex: "Luka Dončić" -> "luka doncic"
    """
    if pd.isna(name): return ""
    # Remove accents/special chars
    clean = unidecode(str(name))
    # Remove footnotes often found in Wiki text (e.g. "LeBron James[a]")
    if '[' in clean:
        clean = clean.split('[')[0]
    
    # Remove common suffixes
    clean = clean.replace('Jr.', '').replace('Sr.', '').replace('III', '').replace('II', '')
    
    # Lowercase and strip punctuation
    clean = clean.replace('.', '').replace('-', ' ').lower().strip()
    return clean

def get_wiki_roster(year):
    """
    Scrapes Wikipedia to get a dictionary of { 'normalized_name': 'Starter'/'Reserve' }
    """
    url = f"https://en.wikipedia.org/wiki/{year}_NBA_All-Star_Game"
    print(f"   > Scraping Wiki: {url}")
    
    try:
        response = requests.get(url, headers=HEADERS)
        soup = BeautifulSoup(response.content, 'html.parser')

        for sup in soup.find_all("sup"):
            sup.decompose()
        
        roster_map = {}
        
        # Wikipedia stores rosters in tables with class="wikitable"
        # We scan all tables for "Starters" and "Reserves" headers
        tables = soup.find_all('table', class_='wikitable')
        
        for table in tables:
            rows = table.find_all('tr')
            current_role = None # Will flip between 'Starter' and 'Reserve'
            
            for row in rows:
                # 1. Check for Section Headers (Starters / Reserves)
                header = row.find('th')
                if header:
                    text = header.get_text(strip=True).lower()
                    if 'starters' in text:
                        current_role = 'Starter'
                        continue
                    elif 'reserves' in text:
                        current_role = 'Reserve'
                        continue
                
                # 2. Extract Player Name
                # Players are usually in the 2nd cell (index 1), sometimes 1st depending on layout
                cells = row.find_all('td')
                if not cells: 
                    continue
                
                # Heuristic: Find the cell with the player link or bold text
                # Standard Wiki Roster: Pos | Player | Team
                player_name = ""
                
                # Try to find the cell with a hyperlink (<a> tag) as that's usually the player
                for cell in cells:
                    if cell.find('a'):
                        # Check if it looks like a player name (not a team city)
                        # This is tricky, but usually Player is the first link in the row
                        potential_name = cell.get_text(strip=True)
                        # specific cleanup for Wiki artifacts
                        if len(potential_name) > 3: # Ignore "G", "F", etc.
                            player_name = potential_name
                            break
                
                if not player_name and len(cells) > 1:
                     # Fallback: assume column 1
                     player_name = cells[1].get_text(strip=True)

                if player_name and current_role:
                    norm_name = normalize_name(player_name)
                    # Don't overwrite if already exists (Starters take priority)
                    if norm_name not in roster_map:
                        roster_map[norm_name] = current_role
                        
        return roster_map

    except Exception as e:
        print(f"   ! Error scraping Wiki for {year}: {e}")
        return {}

# ==========================================
# MAIN LOOP
# ==========================================

for year in range(START_YEAR, END_YEAR + 1):
    file_path = os.path.join(DATA_FOLDER, f"nba_all_star_votes_{year}.csv")
    
    if not os.path.exists(file_path):
        print(f"[{year}] Skipped (File not found: {file_path})")
        continue
        
    print(f"[{year}] Processing...")
    
    # 1. Load CSV
    df = pd.read_csv(file_path)
    
    # 2. Get Ground Truth from Wiki
    wiki_roster = get_wiki_roster(year)
    
    if not wiki_roster:
        print(f"   ! Warning: No roster found on Wikipedia for {year}. Skipping update.")
        continue
        
    # 3. Create Update Logic
    def check_status(row_player_name):
        norm_name = normalize_name(row_player_name)
        role = wiki_roster.get(norm_name, None)
        return role

    # Apply mapping
    # We use a temp series to avoid calling the function twice
    roles = df['Player'].apply(check_status)
    
    df['isStarter'] = roles == 'Starter'
    df['isAllStar'] = roles.notna() # True if they were found in the map (Starter or Reserve)
    
    # 4. Save (Overwrite or New File)
    # output_path = os.path.join(DATA_FOLDER, f"nba_all_star_votes_{year}_updated.csv") 
    output_path = file_path # Overwrite existing
    
    df.to_csv(output_path, index=False)
    
    count_starters = df['isStarter'].sum()
    count_all = df['isAllStar'].sum()
    
    print(f"   > Success. Identified {count_all} All-Stars ({count_starters} Starters).")
    print(f"   > Saved to {output_path}")
    
    # Sleep to be polite to Wikipedia
    time.sleep(1)

print("\nDone!")