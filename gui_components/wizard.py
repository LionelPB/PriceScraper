"""
Defines simple wizards for the PriceScraper GUI.
"""
import math
import re
from tkinter import *
from tkinter import ttk
from tkinter import scrolledtext
from tkinter.messagebox import askyesno
try:
    from . import tutorials
except: 
    import tutorials

def open_wizard(container, done_handler):
    for elem in container.winfo_children(): 
        elem.destroy()
    wiz = Wizard(container, done_handler)
    wiz.pack(expand=True, fill=BOTH)
    for page in tutorials.pages:
        pg = Page(wiz.page_frame, title=page["title"], text=page["content"])
        wiz.add(pg)
class Page(Frame):
    def __init__(self, master: Frame, title: str = "Page title", text: str = "Content", *args, **kwargs):
        super().__init__(master, *args, **kwargs)
        self.master = master
        self.text = scrolledtext.ScrolledText(self, # ScrolledText adds a built-in scrollbar
                highlightthickness=0,
                relief="flat", 
                cursor="", 
                selectforeground="#ffffff", 
                selectbackground="#000000",
                foreground="#000000",
                background=self.master.cget("background"),
                font=("Segoe UI", 12), 
                wrap="word", 
                height=12
                )
        self.text.tag_configure("h1", font=("Segoe UI Light", 18))
        self.text.tag_configure("h2", font=("Segoe UI Light", 14))
        self.text.tag_configure("italic", font=("Segoe UI", 12, "italic"))
        self.text.tag_configure("bold", font=("Segoe UI", 12, "bold"))

        markdown_title = title if title.startswith(("# ", "## ")) else "# " + title
        self._parse_asMarkdown(markdown_title + "\n" + text)
        self.text.configure(state=DISABLED)
        self.text.pack(fill=BOTH, expand=True)
    def _parse_asMarkdown(self, markdown):
        """Render Wizard Markdown Engine (WME) markup in the page text widget."""
        inline_pattern = re.compile(r"(\*\*.+?\*\*|\*.+?\*)")

        def insert_inline(text, heading_tag=None):
            position = 0
            for match in inline_pattern.finditer(text):
                if match.start() > position:
                    tags = (heading_tag,) if heading_tag else ()
                    self.text.insert(END, text[position:match.start()], tags)
                markup = match.group()
                inline_tag = "bold" if markup.startswith("**") else "italic"
                content = markup[2:-2] if inline_tag == "bold" else markup[1:-1]
                tags = tuple(tag for tag in (heading_tag, inline_tag) if tag)
                self.text.insert(END, content, tags)
                position = match.end()
            if position < len(text):
                tags = (heading_tag,) if heading_tag else ()
                self.text.insert(END, text[position:], tags)

        lines = markdown.splitlines()
        for index, line in enumerate(lines):
            heading_tag = None
            if line.startswith("## "):
                heading_tag, line = "h2", line[3:]
            elif line.startswith("# "):
                heading_tag, line = "h1", line[2:]

            end_header = line.find("<endheader>") if heading_tag else -1
            if end_header >= 0:
                insert_inline(line[:end_header], heading_tag)
                insert_inline(line[end_header + len("<endheader>"):])
            else:
                insert_inline(line, heading_tag)
            if index < len(lines) - 1:
                next_line = lines[index + 1]
                next_is_heading = next_line.startswith(("# ", "## "))
                is_heading = heading_tag is not None and end_header < 0
                if not line.strip() or is_heading or next_is_heading or not next_line.strip():
                    self.text.insert(END, "\n")
                else:
                    self.text.insert(END, " ")
