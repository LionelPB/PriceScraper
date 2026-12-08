@echo off
setlocal
REM "setlocal" prevents environment variables like "file" or "command" to stay in the terminal
REM once this script finishes running. 
echo Welcome to the PriceScraper build script. Using Nuitka as compiler doesn't automatically install compilers or open a developer command prompt. 
echo If you want to customize the Python command, use the PYTHONCMD variable. 
echo If you use Nuitka and MSVC isn't used, run this script in the developer command prompt for the Visual Studio version you want to compile with. 

if not defined PYTHONCMD set "PYTHONCMD=python"

choice /c yn /m "Type y to compile the GUI, or n to compile the CLI: "
if errorlevel 2 goto cli
if errorlevel 1 goto gui

:cli
set "file=main.py"
echo --^> Configured to compile CLI
goto askcompiler

:gui
set "file=gui.py"
echo --^> Configured to compile GUI
goto askcompiler

:askcompiler
choice /c yn /m "Type y to compile using Nuitka, or n to compile using PyInstaller: "
if errorlevel 2 goto usepyinstaller
if errorlevel 1 goto usenuitka

:usenuitka
set "command=%PYTHONCMD% -m nuitka --onefile --no-prefer-source-code --enable-plugin=tk-inter --include-data-files=message_template.html=message_template.html --playwright-include-browser=none --include-package=customtkinter --include-package=playwright_stealth %file%"
goto compile

:usepyinstaller
set "command=%PYTHONCMD% -m PyInstaller --onefile --collect-data playwright_stealth --collect-data customtkinter --add-data ^"message_template.html;.^" %file%"
goto compile


:compile
echo Building using command: %command%

%command%
