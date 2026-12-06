"""
A GUI wrapper around `main.py`
"""
from tkinter import *
from tkinter import ttk # Updated widgets. 

from playwright.sync_api import sync_playwright as _sync_playwright
from playwright_stealth import Stealth
sync_playwright = lambda: Stealth().use_sync(_sync_playwright()) # "playwright-stealth" is used without changing anything else. 

from bs4 import BeautifulSoup
import threading
import re # To detect JavaScript URLs
from urllib.parse import urljoin # To correctly join URLs. 
import customtkinter as ctk

import io # To store previews in RAM
import requests # To get previews 
import PIL.Image, PIL.ImageTk # To show previews (default format in Amazon is JPEG). 
import tkinter.font as tk_font # Adjust title trimming when window resizes. 
import marshal
import os
import main

BASE_URL = "https://www.amazon.com/"
SEARCH_URL = BASE_URL + "s?k=" # This is the search URL. 
HEADLESS = False # Set this to "False" to see the browser, if it is in "True", then the browser window won't be visible. 
SETTINGS = {}
CACHE_DIR = "%s/PriceScraper_GUI" % (os.environ.get("temp", "C:/Users/defautuser0/AppData/Local/Temp"))
SETTINGS_FILE = CACHE_DIR + "/PriceScraper_settings.mrshl"
os.makedirs(CACHE_DIR, exist_ok=True) # Don't crash if it already exists. 

def log(text: str = ""): 
    """Changes the status bar to the given message. """
    try: 
        status_bar.set(text)
    except: 
        print("[LOG]: %s" % (text))
    root.update()
def load_settings(): 
    global SETTINGS
    try: 
        with open(SETTINGS_FILE, "rb") as settings: 
            SETTINGS = marshal.load(settings)
    except (Exception, BaseException) as error: 
        log("Unable to load settings: %s" % (error))
def save_settings():
    try: 
        with open(SETTINGS_FILE, "wb") as settings: 
            marshal.dump(SETTINGS, settings)
    except (Exception, BaseException) as error: 
        log("Unable to save settings: %s " % (error))

def search_products(): 
    """Finds products on Amazon by using Playwright. """
    global searchThread
    text = search.get().lower().strip()
    if len(text) == 0: # Nothing to do
        return
    goSearch.configure(state=DISABLED, text="Please wait...")
    search.configure(state=DISABLED)
    root.update()
    clean = text.replace("+", "%2B") # For some reason the browser does not do it for us. 
    clean = clean.replace(" ", "+") # Browser should handle this. 
    searchThread = threading.Thread(target=search_amazon, args=(clean, ), daemon=True) # The last arguments avoids us having to manage the thread. 
    searchThread.start()
def loader_text(newText: str): 
    search_text.set(newText)
def search_amazon(text, *args, **kwargs): 
    """Headlessy opens a browser, and searches Amazon. """
    loader_text("Starting browser...")
    set_status("Preparing to search...")
    url = SEARCH_URL + text
    found = [] # What we got back. 

    try: 
        log("Launching browser...")
        with sync_playwright() as p: 
            browser = p.chromium.launch(headless=HEADLESS, channel="chrome")
            log("Opening new tab...")
            loader_text("Opening tab...")
            set_status("Opening tab...")
            tab = browser.new_page()
            loader_text("Browing home page...")
            set_status("Navigating to \"%s\" before searching..." % (BASE_URL))
            tab.goto(BASE_URL, wait_until="domcontentloaded", timeout=40000)
            tab.wait_for_timeout(2000) # Wait 2 seconds to let the page load and set cookies, etc. 
            loader_text("Searching...")
            set_status("This will take a few seconds...")
            log("Loading URL...")
            tab.goto(url, wait_until="domcontentloaded", timeout=40000)
            log("Waiting for search results...")
            try: 
                tab.wait_for_selector("div[data-component-type='s-search-result']", timeout=5000)
            except: 
                pass
            log("Reading content...")
            html = tab.content()
            log("Closing browser...")
            browser.close() # We don't need it anymore. 
        # Get out of here to close the browser. 
        loader_text("Extracting data...")
        log("Parsing results...")
        set_status("We're almost done...")
        soup = BeautifulSoup(html, "html.parser")
        items = soup.select('div[data-component-type="s-search-result"], div.s-result-item')
        done = 0
        for item in items: 
            title = item.select_one('[data-cy="title-recipe"] h2 span') # Extract title
            if title == None: 
                continue
            title = title.get_text(strip=True)
            price = item.select_one('[data-cy="price-recipe"] .a-price .a-offscreen')
            price = price.get_text(strip=True) if price else "Not available"
            img = item.select_one('img.s-image')
            img = img['src'] if img and img.has_attr('src') else None
            # Try to extract ASIN for JavaScript URLs. 
            anchor = item.select_one('[data-cy="title-recipe"] a[href]')
            href = anchor['href'] if anchor and anchor.has_attr('href') else None
            asin = item.get('data-asin')
            if not asin and href:
                m = re.search(r'/dp/([A-Z0-9]{10})|/gp/product/([A-Z0-9]{10})', href)
                if m:
                    asin = m.group(1) or m.group(2)
            if asin:
                link = urljoin(BASE_URL, f'/dp/{asin}')
            elif href and not href.strip().lower().startswith('javascript:'):
                link = urljoin(BASE_URL, href)
            else:
                link = None
            found.append({
                "title": title, 
                "price": price, 
                "image": img, 
                "link": link,
            })
            done = done + 1
            log("Parsed %s out of %s (%s) results..." % (done, len(items), (done / len(items)) * 100))
    except (Exception, BaseException, KeyboardInterrupt) as error: 
        root.after(0, lambda err=error: show_error(err))
    else: 
        log("Displaying results...")
        root.after(0, lambda: show_results(found))
    finally: 
        loader_text("Search")
        root.after(0, unblock_ui)
