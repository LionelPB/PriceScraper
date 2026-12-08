# PriceScraper
[![License](https://img.shields.io/badge/license-PolyForm%20Perimeter%201.0.1-blue)](LICENSE)

A smart tool to watch in real time the current price
of **any** Amazon product. You have to enter the Amazon product URL and the ceiling price if you choose to use the CLI. 
If you want already compiled executables, see the [Releases page](https://github.com/LionelPB/PriceScraper/releases). Minimal OS requirements: Windows 10 x64 or later. 
## Setup
PriceScraper comes with an integrated GUI. For precompiled executables, see the [Releases page](https://github.com/LionelPB/PriceScraper/releases). 
To run it, ensure you have Python 3 installed (and added to PATH). 
### Clone the repository: 
```bash
git clone https://github.com/LionelPB/PriceScraper
cd PriceScraper
```
### Install dependencies
*The `python3` command generally opens the Microsoft Store under Windows. If it says Python isn't installed through the Microsoft Store, use `python` or `py` instead*
Run this command in the *PriceScraper* folder. 
```bash
setup.cmd
```
This will ensure all dependencies are installed. 
### Run PriceScraper
To run the CLI version of PriceScraper: 
```bash
python3 main.py
```
If you want to run the GUI version: 
```bash
python3 gui.py
```
From the GUI, you'll be able to search Amazon products without having to copy and paste URLs in a terminal. 
## Build an EXE
*All these commands must be run inside the `PriceScraper` folder*

You can use the following command to turn the **CLI** into a portable EXE:
```bash
pyinstaller --onefile --collect-data playwright_stealth --add-data "message_template.html;." main.py
```
You can use the following command to turn the **GUI** into a portable EXE:
```bash
pyinstaller --onefile --collect-data playwright_stealth --collect-data customtkinter --add-data "message_template.html;." gui.py
```
If PyInstaller is not installed run:
```bash
pip install pyinstaller
```
However the final executable will be really big (~80MB).
You have another way of doing it to shrink the executable, which gave me a final executable of ~45MB, almost half the size of the PyInstaller executable:
1. Install Nuitka and `zstandard` for even smaller executables:
```bash
pip install nuitka zstandard
```
2. Run the compilation command for the CLI:
```bash
python3 -m nuitka --onefile --no-prefer-source-code --include-data-files=message_template.html=message_template.html --playwright-include-browser=none --include-package=playwright_stealth main.py
```
You can also compile the GUI:
```bash
python3 -m nuitka --onefile --no-prefer-source-code --enable-plugin=tk-inter --include-data-files=message_template.html=message_template.html --playwright-include-browser=none --include-package=customtkinter --include-package=playwright_stealth gui.py
```
Explanation:
- `--onefile` makes a single executable
- `--no-prefer-source-code` prefers already compiled code (`.pyd` for Windows, `.so` for Linux and `.dylib` for macOS) over compiling existing source files from scratch when both exist side-by-side. This is Nuitka's default behavior, but this flag suppresses Nuitka's warning that recompiling from source is also possible
- `--enable-plugin=tk-inter` bundles Tkinter (absolutely required for `gui.py`, **not necessary for `main.py`**)
- `--include-data-files=message_template.html=message_template.html` includes the file `message_template.html` under the name `message_template.html` in the EXE (you could name it something different) so you don't need the EXE to be in the `PriceScraper` folder
- `--playwright-include-browser=none` tells Nuitka to avoid including any browser, since PriceScraper uses preinstalled browsers. You should see `Nuitka-Plugins:playwright: Including browsers: none` with no browsers listed after, meaning it won't bundle ~150MB of Chromium but will rather use the preinstalled browsers
- `--include-package=customtkinter` ensures Nuitka bundles CustomTkinter JSON themes so CustomTkinter can be used. **Required** for `gui.py`, **unnecessary** for `main.py`
- `--include-package=playwright_stealth` ensures Nuitka bundles the required JavaScript files for playwright-stealth
- `main.py`/`gui.py` is the actual Python file to compile. 

While running, you'll see some warnings, like `Not including 'PIL.ImageQt' automatically in order to avoid bloat...` (but that warning is OK since we don't use PyQt/PySide).

Nuitka also creates (and doesn't remove) build folders, like `gui.build`, `gui.dist` and `gui.onefile-build` (though exact name depends on the Python file compiled). Once Nuitka is finished compiling, it's safe to remove them. 

Remember to use `python` if `python3` does not work. 
This will be really slow since it has to track all dependencies, translate the code to C, and compile it. If you have no C compilers installed, Nuitka will prompt you. You have two options:
1. MinGW
    - It will download and install (only for Nuitka, not for the computer) the correct version of MinGW and use its bundled GCC
2. MSVC
    - **Exclusively for Windows** even though MSVC is faster than other compilers (only under Windows)
    - You must provide your own MSVC (install Visual Studio Build Tools)
    - If you have Python 3.11.x or newer, the oldest Build Tools you can use is Visual Studio Build Tools 2022 (with MSVC 143)
    - You must run the command in the `Developer Command Prompt for VS <XXXX>`
    - You must add `--msvc=latest` at the end of the command so Nuitka uses MSVC
    - You can also specify the MSVC version. For instance you can make Nuitka use MSVC 143 by adding `--msvc=14.3`. 

You can also use the `build_pricescraper.cmd` file so it runs commands for you. 

### Note for MSVC (compiler and interpreter bitness issue ignoring MSVC)
If Nuitka complains about the compiler (it says it ignored the compiler), it's probably because your Python installation is x64 and the compiler is x86 (32-bit). In that case, open the `x64 Native Tools Developer Command Prompt for VS <XXXX>` and rerun the same command in the `PriceScraper` folder.

### Important speed note
The first time you compile using Nuitka, it'll be really slow (~300 files to compile), but Nuitka caches all those files, so next time you recompile, Nuitka will use the cached compiled files and will only recompile files that changed. You can always download already built releases (which are compiled with Nuitka, not PyInstaller)

PyInstaller will be faster, since it only turns the code into bytecode (`.pyc` files, like what you can find in `__pycache__` folders) and zips it onto a single file, with a bootstrapper without compiling anything. 

Since this project needs Playwright which is massive, expect compilation and source code generation to be really slow. 
## Compatibility
While I tried to ensure the scripts work with (almost) every web site, there can still be some that this tool
won't be able to extract prices from. If you think the web site has CAPTCHAs, disable the **HEADLESS** flag
to see the browser window. From then on, just complete the CAPTCHA to continue before the timeout. 
## AgentMail: Obtain API key
- To create an AgentMail account, go to [Agent Mail](https://www.agentmail.to/) and create your account. 
- You'll then have to specify your inbox email address (not your real email address, your bot's email address). 
- Once done, go to **[API keys](https://console.agentmail.to/dashboard/api-keys)** and click **Create API key**. 
- In the dialog that will open, choose a name for your bot. **IMPORTANT**: In *Scope*, choose *No scope*, and make sure *Restrict permissions* is not checked. 
    - Once you create your API key, copy it and set the **AGENTMAIL_APIKEY** variable in *main.py* to the API key. *NOTE*: Once you close the dialog, you will not be able to see the API key again. 
## TODOs

- [x] Add GUI for simple use:
    - [ ] Runs `main.py` with environment variables defined by `gui.py` (the GUI)
    - [ ] Enables the user to set the `INTERVAL` variable for customized refresh rate.
- [ ] In `main.py`, try to use the `INTERVAL` environment variable instead of hardcoding  
