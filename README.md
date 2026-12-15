# PenBridge

Używaj Apple Pencil (1. generacji) na iPadzie jako systemowego pióra Windows. PenBridge działa w Safari i przekazuje nacisk oraz pochylenie pióra przez sieć lokalną. Podgląd monitora możesz włączyć na iPadzie w dowolnym momencie.

## Pobieranie

Otwórz [Releases](../../releases/latest) i wybierz **PenBridge.exe** albo **PenBridge-1.0-Windows-x64.zip**. EXE można uruchomić od razu. Jeśli wybierzesz ZIP, najpierw go rozpakuj. Obie wersje zawierają Pythona.

Potrzebujesz Windows 10 1809 lub nowszego, albo Windows 11 x64, oraz zgodnego iPada z Safari i Apple Pencil. PC i iPad muszą mieć dostęp do tej samej zaufanej sieci domowej. PC może być po kablu, a iPad po Wi-Fi.

1. Uruchom PenBridge.exe na PC. Jeśli pojawi się wybór karty, wybierz tę, która łączy PC z siecią iPada.
2. Otwórz w Safari adres z okna PenBridge i wpisz sześciocyfrowy kod.
3. Zacznij rysować w aplikacji Windows lub wybierz **PREVIEW**, aby zobaczyć główny monitor na iPadzie.

PenBridge używa systemowego wejścia pióra Windows. Reakcja na gesty powiększania i przewijania zależy od aplikacji. Szczegóły znajdziesz w [instrukcji obsługi](docs/README.txt).

## Sieć i wydanie

**Połączenie HTTP w wersji 1.0 jest nieszyfrowane.** Używaj programu wyłącznie w zaufanej sieci domowej i nie przekierowuj portu na routerze. Wydanie Windows nie jest podpisane cyfrowo. Na stronie wydania znajdziesz sumy SHA-256 do sprawdzenia plików po pobraniu.

## Kod i licencja

- [Budowanie i testy](docs/BUILD.md)
- [Licencja MIT](LICENSE)
- [Licencje i pochodzenie zasobów](docs/THIRD-PARTY-NOTICES.md)

PenBridge jest niezależnym projektem i nie jest powiązany z Apple. Apple Pencil, iPad i Safari są znakami towarowymi Apple Inc.