def unblock_ui(): 
    search.configure(state=NORMAL)
    goSearch.configure(state=NORMAL)
def show_error(error): 
    set_status("There was an error while fetching result: \n%s" % (error))
colors = ["#000000", "#444444", "#333333", "#222222", "#ffffff", "#222222", "#333333", "#444444"]
bright = colors[0:4]
idx = -1
hover_color = "#00542d"
def hover(frame): 
    try: 
        frame.configure(bg=hover_color)
    except: 
        pass
    for elem in frame.winfo_children(): 
        try: 
            elem.configure(bg=hover_color, cursor="hand2")
        except: 
            pass
        try: 
            elem.configure(fg="#ffffff")
        except: 
            pass
        hover(elem)
    root.after(0, root.update) # If we were ever called from a thread. 
def leave(frame, orig=None): 
    if orig == None: 
        color, text_color = frame.original_color
    else: 
        color, text_color = orig
    try: 
        frame.configure(bg=color)
    except: 
        pass
    for elem in frame.winfo_children(): 
        try: 
            elem.configure(bg=color, cursor="")
        except: 
            pass
        try: 
            elem.configure(fg=text_color)
        except: 
            pass
        leave(elem, (color, text_color)) # The children might not have ".original_color". 
    root.after(0, root.update) # If we were ever called from a thread. 
def scroll_to_top(): 
    scroll_canvas.yview_moveto(0)
def open_page(frame): 
    result = frame.result
    for elem in container.winfo_children(): 
        elem.destroy()
    set_status("Please wait...")
    contain = Frame(container)
    contain.pack(expand=True, fill=BOTH)
    Label(contain, text=result["title"], font=("Segoe UI", 16, "italic"), anchor="w").pack(fill=X)
    buttons = Frame(contain)
    buttons.pack(fill=X)
    ttk.Button(buttons, text="< Back to search results", command=lambda: show_results(last_results)).pack(side="left")
    track = ttk.Button(buttons, text="Add this product to the tracklist")
    track.configure(command=lambda r=result: (track_untrack(r, track), open_page(frame)))
    track.pack(side="left")
    ttk.Button(buttons, text="Show my Tracklist", command=open_tracklist).pack(side="left")
    if result in tracklist: 
        track.configure(text="Remove from Tracklist")
    else:
        track.configure(text="Add this product to the Tracklist")
    set_status("What do you want to do with this product? ")
    img_label = Label(contain)
    img_label.pack(pady=5)
    pthread = threading.Thread(target=preview_render, args=(result["image"], img_label, False, False), daemon=True)
    pthread.start()
    if SETTINGS["THEME"] == "dark": 
        dark_mode(root)
    scroll_to_top()
def track_untrack(result, btn): 
    if result in tracklist: 
        tracklist.remove(result)
        btn.configure(text="Add this product to the Tracklist")
    else:
        tracklist.append(result)
        btn.configure(text="Added! Remove from Tracklist")
    update_tracklist()
