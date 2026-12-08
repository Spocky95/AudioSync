# AudioSync

Aplikacja desktopowa dla **Windows 11 x64 / Python 3.12**. Przechwytuje wybrane wyjście WASAPI Loopback i kopiuje dźwięk do drugiego urządzenia bez wirtualnego sterownika. Nie zmienia domyślnego urządzenia Windows.

## Uruchomienie

1. Uruchom `setup.bat` (Python 3.12 x64 musi być zainstalowany wraz z launcherem `py`). Zależności trafiają do `.venv`.
2. Uruchom `AudioSync.vbs` — otwiera aplikację bez terminala. Alternatywnie `run.bat` uruchamia teraz `pythonw.exe` i natychmiast zamyka swoje okno (może krótko mignąć). Przy pierwszym starcie wybierane jest główne urządzenie multimedialne Windows.
3. Wybierz **urządzenie główne, na którym aplikacje już odtwarzają dźwięk**, i inne urządzenie dodatkowe. Kliknij **Start**.
4. Zamknięcie okna pozostawia aplikację w zasobniku. Menu zasobnika → **Zakończ** zwalnia strumienie i kończy proces.

Gotowa kompilacja: `dist/AudioSync/AudioSync.exe`. Przenoś **cały folder AudioSync**, nie sam EXE. Nie wymaga Pythona ani administratora. To niepodpisana kompilacja lokalna; nie zawiera instalatora sterowników.

## Synchronizacja i ograniczenia

- W podstawowym trybie główne słuchawki odtwarzają bezpośrednio z Windows. AudioSync wysyła tylko dodatkową kopię. **Nie potrafi opóźnić głównego urządzenia ani przyspieszyć Bluetooth**. Jeśli Bluetooth jest wolniejszy, dodanie opóźnienia jego kopii pogorszy synchronizację.
- Opóźnienie dodatkowej kopii: 0–1000 ms, krok 1 ms, przyciski ±1/±10 ms. Jest dodawane do bufora bazowego. Zmiany bufora, częstotliwości, urządzeń i opóźnienia wymagają Stop → Start.
- W trybie **Wirtualne źródło · dwa wyjścia** wybierz osobny, już zainstalowany wirtualny endpoint odtwarzający. Ręcznie ustaw go jako wyjście odpowiednich aplikacji w Windows. AudioSync przechwytuje jego loopback i odtwarza na dwóch różnych fizycznych wyjściach; oba mają niezależne opóźnienia, głośność i wyciszenie. Zwykle opóźnia się szybsze słuchawki. Aplikacja nie instaluje ani nie konfiguruje wirtualnego sterownika. Upewnij się, że jego własny monitoring nie tworzy dodatkowej kopii/pętli.
- Bufor wyświetlany w kartach to bieżąca liczba oczekujących próbek. Diagnostyka zawiera również opóźnienie resamplera i zgłoszone przez PortAudio opóźnienie wyjścia. **Żadne z nich nie jest pomiarem opóźnienia akustycznego**. Nie uwzględniają pełnego buforowania kodeka/radia/DSP słuchawek.
- Test generuje trzy łagodne impulsy 880 Hz na źródle. Kopia przechodzi tą samą trasą co dźwięk systemowy. Zacznij przy małej głośności. Nie jest to automatyczna kalibracja.
- Domyślne 80 ms to kompromis. Gaming: 30 ms; stabilny tryb: 160 ms. Niższe wartości zwiększają ryzyko przerw. Sterownik i Bluetooth wyznaczają dolną granicę rzeczywistego opóźnienia.

## Urządzenia i jakość

Obsługiwane są dostępne wyjścia Windows WASAPI, niezależnie od producenta: USB, dongle, Bluetooth, HDMI i analogowe. Urządzenie musi obsługiwać strumień w swoim formacie współdzielonym. Preferuj stereo/A2DP zamiast Hands-Free; nazwy hands-free są oznaczane. AudioSync nie wymusza profilu Bluetooth i nie wyłącza mikrofonów. Ich używanie może zmienić profil i jakość na poziomie Windows.

