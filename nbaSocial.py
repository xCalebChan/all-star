import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

def scrape_nba_social_media():
    url = "https://www.popularbasketballers.com/index.php"
    print(f"Connecting to: {url}")

    # 1. Setup Headless Chrome Browser
    # This allows the script to run without opening a visible window
    chrome_options = Options()
    chrome_options.add_argument("--headless") 
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--window-size=1920,1080")
    
    # Initialize Driver
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    
    try:
        driver.get(url)
        
        # 2. Wait for the table to load
        # We wait a few seconds to let the JavaScript 'paint' the table
        print("Waiting for data to load...")
        time.sleep(5) 
        
        # 3. Locate the Table Rows
        # Based on the site structure, we look for the main table rows
        # The table usually has a specific class or just standard tr tags inside tbody
        rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")
        
        if not rows:
            print("No rows found. The site structure might have changed.")
            return

        print(f"Found {len(rows)} players. Extracting data...")
        
        social_data = []

        for row in rows:
            cols = row.find_elements(By.TAG_NAME, "td")
            
            # Ensure we have enough columns (Rank, Player, Team, Followers, Position, Country)
            if len(cols) < 6:
                continue
                
            # Extract specific columns based on the visual table order:
            # 0: Rank, 1: Player, 2: Team, 3: Followers, 4: Position, 5: Country
            
            # The player name sometimes includes the team or extra whitespace, so we clean it
            player_name = cols[1].text.split('\n')[0].strip() 
            
            followers = cols[3].text.strip()
            country = cols[5].text.strip()
            
            social_data.append({
                'Player': player_name,
                'Country': country,
                'Followers': followers
            })

        # 4. Save to CSV
        if social_data:
            df = pd.DataFrame(social_data)
            csv_filename = 'nba_social.csv'
            df.to_csv(csv_filename, index=False, encoding='utf-8')
            print(f"Success! Scraped {len(df)} rows.")
            print(f"Saved to {csv_filename}")
            print(df.head())
        else:
            print("Table was empty after loading.")

    except Exception as e:
        print(f"An error occurred: {e}")
        
    finally:
        driver.quit()

if __name__ == "__main__":
    scrape_nba_social_media()