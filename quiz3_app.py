from flask import Flask, jsonify, request
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
import re

app = Flask(__name__)

REGISTRATION = "FA23-BAI-019"
NEWS_SOURCE   = "24 News HD Pakistan"
BASE_URL      = "https://24newshd.tv"


def get_driver():
    opts = Options()
    opts.add_argument("--headless")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--window-size=1920,1080")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("user-agent=Mozilla/5.0 (X11; Linux x86_64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/120.0.0.0 Safari/537.36")
    driver = webdriver.Chrome(options=opts)
    driver.implicitly_wait(10)
    return driver


def summarize(text, sentences=4):
    """Return first N sentences as summary."""
    text = re.sub(r'\s+', ' ', text).strip()
    parts = re.split(r'(?<=[.!?])\s+', text)
    parts = [p.strip() for p in parts if len(p.strip()) > 30]
    return ' '.join(parts[:sentences]) if parts else text[:500]


def scrape_24news(keyword):
    driver = get_driver()
    result = {
        "registration": REGISTRATION,
        "newssource":   NEWS_SOURCE,
        "keyword":      keyword,
        "url":          "",
        "summary":      ""
    }

    try:
        # ── Step 1: Open search URL ─────────────────────────────────────────
        search_url = f"{BASE_URL}/?s={keyword.replace(' ', '+')}"
        driver.get(search_url)
        time.sleep(3)

        # ── Step 2: Get first result link ───────────────────────────────────
        article_url = None

        # Try common selectors for news search results
        selectors = [
            "h2.entry-title a",
            "h3.entry-title a",
            ".post-title a",
            "article h2 a",
            "article h3 a",
            ".jeg_post_title a",
            ".title a",
            "h2 a",
            "h3 a",
        ]

        for sel in selectors:
            try:
                links = driver.find_elements(By.CSS_SELECTOR, sel)
                if links:
                    article_url = links[0].get_attribute("href")
                    break
            except Exception:
                continue

        # Fallback: find any article link
        if not article_url:
            all_links = driver.find_elements(By.TAG_NAME, "a")
            for lnk in all_links:
                href = lnk.get_attribute("href") or ""
                if "24newshd.tv" in href and len(href) > 30 and href != BASE_URL:
                    text = lnk.text.strip()
                    if len(text) > 15:
                        article_url = href
                        break

        if not article_url:
            result["summary"] = "No results found for the given keyword."
            return result

        result["url"] = article_url

        # ── Step 3: Open article ────────────────────────────────────────────
        driver.get(article_url)
        time.sleep(3)

        # ── Step 4: Extract article text ────────────────────────────────────
        article_text = ""

        content_selectors = [
            ".entry-content p",
            ".post-content p",
            ".article-content p",
            ".content-area p",
            ".jeg_inner_content p",
            "article p",
            ".td-post-content p",
            ".single-content p",
            "p",
        ]

        for sel in content_selectors:
            try:
                paras = driver.find_elements(By.CSS_SELECTOR, sel)
                texts = [p.text.strip() for p in paras if len(p.text.strip()) > 40]
                if texts:
                    article_text = ' '.join(texts[:10])
                    break
            except Exception:
                continue

        if not article_text:
            # Fallback: get body text
            try:
                article_text = driver.find_element(By.TAG_NAME, "body").text
            except Exception:
                article_text = "Could not extract article content."

        result["summary"] = summarize(article_text)

    except Exception as e:
        result["summary"] = f"Error during scraping: {str(e)}"

    finally:
        driver.quit()

    return result


# ── API Endpoint ─────────────────────────────────────────────────────────────

@app.route("/get", methods=["GET"])
def get_news():
    keyword = request.args.get("keyword", "").strip()

    if not keyword:
        return jsonify({
            "error": "Please provide a keyword parameter.",
            "example": "http://13.206.54.52:7000/get?keyword=pakistan"
        }), 400

    data = scrape_24news(keyword)
    return jsonify(data)


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "service":      "24 News HD Scraper API",
        "registration": REGISTRATION,
        "newssource":   NEWS_SOURCE,
        "usage":        "GET /get?keyword=<your_keyword>",
        "port":         7000
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=7000, debug=False)
