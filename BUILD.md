# Budowanie i publikacja PenBridge 1.0

## Wymagania

Windows x64, Windows PowerShell 5.1, kompilator .NET Framework 4.x z Windows
oraz Node.js dostępny w PATH do uruchomienia testów.

Katalog runtime należy przygotować z oficjalnego pakietu CPython 3.13.17
Windows embeddable x86-64. Do runtime/packages włóż katalogi PIL oraz
pillow-13.0.0.dist-info z pakietu Pillow 13.0.0 dla CPython 3.13 Windows x64.
Zachowaj pliki licencyjne obu zależności. W runtime/python313._pth wpisz
cztery wiersze: python313.zip, kropkę, packages oraz dwie kropki.
Zapisz po jednej pozycji w każdym wierszu. Nie włączaj importu site.

## Wydanie

Uruchom w katalogu projektu:

    .\runtime\python.exe -B -X utf8 build_release.py

Skrypt kompiluje oba launchery, sprawdza ZIP i uruchamia testy z rozpakowanej
kopii. Na końcu zapisuje ZIP, samodzielny EXE oraz SHA256SUMS.txt.
Ponowne zbudowanie nie gwarantuje identycznego pliku bajt w bajt. Wersje
zależności są opisane powyżej, a skrypt używa lokalnego kompilatora Windows.

Samodzielny EXE rozpakowuje pliki do %LOCALAPPDATA%\PenBridge\app. Nowa
wersja zawartości otrzymuje osobny katalog. Launcher sprawdza istniejącą
kopię względem osadzonego pakietu. Niespójny katalog zachowuje pod nazwą
invalid-* i przygotowuje nowy. Do usunięcia aplikacji zamknij wszystkie jej
okna i usuń EXE. Dane robocze możesz usunąć osobno z powyższej lokalizacji.

## Lista pierwszego commita

Dodaj tylko źródła, dokumentację, testy i sprawdzone zasoby:

    .gitignore LICENSE THIRD-PARTY-NOTICES.md README.md README.txt BUILD.md AGENTS.md
    docs/ai/
    PenBridge.ps1 PenBridgeLauncher.cs START.cmd
    bridge.py screen.py pad.html build_release.py
    test_bridge.py test_preview.py test_pad.js test_preview.js
    desktop-assets/ web-assets/

Sprawdź listę plików w indeksie przed commitem. Do GitHub Releases trafią
wyłącznie EXE, ZIP, SHA256SUMS.txt, LICENSE i THIRD-PARTY-NOTICES.md.

## Przed publikacją

Potwierdź właściciela praw w LICENSE. Sprawdź wydania na czystym Windows 10
i 11 x64, zaporę, komunikat SmartScreen oraz zamykanie. Przetestuj fizyczne
pióro w Safari na iPadzie, zwłaszcza rozłączenie podczas kreski i powrót po
przerwie Wi-Fi. HTTP w 1.0 jest świadomym wyborem dla zaufanej sieci domowej.
