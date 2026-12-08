"""
Price scraping utility for Amazon products.
"""
# Use BeautifulSoup for HTML parsing and Requests for HTTP requests. 
import time # For delays to avoid overloading servers and hanging the connection. 
import requests # To fetch Amazon's product page. 
from bs4 import BeautifulSoup # To extract price data from the request response. 
from plyer import notification # Makes us able to send notifications to the user. 
import agentmail
import os # To get environment variables for Amazon URL and price ceiling. 
import sys # In case no URL is provided. 
import re
from urllib.parse import quote_plus, urljoin
from playwright.sync_api import sync_playwright # To fetch the web page in case requests + bs4 were blocked. 
from playwright_stealth import Stealth

from dotenv import load_dotenv # Temporary: Load API keys (and potentially set the Amazon URL and ceiling price)
load_dotenv(".env")

logs = []
EMAIL = "vinepe9152@hotkev.com"
BASE_URL = "https://www.amazon.com/"
AMAZON_OFFSCREEN = "a-offscreen" # ONLY FOR AMAZON: It is unlikely that this will work on other sites. 
HEADLESS = False # If there's a CAPTCHA, set this to False so you see the browser and solve it. If there are no ReCAPTCHAs, 
# you can set it to True to avoid opening a browser window. 
PRICE_CLASS = "a-price" # For non-Amazon web sites, extends compatibility by allowing to get prices from different elements. 
SUBTITLE_CLASSES_SEARCHRESULT = "a-size-medium a-spacing-none a-color-base a-text-normal"
SUBTITLE_CLASSES_PRODUCTPAGE = "a-size-medium product-title-word-break"
RATING_CLASSES_SEARCHRESULT = "a-row a-size-small" # Actually a <div>
DESCRIPTION_CLASSES_SEARCHRESULT = "a-size-base a-color-secondary title-differentiators s-line-clamp-1 a-text-normal" # * Only for search results *: The <div>'s classes. Contains a <span> with the description inside
DESCRIPTION_CLASSES_PRODUCTPAGE = "a-size-base a-color-secondary" # * Only for the product page * the classes change
AGENTMAIL_APIKEY = "" # API key for AgentMail. Let it blank to load from environment variables. 

with open("message_template.html", "r", encoding="utf-8") as template: 
    BODY_TEMPLATE = template.read()

def log(msg: str = "") -> None: 
    """Adds a log. Logs aren't saved to any file. """
    logs.append(msg) # But do not print them unless the environment variable DEBUG is set to "true".
    if os.environ.get("DEBUG", "false").lower() == "true":
        print(msg)

class SearchCancelled(Exception):
    pass

def _text_for_classes(element, classes):
    selector = "." + ".".join(classes.split())
    match = element.select_one(selector)
    return match.get_text(" ", strip=True) if match else "Subtitle/description not available"