tracklist = [] # List of products user wants to track. 
last_results = []
def show_results(found, protected=None, callback=None): 
    global color
    global last_results
    global idx
    if protected == None: # Normal search. 
        last_results = found
    set_status("Search results: ")
    for elem in container.winfo_children(): 
        if elem != protected: 
            elem.destroy()
    done = 0
    for result in found: 
        idx = idx + 1
        try: 
            color = colors[idx]
        except: 
            idx = -1
            color = colors[idx]
        text_color = "#ffffff" if color in bright else "#000000"
        frame = Frame(container, bg=color)
        frame.bind("<Enter>", lambda evt, frm=frame: hover(frm))
        frame.bind("<Leave>", lambda evt, frm=frame: leave(frm))
        frame.bind("<Button-1>", lambda evt, frm=frame: open_page(frm))
        frame.result = result
        frame.original_color = (color, text_color)
        icon = Frame(frame, bg=color)
        text = Frame(frame, bg=color)
        icon.pack(side="left")
        text.pack(side="left", fill=X, expand=True)
        full_title = result["title"]
        title = trim(full_title, 60)
        title_label = Label(text, text=title, font=("Calibri", 16), bg=color, fg=text_color, anchor="w")
        title_label.pack(fill=X)
        title_label.full_title = full_title
        if not str(result["price"]).lower().startswith("not"): # Starts with "not" -> Probably "Not available", if it doesn't then it's the price. 
            if "$" in str(result["price"]) or "€" in str(result["price"]) or "EUR" in str(result["price"]): 
                price_text = str(result["price"]) # Keep as is
            else:
                price_text = "$" + str(result["price"]) # Assume price is in dollars. 
            price_label = Label(text, text=price_text, bg=color, fg=text_color, anchor="w", font=("Segoe UI", 11)) # ("Segoe UI", 9) is the default Windows font size. 
            price_label.pack(fill=X)
        else:
            price_label = Label(text, text="Price: " + str(result["price"]), bg=color, fg="#ff0000", anchor="w", font=("Segoe UI", 11)) # ("Segoe UI", 9) is the default Windows font size. 
            price_label.pack(fill=X)
        icon_label = Label(icon, bg=color, fg=text_color)
        icon_label.pack()
        preview_thread = threading.Thread(target=preview_render, args=(result["image"], icon_label), daemon=True)
        preview_thread.start()
        frame.pack(fill=X, pady=1)
        icon.bind("<Button-1>", lambda evt, frm=frame: open_page(frm))
        text.bind("<Button-1>", lambda evt, frm=frame: open_page(frm))
        title_label.bind("<Button-1>", lambda evt, frm=frame: open_page(frm))
        icon_label.bind("<Button-1>", lambda evt, frm=frame: open_page(frm))
        price_label.bind("<Button-1>", lambda evt, frm=frame: open_page(frm))
        if callback != None: 
            callback_frame = Frame(text)
            callback_frame.pack(fill=X)
            callback(callback_frame, result)
            leave(frame)
        done = done + 1
    root.after(440, update_trim)
    if SETTINGS["THEME"] == "dark": 
        dark_mode(root)
def update_trim(evt=None): 
    """Adjusts trimming based on widget size. """
    f = tk_font.Font(family="Calibri", size=16)
    for frame in container.winfo_children():
        children = frame.winfo_children()
        if len(children) < 2:
            continue
        text_frame = children[1]
        labels = text_frame.winfo_children()
        if not labels:
            continue
        title_label = labels[0]
        full_title = getattr(title_label, "full_title", title_label.cget("text"))
        free_pixels = text_frame.winfo_width()
        if free_pixels <= 10: 
            continue
        avg_char_px = max(6, f.measure("n"))
        max_chars = max(8, int(free_pixels / avg_char_px))
        title_label.configure(text=trim(full_title, max_chars))
def trim(string: str = "String to trim", chars: int = 13): 
    """
       Trims a string. It avoids to overflow the label in which the text is. 
       If the string to trim's length is less that chars - 3, the string is returned as is. 
    """
    if len(string) <= chars - 3: 
        return string # It fits, so no need to trim! 
    return string[0:chars-3] + "..." # -3 because len("...") is 3. 
