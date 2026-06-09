#!/usr/bin/env python3
"""
Task6_WebScraper.py
Interactive Web Scraping CLI Program

"""

import os
import sys
import time
import json
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
import pandas as pd

# Define ANSI codes for console styling
class Style:
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    RESET = '\033[0m'

def print_header(title):
    print(f"\n{Style.BOLD}{Style.BLUE}=== {title} ==={Style.RESET}")

def print_success(msg):
    print(f"{Style.GREEN}✔ {msg}{Style.RESET}")

def print_info(msg):
    print(f"{Style.CYAN}ℹ {msg}{Style.RESET}")

def print_warning(msg):
    print(f"{Style.YELLOW}⚠ {msg}{Style.RESET}")

def print_error(msg):
    print(f"{Style.RED}✘ {msg}{Style.RESET}")


class WebScraper:
    """Core Scraping engine for fetching pages and extracting structured data."""
    
    def __init__(self, user_agent=None):
        self.session = requests.Session()
        # Modern User-Agent to prevent getting blocked by generic request blockers
        self.user_agent = user_agent or (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "WebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        self.session.headers.update({"User-Agent": self.user_agent})

    def fetch_page(self, url, delay=1.0):
        """Fetches page content with polite delay, retry logic, and error handling."""
        if delay > 0:
            time.sleep(delay)
        
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            return response.text
        except requests.exceptions.HTTPError as e:
            raise Exception(f"HTTP error: {e.response.status_code} {e.response.reason}")
        except requests.exceptions.ConnectionError:
            raise Exception("Connection error: Failed to connect to the server. Check your network or the URL.")
        except requests.exceptions.Timeout:
            raise Exception("Timeout error: The server took too long to respond (>10 seconds).")
        except requests.exceptions.RequestException as e:
            raise Exception(f"Network error: {e}")

    def parse_page(self, html):
        """Parses page into BeautifulSoup object with fallback parser."""
        try:
            return BeautifulSoup(html, 'lxml')
        except Exception:
            # Fallback to standard parser if lxml is missing or issues occur
            return BeautifulSoup(html, 'html.parser')

    def scrape_simple(self, soup, selector, attr=None):
        """Extracts data matching a single CSS selector."""
        elements = soup.select(selector)
        results = []
        for el in elements:
            if attr:
                val = el.get(attr)
                results.append(val.strip() if val else "")
            else:
                results.append(el.get_text(strip=True))
        return results

    def scrape_structured(self, soup, container_selector, fields):
        """
        Extracts multi-column data using a parent container CSS selector 
        and relative child CSS selectors. Keeps rows aligned properly.
        
        fields structure:
        [
            {
                'name': 'ColumnName',
                'selector': 'relative_css_selector',
                'attribute': 'href' or None,
                'multiple': True/False,
                'separator': ', '
            }
        ]
        """
        containers = soup.select(container_selector)
        if not containers:
            return []
            
        results = []
        for container in containers:
            row = {}
            for field in fields:
                name = field['name']
                sel = field['selector']
                attr = field.get('attribute')
                is_multiple = field.get('multiple', False)
                sep = field.get('separator', ', ')
                
                # Use parent container itself if selector is empty, '.' or 'self'
                if not sel or sel.strip() in ('.', 'self'):
                    matching_elements = [container]
                else:
                    if is_multiple:
                        matching_elements = container.select(sel)
                    else:
                        el = container.select_one(sel)
                        matching_elements = [el] if el else []
                
                if not matching_elements:
                    row[name] = ""
                else:
                    vals = []
                    for el in matching_elements:
                        if attr:
                            val = el.get(attr)
                            vals.append(val.strip() if val else "")
                        else:
                            vals.append(el.get_text(strip=True))
                    
                    if is_multiple:
                        row[name] = sep.join([v for v in vals if v])
                    else:
                        row[name] = vals[0] if vals else ""
            results.append(row)
        return results

    def get_next_page_url(self, soup, current_url, selector):
        """Finds next page URL by CSS selector and resolves relative links."""
        if not selector:
            return None
        next_el = soup.select_one(selector)
        if next_el:
            href = next_el.get('href')
            if href:
                return urljoin(current_url, href)
        return None


class InteractiveCLI:
    """Manages CLI menus, user configuration, page navigation, and result presentation."""

    def __init__(self):
        self.url = None
        self.mode = 'simple'  # 'simple' or 'structured'
        
        self.simple_selector = None
        self.simple_attr = None
        
        self.container_selector = None
        self.fields = []
        
        self.pagination_type = 'none'  # 'none', 'selector', 'url'
        self.next_page_selector = None
        self.url_pattern = None
        self.page_start = 1
        self.max_pages = 1
        self.delay = 1.0
        
        self.scraped_data = None

    def display_banner(self):
        banner = f"""
{Style.BOLD}{Style.CYAN}┌────────────────────────────────────────────────────────┐
│             INTERACTIVE WEB SCRAPER CLI                │
│       Cognifyz Python Internship - Level 3 Task 6      │
└────────────────────────────────────────────────────────┘{Style.RESET}"""
        print(banner)

    def print_current_config(self):
        print_header("Current Scraping Configuration")
        print()
        if not self.url:
            print("  Target Website: [None - Please select preset or enter URL]")
            return
            
        print(f"  Target Website: {Style.BOLD}{self.url}{Style.RESET}")
        print(f"  Scrape Mode:    {Style.BOLD}{self.mode.capitalize()}{Style.RESET}")
        
        if self.mode == 'simple':
            print(f"  Selector:       {self.simple_selector}")
            print(f"  Attribute:      {self.simple_attr or 'Text'}")
        else:
            print(f"  Container:      {self.container_selector}")
            print("  Fields:")
            for f in self.fields:
                attr_str = f" [Attr: {f['attribute']}]" if f.get('attribute') else " [Text]"
                mult_str = " (Merged Multiple)" if f.get('multiple') else ""
                print(f"    - {f['name']} -> Selector: '{f['selector']}'{attr_str}{mult_str}")
                
        pag_str = "None (Single Page)"
        if self.pagination_type == 'selector':
            pag_str = f"Selector-based (Next Button: '{self.next_page_selector}')"
        elif self.pagination_type == 'url':
            pag_str = f"URL Pattern-based (Pattern: '{self.url_pattern}')"
            
        print(f"  Pagination:     {pag_str} (Max Pages: {self.max_pages})")
        print(f"  Request Delay:  {self.delay}s")
        
        if self.scraped_data is not None:
            print(f"  Status:         {Style.GREEN}Data Available ({len(self.scraped_data)} rows){Style.RESET}")
        else:
            print(f"  Status:         {Style.YELLOW}No Scraped Data Yet{Style.RESET}")

    def select_preset(self):
        print_header("Select a Preset Test Website")
        print("1. Quotes to Scrape (https://quotes.toscrape.com/)")
        print("   - Extracts: Quote Text, Author, Tags")
        print("   - Features: Multi-page selector-based pagination")
        print("2. Hacker News (https://news.ycombinator.com/)")
        print("   - Extracts: Title, Link URL")
        print("   - Features: Basic table row container parsing")
        print("3. Books to Scrape (http://books.toscrape.com/)")
        print("   - Extracts: Book Title, Price, Availability")
        print("   - Features: Multi-page scraping of catalog list")
        print("4. Return to Main Menu")
        
        choice = input(f"\n{Style.BOLD}Select a preset option (1-4): {Style.RESET}").strip()
        
        if choice == '1':
            self.url = "https://quotes.toscrape.com/"
            self.mode = "structured"
            self.container_selector = ".quote"
            self.fields = [
                {"name": "Quote", "selector": "span.text", "attribute": None, "multiple": False},
                {"name": "Author", "selector": "small.author", "attribute": None, "multiple": False},
                {"name": "Tags", "selector": "div.tags a.tag", "attribute": None, "multiple": True, "separator": ", "}
            ]
            self.pagination_type = "selector"
            self.next_page_selector = "li.next > a"
            self.max_pages = 2
            self.delay = 1.0
            self.scraped_data = None
            print_success("Preset loaded: Quotes to Scrape. Max pages set to 2.")
            
        elif choice == '2':
            self.url = "https://news.ycombinator.com/"
            self.mode = "structured"
            self.container_selector = "tr.athing"
            self.fields = [
                {"name": "Title", "selector": "span.titleline > a", "attribute": None, "multiple": False},
                {"name": "Link", "selector": "span.titleline > a", "attribute": "href", "multiple": False}
            ]
            self.pagination_type = "selector"
            self.next_page_selector = "a.morelink"
            self.max_pages = 1
            self.delay = 1.0
            self.scraped_data = None
            print_success("Preset loaded: Hacker News. Max pages set to 1.")
            
        elif choice == '3':
            self.url = "http://books.toscrape.com/"
            self.mode = "structured"
            self.container_selector = "article.product_pod"
            self.fields = [
                {"name": "Title", "selector": "h3 > a", "attribute": "title", "multiple": False},
                {"name": "Price", "selector": "p.price_color", "attribute": None, "multiple": False},
                {"name": "Availability", "selector": "p.instock.availability", "attribute": None, "multiple": False}
            ]
            self.pagination_type = "selector"
            self.next_page_selector = "li.next > a"
            self.max_pages = 2
            self.delay = 1.0
            self.scraped_data = None
            print_success("Preset loaded: Books to Scrape. Max pages set to 2.")
            
        elif choice == '4':
            return
        else:
            print_error("Invalid choice.")

    def configure_custom(self):
        print_header("Configure Custom Web Scraper")
        url = input("Enter target website URL (default: https://quotes.toscrape.com/): ").strip()
        if not url:
            url = "https://quotes.toscrape.com/"
            
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            print_error("Invalid URL format. Make sure to include http:// or https://")
            return
            
        self.url = url
        self.scraped_data = None
        
        print("\nSelect scraping mode:")
        print("1. Simple Mode (Scrape list of a single CSS selector e.g. all headings)")
        print("2. Structured Mode (Scrape multiple aligned columns relative to a container card)")
        
        mode_choice = input("Choice (1-2) [default: 1]: ").strip()
        if not mode_choice:
            mode_choice = '1'
        
        if mode_choice == '1':
            self.mode = 'simple'
            self.simple_selector = input("Enter CSS Selector to scrape [default: h1]: ").strip()
            if not self.simple_selector:
                self.simple_selector = "h1"
                
            attr = input("Extract HTML attribute instead of inner text? (e.g. 'href' or 'src'. Press Enter for Text): ").strip()
            self.simple_attr = attr if attr else None
            print_success(f"Simple Mode configured. Selector: '{self.simple_selector}'")
            
        elif mode_choice == '2':
            self.mode = 'structured'
            container = input("Enter parent container CSS selector [default: .quote]: ").strip()
            if not container:
                container = ".quote"
            self.container_selector = container
            
            self.fields = []
            adding = True
            print_info("Define fields to extract from each parent container:")
            
            default_fields = [
                {"name": "QuoteText", "selector": "span.text", "attribute": None, "multiple": False},
                {"name": "Author", "selector": "small.author", "attribute": None, "multiple": False}
            ]
            
            use_default_fields = input("Use default structured fields (QuoteText -> 'span.text', Author -> 'small.author')? (y/n) [default: y]: ").strip().lower() != 'n'
            if use_default_fields:
                self.fields = default_fields
                adding = False
                print_success("Default structured fields added.")
            
            while adding:
                f_name = input("\nEnter field name (e.g. Title, Price, Link): ").strip()
                if not f_name:
                    print_warning("Field name cannot be empty.")
                    continue
                
                f_sel = input(f"Enter relative CSS selector for '{f_name}' [default: .]: ").strip()
                if not f_sel:
                    f_sel = "."
                    
                f_attr = input(f"Extract HTML attribute? (e.g. 'href', 'src'. Press Enter for inner text): ").strip()
                f_attr = f_attr if f_attr else None
                
                f_mult = input(f"Extract multiple matching elements of '{f_name}' and join them? (y/n) [default: n]: ").strip().lower() == 'y'
                f_sep = ", "
                if f_mult:
                    sep_input = input("Enter character delimiter to join elements (default is ', '): ")
                    if sep_input:
                        f_sep = sep_input
                        
                self.fields.append({
                    "name": f_name,
                    "selector": f_sel,
                    "attribute": f_attr,
                    "multiple": f_mult,
                    "separator": f_sep
                })
                
                adding = input("Add another field? (y/n) [default: n]: ").strip().lower() == 'y'
                
            print_success(f"Structured mode configured with {len(self.fields)} fields.")
        else:
            print_error("Invalid choice.")
            return

        # Configure pagination
        print("\nConfigure pagination options:")
        print("1. None (Single page)")
        print("2. Selector-based (Follow a 'Next Page' link CSS Selector)")
        print("3. URL Pattern-based (Iterate page numbers in the URL)")
        
        pag_choice = input("Choice (1-3) [default: 1]: ").strip()
        if not pag_choice:
            pag_choice = '1'
            
        if pag_choice == '1':
            self.pagination_type = 'none'
            self.max_pages = 1
            print_success("Pagination disabled (Single Page).")
        elif pag_choice == '2':
            self.pagination_type = 'selector'
            self.next_page_selector = input("Enter CSS Selector for the Next Page button/link [default: li.next > a]: ").strip()
            if not self.next_page_selector:
                self.next_page_selector = "li.next > a"
            try:
                pages_str = input("Enter maximum page count [default: 1]: ").strip()
                pages = int(pages_str) if pages_str else 1
                self.max_pages = max(1, pages)
            except ValueError:
                self.max_pages = 1
            print_success(f"Selector-based pagination configured. Max pages: {self.max_pages}")
        elif pag_choice == '3':
            self.pagination_type = 'url'
            print_info("Use '{page}' in your URL template where the page number is replaced.")
            print("Example: https://news.ycombinator.com/news?p={page}")
            pattern = input("Enter URL Pattern [default: https://quotes.toscrape.com/page/{page}/]: ").strip()
            if not pattern:
                pattern = "https://quotes.toscrape.com/page/{page}/"
            if '{page}' not in pattern:
                print_error("Pattern must contain the '{page}' placeholder!")
                return
            self.url_pattern = pattern
            try:
                start_str = input("Enter start page number [default: 1]: ").strip()
                self.page_start = int(start_str) if start_str else 1
                pages_str = input("Enter maximum page count [default: 1]: ").strip()
                pages = int(pages_str) if pages_str else 1
                self.max_pages = max(1, pages)
            except ValueError:
                self.page_start = 1
                self.max_pages = 1
            print_success(f"URL pagination configured. Start: {self.page_start}, Max pages: {self.max_pages}")
            
        try:
            delay_input = input("Enter request delay in seconds [default: 1.0]: ").strip()
            self.delay = float(delay_input) if delay_input else 1.0
        except ValueError:
            self.delay = 1.0

    def run_scraper(self):
        if not self.url:
            print_error("No target website configured. Choose a preset or define a custom site.")
            return
            
        if self.mode == 'simple' and not self.simple_selector:
            print_error("CSS Selector is empty. Please configure a valid selector in Option 2.")
            return

        if self.mode == 'structured':
            if not self.container_selector:
                print_error("Container CSS Selector is empty. Please configure a valid selector in Option 2.")
                return
            if not self.fields:
                print_error("No fields defined for structured scraping. Please configure fields in Option 2.")
                return

        print_header("Scraper In Progress")
        
        scraper = WebScraper()
        results = []
        current_url = self.url
        page = 1
        max_p = self.max_pages if self.pagination_type != 'none' else 1
        
        while page <= max_p and current_url:
            # For URL pattern pagination, construct target URL
            if self.pagination_type == 'url':
                try:
                    current_url = self.url_pattern.format(page=self.page_start + page - 1)
                except Exception as e:
                    print_error(f"Failed to compile page URL: {e}")
                    break
                    
            print_info(f"Page {page}/{max_p}: Fetching {current_url}...")
            
            try:
                html = scraper.fetch_page(current_url, delay=self.delay if page > 1 else 0.0)
                soup = scraper.parse_page(html)
            except Exception as e:
                print_error(f"Failed on page {page}: {e}")
                break
                
            # Extract data
            try:
                if self.mode == 'simple':
                    data = scraper.scrape_simple(soup, self.simple_selector, self.simple_attr)
                    page_results = [{"Value": val} for val in data]
                else:
                    page_results = scraper.scrape_structured(soup, self.container_selector, self.fields)
            except Exception as e:
                print_error(f"Data extraction failed (possible invalid CSS selector): {e}")
                break
                
            items_scraped = len(page_results)
            print_success(f"Successfully scraped {items_scraped} items from page {page}.")
            results.extend(page_results)
            
            # Stop if we hit maximum page threshold
            if page >= max_p:
                break
                
            # Look up next page URL if selector pagination
            if self.pagination_type == 'selector':
                if not self.next_page_selector:
                    print_error("Next Page CSS Selector is empty. Ending pagination.")
                    break
                try:
                    next_url = scraper.get_next_page_url(soup, current_url, self.next_page_selector)
                except Exception as e:
                    print_error(f"Failed to find next page url using selector '{self.next_page_selector}': {e}")
                    break
                if not next_url:
                    print_warning("No 'Next Page' link found. Ending pagination traversal.")
                    break
                current_url = next_url
            
            page += 1
            
        if not results:
            print_warning("Scrape completed, but 0 items were matched. Please check your CSS selectors.")
            self.scraped_data = None
        else:
            self.scraped_data = pd.DataFrame(results)
            print_success(f"Scrape execution completed! Extracted {len(self.scraped_data)} total items.")

    def display_results(self):
        if self.scraped_data is None or self.scraped_data.empty:
            print_warning("No scraped data found. Execute a scrape run first.")
            return
            
        print_header("Scraped Results Preview")
        total = len(self.scraped_data)
        preview_limit = 15
        preview_df = self.scraped_data.head(preview_limit)
        
        # Print table
        try:
            # tabulate package was installed in venv, formatting markdown is neatest
            print(preview_df.to_markdown(index=False))
        except Exception:
            # Fallback to standard pandas printer
            print(preview_df.to_string(index=False))
            
        if total > preview_limit:
            print(f"\n{Style.CYAN}... and {total - preview_limit} more items. Choose option 5 to export all.{Style.RESET}")

    def export_results(self):
        if self.scraped_data is None or self.scraped_data.empty:
            print_warning("No data available to export. Run the scraper first.")
            return
            
        print_header("Export Scraped Dataset")
        print("1. Export to CSV file")
        print("2. Export to JSON file")
        print("3. Cancel and return")
        
        choice = input(f"\n{Style.BOLD}Select export format (1-3): {Style.RESET}").strip()
        
        if choice == '1':
            filename = input("Enter output CSV filename (default: 'scraped_data.csv'): ").strip()
            if not filename:
                filename = 'scraped_data.csv'
            if not filename.endswith('.csv'):
                filename += '.csv'
                
            try:
                self.scraped_data.to_csv(filename, index=False, encoding='utf-8')
                print_success(f"Data saved successfully as CSV to: {os.path.abspath(filename)}")
            except Exception as e:
                print_error(f"Failed to export CSV: {e}")
                
        elif choice == '2':
            filename = input("Enter output JSON filename (default: 'scraped_data.json'): ").strip()
            if not filename:
                filename = 'scraped_data.json'
            if not filename.endswith('.json'):
                filename += '.json'
                
            try:
                self.scraped_data.to_json(filename, orient='records', indent=4, force_ascii=False)
                print_success(f"Data saved successfully as JSON to: {os.path.abspath(filename)}")
            except Exception as e:
                print_error(f"Failed to export JSON: {e}")
        elif choice == '3':
            return
        else:
            print_error("Invalid selection.")

    def clear_screen(self):
        os.system('cls' if os.name == 'nt' else 'clear')

    def wait_for_enter(self, msg="Press Enter to return to Main Menu..."):
        input(f"\n{Style.BOLD}{Style.CYAN}{msg}{Style.RESET}")

    def run(self):
        while True:
            self.clear_screen()
            self.display_banner()
            self.print_current_config()
            print_header("Main Menu Options")
            print()
            print("1. Select a Preset Website (Quotes / HackerNews / Books)")
            print("2. Configure Custom Target Website & Selectors")
            print("3. Execute Scraper (Run)")
            print("4. Preview Scraped Data Table")
            print("5. Export Scraped Data to File (CSV / JSON)")
            print("6. Exit Scraper CLI")
            
            choice = input(f"\n{Style.BOLD}Select an action (1-6): {Style.RESET}").strip()
            
            if choice == '1':
                self.select_preset()
                self.wait_for_enter()
            elif choice == '2':
                self.configure_custom()
                self.wait_for_enter()
            elif choice == '3':
                self.run_scraper()
                self.wait_for_enter()
            elif choice == '4':
                self.display_results()
                self.wait_for_enter()
            elif choice == '5':
                self.export_results()
                self.wait_for_enter()
            elif choice == '6':
                print_info("Thank you for using Interactive Web Scraper CLI. Goodbye!")
                break
            else:
                print_error("Invalid menu option. Please enter a value from 1 to 6.")
                self.wait_for_enter()



if __name__ == '__main__':
    # Adjust stdout encoding on Windows systems just in case
    try:
        if sys.platform.startswith('win'):
            os.system('color')  # Enable ANSI terminal codes on Windows 10+
    except Exception:
        pass
        
    try:
        cli = InteractiveCLI()
        cli.run()
    except KeyboardInterrupt:
        print("\n")
        print_info("Program interrupted by user. Exiting.")
        sys.exit(0)
