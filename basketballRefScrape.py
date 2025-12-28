import cloudscraper
import pandas as pd
from bs4 import BeautifulSoup
import time
import os
import random

def scrape_nba_all_star_voting_to_csv(year):
    """
    Scrapes NBA All-Star voting data and saves it to a CSV file.
    """
    url = f"https://www.basketball-reference.com/allstar/NBA_{year}_voting.html"
    print(f"Accessing: {url}")
    
    # Use cloudscraper to handle anti-bot checks
    scraper = cloudscraper.create_scraper() 
    
    try:
        response = scraper.get(url)
        if response.status_code != 200:
            print(f"Failed to retrieve page. Status code: {response.status_code}")
            return
    except Exception as e:
        print(f"Error: {e}")
        return

    soup = BeautifulSoup(response.content, 'html.parser')
    
    # --- 1. Identify Starters ---
    starter_names = set()
    starters_div = soup.select_one('#div_all-star-starters')
    
    if starters_div:
        # Grab all player links inside the starters section
        for link in starters_div.select('a[href*="/players/"]'):
            starter_names.add(link.text.strip())
            
    # --- 2. Extract Voting Data ---
    voting_data = []
    
    # Select rows from both East and West results tables
    voting_rows = soup.select('#div_voting-results-E tr, #div_voting-results-W tr')
    
    for row in voting_rows:
        player_link = row.select_one('a[href*="/players/"]')
        if not player_link:
            continue
            
        player_name = player_link.text.strip()
        cells = row.find_all('td')
        
        if not cells:
            continue
            
        try:
            # The vote count is usually in the last column
            vote_text = cells[-1].text.strip().replace(',', '')
            votes = int(vote_text)
        except ValueError:
            continue
            
        voting_data.append({
            'Year': year,
            'Player': player_name,
            'Votes': votes,
            'Starter': player_name in starter_names
        })

    # --- 3. Save to CSV ---
    df = pd.DataFrame(voting_data)
    
    if not df.empty:
        # Sort by votes high-to-low
        df = df.sort_values(by='Votes', ascending=False)
        
        # Define filename
        csv_filename = f'nba_all_star_votes_{year}.csv'
        
        # Save to CSV (index=False prevents saving the row numbers 0, 1, 2...)
        csv_filename = os.path.join('all_star_votes', csv_filename)
        df.to_csv(csv_filename, index=False)
        
        print(f"Success! Saved {len(df)} rows to '{csv_filename}'.")
        print(df.head()) # Preview the first few rows
    else:
        print("No data found to save.")

def scrape_detailed_voting_2017_on(year):
    """
    Scrapes detailed NBA All-Star voting data (Fan, Media, Player votes) 
    for years 2017 onwards. Aggregates Frontcourt/Backcourt and East/West 
    into a single CSV.
    """
    print(f"--- Starting Scrape for {year} ---")
    
    # Define the 4 combinations to fetch
    conferences = ['eastern', 'western']
    positions = ['frontcourt', 'backcourt']
    
    # List to hold all collected rows
    all_data = []
    
    scraper = cloudscraper.create_scraper()
    
    for conference in conferences:
        for position in positions:
            # Construct the URL pattern specifically for 2017+ detailed pages
            # Example: .../allstar/NBA_2018_voting-frontcourt-western-conference.html
            base_url = "https://www.basketball-reference.com/allstar"
            url = f"{base_url}/NBA_{year}_voting-{position}-{conference}-conference.html"
            
            print(f"Fetching {conference.title()} {position.title()}...")
            
            try:
                # Add a random delay to be polite and avoid blocks
                time.sleep(random.uniform(2, 4))
                
                response = scraper.get(url)
                if response.status_code != 200:
                    print(f"  [!] Failed to load page (Status: {response.status_code})")
                    continue
                
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Find the stats table (class is usually 'stats_table')
                table = soup.find('table', {'class': 'stats_table'})
                
                if not table:
                    print("  [!] Table not found on page.")
                    continue
                
                # Parse the table rows
                rows = table.find('tbody').find_all('tr')
                
                for row in rows:
                    # Skip header rows that might appear in the middle of data
                    if 'thead' in row.get('class', []):
                        continue
                        
                    # Helper to get text by data-stat attribute
                    def get_val(stat_name, parser=str, default=0):
                        cell = row.find(['td', 'th'], {'data-stat': stat_name})
                        if not cell:
                            return default
                        text = cell.text.strip().replace(',', '')
                        return parser(text) if text else default

                    player_name = get_val('player_name')
                    if not player_name: 
                        continue

                    # Collect all detailed metrics
                    row_data = {
                        'Year': year,
                        'Conference': conference.title(),
                        'Position': position.title(),
                        'Player': player_name,
                        'Fan Votes': get_val('fan_votes', int),
                        'Fan Rank': get_val('fan_rank', int),
                        'Player Votes': get_val('player_votes', int),
                        'Player Rank': get_val('player_rank', int),
                        'Media Votes': get_val('media_votes', int),
                        'Media Rank': get_val('media_rank', int),
                        'Weighted Score': get_val('score', float)
                    }
                    
                    all_data.append(row_data)

            except Exception as e:
                print(f"  [!] Error processing {url}: {e}")

    # --- Save to CSV ---
    if all_data:
        df = pd.DataFrame(all_data)
        
        # Sort nicely: by Conference -> Position -> Weighted Score (Ascending is best)
        # Note: In 2017+ system, lower 'Weighted Score' is better.
        df = df.sort_values(by=['Conference', 'Position', 'Weighted Score'], ascending=[True, True, True])
        
        csv_filename = f'nba_all_star_votes_{year}.csv'
        csv_filename = os.path.join('all_star_votes', csv_filename)
        df.to_csv(csv_filename, index=False)
        
        print(f"\nSuccess! Collected {len(df)} players.")
        print(f"Saved to: {csv_filename}")
        print(df.head()) # Preview
    else:
        print("\nNo data collected.")

if __name__ == "__main__":
    START_YEAR = 2000
    END_YEAR = 2025
    print(f"Starting scraping job: {START_YEAR} to {END_YEAR}\n")
    
    for year in range(START_YEAR, END_YEAR + 1):
        # Rate Limiting: Sleep between years to be polite
        if year > START_YEAR:
            wait_time = random.uniform(3, 6)
            print(f"Waiting {wait_time:.1f}s...")
            time.sleep(wait_time)
        
        # Logic Switch
        if year <= 2016:
            scrape_nba_all_star_voting_to_csv(year)
        else:
            scrape_detailed_voting_2017_on(year)
            
    print("\n--- All Done! Check the 'all_star_votes' folder. ---")