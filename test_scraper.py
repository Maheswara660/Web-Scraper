import unittest
from bs4 import BeautifulSoup
from Task6_WebScraper import WebScraper

class TestWebScraper(unittest.TestCase):
    def setUp(self):
        self.scraper = WebScraper()
        
    def test_scrape_simple(self):
        html = "<html><body><h1>Hello World</h1><p class='desc'>Description Text</p></body></html>"
        soup = self.scraper.parse_page(html)
        results = self.scraper.scrape_simple(soup, "h1")
        self.assertEqual(results, ["Hello World"])
        
        results_class = self.scraper.scrape_simple(soup, ".desc")
        self.assertEqual(results_class, ["Description Text"])

    def test_scrape_structured(self):
        html = """
        <html>
          <body>
            <div class="product">
              <h2 class="title">Product 1</h2>
              <span class="price">$10.00</span>
              <a href="/prod1">Link 1</a>
            </div>
            <div class="product">
              <h2 class="title">Product 2</h2>
              <span class="price">$20.00</span>
              <a href="/prod2">Link 2</a>
            </div>
          </body>
        </html>
        """
        soup = self.scraper.parse_page(html)
        fields = [
            {"name": "Name", "selector": ".title", "attribute": None},
            {"name": "Price", "selector": ".price", "attribute": None},
            {"name": "URL", "selector": "a", "attribute": "href"}
        ]
        results = self.scraper.scrape_structured(soup, ".product", fields)
        
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["Name"], "Product 1")
        self.assertEqual(results[0]["Price"], "$10.00")
        self.assertEqual(results[0]["URL"], "/prod1")
        self.assertEqual(results[1]["Name"], "Product 2")
        self.assertEqual(results[1]["Price"], "$20.00")
        self.assertEqual(results[1]["URL"], "/prod2")

    def test_scrape_structured_multiple(self):
        html = """
        <div class="card">
          <h3>Card Title</h3>
          <div class="tags">
            <span class="tag">tag1</span>
            <span class="tag">tag2</span>
          </div>
        </div>
        """
        soup = self.scraper.parse_page(html)
        fields = [
            {"name": "Tags", "selector": ".tag", "attribute": None, "multiple": True, "separator": " | "}
        ]
        results = self.scraper.scrape_structured(soup, ".card", fields)
        self.assertEqual(results[0]["Tags"], "tag1 | tag2")

if __name__ == '__main__':
    unittest.main()
