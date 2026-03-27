import cloudscraper
import json
import random
import datetime
import os
import time
from bs4 import BeautifulSoup

def extract_lots(html_content):
    soup = BeautifulSoup(html_content, 'html.parser')
    lots = []
    
    # Each lot is contained in a div with autoqa-sale-details-item class
    lot_items = soup.select('.autoqa-sale-details-item')
    print(f"Found {len(lot_items)} lot items in HTML.")
    
    for item in lot_items:
        try:
            # Title
            title_node = item.select_one('.autoqa-itemcard-title')
            title = title_node.get_text(strip=True) if title_node else "N/A"
            
            # Estimate / Price / Current Bid
            price_node = item.select_one('.autoqa-itemcard-adjudicated-amount .text-md-subtitle-2')
            if not price_node:
                price_node = item.select_one('.autoqa-itemcard-adjudicated-amount')
            
            price = price_node.get_text(strip=True) if price_node else "N/A"
            
            # Sale Type (Live, Catalogue, Chrono)
            sale_type = "N/A"
            status = "Auction continue" # Replaced "Open"
            
            badge_node = item.select_one('.text-h6.font-weight-bold')
            if badge_node:
                text = badge_node.get_text(strip=True)
                if "Live" in text:
                    sale_type = "Live"
                elif "Catalogue" in text:
                    sale_type = "Catalogue"
                elif "Chrono" in text:
                    sale_type = "Chrono"
                
                if "Adjugé" in text or "Vendu" in text:
                    status = "Auction completed" # Replaced "Finished"
            
            # Fallback check for status in price area
            if price != "N/A" and ("Adjugé" in price or "Vendu" in price):
                status = "Auction completed"

            # Fallback check for chrono icon if text is missing
            if sale_type == "N/A":
                if item.select_one('.mdi-timer-sand'):
                    sale_type = "Chrono"
                elif item.select_one('.online--text') and "Live" in item.get_text():
                    sale_type = "Live"

            # Image URL
            img_node = item.select_one('img')
            img_url = img_node.get('src') if img_node else "N/A"
            if img_url and img_url.startswith('//'):
                img_url = 'https:' + img_url
            
            # Date
            date_node = item.select_one('.bottom span')
            date = date_node.get_text(strip=True) if date_node else "N/A"
            
            # Seller
            seller_node = item.select_one('.organization-name span:last-child')
            seller = seller_node.get_text(strip=True) if seller_node else "N/A"
            
            # Lot URL
            link_node = item.select_one('a')
            lot_url = "https://www.interencheres.com" + link_node.get('href') if link_node else "N/A"
            
            # Filter criteria: Only Live
            if sale_type == "Live":
                lots.append({
                    "title": title,
                    "price": price,
                    "sale_type": sale_type,
                    "status": status,
                    "image_url": img_url,
                    "date": date,
                    "seller": seller,
                    "lot_url": lot_url
                })
        except Exception as e:
            print(f"Error extracting an item: {e}")
            
    return lots

def get_new_scraper():
    return cloudscraper.create_scraper(
        browser={
            'browser': 'firefox',
            'platform': 'windows',
            'mobile': False
        }
    )

def load_existing_data(file_path):
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                updated_db = {}
                for item in data:
                    if 'lot_url' in item:
                        # Upgrade old status labels
                        if item.get('status') == "Open": item['status'] = "Auction continue"
                        elif item.get('status') == "Finished": item['status'] = "Auction completed"
                        
                        if item.get('sale_type') == 'Live':
                            updated_db[item['lot_url']] = item
                return updated_db
        except Exception as e:
            print(f"Error loading {file_path}: {e}")
    return {}