Każde wyjście pracuje z własną domyślną częstotliwością. Przechwytywanie domyślnie używa częstotliwości źródła. Ręczne 44,1/48/96 kHz może nie być akceptowane przez sterownik — wtedy wybierz Auto. Stereo jest zachowane; mono jest powielane, wyjście mono dostaje średnią kanałów. Standardowe 5.1/7.1 jest miksowane do stereo z kanałem centralnym/surround, bez LFE i z ograniczeniem szczytów. Nietypowe maski kanałów nie są rozpoznawane; preferuj stereo w konfiguracji Windows.

Identyfikacja używa trwałych ID Core Audio. Powiązanie z PortAudio wymaga jednoznacznej nazwy: urządzenia o identycznych nazwach są pomijane, zamiast ryzykować wybór innego endpointu. Nadaj im różne nazwy ręcznie w Windows. Po zmianie ID (np. ponownym parowaniu) wybierz urządzenie ponownie.

Po błędzie silnik zamyka strumienie i co 2 sekundy próbuje otworzyć te same ID. Nie przełącza automatycznie na inne głośniki. Niektóre sterowniki zawieszają callback loopback przy ciszy; sama cisza nie uruchamia ponownego łączenia. Obecność endpointów jest sprawdzana co 2 sekundy, niezależnie od callbacków. Jeśli sterownik zawiesi się mimo aktywnego endpointu, może być konieczny ręczny Stop/Start.

Regulacja głośności głównej w trybie podstawowym jest **jawną zmianą głośności endpointu Windows**; wpływ tej regulacji na przechwytywany sygnał zależy od sterownika. Głośność kopii jest programowa. Globalna głośność obu kopii działa tylko w trybie wirtualnym. Zapisany suwak główny nie nadpisuje głośności Windows przy uruchomieniu.

## Ustawienia i prywatność

Profile Gaming, Movies i Music zapisują trasę, bufory, opóźnienia i głośności po kliknięciu **Zapisz profil**. Bez zapisanej konfiguracji zmieniają bufor bazowy. Ostatnia konfiguracja jest zapisywana przy Start i zamknięciu. Automatyczny start ostatniej trasy jest opcjonalny. Ustawienia za ikoną koła zębatego zawierają opcję startu z Windows; tylko jej ręczne zaznaczenie zapisuje wpis `HKCU\Software\Microsoft\Windows\CurrentVersion\Run\AudioSync`.

Dane: `%LOCALAPPDATA%\AudioSync\settings.json`, logi `audiosync.log` (rotacja 3 × 2 MB). Brak nagrywania dźwięku do plików, telemetrii i połączeń sieciowych w aplikacji. Instalacja zależności wymaga internetu. Przed udostępnieniem logów/diagnostyki sprawdź nazwy urządzeń i ścieżki.

## Testy i budowanie

```bat
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m scripts.diagnose
.venv\Scripts\python.exe -m scripts.smoke_ui
build.bat
dist\AudioSync\AudioSync.exe --diagnose diagnostics.json
dist\AudioSync\AudioSync.exe --self-test packaged-test.json
```

`scripts.smoke_engine` jest lokalnym testem pod konkretne endpointy LIGHTSPEED → R27qe, z wyciszoną kopią. Zmień wybór urządzeń przed użyciem na innym komputerze. Nie uruchamia się automatycznie podczas pytest.

### Co faktycznie sprawdzono 7 grudnia 2026