def _parse_search_results(html, report, BASE_URL, cancel_event=None):
    soup = BeautifulSoup(html, "html.parser")
    items = soup.select('div[data-component-type="s-search-result"], div.s-result-item')
    found = []
    done = 0
    for item in items:
        if cancel_event is not None and cancel_event.is_set():
            raise SearchCancelled()

        title = item.select_one('[data-cy="title-recipe"] h2 span')
        if title is None:
            continue
        title = title.get_text(strip=True)
        subtitle = _text_for_classes(item, SUBTITLE_CLASSES_SEARCHRESULT)
        rating_element = item.select_one(
            "." + ".".join(RATING_CLASSES_SEARCHRESULT.split())
        )
        stars = None
        ratings = None
        if rating_element:
            stars_element = rating_element.select_one(".a-icon-alt")
            if stars_element is None:
                stars_element = rating_element.select_one(
                    ".a-size-small.a-color-base"
                )
            if stars_element:
                stars_match = re.search(
                    r"\d+(?:\.\d+)?", stars_element.get_text(strip=True)
                )
                if stars_match:
                    stars = float(stars_match.group())

            for ratings_element in rating_element.select("a[aria-label]"):
                ratings_match = re.search(
                    r"(\d[\d,]*)\s+ratings?", ratings_element["aria-label"], re.I
                )
                if ratings_match:
                    ratings = int(ratings_match.group(1).replace(",", ""))
                    break
            if ratings is None:
                ratings_text = rating_element.get_text(" ", strip=True)
                ratings_match = re.search(r"\((\d[\d,]*)\)", ratings_text)
                if ratings_match:
                    ratings = int(ratings_match.group(1).replace(",", ""))
        rating = {"stars": stars, "ratings": ratings}
        description = _text_for_classes(item, DESCRIPTION_CLASSES_SEARCHRESULT)
        price = item.select_one('[data-cy="price-recipe"] .a-price .a-offscreen')
        price = price.get_text(strip=True) if price else "Not available"
        image = item.select_one('img.s-image')
        image = image['src'] if image and image.has_attr('src') else None
        anchor = item.select_one('[data-cy="title-recipe"] a[href]')
        href = anchor['href'] if anchor and anchor.has_attr('href') else None
        asin = item.get('data-asin')
        if not asin and href:
            match = re.search(r'/dp/([A-Z0-9]{10})|/gp/product/([A-Z0-9]{10})', href)
            if match:
                asin = match.group(1) or match.group(2)
        if asin:
            link = urljoin(BASE_URL, '/dp/%s' % (asin))
        elif href and not href.strip().lower().startswith('javascript:'):
            link = urljoin(BASE_URL, href)
        else:
            link = None
        found.append({
            "title": title,
            "subtitle": subtitle,
            "rating": rating,
            "description": description,
            "price": price,
            "image": image,
            "link": link,
        })
        done += 1
        report("Parsed %s out of %s (%s%%) results..." % (done, len(items), round((done / len(items)) * 100)))
    return found

def _parse_product_page(html, AMAZON_URL):
    soup = BeautifulSoup(html, "html.parser")
    title_element = soup.select_one("#productTitle")
    price_element = soup.find(class_=PRICE_CLASS)
    if price_element:
        offscreen = price_element.find(class_=AMAZON_OFFSCREEN)
        price = offscreen.get_text(strip=True) if offscreen else price_element.get_text(" ", strip=True)
    else:
        price = "Not available"
    image_element = soup.select_one("#landingImage")
    image = None
    if image_element:
        image = image_element.get("src") or image_element.get("data-old-hires")
    return {
        "title": title_element.get_text(" ", strip=True) if title_element else "Not available",
        "subtitle": _text_for_classes(soup, SUBTITLE_CLASSES_PRODUCTPAGE),
        "description": _text_for_classes(soup, DESCRIPTION_CLASSES_PRODUCTPAGE),
        "price": price,
        "image": image,
        "link": AMAZON_URL,
    }

def search_amazon(query, HEADLESS=HEADLESS, BASE_URL=BASE_URL,
                  log_callback=None, progress_callback=None, cancel_event=None):
    """Search Amazon with Requests first and use Playwright as a fallback."""
    def check_cancelled():
        if cancel_event is not None and cancel_event.is_set():
            raise SearchCancelled()

    search_url = BASE_URL + "s?k=" + quote_plus(query)

    def report(message):
        if log_callback == None:
            log(message)
        else:
            log_callback(message)
            log(message)

    def progress(loader, status):
        if progress_callback is not None:
            progress_callback(loader, status)

    check_cancelled()
    progress("Searching...", "Fetching search results...")
    report("Fetching search results with Requests...")

    try:
        response = requests.get(
            search_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
                "Connection": "close",
            },
            timeout=20,
        )
        response.raise_for_status()
        check_cancelled()
    except requests.RequestException as error:
        report("Requests search failed, falling back to Playwright: %s" % (error))
    else:
        found = _parse_search_results(
            response.content, report, BASE_URL, cancel_event
        )
        check_cancelled()
        if found:
            report("Search results loaded with Requests.")
            return found
        report("Requests returned no product results, falling back to Playwright...")

    check_cancelled()
    progress("Starting browser...", "Preparing to search...")
    report("Launching browser...")

    with Stealth().use_sync(sync_playwright()) as playwright:
        check_cancelled()
        browser = playwright.chromium.launch(headless=HEADLESS, channel="chrome")
        try:
            report("Opening new tab...")
            progress("Opening tab...", "Opening tab...")
            tab = browser.new_page()

            progress("Browsing home page...", 'Navigating to "%s" before searching...' % (BASE_URL))
            tab.goto(BASE_URL, wait_until="domcontentloaded", timeout=40000)
            check_cancelled()

            if cancel_event is None:
                tab.wait_for_timeout(2000)
            else:
                cancel_event.wait(2)
                check_cancelled()

            progress("Searching...", "This will take a few seconds...")
            report("Loading URL...")
            tab.goto(search_url, wait_until="domcontentloaded", timeout=40000)
            check_cancelled()

            report("Waiting for search results...")
            try:
                tab.wait_for_selector(
                    "div[data-component-type='s-search-result']",
                    timeout=5000,
                )
            except Exception:
                pass
            check_cancelled()

            report("Reading content...")
            html = tab.content()
            check_cancelled()
        finally:
            report("Closing browser...")
            browser.close()

    progress("Extracting data...", "We're almost done...")
    report("Parsing results...")
    found = _parse_search_results(html, report, BASE_URL, cancel_event)
    check_cancelled()
    return found