def save_data(file_path, lots_dict):
    try:
        data = list(lots_dict.values())
        data.sort(key=lambda x: x.get('last_updated', ''), reverse=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving {file_path}: {e}")

def scrape_interencheres(search_query="car"):
    base_url = "https://www.interencheres.com/"
    file_path = "lots.json"
    
    headers = {
        "User-Agent": "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Priority": "u=0, i",
        "Connection": "keep-alive"
    }

    print(f"Initializing scraper for query: {search_query}")
    scraper = get_new_scraper()
    
    while True:
        print(f"\n--- Starting new scraping cycle: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ---")
        
        # Load fresh DB every cycle start
        current_db = load_existing_data(file_path)
        print(f"Loaded {len(current_db)} existing live lots.")
        
        seen_urls = set()
        page = 1
        max_pages = 100 # Increased page limit
        max_retries = 2
        
        while page <= max_pages:
            retries = 0
            success = False
            while retries <= max_retries:
                search_url = f"https://www.interencheres.com/recherche/lots?search={search_query}&page={page}"
                print(f"Scoping Page {page} (Attempt {retries + 1}): {search_url}")
                
                headers["Referer"] = base_url if page == 1 else f"https://www.interencheres.com/recherche/lots?search={search_query}&page={page-1}"
                
                try:
                    search_resp = scraper.get(search_url, headers=headers, timeout=30)
                    
                    if search_resp.status_code == 200:
                        page_lots = extract_lots(search_resp.text)
                        
                        if not page_lots:
                            print(f"No lots found on page {page}. Ending crawl for this cycle.")
                            page = max_pages + 1 # Break outer loop
                            success = True
                            break
                        
                        timestamp = datetime.datetime.now().isoformat()
                        for lot in page_lots:
                            url = lot['lot_url']
                            seen_urls.add(url)
                            lot['last_updated'] = timestamp
                            
                            if url in current_db:
                                # Update existing record with new info (keep historical last_price if needed, but we update to latest)
                                current_db[url].update(lot)
                            else:
                                # New lot
                                current_db[url] = lot
                        
                        # Partial save
                        save_data(file_path, current_db)
                        print(f"Page {page} handled. Current DB size: {len(current_db)}")
                        
                        page += 1
                        success = True
                        time.sleep(random.uniform(2, 5))
                        break
                    
                    elif search_resp.status_code == 403:
                        print("Access Forbidden (403) - Captcha/Challenge detected.")
                        print("Deleting cookies and taking a new scraper instance...")
                        scraper.cookies.clear()
                        scraper = get_new_scraper()
                        time.sleep(10)
                        retries += 1
                    elif search_resp.status_code == 416:
                        print("End of pages reached (416).")
                        page = max_pages + 1
                        success = True
                        break
                    else:
                        print(f"Unexpected status: {search_resp.status_code}. Retrying...")
                        retries += 1
                        time.sleep(5)
                        
                except Exception as e:
                    print(f"Network error: {e}")
                    retries += 1
                    time.sleep(5)
            
            if not success:
                print(f"Failed to fetch page {page} after retries. Moving to cycle cleanup.")
                break

        # After finishing the crawl, check for removed products
        print("\nPost-crawl status update...")
        timestamp = datetime.datetime.now().isoformat()
        completion_count = 0
        for url, lot in current_db.items():
            # If it was "Auction continue" but not seen in this crawl, mark as completed
            if lot.get('status') == "Auction continue" and url not in seen_urls:
                lot['status'] = "Auction completed"
                lot['last_updated'] = timestamp
                completion_count += 1
        
        if completion_count > 0:
            print(f"Marked {completion_count} lots as 'Auction completed' because they were removed from the site.")
            save_data(file_path, current_db)
        
        print(f"Cycle finished. Total lots in DB: {len(current_db)}")
        
        # Wait before next cycle
        wait_time = 60 # 1 minutes
        print(f"Waiting {wait_time} seconds before next cycle. Press Ctrl+C to stop manually.")
        time.sleep(wait_time)

if __name__ == "__main__":
    import sys
    query = sys.argv[1] if len(sys.argv) > 1 else "car"
    try:
        scrape_interencheres(query)
    except KeyboardInterrupt:
        print("\nBot stopped manually.")
