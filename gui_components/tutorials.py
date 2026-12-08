"""
Tutorials for the PriceScraper GUI
"""
pages = [
    {
        "title": "Learn how to use PriceScraper",
        "content": """This is the full PriceScraper tutorial. It will teach you how to use the GUI, then how to use the CLI.
To go to the next page, press **Next**. You can also go back to a previous page by using **Previous**. Once you're done with the tutorial, click **Close wizard**.
""",
    },
    {
        "title": "(GUI) Searching products", 
        "content": """
To search, type the text you want to search in the top-left entry and press Enter/Return,
or use the **Search** button. PriceScraper first tries Requests, which is lighter and faster, but search requests are often detected and fail (usually with error code 503).
The fallback is Playwright, which launches a preinstalled browser (Google Chrome) either headlessly (without showing the browser window)
or with a visible window. In visible mode, avoid interacting with the browser unless you need to solve a CAPTCHA; interact only with the website.
Do not reload or interrupt the browser, as doing so may cause a crash. Playwright expects to control it.

Once the website's DOM has finished loading, Playwright copies the current HTML structure, closes the browser, and sends the captured HTML to Beautiful Soup 4 (or *bs4*), which parses it and extracts metadata such as price, description, title, star ratings, and more.

However, for Amazon's search page to load properly, it appears that some cookies need to be set. To do so, the browser first loads **https://www.amazon.com/** and waits for it to finish loading.
Once loaded, the tab is redirected to the search page.

You can set PriceScraper to go directly to the search page, which can speed things up, but you shouldn't
enable that, since you will probably get the *Sorry! Something went wrong on our side!* message
and no search results will be found. 
""", 
    }, 
]
