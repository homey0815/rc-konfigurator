@echo off
rem ==========================================================================
rem  RC-Konfigurator - Start per Doppelklick
rem  Erster Start: legt .venv an und installiert alles (einige Minuten).
rem  Danach: Oberflaeche im Browser. "start.bat menue" bzw. konsole.bat
rem  oeffnet stattdessen das Konsolenmenue.
rem ==========================================================================
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
title RC-Konfigurator
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "VPY=%CD%\.venv\Scripts\python.exe"

if not exist "%VPY%" call :einrichten || goto :ende
if not exist ".venv\installiert.txt" (
    call :installieren || goto :ende
    echo.
    pause
)
if /i "%~1"=="menue" goto :menue

:oberflaeche
cls
echo.
echo  RC-Konfigurator wird gestartet. Der Browser oeffnet sich gleich.
echo  Dieses Fenster offen lassen, solange du arbeitest.
"%VPY%" -m rckonfig ui
if errorlevel 1 (
    echo.
    echo  Start fehlgeschlagen. Meldung oben pruefen oder "Installation aktualisieren"
    echo  ueber konsole.bat ausfuehren.
    pause
)
goto :eof

:menue
cls
echo.
echo  ============================================
echo     RC-Konfigurator
echo  ============================================
echo.
echo    [1]  Felge erzeugen
echo    [2]  Alle Beispiel-Felgen erzeugen
echo    [3]  Toleranztest (Kalibrierkoerper)
echo    [4]  Bibliothek anzeigen
echo    [5]  Bibliothek pruefen
echo    [6]  Ausgabeordner oeffnen
echo    [7]  Tests ausfuehren
echo    [8]  Installation aktualisieren
echo    [9]  Oberflaeche im Browser starten
echo    [0]  Beenden
echo.
choice /c 1234567890 /n /m "  Auswahl: "
set "taste=%errorlevel%"
if "%taste%"=="1" call :felge
if "%taste%"=="2" call :alle_felgen
if "%taste%"=="3" call :toleranztest
if "%taste%"=="4" call :rk bibliothek liste
if "%taste%"=="5" call :rk bibliothek pruefen
if "%taste%"=="6" call :ausgabe_oeffnen
if "%taste%"=="7" "%VPY%" -m pytest -q
if "%taste%"=="8" call :installieren
if "%taste%"=="9" goto :oberflaeche
if "%taste%"=="10" goto :eof
echo.
pause
goto :menue


rem ------------------------------------------------------------------ Aktionen
:felge
call :auswahl "konfigurationen\*.yaml" KONFIG "Konfiguration waehlen:" || exit /b 0
echo.
call :rk felge "konfigurationen\%KONFIG%.yaml" --ausgabe ausgabe
exit /b 0

:alle_felgen
for %%F in (konfigurationen\felge_*.yaml) do (
    echo.
    echo  --- %%~nF ---
    call :rk felge "%%F" --ausgabe ausgabe
)
exit /b 0

:toleranztest
call :auswahl "bibliothek\mitnehmer\*.yaml" MITNEHMER "Mitnehmer waehlen:" || exit /b 0
call :auswahl "profile\*.yaml" PROFIL "Druckprofil waehlen:" || exit /b 0
echo.
call :rk toleranztest --mitnehmer "%MITNEHMER%" --profil "%PROFIL%" --ausgabe ausgabe
exit /b 0

:ausgabe_oeffnen
if not exist "ausgabe" mkdir "ausgabe"
start "" explorer "%CD%\ausgabe"
exit /b 0

:rk
"%VPY%" -m rckonfig %*
exit /b %errorlevel%


rem ------------------------------------------------------------------ Auswahlliste
rem  %1 = Dateimuster, %2 = Ergebnisvariable, %3 = Ueberschrift
:auswahl
for /f "delims==" %%V in ('set eintrag 2^>nul') do set "%%V="
set "%~2="
set /a n=0
echo.
echo  %~3
for %%F in (%~1) do (
    set /a n+=1
    set "eintrag!n!=%%~nF"
    echo    [!n!]  %%~nF
)
if !n! EQU 0 (
    echo    Keine Eintraege gefunden.
    exit /b 1
)
set "wahl="
set /p "wahl=  Nummer: "
if not defined wahl exit /b 1
if not defined eintrag%wahl% (
    echo  Ungueltige Auswahl.
    exit /b 1
)
set "%~2=!eintrag%wahl%!"
exit /b 0


rem ------------------------------------------------------------------ Einrichtung
:einrichten
echo.
echo  Erster Start: Python-Umgebung wird eingerichtet ...
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY (
    echo.
    echo  Python wurde nicht gefunden.
    echo  Bitte Python 3.12 installieren, z. B. mit:
    echo      winget install Python.Python.3.12
    echo  oder von https://www.python.org - dabei "Add python.exe to PATH" anhaken.
    echo  Danach diese Datei erneut starten.
    exit /b 1
)
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"
if errorlevel 1 (
    echo  Python ist zu alt. Benoetigt wird mindestens 3.10, empfohlen 3.12.
    exit /b 1
)
%PY% -m venv .venv
if errorlevel 1 (
    echo  Virtuelle Umgebung konnte nicht angelegt werden.
    exit /b 1
)
exit /b 0

:installieren
echo.
echo  Pakete werden installiert (build123d ist gross, das dauert etwas) ...
if exist ".venv\installiert.txt" del ".venv\installiert.txt"
"%VPY%" -m pip install --upgrade pip >nul
"%VPY%" -m pip install -e ".[dev]"
if errorlevel 1 (
    echo.
    echo  Installation fehlgeschlagen.
    echo  Haeufigste Ursache: zu neue Python-Version ohne fertige CAD-Pakete.
    echo  Dann Python 3.12 installieren, den Ordner .venv loeschen und neu starten.
    exit /b 1
)
echo installiert> ".venv\installiert.txt"
echo.
echo  Installation fertig.
"%VPY%" -m rckonfig bibliothek pruefen
exit /b 0


:ende
echo.
pause
exit /b 1