# Load AgentMail API key from environment if AGENTMAIL_APIKEY is empty.
if not AGENTMAIL_APIKEY:
    AGENTMAIL_APIKEY = os.environ.get("AGENTMAIL_APIKEY", None)
    if AGENTMAIL_APIKEY == None: 
        print("WARNING: There isn't any AgentMail API key defined. Email sending will fail. ")
        log("No API key defined in variable or in environment variables. ")

def send_mail(price: float, MAX_PRICE: float, AMAZON_URL: str) -> None:
    """Sends the email to the user. """    
    log("Sending email with price: $%d" % (price))
    print("Sending email...")
    client = agentmail.AgentMail(api_key=AGENTMAIL_APIKEY)

    body = BODY_TEMPLATE % (price, MAX_PRICE, MAX_PRICE - price, AMAZON_URL)


    try: 
        response = client.inboxes.messages.send(
            inbox_id="pricescraper@agentmail.to",
            to=EMAIL, 
            subject="AMAZON PRODUCT PRICE BELOW CEILING", 
            html=body, 
        )
    except (Exception, BaseException, KeyboardInterrupt) as error: 
        log("There was an error sending the email: %s" % (error))
        print("An error occurred while sending email: %s" % (error))
        # We won't exit, as the notification will show. 
    else: 
        print("Email successfully sent, reponse ID: %s. " % (response))
