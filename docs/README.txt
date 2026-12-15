PenBridge 1.0
Windows 10 1809+ lub 11 x64 + iPad z Apple Pencil i Safari.

1. Zamknij poprzednią sesję PenBridge. Samodzielny EXE można uruchomić
   od razu. Jeśli masz ZIP, rozpakuj całe archiwum do osobnego folderu.
   Oba warianty zawierają Pythona i biblioteki.
2. Uruchom PenBridge.exe. Okno PenBridge pokazuje adres, kod i stan połączenia.
   Kliknij adres, aby go skopiować. Okno można przeciągnąć za logo.
   W menu pod prawym przyciskiem myszy dostępne są „Pokaż kod” oraz
   „Cofnij dostęp iPada”. Cofnięcie dostępu kończy kreskę i zmienia kod.
   PenBridge wykrywa tylko aktywne fizyczne karty z prywatnym IPv4.
   Jeśli lista ma kilka adresów, wybierz kartę z tej samej sieci co iPad.
   Adresy adapterów VPN i wirtualnych są pomijane, także przy użyciu --ip.
   PC może być po kablu, a iPad po Wi-Fi. Jeśli zapora zapyta, zezwól tylko w zaufanej sieci prywatnej.
3. Otwórz w Safari adres HTTP z okna PenBridge na PC.
   Wpisz 6 cyfr z okna PC i naciśnij przycisk ›. Opcjonalnie wybierz PREVIEW.
   Po sparowaniu PC pokazuje nowy kod na kolejne parowanie. Po odświeżeniu
   strony wpisz aktualny kod. Pięć błędnych prób blokuje parowanie na minutę.
4. Przenieś np. GIMP na główny monitor. Sprawdź najpierw celowanie w rogach
   obrazu, potem lekki i mocny nacisk oraz kilka szybkich kresek.
5. Na iPadzie opcja „Rozłącz” jest w menu rysowania. Zamknięcie okna
   PenBridge na PC kończy sesję i serwer.

To lustrzane odbicie głównego monitora, nie drugi pulpit. Na iPadzie pióro
celuje bezpośrednio w obraz. Nacisk jest przekazywany przez Windows Ink
przez cały czas rysowania. Podgląd korzysta
z kolejnych klatek JPEG. Przesył pióra jest oddzielny i nie czeka na klatkę.
Gdy obraz zniknie, nie zaczynaj rysować w tym trybie: wyłącz obraz albo
poczekaj, aż wróci. Oba tryby są dostępne po uruchomieniu PenBridge.exe.
Obraz jest domyślnie wyłączony. Dopiero pierwsze żądanie klatki po wybraniu
„PREVIEW” ładuje moduł podglądu. „BACK” zatrzymuje pobieranie
klatek. Pióro działa niezależnie od dostępności modułu obrazu.

Podgląd dopasowuje cały monitor do dostępnego miejsca z zachowaniem proporcji.
Wybierz „Pełny ekran”, aby ukryć paski przeglądarki. Jeśli Safari nie udostępnia
tej funkcji, wybierz „Udostępnij” → „Dodaj do ekranu początkowego”.
Włącz „Otwórz jako aplikację internetową”, jeśli widzisz tę opcję, a potem
uruchom PenBridge z dodanej ikony.

Przeciągnij ikonę ↻ przy górnej krawędzi obrazu po łuku wokół środka
podglądu. Uchwyt obraca się razem z obrazem na iPadzie. Na klawiaturze użyj strzałek. Home zeruje obrót.
Wyłączenie obrazu również zeruje obrót. Ikona cofania pod podglądem wysyła Ctrl+Z do aktywnego
okna Windows.

Przesuń dwa palce w górę lub w dół na polu rysika, aby przewinąć.
Rozsuń lub zsuń dwa palce, aby przybliżyć lub oddalić widok. Windows
otrzymuje kółko myszy lub Ctrl z kółkiem w miejscu odpowiadającym środkowi gestu na podglądzie. Reakcja na zoom
zależy od aplikacji. Gesty nie działają w trakcie kreski piórem.

Jeśli obraz jest za wolny, porównaj mniejszy rozmiar w terminalu w folderze rozpakowanego ZIP-a:
  .\runtime\python.exe -X utf8 src\bridge.py --preview --preview-width 960
To polecenie uruchamia tryb konsolowy. Kończy go Ctrl+C.
Domyślny dłuższy bok to 1280 pikseli; dla ostrzejszego tekstu spróbuj 1600.
Jeśli zmienisz główny monitor lub jego rozdzielczość, uruchom program ponownie.
Jeśli Windows pokazuje kilka lokalnych adresów, wybierz kartę Ethernet/Wi-Fi
z tej samej sieci co iPad. Nie używaj sieci gościnnej ani nie wyłączaj zapory.

Pulpit jest przesyłany dopiero po włączeniu podglądu ze sparowanej karty.
Połączenie HTTP nie jest szyfrowane. Używaj PenBridge tylko we własnej,
zaufanej sieci domowej. Kod parowania ogranicza dostęp, ale nie chroni
przed podsłuchem ruchu. Nie przekierowuj portu na routerze.
PenBridge nie nagrywa ani nie przesyła pulpitu przez Internet.

Parowanie
Każde parowanie wydaje nowy losowy klucz przypisany do karty Safari.
Nowe parowanie, „Rozłącz” oraz „Cofnij dostęp iPada” unieważniają poprzedni
klucz. Bez komunikacji pióro jest zwalniane po 2 sekundach, a sesja wygasa
po 20 sekundach. Krótsza przerwa w sieci pozwala wznowić sesję.
Limit błędnych prób parowania jest wspólny dla całego serwera.

Wydanie 1.0
Okno Windows z kodem i statusem sesji, osobny ekran parowania na iPadzie,
opcjonalny podgląd z płynnym obrotem, gesty przewijania i zoomu oraz cofanie.

Weryfikacja wydania
PenBridge.exe nie jest podpisany cyfrowo. Skróty SHA-256 paczek są w
SHA256SUMS.txt. Instrukcja budowania i lista publikowanych plików są
w BUILD.md. Licencje są opisane w THIRD-PARTY-NOTICES.md.
