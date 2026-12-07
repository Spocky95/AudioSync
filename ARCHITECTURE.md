# Architektura AudioSync

## Przepływ

Tryb podstawowy: aplikacje Windows → główny endpoint → słuchawki; loopback tego endpointu → AudioEngine → AudioRouter → dodatkowy endpoint.

Tryb rozszerzony: aplikacje → niezależny wirtualny endpoint → loopback → dwa AudioRouter → dwie pary słuchawek. Wybrany endpoint źródłowy nigdy nie znajduje się w liście wyjść. Generator testowy jest osobnym źródłem impulsów, nie odtwarza przechwyconego sygnału.

## Moduły

| Klasa | Odpowiedzialność |
| --- | --- |
| DeviceManager | Enumeracja WASAPI i powiązanie nazw z trwałymi ID Core Audio; odczyt/zmiana głośności |
| AudioEngine | Nieblokujące start/stop, wątek właściciela PortAudio, callback capture, kolejka wejściowa, ponowne łączenie i sprzątanie |
| AudioRouter | Mapowanie kanałów, osobny resampler/bufor dla każdego wyjścia, głośność i priming |
| AudioBuffer | Prealokowany pierścień float32 z krótką blokadą; brak nieograniczonego wzrostu |
| AudioSynchronizer | Regulator PI ze średnią wygładzoną; limit ±2000 ppm |
| AudioResampler | Stanowy HQ SoXR z płynną zmianą proporcji |
| SettingsManager | Atomowy zapis JSON i jawny opt-in autostartu |
| MainWindow | Wyłącznie sterowanie i prezentacja snapshotów, Qt timer 10 Hz, skan w executorze |
| SystemTrayManager | Pokazanie okna, zatrzymanie, zakończenie, powiadomienia |

## Wątki i ograniczenia

GUI Qt nie wykonuje otwierania ani zamykania strumieni. AudioEngine tworzy PortAudio i zarządza jego cyklem życia w jednym wątku. Callback wejściowy przekazuje bytes przez ograniczoną kolejkę (32 bloki), a worker wykonuje downmix i SoXR. Callbacki wyjściowe odczytują niezależne bufory. Każdy worker używający COM ma parę CoInitialize/CoUninitialize. Snapshot statystyk jest zastępowany jako słownik; liczniki nie są atomowym pomiarem wszystkich strumieni w identycznej chwili.

Bufor wyjściowy ma pojemność opóźnienie + bufor bazowy + 400 ms rezerwy. Nadmiar usuwa najstarsze próbki, niedobór wypełnia zerami i uruchamia ponowny priming. Zmiana gain jest rampą w obrębie bloku; niedobór wygasza końcówkę. Awaryjne odrzucenie próbek może być słyszalne: nie gwarantujemy bezklikowej rekonstrukcji brakującego dźwięku. W callbackach pozostają alokacje (wynik, rampa, bytes) i krótka blokada; CPython/PortAudio nie jest hard-real-time.

Regulator obserwuje zajętość bufora, a dodatni błąd zwiększa proporcję wejście/wyjście SoXR, produkując mniej próbek. Nie resetuje resamplera między blokami. Priming nie jest liczony jako niedopełnienie. Rzeczywiste opóźnienie zależy też od bufora wejściowego, SoXR, PortAudio, Windows i urządzenia. Odczyt w GUI nie jest kalibracją akustyczną.

Stan: stopped → starting → running; błąd → reconnecting → ponowna sesja. Stop przerywa również oczekiwanie między próbami. GUI czeka asynchronicznie na zakończenie wątku przed opuszczeniem aplikacji. Zamknięcie strumieni odbywa się w finally. Awaria/zawieszenie natywnego sterownika podczas close może uniemożliwić terminowe wyjście — nie zabijamy wątku w środku PortAudio.

Brak kontroli wyłącznego trybu innych aplikacji, DRM, profilu Bluetooth, globalnej routingu Windows lub rzeczywistej latencji radia. Dublowanie przez inne aplikacje/monitoring sterownika może utworzyć pętlę poza kontrolą AudioSync.
