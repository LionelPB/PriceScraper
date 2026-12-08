"""
A GUI wrapper around `main.py`
"""
from tkinter import *
from tkinter import ttk # Updated widgets. 
from tkinter import TclError
from tkinter import messagebox
from tkinter import scrolledtext

from gui_components.wizard import open_wizard

import threading
import queue
import customtkinter as ctk

import io # To store previews in RAM
import requests # To get previews 
import PIL.Image, PIL.ImageTk # To show previews (default format in Amazon is JPEG). 
import sys
import tkinter.font as tk_font # Adjust title trimming when window resizes. 
import marshal
import os
import main

HEADLESS = main.HEADLESS
BASE_URL = main.BASE_URL
search_events = queue.Queue()
SETTINGS = {}
STAR = "★"
HALFSTAR = "⯪"
EMPTYSTAR = "☆"
CACHE_DIR = "%s/PriceScraper_GUI" % (os.environ.get("temp", "C:/Users/defautuser0/AppData/Local/Temp"))
SETTINGS_FILE = CACHE_DIR + "/PriceScraper_settings.mrshl"
search_cancel_event = None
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
    """Starts an Amazon search in a background thread."""
    global searchThread
    global search_cancel_event

    if search_cancel_event != None:
        search_cancel_event.set()
        set_status("Cancelling...")
        search_text.set("Cancelling...")
        goSearch.configure(state=DISABLED)
        return # Don't search

    text = search.get().lower().strip()
    if len(text) == 0: # Nothing to do
        return

    search_cancel_event = threading.Event()
    goSearch.configure(state=NORMAL)
    search.configure(state=DISABLED)
    search_text.set("Cancel")
    root.update()
    searchThread = threading.Thread(
        target=_search_amazon, 
        args=(text, search_cancel_event, ), 
        daemon=True
    )
    searchThread.start()
def loader_text(newText: str): 
    search_text.set(newText)
def _search_amazon(text, cancel_event):
    try:
        found = main.search_amazon(
            text,
            HEADLESS=HEADLESS,
            BASE_URL=BASE_URL,
            log_callback=lambda message: search_events.put(("log", message)),
            progress_callback=lambda loader, status: search_events.put(("progress", loader, status)),
            cancel_event=cancel_event,
        )
    except main.SearchCancelled:
        search_events.put(("log", "Search cancelled."))
    except Exception as error:
        search_events.put(("error", error))
    else:
        if cancel_event.is_set():
            search_events.put(("log", "Search cancelled."))
        else:
            search_events.put(("results", found))
    finally:
        search_events.put(("finished",))
def _process_search_events():
    while True:
        try:
            event = search_events.get_nowait()
        except queue.Empty:
            break
        if event[0] == "log":
            log(event[1])
        elif event[0] == "progress":
            # Ignore "loader_text" to keep the button label "Cancel"
            set_status(event[2])
        elif event[0] == "results":
            log("Displaying results...")
            show_results(event[1])
        elif event[0] == "error":
            show_error(event[1])
        elif event[0] == "finished":
            loader_text("Search")
            unblock_ui()
    root.after(50, _process_search_events)
def _start_search_event_polling():
    root.after(50, _process_search_events)
def unblock_ui(): 
    global search_cancel_event
    search_cancel_event = None
    search.configure(state=NORMAL)
    goSearch.configure(state=NORMAL)
def show_error(error): 
    set_status("There was an error while fetching result: \n%s" % (error))
colors = ["#000000", "#444444", "#333333", "#222222", "#ffffff", "#222222", "#333333", "#444444"]
bright = colors[0:4]
idx = -1
hover_color = "#00542d"
def _hover(frame): 
    try: 
        frame.configure(bg=hover_color)
    except: 
        pass
    for elem in frame.winfo_children(): 
        if not isinstance(elem, ctk.CTkButton):
            try: 
                elem.configure(bg=hover_color, cursor="hand2")
            except: 
                pass
            try: 
                elem.configure(fg="#ffffff")
            except: 
                pass
        _hover(elem)
    root.after(0, root.update) # If we were ever called from a thread. 