img_cache = []
def preview_render(preview: str, target: Label, resize: bool = True, use_cache: bool = True): 
    """Downloads a JPEG preview onto RAM and shows it in the label. """
    if use_cache:
        for possible_img in img_cache: 
            if possible_img[-1] == preview: # We already have it! 
                root.after(0, lambda: set_image(possible_img[0], target, preview))
                return
    # Because we're here, the image isn't cached. 
    try : 
        req = requests.get(preview, timeout=10) # No more than 10 seconds per preview. 
        if req.status_code == 200: 
            img = req.content
            img = io.BytesIO(img)
            img = PIL.Image.open(img)
            if resize:
                img.thumbnail((100, 100), PIL.Image.Resampling.LANCZOS)
            tk_img = PIL.ImageTk.PhotoImage(master=root, image=img)
            root.after(0, lambda: set_image(tk_img, target, preview))
        else: 
            log("Preview download failed, status code: %s" % (req.status_code))
            raise Exception("The preview file was not found: %s" % (req.status_code))
    except (BaseException, Exception, KeyboardInterrupt) as error: 
        print("Could not fetch preview: %s" % (error))
def set_image(image, target, url=None): 
    img_cache.append([image, url]) # The image and where we found it. 
    try: 
        target.configure(image=image)
    except: 
        pass # Last results may still be downloading, and user has clicked on a product, so everything got destroyed. 
    root.update()
def update_tracklist(): 
    elems = len(tracklist)
    add = "s"
    if elems == 1: 
        add = ""
    tracklist_counter.set("%s element%s in the Tracklist" % (elems, add))
def _search_key(evt):
    if search["state"] == "disabled": # Don't search if currently searching
        return
    if evt.keysym == "Return":
        search_products()
def show_widgets(): 
    """Adds widgets to the empty window. """
    global search
    global scroll_canvas
    global goSearch
    global container
    global search_text
    global canvas_frame
    global text_status
    global tracklist_frame
    global tracklist_label
    global tracklist_counter
    global text_statusLabel
    global status_bar
    global status_label
    search = ttk.Entry(top, width=100)
    search.grid(row=0, column=0, sticky="ew")
    search.bind("<KeyPress>", _search_key)
    search_text = StringVar(root, value="Search")
    goSearch = ttk.Button(top, textvariable=search_text, command=search_products)
    goSearch.grid(row=0, column=1, sticky="e")
    tracklist_frame = Frame(top)
    tracklist_counter = StringVar(root, value="Please wait...")
    tracklist_label = Label(tracklist_frame, cursor="hand2", bg="#ffffff", textvariable=tracklist_counter, font=("Segoe UI", 11), anchor="e")
    tracklist_label.pack(expand=True, fill=BOTH)
    tracklist_label.bind("<Enter>", lambda evt: (tracklist_label.configure(bg="#000000", fg="#ffffff"), tracklist_counter.set("               See my Tracklist")))
    tracklist_label.bind("<Leave>", lambda evt: (tracklist_label.configure(bg="#ffffff", fg="#000000"), update_tracklist()))
    tracklist_label.bind("<Button-1>", lambda evt: open_tracklist())
    tracklist_frame.grid(row=0, column=2, sticky="e")
    top.grid_columnconfigure(0, weight=1)
    scroll_canvas = Canvas(center, highlightthickness=0)
    scroll_canvas.pack(expand=True, fill=BOTH)
    canvas_frame = Frame(scroll_canvas)
    scroll_canvas.create_window(0, 0, window=canvas_frame, anchor="nw", tags="inner_window")
    # Update width and text trimming on resize. 
    scroll_canvas.bind(
        "<Configure>", 
        lambda evt: scroll_canvas.itemconfigure("inner_window", width=evt.width)
    )
    canvas_frame.bind(
        "<Configure>",
        lambda evt: scroll_canvas.configure(scrollregion=scroll_canvas.bbox("all"))
    )
    canvas_frame.bind("<Configure>", update_trim, add="+")
    # Scrollbars to scroll through the frame. 
    v_scrollbar = ttk.Scrollbar(center, orient="vertical", command=scroll_canvas.yview)
    scroll_canvas.configure(yscrollcommand=v_scrollbar.set)
    v_scrollbar.pack(side=RIGHT, fill=Y)
    scroll_canvas.pack(side=LEFT, expand=True, fill=BOTH)
    text_status = StringVar(root, value="Search for any product with the search bar above. ")
    text_statusLabel = Label(canvas_frame, textvariable=text_status, font=("Calibri", 18))
    text_statusLabel.pack(expand=True, fill=BOTH)
    container = Frame(canvas_frame)
    container.pack(expand=True, fill=BOTH)
    status_bar = StringVar(root, value="Search for products with the search bar. ")
    status_label = Label(bottom, anchor="w", textvariable=status_bar)
    status_label.pack(side=LEFT, fill=X)
    update_tracklist()
