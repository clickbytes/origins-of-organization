# T-0006: audyt danych Frantza–Granicka w 10 krokach, koordynowany przez agenta prowadzącego

## Cel i ustalony zakres

Odtworzyć dane z Figure 4, wyjaśnić rozbieżności wcześniejszego odczytu i sprawdzić, jak niepewność odczytu wpływa na ocenę **już zamrożonej prognozy**.

Zgodnie z wybranym zakresem nie dopasowujemy ponownie parametrów modelu. Pierwotna prognoza, jej odniesienie do serii 12-godzinnej oraz historyczny wynik pozostają zachowane. Seria 24-godzinna jest już znana; cały nowy wynik będzie oznaczony jako analiza retrospektywna.

Punktem startowym jest wydanie `v0.4.0`, commit `c2adb9c`. Zadanie jest już zapisane jako [T-0006](/home/ppotepa/git/lab/projects/quantitative-models/origins-of-organization/tasks/T-0006.md). Dostępny jest [źródłowy PDF artykułu](https://groups.mrl.illinois.edu/granick/Publications/PDF%20files/1994/Granick%20group%20-%2061%20-%20exchange%20kinetics%20-%20ma00087a025.pdf).

**Sukcesem jest odtwarzalna ocena danych — również wtedy, gdy uczciwym wynikiem pozostanie nierozstrzygnięcie.** Niepewność odczytu wykresu nie będzie przedstawiana jako zmienność eksperymentalna.

## Organizacja pracy agentów

Jednocześnie pracuje najwyżej **koordynator i trzech wykonawców**. Role mogą być uruchamiane kolejno w tych samych slotach.

| Rola | Zalecany model | Odpowiedzialność |
|---|---|---|
| K — koordynator | Model prowadzący | Protokół, przydziały, decyzje naukowe, rejestr, integracja i wydanie |
| S — agent źródłowy | `gpt-6-luna` | Wyszukanie danych, sprawdzenie pochodzenia, dokumentacja dostępu |
| R1 i R2 — odczytujący | Dwa osobne konteksty `gpt-6.1-terra` | Niezależne oznaczenie osi, symboli i niejednoznaczności |
| P — programista | `gpt-6-luna` | Konwersja współrzędnych, przedziały niepewności, raport i testy |
| V — weryfikator | Osobny kontekst `gpt-6.1-terra` | Kontrola obrazów, rozbieżności odczytów i niezależny odbiór obliczeń |

Modele są przypisane do ograniczonych zadań. Koordynator rozstrzyga kwestie wykraczające poza ich instrukcje. Niepowodzenie testu lub niejednoznaczny symbol nie upoważnia wykonawcy do zmiany kryterium.

Każdy przydział zawiera:

- cel i warunek zakończenia;
- dozwolone wejścia oraz katalog zapisu;
- dokładny format wyniku;
- czynności zabronione;
- test odbioru;
- sposób zgłoszenia braku danych.

Każdy agent oddaje raport z pięcioma polami: `status`, `inputs`, `artifacts`, `checks`, `unresolved`. Status ma jedną z wartości: `ready`, `needs_review`, `blocked`.

Tylko koordynator tworzy identyfikatory rekordów, zmienia ich statusy, scala gałęzie i publikuje wydanie. R1 i R2 otrzymują nowe konteksty bez historii rozmowy, wcześniejszych CSV, prognoz i wyników drugiego odczytującego. Jest to rozdzielenie procedur odczytu, nie nowy ślepy eksperyment ani niezależna replikacja laboratoryjna.

## Plan wykonania — dokładnie 10 kroków

### 1. Zamrozić zakres, stan repozytorium i kryteria oceny

**Odpowiedzialny:** K. **Zależności:** brak.

Koordynator czyta aktualny brief, uruchamia `research.py work`, sprawdza gałęzie i stan T-0006/Q-0005. Potwierdza, że punktem startowym jest wydane 0.4.0 i nie otwarto innej iteracji. Jeśli stan się zmienił, najpierw uzgadnia plan z nowymi commitami.

Przy niezmienionym stanie otwiera iterację:

```sh
python3 tools/release.py --open 0.5 --question Q-0005
```

Przed nowym odczytem zapisuje i osobno commituje protokół obejmujący:

- zakres: audyt źródła i ocena starej prognozy, bez ponownego dopasowania;
- cztery czasy oceny: 0,5; 1; 2; 3 godziny;
- cztery czasy przygotowania: 0,5; 6; 12; 24 godziny;
- zachowanie jednostek logarytmicznych publikacji bez zgadywania podstawy logarytmu;
- kryteria z kroku 8 oraz zasady obsługi brakujących punktów;
- ujawnienie znajomości wcześniejszych danych i wyników przez koordynatora.

Tworzy manifest SHA-256 historycznych CSV, zamrożonej prognozy, wyniku i wcześniejszego audytu. Rezerwację identyfikatorów prowadzi wyłącznie K; wykonawcy nie tworzą rekordów badawczych.

**Wynik:** commit protokołu, manifest chronionych wejść i przydziały agentów.

**Warunek odbioru:** protokół istnieje przed nową ekstrakcją; bramka `build.py --check` przechodzi.

### 2. Sprawdzić dostępność pierwotnych danych liczbowych

**Odpowiedzialny:** S. **Zależności:** krok 1.

Agent sprawdza stronę wydawcy, materiały dodatkowe, archiwum autorów oraz publiczne repozytoria danych. Wyszukiwania obejmują DOI `10.1021/ma00087a025`, pełny tytuł publikacji oraz nazwiska autorów z frazą „Figure 4 data”.

Budżet wyszukiwania: **maksymalnie 30 minut i 20 trafnych wyników**. Zapisuje zapytania, adresy, daty dostępu i przyczynę przyjęcia lub odrzucenia każdego kandydata. Nie kontaktuje się z autorami.

Dane liczbowe są kwalifikowane tylko wtedy, gdy można jednoznacznie ustalić ich związek z Figure 4, serię przygotowania, czas i jednostkę. Dane wymagające nieznanej normalizacji lub założenia podstawy logarytmu pozostają niekwalifikowane.

Pobrany PDF musi odpowiadać SHA-256 z S-0013:

```text
ff0217183b5c7bb21aa446b2e80914ef9e57afc236d9b734fd7ebfdf7059a6c8
```

Inny checksum wymaga sprawdzenia wersji dokumentu, zanim zostanie użyty.

**Wynik:** dziennik wyszukiwania, manifest źródeł i kwalifikacja kandydatów.

**Warunek odbioru:** K zatwierdza pochodzenie. Brak danych liczbowych oznacza przejście do odczytu wykresu, z udokumentowanym zakresem poszukiwań.

### 3. Przygotować identyczne pakiety źródłowe dla odczytujących

**Odpowiedzialny:** K, pomoc techniczna S. **Zależności:** krok 2.

Przygotować pełną stronę 3 PDF, odpowiadającą stronie artykułu 2555, oraz wycinek Figure 4. Podstawowy render: 300 dpi. Zapisać wersję narzędzia renderującego, polecenie, rozmiary obrazu, współrzędne wycinka i hashe plików.

Pakiet zawiera obraz, podpis figury, definicję osi i pusty formularz anotacji. Nie zawiera poprzednich współrzędnych, wartości CSV, parametrów modelu ani wskazania „oczekiwanego” błędnego punktu.

Powstają dwa oddzielne katalogi robocze R1 i R2. Obaj pracują na tym samym układzie współrzędnych. Powiększenie obrazu służy wyłącznie oglądaniu; nie jest nową informacją pomiarową.

Minimalny kontrakt `annotations.json`:

- identyfikator odczytującego i hashe źródeł;
- oznaczenia serii według podpisu figury;
- kotwice osi z wartościami i granicami położenia;
- identyfikatory markerów, dopuszczalne serie, granice położenia i uwagi;
- status markera: `visible`, `overlap`, `clipped` lub `unreadable`.

**Wynik:** dwa kompletne pakiety wejściowe i wspólny kontrakt danych.

**Warunek odbioru:** oba pakiety mają te same źródła, ale oddzielne miejsca zapisu. Nie zawierają wcześniejszego wyniku liczbowego.

### 4. Wykonać pierwszy pełny odczyt Figure 4

**Odpowiedzialny:** R1. **Zależności:** krok 3.

R1 identyfikuje osie, wszystkie widoczne znaczniki czterech serii oraz miejsca nakładania i obcięcia symboli. Odczyt obejmuje cały wykres, nie tylko czasy późniejszej oceny.

Dla każdego markera zapisuje jego otoczenie na obrazie i prostokąt obejmujący dopuszczalne położenie środka. Dla symbolu izolowanego domyślną konserwatywną granicą jest obrys symbolu poszerzony o jeden piksel. Przy nakładaniu zapisuje wszystkie uzasadnione przypisania serii; nie wybiera przypisania na podstawie gładkości oczekiwanej krzywej.

Nieczytelne lub obcięte punkty mogą pozostać bez wartości centralnej. Nie wolno dopisywać ich z modelu, poprzedniego CSV ani domniemanego trendu.

**Wynik:** anotacje R1, obraz z numerami markerów i lista miejsc niepewnych.

**Warunek odbioru:** każdy wpis ma wskazany fragment źródła; wszystkie widoczne symbole są odnotowane. Wynik R1 zostaje zamrożony przed udostępnieniem drugiego odczytu.

### 5. Wykonać drugi odczyt bez dostępu do pierwszego

**Odpowiedzialny:** R2. **Zależności:** krok 3; działa równolegle z krokiem 4.

R2 wykonuje ten sam zakres pracy i samodzielnie kalibruje osie. Otrzymuje wyłącznie pakiet źródłowy i kontrakt danych.

Nie dostaje listy problematycznych wartości znalezionych przez R1 ani starego audytu. Raportuje również elementy, których nie umie rozpoznać.

**Wynik:** anotacje R2, niezależne oznaczenia na obrazie i lista niepewności.

**Warunek odbioru:** wynik jest zamrożony przed porównaniem z R1. Koordynator zapisuje zakres faktycznie udostępnionych informacji obu odczytującym.

### 6. Zaimplementować narzędzie audytu na danych syntetycznych

**Odpowiedzialny:** P. **Zależności:** kontrakt z kroku 3. Może działać równolegle z krokami 4–5.

Powstaje osobny moduł `analysis/frantz_fig4_audit.py`. Dotychczasowy mechanizm `lock/replay` zachowuje swoją funkcję i format.

Nowe interfejsy:

```sh
python3 -m analysis.frantz_fig4_audit map \
  --reading ANNOTATIONS_JSON --out NEW_DIRECTORY

python3 -m analysis.frantz_fig4_audit score \
  --curves ACCEPTED_CSV --locked FORECAST_JSON --out NEW_DIRECTORY
```

`map` przelicza współrzędne na jednostki wykresu. Transformację liniową wyznacza z końcowych opisanych kotwic osi; pośrednie podziałki sprawdzają jej zgodność. Uwzględnia niepewność kotwic i markerów.

Do czterech ustalonych czasów stosuje wyłącznie interpolację odcinkową między sąsiednimi markerami dopuszczalnej interpretacji. Nie ekstrapoluje. Przy niepewnym przypisaniu lub położeniu uwzględnia wszystkie dopuszczalne warianty i zachowuje ich wspólną obwiednię. Brak uzasadnionego, skończonego przedziału daje wynik brakujący.

Obliczenia przedziałowe mają być konserwatywne. Domyślna implementacja używa standardowego `Fraction` dla współrzędnych i operacji arytmetycznych; zapis dziesiętny granic zaokrągla na zewnątrz do 12 miejsc. Szerokich przedziałów nie zawęża się przez dopasowanie krzywej.

Tabela wejściowa `score` zawiera:

```text
age_h,time_h,log_low,log_nominal,log_high,status,point_ids
```

Wartość centralna może być pusta. Brakujące granice pozostają jawne. Nowe CSV i JSON są zapisywane jako UTF-8 z zakończeniami LF; istniejący katalog wyjściowy powoduje odmowę zapisu.

**Wynik:** narzędzie, opis interfejsu i testy na sztucznych wykresach.

**Warunek odbioru:** testy przechodzą przed przekazaniem P rzeczywistych odczytów. Kod nie zawiera dopasowania `beta` ani automatycznego uzupełniania braków.

### 7. Rozstrzygnąć różnice między odczytami przed obliczeniem wyniku modelu

**Odpowiedzialny:** V, decyzję zatwierdza K. **Zależności:** kroki 4–6.

V porównuje kalibracje osi, przypisania symboli i przedziały. Do każdej rozbieżności przypisuje kategorię: pominięty marker, błędna seria, przesunięcie osi, różnica granic odczytu albo rzeczywista nieczytelność.

Zasady uzgodnienia:

- Nie uśredniać odczytów automatycznie.
- Przy dwóch dopuszczalnych odczytach zachować przedział obejmujący oba.
- Odrzucić odczyt tylko przy wykazanym błędzie technicznym, z odniesieniem do obrazu.
- Zachować pierwotne anotacje i dopisać korektę jako nową wersję.
- Po jednej rundzie korekt nadal niejednoznaczne miejsca pozostawić jako niepewne lub brakujące.

Jeśli znaleziono autentyczne dane liczbowe, raportuje się je osobno od digitalizacji. Niezgodności danych źródłowych z obrazem nie rozstrzyga się przez wybór lepszego dopasowania do modelu.

Przed uruchomieniem oceny modelu koordynator commituje zaakceptowane odczyty, tabelę uzgodnień i wszystkie nierozstrzygnięcia.

**Wynik:** zatwierdzony pakiet danych w `data/frantz_fig4_audit/`, z pełną historią pochodzenia.

**Warunek odbioru:** każdy odrzucony wariant ma uzasadnienie źródłowe; wybór danych jest zamknięty przed obejrzeniem nowego wyniku modelu.

### 8. Ocenić starą prognozę i odporność historycznego wyniku

**Odpowiedzialny:** K uruchamia narzędzie P. **Zależności:** krok 7.

Z zamrożonego manifestu odczytać historyczne przewidywania modelu i historyczną prognozę referencyjną 12 h. Obie pozostają stałe.

Dla przewidywania \(p_i\) i dopuszczalnego odczytu \([l_i,u_i]\):

- najmniejszy błąd to odległość \(p_i\) od przedziału, czyli zero, gdy przewidywanie leży wewnątrz;
- największy błąd to większa z odległości do obu końców;
- granice MAE to średnie tych błędów dla dokładnie czterech czasów.

Granice są konserwatywną obwiednią. Nie są przedziałem ufności i nie zakładają, że wspólna niepewność osi staje się czterema niezależnymi pomiarami.

Ocena diagnostyczna używa historycznych, niezmienionych progów:

- dolna granica MAE większa od `0.13505263157894737`: rozbieżność utrzymuje się dla wszystkich dopuszczonych odczytów przy historycznym kryterium;
- górna granica MAE nie większa od `0.05`: zgodność z historycznym kryterium dokładności;
- pozostałe przypadki: nierozstrzygnięcie;
- brak któregokolwiek z czterech wymaganych przedziałów serii 24 h: `incomplete_source`, bez pełnego MAE i bez zmiany mianownika.

Osobno porównać stare odczyty wszystkich czterech serii z nowymi. Przy kontroli deklarowanych granic ±0,04 i ±0,05 h uwzględnić oba wymiary, a nie samą różnicę wartości centralnych. Szczególnie wskazać punkt 12 h/1 h oraz nakładające się symbole w okolicy 0,5 h.

**Wynik:** tabele porównawcze, przedziały MAE, wykres diagnostyczny i raport ograniczeń w `analysis/results/frantz_fig4_audit/`.

**Warunek odbioru:** żadna stara prognoza, wartość parametru ani historyczny wynik nie zostały nadpisane.

### 9. Przeprowadzić niezależny odbiór z czystego checkoutu

**Odpowiedzialny:** V w świeżym kontekście. **Zależności:** krok 8.

V otrzymuje przypięty commit, manifest wejść i polecenia odtworzenia. Nie przejmuje aktywnego katalogu ani środowiska programisty.

Sprawdza:

- transformację osi, odwrócony kierunek osi pionowej i skalowanie wycinka;
- propagację niepewności kotwic i symboli;
- nakładające się symbole, obcięcie, brak punktu i zakaz ekstrapolacji;
- odrzucanie duplikatów, błędnych serii, NaN, niespójnych granic i niewłaściwych hashy;
- interpolację na prostych przypadkach z wynikiem znanym analitycznie;
- granice MAE dla przewidywania poniżej, wewnątrz i powyżej przedziału;
- zachowanie dokładnie na progach oraz odmowę pełnego werdyktu dla niekompletnej serii;
- odtworzenie historycznego MAE modelu `0.3657017544…` i odniesienia `0.13` z tolerancją `1e-12`;
- zgodność chronionych artefaktów z manifestem z kroku 1.

Co najmniej obliczenie MAE i kontrolę krytycznego markera V wykonuje niezależnie od nowego kodu. Uruchamia nowe testy oraz wymagane `build.py --check` i `build.py --test`.

**Wynik:** raport odbioru z poleceniami, wynikami i ewentualnymi błędami.

**Warunek odbioru:** brak niewyjaśnionych rozbieżności. Błędy wracają do właściciela właściwego kroku; kryterium nie zmienia się w celu uzyskania pozytywnego wyniku.

### 10. Uzupełnić rejestr, scalić i opublikować wynik audytu

**Odpowiedzialny:** K. **Zależności:** krok 9.

Koordynator opisuje wynik, jego ograniczenia i następne zadanie. Dodaje nowy rekord obliczeniowy z odpowiednim źródłem, dowodem odtworzenia i założeniami. Domyślne oznaczenia: `computed`, `novelty: unknown`; porównania ze źródłem nie oznacza jako wykonane bez osobnego sprawdzenia.

Nie przepisuje stwierdzenia C-0005 ani wcześniejszej decyzji. Nowa interpretacja otrzymuje nowy rekord, a odniesienia do poprzedniego wyniku są dopisywane.

T-0006 można zamknąć, gdy rozbieżności odczytu są wyjaśnione, a wszystkie 16 wymaganych kombinacji serii i czasu mają sprawdzone wartości lub skończone, uzasadnione przedziały. Jeśli źródło nadal nie pozwala ustalić wymaganych granic, zadanie pozostaje otwarte z dokładnym wskazaniem brakujących danych. Sama zakończona próba audytu nie oznacza jego rozstrzygnięcia.

Q-0005 pozostaje otwarte: ten audyt nie tworzy nowej niewidzianej serii testowej. Q-0004 i Q-0006 zachowują swoje odrębne wymagania pomiarowe.

Koordynator aktualizuje przewodnik analizy, zamyka iterację z rzeczywistym wynikiem, regeneruje dokumenty i wykonuje wymagane bramki wydania. Następnie tworzy PR do `main`, scala merge commitem po przejściu CI i sprawdza tag oraz artefakty release’u. Tagi tworzy pipeline.

Eksport findings ma zawierać nowy wynik i ograniczenia. Po sygnale do istniejącego agregatora należy potwierdzić właściwy SHA i aktualność wpisu; zmiana kodu agregatora pozostaje poza tym zadaniem.

**Wynik:** scalone, odtwarzalne wydanie audytu oraz jedno zalecenie dalszej pracy wynikające z uzyskanej jakości danych.

**Warunek odbioru:** raport końcowy jednoznacznie rozróżnia wykonane czynności, rozstrzygnięte rozbieżności i nadal brakujące obserwacje.