def _leave(frame, orig=None): 
    if orig == None: 
        color, text_color = frame.original_color
    else: 
        color, text_color = orig
    try: 
        frame.configure(bg=color)
    except: 
        pass
    for elem in frame.winfo_children(): 
        if not isinstance(elem, ctk.CTkButton):
            try: 
                elem.configure(bg=color, cursor="")
            except: 
                pass
            try: 
                elem.configure(fg=text_color)
            except: 
                pass
        _leave(elem, (color, text_color)) # The children might not have ".original_color". 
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
    buttons = Frame(contain)
    buttons.pack(fill=X)
    ttk.Button(buttons, text="< Back to search results", command=lambda: show_results(last_results)).pack(side="left", padx=5)
    track = ttk.Button(buttons, text="Add this product to the Tracklist")
    track.configure(command=lambda r=result: (track_untrack(r, track), open_page(frame)))
    track.pack(side="left", padx=5)
    ttk.Button(buttons, text="Show my Tracklist", command=open_tracklist).pack(side="left")
    if result in tracklist: 
        track.configure(text="Remove from Tracklist")
    else:
        track.configure(text="Add this product to the Tracklist")
    set_status("What do you want to do with this product? ")
    product_frm = Frame(container)
    product_frm.pack(expand=True, fill=BOTH)
    img_label = Label(product_frm)
    img_label.pack(pady=5, side="left")
    txt = scrolledtext.ScrolledText(product_frm, # ScrolledText adds a built-in scrollbar
               highlightthickness=0,
               relief="flat", 
               cursor="", 
               selectforeground="#ffffff", 
               selectbackground="#000000",
               foreground="#000000" if SETTINGS["THEME"] == "light" else "#ffffff",
               background="#ffffff" if SETTINGS["THEME"] == "light" else "#000000",
               font=("Segoe UI Light", 12), 
               wrap="word", 
               height=12,
               )
    txt.tag_configure("title", font=("Segoe UI Light", 18, "bold"))
    txt.tag_configure("subtitle", font=("Segoe UI Light", 16, "italic"))
    txt.tag_configure("nocolorrating", font=("Segoe UI Symbol", 14))
    txt.tag_configure("rating", font=("Segoe UI Symbol", 14), foreground="#f5b301") # Font supporting UTF-8 stars.
    txt.insert(END, result["title"], ("title",))
    txt.insert(END, "\n")
    txt.insert(END, result["subtitle"], ("subtitle",))
    txt.insert(END, "\n\n" + result["description"] + "\n\n")
    try:
        rating = result["rating"]
        txt.insert(END, "%s out of 5 " % (rating["stars"]), "nocolorrating")
        rating_value = float(rating["stars"])
        if not 0 <= rating_value <= 5:
            raise ValueError("Rating must be between 0 and 5.")
        full_stars = int(rating_value)
        half_stars = int(rating_value - full_stars >= 0.5)
        stars = (
            STAR * full_stars
            + HALFSTAR * half_stars
            + EMPTYSTAR * (5 - full_stars - half_stars)
        )
        ratings_count = rating.get("ratings")
        txt.insert(END, stars, ("rating"))
        txt.insert(END, " %s global ratings" % (ratings_count) if ratings_count is not None else " Ratings count unavailable", "nocolorrating")
    except:
        stars = "Ratings unavailable"
    txt.configure(state=DISABLED)
    txt.pack(fill=X, side="left")
    txt.see("0.0")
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
    if protected == None: # Normal search
        last_results = found
    set_status("Search results: ")
    for elem in container.winfo_children(): 
        if elem != protected: 
            elem.destroy()
    done = 0
    frms = []
    for result in found: 
        idx = idx + 1
        try: 
            color = colors[idx]
        except: 
            idx = -1
            color = colors[idx]
        text_color = "#ffffff" if color in bright else "#000000"
        frame = Frame(container, bg=color)
        frame.bind("<Enter>", lambda evt, frm=frame: _hover(frm))
        frame.bind("<Leave>", lambda evt, frm=frame: _leave(frm))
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
        subtitle_label = Label(text, text=result["subtitle"], font=("Calibri", 14, "italic"), bg=color, fg=text_color, anchor="w")
        subtitle_label.pack(fill=X)
        desc_lbl = Label(text, text=trim(result["description"], 120), font=("Calibri", 11), bg=color, fg=text_color, anchor="w")
        desc_lbl.pack(fill=X)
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
        subtitle_label.bind("<Button-1>", lambda evt, frm=frame: open_page(frm))
        desc_lbl.bind("<Button-1>", lambda evt, frm=frame: open_page(frm))
        if callback != None: 
            callback_frame = Frame(text)
            callback_frame.pack(fill=X)
            callback(callback_frame, result)
            _leave(frame)
        done = done + 1
        frms.append(frame)
    root.after(440, update_trim)
    if SETTINGS["THEME"] == "dark": 
        dark_mode(root)
        for frm in frms:
            root.update()
            _hover(frm)
            root.update()
            _leave(frm)