def get_prices(): # To make "gui.py" easier. 
    AMAZON_URL = os.environ.get("AMAZON_URL", "").strip()
    if not AMAZON_URL:
        raise ValueError("AMAZON_URL must be set to the Amazon product URL.")

    MAX_PRICE = os.environ.get("MAX_PRICE", "").strip()
    if not MAX_PRICE:
        raise ValueError("MAX_PRICE must be set to the maximum price.")
    try:
        MAX_PRICE = float(MAX_PRICE)
    except ValueError as error:
        raise ValueError("MAX_PRICE must be a valid number.") from error

    try:
        INTERVAL = int(os.environ.get("INTERVAL", "800"))
    except ValueError as error:
        raise ValueError("INTERVAL must be a positive number of seconds.") from error
    if INTERVAL <= 0:
        raise ValueError("INTERVAL must be a positive number of seconds.")

    log("Amazon URL and price ceiling loaded from environment.")
    # Now, we have both the product URL and the price ceiling. 
    # Launch Playwright but only use it as fallback in case the requests + bs4 method fails.
    while True:
        with sync_playwright() as p:
            log("Launching Google Chrome browser...")
            browser = p.chromium.launch(headless=HEADLESS, channel="chrome")
            page = browser.new_page()
            try: 
                log("Fetching for new price...")
                req = requests.get(AMAZON_URL, 
                                # Add fake user agents to avoid Amazon blocking the request.
                                headers={
                                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36", # This is an user agent for Chrome on Windows. 
                                    "Connection": "close",  # This ensures the connection closes to avoid making the script crash. 
                                    }) 
                if req.status_code != 200: 
                    raise Exception("Web page fetch failed: %d" % (req.status_code))
                # Do not need an "else" block, if there's a non-200 status code, the exception will be raised, and this code will never run. 
                content = req.content # Here's the HTML of the web page. 
            except (Exception, BaseException, KeyboardInterrupt) as error: 
                log("Unable to fetch new price: %s" % (error))
                print("Could not fetch the product page. Make sure you gave a valid URL and that you've an internet connection. \n Details: %s" % (error))
                sys.exit(1)
            # Parse the HTML response and extract the current price. 
            log("Successfully fetched the web page, extracting price...")

            try: 
                product = _parse_product_page(content, AMAZON_URL)
                price = product["price"]
                if price == "Not available":
                    raise Exception("Price element with class \"%s\" not found in the web page. If the page you're fetching is not from Amazon, update PRICE_CLASS accordingly. " % (PRICE_CLASS))
                log("Extracted price: %s. " % (price))
            except (Exception, BaseException, KeyboardInterrupt) as error: 
                log("Unable to extract price: %s" % (error))
                print("Could not extract the price from the web page. Make sure the URL is correct. \n Details: %s\nDO NOT WORRY, the script is going to open Playwright and retry. " % (error))
                # sys.exit(1)
                # Try with Playwright now. 
                log("Using Playwright to fetch the web page...")
                page.goto(AMAZON_URL, wait_until="load")
                # Wait for 10 seconds for the price to be here, else there's a timeout and we exit. 
                page.wait_for_selector(f".{PRICE_CLASS}", timeout=10000)
                content = page.content() # You may not know this returns the HTML updated (by JavaScript) of the web page, 
                                        #  not the raw original HTML. 
                # OK, let's try to extract the price out of the HTML. 
                try: 
                    product = _parse_product_page(content, AMAZON_URL)
                    price = product["price"]
                    if price == "Not available":
                        raise Exception("Price element with class \"%s\" not found in the web page. If the page you're fetching is not from Amazon, update PRICE_CLASS accordingly. " % (PRICE_CLASS))
                except (Exception, BaseException, KeyboardInterrupt) as error:
                    log("Unable to extract price with Playwright: %s" % (error))
                    print("Could not extract the price from the web page even with Playwright. Make sure the URL is correct and that the price element class is correct. \n Details: %s" % (error))
                    sys.exit(1)
                finally: 
                    # Close the browser even if everything succeeds, so it frees up RAM and CPU. 
                    browser.close()
            # Because we're still here, everything went well, and we've the price as as string. 
            # Clean the price, its appearance depends on the country it is being fetched from.
            price = price.replace("€", "").replace("$", "").replace(" ", "").strip() # Remove symbols and spaces. Handles both American and European formats. 
            if "," in price and (len(price) - price.rfind(",") <= 3):
                # European format (e. g. 1.186,03 or 186,03). 
                price = price.replace(".", "").replace(",", ".")
            else:
                # American format (e. g. 1,186.03 or 186.03). 
                price = price.replace(",", "")

            # Remove any trailing dot. 
            if price.endswith("."):
                price = price[:-1]
            price = float(price) # No price comparison errors. 
            if price >= MAX_PRICE: 
                log("Price still above ceiling. ")
                print("Current price: %s. Ceiling: %s. " % (price, MAX_PRICE))
            elif price < MAX_PRICE: 
                log("Price below ceiling! ")
                print("Current price: %s. Ceiling: %s. " % (price, MAX_PRICE))
                print("**** PRICE BELOW CEILING! ****")
                print("An email and a notification have been sent to you with all the details. ")
                notification.notify(
                    title="AMAZON PRICE BELOW CEILING! ",
                    message="The current price of the product is $%s (your ceiling is of $%s). Check your email for more details. " % (price, MAX_PRICE),
                    timeout=60, # So the user really sees it. 
                )
                send_mail(price, MAX_PRICE, AMAZON_URL)
            # Wait for next update.
            time.sleep(INTERVAL)
if __name__ == "__main__": 
    get_prices()