def set_status(status): 
    text_status.set(status)
def clear(): 
    """Clears the scrollable frame. Must be called from the main thread. """
    for elem in canvas_frame.winfo_children(): 
        elem.destroy()
    root.update()
def open_tracklist(): 
    """Shows the current tracking items. """
    for elem in container.winfo_children(): 
        elem.destroy()
    cont = Frame(container)
    Label(cont, text="The Tracklist tracks the prices of the added products and notifies you when their price gets below a ceiling. ").pack()
    buttons = Frame(cont)
    buttons.pack(fill=X)
    ttk.Button(buttons, text="< Show results from my last search", command=lambda: show_results(last_results)).pack(side="left")
    ttk.Button(buttons, text="Logged prices >").pack(side="left")
    te = ttk.Button(buttons, text="Track everything")
    te.pack(side="left")
    if tracklist == current: # Everything is tracked. 
        te.configure(text="Stop tracking everything")
    elif len(current) >= 1 and len(current) < len(tracklist): 
        # Calculate percentage of tracked items as an integer. Guard against division by zero.
        if len(tracklist) == 0:
            percent = 0
        else:
            percent = int(len(current) * 100 / len(tracklist))
        te.configure(text="%s/%s (%s%%) being tracked. Track everything" % (len(current), len(tracklist), percent))
    else: 
        te.configure(text="Start tracking everything")
    te.configure(command=lambda: track_all(te))
    cont.pack(fill=X)
    if tracklist == []: # Empty!
        set_status("Your Tracklist is empty. \n Search products, click on them, \n add them to the Tracklist and come back here. ")
    else: 
        show_results(tracklist, cont, choose_times)
        set_status("Contents of my Tracklist")
    if SETTINGS["THEME"] == "dark": 
        dark_mode(root)
    scroll_to_top()
def track_all(button): 
    if tracklist == current: # Everything being tracked. 
        for item in tracklist: 
            start_track(button, item)
    else: 
        for item in tracklist: 
            if item not in current: 
                start_track(button, item)
    open_tracklist()
def choose_times(frame, result): 
    Label(frame, text="Choose verification interval for this product: ", anchor="w").pack(fill=X)
    frm = Frame(frame)
    frm.pack(fill=X)
    Label(frm, text="Interval in hours to wait between price checks: ").grid(row=0, column=0)
    state = NORMAL
    if result in current: 
        state = DISABLED # Running, so no changes allowed. 
    check_interval = IntVar(root)
    if result.get("interval", None) != None:
        check_interval.set(result["interval"])
    else:
        check_interval.set(6) # Check twice per day. That should be enough. 
    spin = ttk.Spinbox(frm, state=state, textvariable=check_interval, from_=1, to=72, increment=1)
    spin.grid(row=0, column=1)
    result["interval"] = check_interval.get()
    b = ttk.Button(frame, text="Start tracking for this item")
    b.configure(command=lambda: (_update_interval(result, check_interval), start_track(b, result), open_tracklist()))
    check_interval.trace_add("write", lambda *args, res=result, ci=check_interval: _update_interval(res, ci))
    b.pack(anchor="w")
    b.result = result
    if result in current: 
        b.configure(text="Stop tracking")
    else: 
        b.configure(text="Start tracking")
def _update_interval(result, check_interval, value: str = "interval"):
    try:
        if check_interval.get() < 1:
            check_interval.set(1) # Minimum interval is 1 hour. 
        if result[value] != check_interval.get(): # Only update if what the user wrote is different than the previously wrote value. 
            result[value] = check_interval.get()
            print("Successfully updated interval for \"%s\" to %s" % (result["title"], result["interval"]))
    except:
        pass # Probably cleared the spinbox. 
def start_track(btn, result): 
    if result in current: 
        current.remove(result)
        btn.configure(text="This item is no longer tracked. Track it again")
        try: 
            btn.result["interval"].configure(state=NORMAL)
        except: 
            pass
    else: 
        current.append(result)
        btn.configure(text="Currently tracked. Stop tracking")
        try: 
            btn.result["interval"].configure(state=DISABLED)
        except: 
            pass