def update_trim(evt=None): 
    """Adjusts trimming based on widget size. """
    f = tk_font.Font(family="Calibri", size=16)
    for frame in container.winfo_children():
        if not isinstance(frame, Label) and not isinstance(frame, ctk.CTkLabel):
            continue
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
        return string # If it fits, no need to trim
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
        pass # Last results may still be downloading, and user has clicked on a product, so everything got destroyed but the image is cached anyways. 
    root.update()
def update_tracklist(): 
    elems = len(tracklist)
    add = "s"
    if elems == 1: 
        add = ""
    tracklist_counter.set("%s element%s in the Tracklist" % (elems, add))
def _search_key(evt):
    if search.cget("state") == "disabled": # Don't search if currently searching
        return
    if evt.keysym == "Return":
        search_products()
def _mousewheel_scroll(evt):
    widget = evt.widget
    while widget is not None and widget is not scroll_canvas:
        widget = getattr(widget, "master", None)
    if widget is None:
        return

    number = getattr(evt, "num", None)
    delta = 120 if number == 4 else -120 if number == 5 else getattr(evt, "delta", 0)
    if delta == 0:
        return "break"
    lines = min(4, max(1, abs(delta) // 120))
    scroll_canvas.yview_scroll(-lines if delta > 0 else lines, "units")
    return "break"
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
    if SETTINGS["style"] == "ctk":
        search = ctk.CTkEntry(top, width=100)
    else:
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
    scroll_canvas.bind_all("<MouseWheel>", _mousewheel_scroll)
    scroll_canvas.bind_all("<Button-4>", _mousewheel_scroll)
    scroll_canvas.bind_all("<Button-5>", _mousewheel_scroll)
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
    settings_btn = ttk.Button(bottom, text="Settings", command=open_settings)
    settings_btn.pack(side=RIGHT)
    update_tracklist()
def open_settings():
    for elem in container.winfo_children(): 
        elem.destroy()
    set_status("Settings")
    theme_group = LabelFrame(container, text="Theme settings")
    Label(theme_group, text="Remove the theme file to apply a new theme: ").pack(side=LEFT)
    ttk.Button(theme_group, text="Choose a new theme", command=reset_theme).pack(side=LEFT)
    theme_group.pack()
    help_group = LabelFrame(container, text="Help")
    Label(help_group, text="Learn how to use PriceScraper: ").pack(side=LEFT)
    ttk.Button(help_group, text="Learn >>", command=lambda: open_wizard(root, close_wizard)).pack(side=LEFT)
    help_group.pack()
def close_wizard():
    global top
    global center
    global bottom
    for elem in root.winfo_children(): 
        elem.destroy()
        
    top = Frame(root)
    center = Frame(root)
    bottom = Frame(root)

    top.pack(fill=X)
    center.pack(expand=True, fill=BOTH)
    bottom.pack(fill=X)

    show_widgets()
def reset_theme(): 
    global SETTINGS
    global top
    global center
    global bottom
    import importlib

    importlib.reload(ttk) # It reloads ttk to overwrite changes made by "ctk2tk"
    try: 
        os.remove(SETTINGS_FILE) # No settings file -> Will ask for settings on restart
    except:
        pass # Maybe not there
    for elem in root.winfo_children():
        elem.destroy()
    SETTINGS = {} # If can't load settings, and there are no settings, it will ask the user for a theme. 
    load_all_settings() # Will see no settings, and will ask the user. 
    top = Frame(root)
    center = Frame(root)
    bottom = Frame(root)
    top.pack(fill=X)
    center.pack(expand=True, fill=BOTH)
    bottom.pack(fill=X)
    show_widgets()
    messagebox.showinfo("Restart PriceScraper", "PriceScraper will automatically close. Please relaunch it manually to see the chosen theme. ")
    sys.exit()
def set_status(status): 
    text_status.set(status)
def clear(): 
    """Clears the scrollable frame. Must be called from the main thread. """
    for elem in canvas_frame.winfo_children(): 
        elem.destroy()
    root.update()
def _all_items_tracked():
    return bool(tracklist) and len(tracklist) == len(current) and all(item in current for item in tracklist)
def open_tracklist(): 
    """Shows the current tracking items. """
    for elem in container.winfo_children(): 
        elem.destroy()
    cont = Frame(container)
    Label(cont, text="The Tracklist tracks the prices of the added products and notifies you when their price gets below a ceiling. ").pack()
    buttons = Frame(cont)
    buttons.pack(fill=X)
    ttk.Button(buttons, text="< Show results from my last search", command=lambda: show_results(last_results)).pack(side="left", padx=5)
    ttk.Button(buttons, text="Price history >").pack(side="left", padx=5)
    te = ttk.Button(buttons, text="Track everything")
    te.pack(side="left", padx=5)
    if tracklist != [] or current != []:
        if _all_items_tracked():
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
    else:
        te.configure(state=DISABLED)
    cont.pack(fill=X)
    if tracklist == []: # Empty!
        set_status("Your Tracklist is empty. \n Search products, click on them, \n add them to the Tracklist and come back here. ")
    else: 
        show_results(tracklist, cont, choose_times)
        set_status("Contents of my Tracklist")
    if SETTINGS["THEME"] == "dark": 
        dark_mode(root)
    scroll_to_top()
def _parse_price(value):
    """Convert a displayed price to a number, or return None if unavailable."""
    price = str(value).replace("\xa0", " ").strip()
    if not price or price.lower().startswith("not"):
        return None

    price = "".join(char for char in price if char.isdigit() or char in ".,-")
    if not any(char.isdigit() for char in price):
        return None

    if "," in price and (price.rfind(",") > price.rfind(".") or "." not in price):
        if len(price) - price.rfind(",") <= 3:
            price = price.replace(".", "").replace(",", ".")
        else:
            price = price.replace(",", "")
    else:
        price = price.replace(",", "")

    try:
        return float(price)
    except ValueError:
        return None
def track_all(button): 
    if _all_items_tracked():
        for item in tracklist: 
            start_tracking(button, item)
    else: 
        for item in tracklist: 
            if item not in current: 
                start_tracking(button, item)
    open_tracklist()
def choose_times(frame, result): 
    interval_frm = Frame(frame)
    interval_frm.pack(fill=X)
    Label(interval_frm, text="Interval in hours to wait between price checks: ").grid(row=0, column=0)
    state = NORMAL
    if result in current: 
        state = DISABLED # Running, so no changes allowed. 
    check_interval = IntVar(root)
    if result.get("interval", None) != None:
        check_interval.set(result["interval"])
    else:
        check_interval.set(6) # Check twice per day. That should be enough. 
    spin = ttk.Spinbox(interval_frm, state=state, textvariable=check_interval, from_=1, to=72, increment=1)
    spin.grid(row=0, column=1)
    result["interval"] = check_interval.get()

    ceiling_frame = Frame(frame)
    ceiling_frame.pack(fill=X)
    Label(ceiling_frame, text="Price ceiling (to be notified if price is the following or lower): ").grid(row=0, column=0)
    state = NORMAL
    if result in current: 
        state = DISABLED # Running, so no changes allowed. 
    ceiling = result.get("ceiling")
    if ceiling is None:
        ceiling = _parse_price(result.get("price", ""))
        if ceiling is not None and ceiling - 5 > 0:
            ceiling -= 5
    else:
        ceiling = _parse_price(ceiling)
    if ceiling == None:
        ceiling = ""
    ceiling_value = StringVar(root, value=str(ceiling))
    ceiling_spin = ttk.Spinbox(
        ceiling_frame,
        state=state,
        textvariable=ceiling_value,
        from_=1,
        to=1000000,
        increment=0.01,
        format="%.2f",
    )
    ceiling_spin.grid(row=0, column=1)
    if ceiling != "" and result.get("ceiling") is None:
        result["ceiling"] = ceiling

    b = ttk.Button(frame, text="Start tracking for this item")
    b.configure(command=lambda: (
        _update_interval(result, check_interval),
        _update_interval(result, ceiling_value, "ceiling"),
        start_tracking(b, result),
        open_tracklist(),
    ))
    check_interval.trace_add("write", lambda *args, res=result, ci=check_interval: _update_interval(res, ci))
    ceiling_value.trace_add("write", lambda *args, res=result, cv=ceiling_value: _update_interval(res, cv, "ceiling"))
    b.pack(anchor="w")
    b.result = result
    if result in current: 
        b.configure(text="Stop tracking")
    else: 
        b.configure(text="Start tracking")
    remove_fromTracklist = ttk.Button(frame, text="Remove from Tracklist", command=lambda r=result: remove_itemFromTracklist(r))
    remove_fromTracklist.pack(anchor="w")
def remove_itemFromTracklist(result):
    if messagebox.askyesno("Remove from Tracklist", "Are you sure you want to remove \"%s\" from the Tracklist?" % (result["title"])):
        if result in current:
            current.remove(result)
        if result in tracklist:
            tracklist.remove(result)
        update_tracklist()
        open_tracklist()
def _update_interval(result, check_interval, value: str = "interval"):
    try:
        new_value = float(check_interval.get()) if value == "ceiling" else int(check_interval.get())
        if new_value < 1:
            new_value = 1
            check_interval.set(new_value)
        if result.get(value) != new_value:
            result[value] = new_value
            print("Successfully updated %s for \"%s\" to %s" % (value, result["title"], new_value))
    except (TclError, ValueError, TypeError):
        pass # The spinbox may be temporarily empty while the user edits it.
def start_tracking(btn, result): 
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
    if SETTINGS.get("style") == "ctk":
        ctk2tk()
        ctk.set_appearance_mode(SETTINGS["THEME"])
        ctk.set_default_color_theme(SETTINGS.get("theme_color", "blue"))
def dark_mode(what): 
    """Makes the entire window in dark mode. """
    for elem in what.winfo_children(): 
        if SETTINGS["style"] == "ctk" and not isinstance(elem, ctk.CTkButton): 
            try: 
                elem.configure(fg_color="#444444", bg_color="#444444")
            except: 
                pass
            try: 
                elem.configure(text_color="#ffffff")
            except: 
                pass
        # Even in ctk mode, there are still non-ctk frames. 
        if isinstance(elem, ctk.CTkButton): 
            continue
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
    ttk.Button = ctk.CTkButton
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
_start_search_event_polling()
root.mainloop()