class Wizard(Frame):
    def __init__(self, master: Tk, close_handler: callable, *args, **kwargs):
        super().__init__(master, *args, **kwargs)
        self.master = master
        self.index = 0
        self.close_handler = close_handler
        self.pages = []
        self.page = None
        self.animating = False
        self.animation_job = None
        self.slider_job = None
        self.pending_seek = None
        self.wheel_steps = 0
        self.wheel_job = None
        self.page_frame = Frame(self)
        self.bottom = Frame(self)
        self.next = ttk.Button(self.bottom, text="Next", command=self.next_page)
        self.prev = ttk.Button(self.bottom, text="Previous", command=self.prev_page)
        self.cancel = ttk.Button(self.bottom, text="Close wizard", command=self.close)
        self.page_number = DoubleVar(self, value=1)
        self.page_seek = ttk.Scale(
            self.bottom, from_=1, to=1, length=140,
            variable=self.page_number, command=self._preview_seek
        )
        self.page_seek.bind("<Button-1>", self._click_slider_to_pointer)
        self.page_seek.bind("<B1-Motion>", self._drag_slider_to_pointer)
        self.page_count = ttk.Label(self.bottom, text="Page 0 / 0")
        self.page_count.pack(side=LEFT, padx=(5, 2))
        self.page_seek.pack(side=LEFT, fill=X, expand=True, padx=5)
        self.next.pack(side=RIGHT, padx=5)
        self.cancel.pack(side=RIGHT, padx=5)
        self.prev.pack(side=RIGHT, padx=5)
        self.page_frame.pack(fill=BOTH, expand=True)
        self.bottom.pack(fill=X)
        self._update_navigation_buttons()
        self.update()
    def _update_navigation_buttons(self, sync_slider=True):
        state = NORMAL if self.pages else DISABLED
        self.prev.configure(state=state)
        self.next.configure(state=state)
        self.page_seek.configure(state=state, to=max(len(self.pages), 1))
        if sync_slider:
            self.page_number.set(self.index + 1 if self.pages else 1)
            self.page_count.configure(
                text="Page %s / %s" % (self.index + 1 if self.pages else 0, len(self.pages))
            )
    def update_currentPage(self, direction=0):
        new_page = self.pages[self.index]
        old_page = self.page
        if old_page == new_page:
            return
        self.page = new_page
        if old_page is None or direction == 0:
            if old_page is not None:
                old_page.pack_forget()
            new_page.pack(side=TOP, fill=BOTH, expand=True)
            return

        self.animating = True
        width = max(self.page_frame.winfo_width(), 1)
        old_page.pack_forget()
        new_page.pack_forget()
        old_page.place(x=0, y=0, relwidth=1, relheight=1)
        new_page.place(x=direction * width, y=0, relwidth=1, relheight=1)

        def animate(step=0):
            progress = step / 12
            eased = progress * progress * (3 - 2 * progress)
            distance = int(width * eased)
            old_page.place_configure(x=-direction * distance)
            new_page.place_configure(x=direction * (width - distance))
            if step < 12:
                self.animation_job = self.after(15, lambda: animate(step + 1))
            else:
                old_page.place_forget()
                new_page.place_forget()
                new_page.pack(side=TOP, fill=BOTH, expand=True)
                self._finish_animation()

        animate()
    def _finish_animation(self):
        self.animating = False
        self.animation_job = None
        target = self.pending_seek
        self.pending_seek = None
        if target is None:
            return
        if target == self.index:
            return
        direction = 1 if target > self.index else -1
        self.index = target
        self._update_navigation_buttons(sync_slider=False)
        self.update_currentPage(direction=direction)
    def _bounce_page(self, direction):
        if self.page is None:
            return
        self.animating = True
        width = max(self.page_frame.winfo_width(), 1)
        distance = max(width // 5, 1)
        self.page.pack_forget()
        self.page.place(x=0, y=0, relwidth=1, relheight=1)

        def animate(step=0):
            offset = int(distance * math.sin(math.pi * step / 16))
            self.page.place_configure(x=-direction * offset)
            if step < 16:
                self.animation_job = self.after(15, lambda: animate(step + 1))
            else:
                self.page.place_forget()
                self.page.pack(side=TOP, fill=BOTH, expand=True)
                button = self.next if direction > 0 else self.prev
                button.configure(state=DISABLED)
                self._finish_animation()

        animate()
    def prev_page(self):
        if self.animating or not self.pages:
            return
        if self.index == 0:
            self._bounce_page(direction=-1)
            return
        self.index -= 1
        self._update_navigation_buttons()
        self.update_currentPage(direction=-1)
    def next_page(self):
        if self.animating or not self.pages:
            return
        if self.index == len(self.pages) - 1:
            self._bounce_page(direction=1)
            return
        self.index += 1
        self._update_navigation_buttons()
        self.update_currentPage(direction=1)
    def seek_page(self, event=None):
        if not self.pages:
            self._update_navigation_buttons()
            return "break"
        try:
            target = int(float(self.page_number.get()) + 0.5) - 1
        except (TypeError, ValueError):
            self._update_navigation_buttons()
            return "break"
        target = max(0, min(target, len(self.pages) - 1))
        if self.animating:
            self.pending_seek = target
            return "break"
        if target == self.index:
            if event is not None:
                self.page_number.set(self.index + 1)
                self.page_count.configure(
                    text="Page %s / %s" % (self.index + 1, len(self.pages))
                )
            return "break"
        direction = 1 if target > self.index else -1
        self.index = target
        self._update_navigation_buttons(sync_slider=False)
        self.update_currentPage(direction=direction)
        return "break"
    def _preview_seek(self, value):
        if self.pages:
            page_number = max(1, min(int(float(value) + 0.5), len(self.pages)))
            self.page_count.configure(
                text="Page %s / %s" % (page_number, len(self.pages))
            )
            self.seek_page()
    def _slider_value_at(self, event):
        if not self.pages:
            return None
        inset = max(self.page_seek.winfo_height() // 2, 1)
        travel = max(self.page_seek.winfo_width() - 2 * inset, 1)
        fraction = max(0, min(1, (event.x - inset) / travel))
        return 1 + fraction * (len(self.pages) - 1)
    def _click_slider_to_pointer(self, event):
        target = self._slider_value_at(event)
        if target is None:
            return "break"
        if self.slider_job is not None:
            self.after_cancel(self.slider_job)
            self.slider_job = None
        start = self.page_number.get()

        def animate(step=1):
            progress = step / 12
            eased = progress * progress * (3 - 2 * progress)
            value = start + (target - start) * eased
            self.page_number.set(value)
            self._preview_seek(value)
            if step < 12:
                self.slider_job = self.after(15, lambda: animate(step + 1))
            else:
                self.slider_job = None

        animate()
        return "break"
    def _drag_slider_to_pointer(self, event):
        target = self._slider_value_at(event)
        if target is None:
            return "break"
        if self.slider_job is not None:
            self.after_cancel(self.slider_job)
            self.slider_job = None
        self.page_number.set(target)
        self._preview_seek(target)
        return "break"
    def _wheel_page(self, event):
        number = getattr(event, "num", None)
        delta = getattr(event, "delta", 0)
        direction = -1 if number == 4 or delta > 0 else 1 if number == 5 or delta < 0 else 0
        if direction:
            self.wheel_steps = direction
            if self.wheel_job is not None:
                self.after_cancel(self.wheel_job)
            self.wheel_job = self.after(220, self._drain_wheel)
        return "break"
    def _drain_wheel(self):
        self.wheel_job = None
        if not self.wheel_steps:
            return
        if self.animating:
            self.wheel_job = self.after(30, self._drain_wheel)
            return
        direction = 1 if self.wheel_steps > 0 else -1
        self.wheel_steps -= direction
        old_index = self.index
        if direction > 0:
            self.next_page()
        else:
            self.prev_page()
        if self.index == old_index:
            self.wheel_steps = 0
        elif self.wheel_steps:
            self.wheel_job = self.after(260, self._drain_wheel)
    def close(self):
        for job in (self.wheel_job, self.animation_job, self.slider_job):
            if job is not None:
                self.after_cancel(job)
        self.destroy()
        self.close_handler()
    def add(self, page: Page):
        self.pages.append(page)
        self._update_navigation_buttons()
        for widget in (self.page_frame, page, page.text):
            widget.bind("<MouseWheel>", self._wheel_page, add="+")
            widget.bind("<Button-4>", self._wheel_page, add="+")
            widget.bind("<Button-5>", self._wheel_page, add="+")
        if len(self.pages) == 1:
            self.update_currentPage()

if __name__ == "__main__":
    tk = Tk()
    tk.title("Wizard")
    from tkinter import messagebox
    if messagebox.askyesno("Choose what to open", "What do you want to open? \n1. The PriceScraper tutorial (select Yes)\n2. The Markdown rendering demo (answer No)") == True:
        open_wizard(tk, tk.destroy)
    else:
        wiz = Wizard(tk, close_handler=tk.destroy)
        pg = Page(wiz.page_frame, title="Page 1 of 10",
                  text="""
The Wizard Markdown Engine (WME) provides basic Markdown functionality.
For instance, there are 2 types of headers:
# Biggest header
And the smaller one:
## Smaller header
WME also supports **bold text**, *italic* and can stop headers and switch to normal text using
the special <endheader> tag *without needing a newline between the header and the normal text*. Example:
# Big header <endheader>turns into normal text

This way text can change of size without needing a newline. Go to the next page to see where it's used.

""",
                  )
        wiz.add(pg)
        for x in range(9):
            pg = Page(wiz.page_frame, title="Page %s of 10" % (x + 2), 
                    # The ORIGINAL lorem ipsum
                    text="## Neque porro quisquam est, <endheader>qui dolorem ipsum quia dolor sit amet, consectetur, adipisci velit, sed quia non numquam eius modi tempora incidunt ut labore et dolore magna aliquam quaerat voluptatem. Ut enim ad minima veniam, quis nostrum exercitationem ullam corporis suscipit laboriosam, nisi ut aliquid ex ea commodi consequatur? Quis autem vel eum iure reprehenderit qui in ea voluptate velit esse quam nihil molestiae consequatur, vel illum qui dolorem eum fugiat quo voluptas nulla pariatur? At vero eos et accusamus et iusto odio dignissimos ducimus qui blanditiis praesentium voluptatum deleniti atque corrupti quos dolores et quas molestias excepturi sint occaecati cupiditate non provident, similique sunt in culpa qui officia deserunt mollitia animi, id est laborum et dolorum fuga.\n\n" + " " * 80 + "*[De finibus bonorum et malorum, Marcus Tullius Cicero]*" + "\n\n# N<endheader>or again is there anyone who loves or pursues or desires to obtain pain of itself, because it is pain, but occasionally circumstances occur in which toil and pain can procure him some great pleasure. To take a trivial example, which of us ever undertakes laborious physical exercise, except to obtain some advantage from it? But who has any right to find fault with a man who chooses to enjoy a pleasure that has no annoying consequences, or one who avoids a pain that produces no resultant pleasure? On the other hand, we denounce with righteous indignation and dislike men who are so beguiled and demoralized by the charms of pleasure of the moment, so blinded by desire, that they cannot foresee the pain and trouble that are bound to ensue; and equal blame belongs to those who fail in their duty through weakness of will, which is the same as saying through shrinking from toil and pain.\n\n" + " " * 75 + "**[On the Ends of Good and Evil, Marcus Tullius Cicero]**"
                    )
            wiz.add(pg)
        wiz.pack(fill=BOTH, expand=True)
    tk.mainloop()