import cloudscraper
import json
import random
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
            
            # Estimate / Price
            price_node = item.select_one('.autoqa-itemcard-adjudicated-amount .text-md-subtitle-2')
            price = price_node.get_text(strip=True) if price_node else "N/A"
            
            # Sale Type (Live, Catalogue, Chrono)
            # Look for badge text in .text-h6 or .online--text
            sale_type = "N/A"
            badge_node = item.select_one('.text-h6.font-weight-bold')
            if badge_node:
                text = badge_node.get_text(strip=True)
                if "Live" in text:
                    sale_type = "Live"
                elif "Catalogue" in text:
                    sale_type = "Catalogue"
                elif "Chrono" in text:
                    sale_type = "Chrono"
            
            # Fallback check for chrono icon if text is missing but color/class is present
            if sale_type == "N/A":
                if item.select_one('.mdi-timer-sand'):
                    sale_type = "Chrono"
                elif item.select_one('.online--text') and "Live" in item.get_text(): # Very broad fallback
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
            
            lots.append({
                "title": title,
                "price": price,
                "sale_type": sale_type,
                "image_url": img_url,
                "date": date,
                "seller": seller,
                "lot_url": lot_url
            })
        except Exception as e:
            print(f"Error extracting an item: {e}")
            
    return lots

def scrape_interencheres(search_query="car"):
    base_url = "https://www.interencheres.com/"
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:148.0) Gecko/20100101 Firefox/148.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "same-origin",
        "Sec-Fetch-Site": "same-origin",
        "Priority": "u=2",
        "Cache-Control": "max-age=0",
        "Te": "trailers"
    }
    
    scraper = cloudscraper.create_scraper(
        browser={
            'browser': 'firefox',
            'platform': 'windows',
            'mobile': False
        }
    )
    
    print(f"Step 1: Obtaining initial cookies from: {base_url}")
    scraper.get(base_url, headers=headers)
    
    import time
    time.sleep(1)
    
    page = 1
    all_lots = []
    max_retries = 2
    
    while True:
        retries = 0
        while retries <= max_retries:
            search_url = f"https://www.interencheres.com/recherche/lots?search={search_query}&page={page}"
            print(f"\nStep 2: Making search request (Page {page}, Attempt {retries + 1}): {search_url}")
            
            # Update referer for each page
            headers["Referer"] = base_url if page == 1 else f"https://www.interencheres.com/recherche/lots?search={search_query}&page={page-1}"
            
            try:
                search_resp = scraper.get(search_url, headers=headers)
                print(f"Search Status Code: {search_resp.status_code}")
                
                if search_resp.status_code == 200:
                    # Extract data
                    page_lots = extract_lots(search_resp.text)
                    
                    if not page_lots:
                        if page == 1 or retries < max_retries:
                            print(f"No lots found on page {page}. Retrying with cookie clear and delay...")
                            wait_time = random.uniform(5.0, 10.0)
                            print(f"Waiting {wait_time:.2f} seconds...")
                            time.sleep(wait_time)
                            
                            # Clear cookies and re-initialize
                            scraper.cookies.clear()
                            scraper.get(base_url, headers=headers)
                            time.sleep(1)
                            
                            retries += 1
                            continue
                        else:
                            print(f"No lots found on page {page} after {max_retries} retries. Finishing.")
                            break
                    else:
                        # Found lots, proceed
                        all_lots.extend(page_lots)
                        
                        # Real-time saving
                        with open("lots.json", "w", encoding="utf-8") as f:
                            json.dump(all_lots, f, indent=4, ensure_ascii=False)
                        print(f"Page {page} processed. Total lots: {len(all_lots)}. Saved to lots.json.")
                        
                        # Rate limiting / Be nice
                        time.sleep(random.uniform(1.0, 2.0))
                        page += 1
                        break # Break inner retry loop to move to next page
                
                elif search_resp.status_code == 416: # Range Not Satisfiable - usually means no more pages
                    print(f"Reached end of results at page {page}.")
                    break
                else:
                    print(f"Unexpected status code {search_resp.status_code} on page {page}.")
                    break
            except Exception as e:
                print(f"Error during request: {e}")
                break
        
        # Determine if we should exit the outer while loop
        # We exit if the inner loop didn't increment 'page' or if we broke out of it intentionally
        if search_resp.status_code != 200 or not page_lots:
            break

    # Extract and save cookies
    cookie_dict = scraper.cookies.get_dict()
    with open("cookies.json", "w", encoding="utf-8") as f:
        json.dump(cookie_dict, f, indent=4)
    print("Cookies saved to cookies.json.")


if __name__ == "__main__":
    import sys
    query = sys.argv[1] if len(sys.argv) > 1 else "car"
    scrape_interencheres(query)
