# Interencheres Lot Scraper

A Python-based web scraper for Interencheres lot listings. It extracts lot details including title, price, image URL, date, seller, and sale type (Live, Catalogue, Chrono) while implementing anti-bot measures.

## Features

- **Infinite Execution**: The bot runs in a continuous loop until manually stopped.
- **Auction Status Tracking**: 
  - **"Auction continue"**: For currently active lots.
  - **"Auction completed"**: Automatically re-labels lots that are finished or no longer present on the website.
- **Cloudflare & Captcha Bypass**: 
  - Uses `cloudscraper` to handle protected pages.
  - Automatic session reset (clears cookies and re-initializes scraper) upon 403 Forbidden errors (captchas).
- **Removed Product Recording**: If a previously tracked lot is removed from the search results, it is marked as completed rather than being deleted, preserving its last known price and info.
- **Multi-Page Scraping**: Automatically iterates through up to 100 pages of search results per cycle.
- **Real-Time Saving**: Results are saved to `lots.json` incrementally after each page is processed.
- **Cycle Wait Time**: Currently configured to wait 60 seconds between full scraping cycles.

## Installation

Ensure you have Python 3.7+ installed. Clone the repository and install the dependencies:

```bash
pip install -r requirements.txt
```

*Note: Depends on `cloudscraper` and `beautifulsoup4`.*

## Usage

### Run Default Search
To run the scraper with the default search term "car":
```bash
python run_scraper.py
```

### Run Custom Search
To search for a specific item (e.g., "iphone"):
```bash
python scraper.py "iphone"
```

### Stopping the Bot
The bot will run indefinitely. To stop it, press **Ctrl+C** in the terminal.

## Output

The scraper generates:
- `lots.json`: A structured JSON file containing all extracted lot details with updated statuses and timestamps.

## License

MIT