def load_all_settings(): 
    global SETTINGS
    global THEME
    load_settings()
    if SETTINGS == {}: # Could not load. 
        frame = Frame(root, bg="#555555")
        Label(frame, text="Choose a style", fg="#ffffff", bg="#555555", font=("Calibri", 24)).pack()
        Label(frame, text="Your choices will be saved and will only change appearance. \nYou can change these settings later. ", fg="#ffffff", bg="#555555").pack()
        frame.pack(expand=True, fill=BOTH)
        buttons = Frame(frame, bg="#555555")
        choice = StringVar(root, value="ttk")
        ttk.Button(buttons, text="I prefer this style", command=lambda: (choice.set("ttk"), root.quit())).pack(pady=24)
        ctk.CTkButton(buttons, text="I prefer this style", command=lambda: (choice.set("ctk"), root.quit())).pack(pady=24)
        buttons.pack(fill=X)
        root.mainloop()
        choice = choice.get()
        style = choice
        if choice != "ttk": 
            ctk2tk()
        frame.destroy()
        frame = Frame(root, bg="#555555")
        Label(frame, text="Choose a theme", fg="#ffffff", bg="#555555", font=("Calibri", 24)).pack()
        Label(frame, text="Your choices will be saved and will only change theme color. \nYou can change these settings later. ", fg="#ffffff", bg="#555555").pack()
        frame.pack(expand=True, fill=BOTH)
        buttons = Frame(frame, bg="#555555")
        choice = StringVar(root, value="ttk")
        ttk.Button(buttons, text="Light theme", command=lambda: (choice.set("light"), root.quit())).pack(pady=24)
        ttk.Button(buttons, text="Dark theme", command=lambda: (choice.set("dark"), root.quit())).pack(pady=24)
        buttons.pack(fill=X)
        root.mainloop()
        THEME = choice.get()
        frame.destroy()
        if style == "ctk": 
            frame = Frame(root, bg="#555555")
            Label(frame, text="Choose a theme color", fg="#ffffff", bg="#555555", font=("Calibri", 24)).pack()
            Label(frame, text="Your choices will be saved and will only change theme color. \nYou can change these settings later. ", fg="#ffffff", bg="#555555").pack()
            frame.pack(expand=True, fill=BOTH)
            buttons = Frame(frame, bg="#555555")
            choice = StringVar(root, value="ttk")
            ctk.set_default_color_theme("blue")
            ttk.Button(buttons, text="Blue theme color", command=lambda: (choice.set("blue"), root.quit())).pack(pady=24)
            ctk.set_default_color_theme("dark-blue")
            ttk.Button(buttons, text="Dark blue theme color", command=lambda: (choice.set("dark-blue"), root.quit())).pack(pady=24)
            ctk.set_default_color_theme("green")
            ttk.Button(buttons, text="Green theme color", command=lambda: (choice.set("green"), root.quit())).pack(pady=24)
            buttons.pack(fill=X)
            root.mainloop()
            THEME_COLOR = choice.get()
            frame.destroy()
        SETTINGS["THEME"] = THEME
        try: 
            SETTINGS["theme_color"] = THEME_COLOR
        except: 
            pass
        SETTINGS["style"] = style
        save_settings()
    if SETTINGS["style"] == "ctk" and SETTINGS["THEME"] == "dark": 
        ctk.set_appearance_mode("dark") 
def dark_mode(what): 
    """Makes the entire window in dark mode. """
    for elem in what.winfo_children(): 
        if SETTINGS["style"] == "ctk": 
            try: 
                elem.configure(fg_color="#444444", bg_color="#444444")
            except: 
                pass
            try: 
                elem.configure(text_color="#ffffff")
            except: 
                pass
        # Even in ctk mode, there are still non ctk frames. 
        try: 
            elem.configure(bg="#222222")
        except: 
            pass
        try: 
            elem.configure(fg="#ffffff")
        except: 
            pass

        dark_mode(elem)
    if SETTINGS["style"] == "ctk": 
        ctk.set_default_color_theme(SETTINGS["theme_color"])
def ctk2tk():
    """Wrapper to replace ttk functions to ctk ones, so ttk.Button is ctk.CTkButton"""
    global Label
    global Entry
    ttk.Button = ctk.CTkButton
    Entry = ctk.CTkEntry
    ttk.Combobox = ctk.CTkComboBox
current = []
root = Tk()
root.title("PriceScraper GUI")
root.minsize(600, 400)
top = Frame(root)
center = Frame(root)
bottom = Frame(root)
load_all_settings()
top.pack(fill=X)
center.pack(expand=True, fill=BOTH)
bottom.pack(fill=X)
if SETTINGS.get("THEME") == "dark": 
    dark_mode(root)
show_widgets()
if SETTINGS.get("THEME") == "dark": 
    dark_mode(root)
root.mainloop()