- Windows: enumeracja czterech wyjść i odpowiadających im loopbacków oraz ID Core Audio.
- Rzeczywiste otwarcie przechwytywania LIGHTSPEED (8 kanałów, 48 kHz), resampling/downmix i wyjście R27qe (stereo, 48 kHz); 3 s, kopia wyciszona, bez zgłoszonych przepełnień/niedopełnień, poprawne zamknięcie.
- 18 automatycznych testów: bufory, częstotliwość/amplituda/ciągłość resamplingu, downmix, opóźnienia, niezależne trasy, zabezpieczenie pętli, zapis ustawień i zatrzymanie podczas ponownego łączenia. Symulacja regulatora: po 10 minut dla odchyłek ±100 i ±1000 ppm.
- Renderowanie interfejsu i przełączenie motywu/języka/profilu w trybie offscreen.
- Dwie równoległe wyciszone kopie LIGHTSPEED → R27qe + Oculus: dwa cykle po 6 s, bez restartów i zgłoszonych błędów. Osobny test 7 s cyfrowej ciszy z NVIDIA Broadcast potwierdził brak niepotrzebnych restartów.
- Kompilacja PyInstaller i test gotowego EXE: cztery urządzenia, działający SoXR i render okna, bez błędu. Tryb `--self-test` zapisuje raport JSON i PNG, używa tymczasowych ustawień i nie odtwarza dźwięku.

**Nie potwierdzono odsłuchu na dwóch fizycznych słuchawkach, jakości Bluetooth, działania przez wiele godzin ani fizycznego odłączenia/ponownego podłączenia.** Aktywnego endpointu Bluetooth nie było podczas implementacji. Symulacja regulatora nie zastępuje testu sprzętowego.

### Test akceptacyjny na Twoich słuchawkach

1. Połącz obie pary, wybierz wyjście stereo Bluetooth, odśwież urządzenia. Ustaw muzykę na główne wyjście Windows.
2. Start: potwierdź oba kanały w obu parach, wyciszenie kopii, zmianę głośności i brak narastającego echa. Główna para nie powinna otrzymywać drugiej kopii.
3. Uruchom impulsy. Porównaj odsłuch; dla pomiaru akustycznego nagraj obie słuchawki wspólnym mikrofonem i zmierz różnicę impulsów w edytorze audio. Nie używaj samych wartości kolejki do kalibracji.
4. Sprawdź 0, 100 i 1000 ms opóźnienia; zmiany po Stop/Start. Jeśli trzeba opóźnić główne słuchawki, sprawdź tryb wirtualny.
5. Odtwarzaj przez co najmniej 2–4 godziny. Zapisz początkowe/końcowe ms kolejki, ppm i liczniki. Kolejka powinna oscylować wokół celu; stały wzrost lub powtarzalne błędy wymagają większego bufora i analizy logów.
6. Odłącz dodatkowe urządzenie, poczekaj na powiadomienie, podłącz je ponownie. Zweryfikuj wznowienie na tym samym ID. Powtórz dla źródła, po uśpieniu i przy przełączeniu profilu Bluetooth.
7. Sprawdź film, grę, ciszę, zmianę domyślnego urządzenia, 44,1/48 kHz, Start/Stop ×20 oraz wyjście z zasobnika. Przy zmianie domyślnego urządzenia trasa pozostaje przypięta do wybranego źródła.

## Wybór bibliotek

- [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch): rzeczywiste WASAPI loopback, callbacki PortAudio, bez wirtualnego kabla w podstawowym trybie.
- [SoXR](https://python-soxr.readthedocs.io/en/stable/soxr.html): ciągły resampling wysokiej jakości; zmienna proporcja kompensuje zegary bez cyklicznego usuwania pojedynczych próbek. API `vr/set_io_ratio` jest eksperymentalne, dlatego wersja jest przypięta i objęta testami.
- Pycaw/comtypes: Core Audio, stabilne ID, obecność urządzeń i regulacja głośności endpointu.
- PySide6: natywna pętla GUI i tray; NumPy: bloki float32. Callbacki Pythona nie dają gwarancji hard-real-time; występują ograniczone alokacje i krótkie blokady bufora.
- PyInstaller w trybie onedir dla przewidywalnego ładowania DLL i szybszego uruchamiania. Zależności i ich licencje są dołączane przez hooki; przed dystrybucją komercyjną sprawdź wymagania licencji Qt/PySide6 i pozostałych bibliotek.
