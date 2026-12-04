# Dalszy program badań po 0.5.0 — plan w 10 krokach koordynowany przez agenta prowadzącego

## Cel i przyjęty zakres

Głównym celem jest sprawdzenie **Q-0004: czy kolejność wcześniejszych kontaktów pozwala przewidzieć ilość świeżego materiału zatrzymanego po jednakowym podaniu i płukaniu**.

Najpierw wykorzystujemy istniejący model wspólnych miejsc wiązania. Rozróżniamy:

- różnicę między przygotowaniami A→B, B→A i jednoczesnym A+B;
- różnicę wyjaśnianą przez ilości materiału pozostałego przed podaniem świeżego A;
- obserwację, której istniejący model nie potrafi wyjaśnić przy dopuszczonych parametrach i błędach pomiaru.

Pomocniczo szukamy lepszego źródła dla T-0006 i opracowujemy wymagania pomiarowe Q-0006 dotyczące starzenia, przepływu i ponownego wiązania. **Nie dodajemy mechanizmu starzenia, nowej geometrii ani dodatkowego parametru wyłącznie po to, aby poprawić zgodność.**

Plan kończy się wynikiem osiągalnym bez własnego laboratorium:

- jeżeli istnieje odpowiednia niewykorzystana seria — zamrożoną prognozą i jej oceną;
- jeżeli jej nie znajdziemy — odtwarzalną analizą ograniczeń, konkretnym projektem pomiaru i przygotowaną prośbą o dane.

Szkic korespondencji pozostaje do decyzji autora. Po przejściu kontroli plan obejmuje PR, scalenie merge commitem, wydanie i sprawdzenie indeksu.

Punkt startowy: wydane **0.5.0**, audyt **7 skończonych przedziałów z 16**, otwarte T-0006, Q-0004, Q-0005 i Q-0006.

## Organizacja pracy

Jednocześnie działają najwyżej **koordynator i trzech wykonawców**. Role uruchamia się etapami; nie tworzy się dodatkowego poziomu koordynatorów.

| Rola | Zalecany model | Zadanie |
|---|---|---|
| K — koordynator | Model prowadzący | Protokół, decyzje naukowe, przydziały, identyfikatory, integracja i wydanie |
| S — badacz źródeł | `gpt-6-luna` | Wyszukiwanie i dokumentowanie pochodzenia danych |
| D — opiekun danych | `gpt-6-luna` | Kwalifikacja, jednostki, identyfikatory próbek, rozdział kalibracji i testu |
| P — programista | `gpt-6-luna` | Małe moduły analizy, walidacja i testy syntetyczne |
| R — czytelnik wykresów | `gpt-6.1-terra` | Odczyt obrazu tylko wtedy, gdy rzeczywiście potrzebny |
| V — niezależny weryfikator | Osobny kontekst; `gpt-6.1-terra` dla obrazów | Kontrola danych, obliczeń i odtwarzania; kwestie matematyczne zatwierdza K |

Każdy przydział musi zawierać: cel, przypięte wejścia, dozwolone pliki do zapisu, format wyniku, zakazy, komendę sprawdzającą oraz warunek zakończenia.

Każdy wykonawca oddaje raport:

```text
status: ready | needs_review | blocked
inputs: pliki, rewizje, hashe i faktycznie dostępne informacje
artifacts: utworzone pliki
checks: polecenia, wyniki i pominięte kontrole wraz z powodem
unresolved: pozostałe braki i ich wpływ
```

`ready` oznacza gotowość do odbioru przez K. Nie zastępuje niezależnej weryfikacji. Wykonawcy nie tworzą rekordów badawczych, nie zmieniają kryteriów, nie scalają gałęzi i nie publikują.

## Dokładnie 10 kroków

### 1. Ustalić stan początkowy, pytanie iteracji i chronione artefakty

**Właściciel:** K.  
**Zależności:** brak.

**Czynności:**

- Przeczytać aktualny brief, uruchomić `python3 research.py work`, sprawdzić status Git, tag i otwarte iteracje.
- Otworzyć kontekst Q-0004, T-0007 oraz pomocniczo T-0006 i Q-0006. Sprawdzić zmiany od 0.5.0 przed ponawianiem pracy.
- Zachować `historia-rozmowy.md` i pozostałe cudze zmiany. Jeżeli narzędzie wydania wymaga czystego drzewa, pracować w osobnym czystym worktree.
- Przy niezmienionym stanie rozpocząć następną iterację `0.6` na Q-0004. Jeśli numer lub stan się zmienił, stosować aktualny porządek repozytorium.
- Zapisać zobowiązania programu jako zadania; istniejących T-0006, T-0007 i T-0008 nie dublować. Nowe identyfikatory rezerwuje wyłącznie K.
- Utworzyć manifest SHA-256 historycznych prognoz, danych, wyników i pakietu audytu 0.5.0.
- Zapisać wstępne przewidywania: różne stany początkowe mogą dawać różne odpowiedzi; przy identycznym pełnym stanie, parametrach i późniejszym wymuszeniu istniejący model powinien dawać tę samą odpowiedź. To kontrola modelu, nie nowa hipoteza o materiale.
- Oddzielnie zapisać możliwe zakończenia: test empiryczny, wyłącznie analiza retrospektywna albo brak kwalifikujących danych.

**Wynik:** commit protokołu, manifest, lista zadań i karta przydziałów.

**Odbiór:** `python3 build.py --check` przechodzi; protokół poprzedza nowe obliczenia rozstrzygające.

**Gdy brakuje warunków:** odnotować konkretną przeszkodę; nie otwierać konkurencyjnej numerowanej iteracji i nie naruszać historii poprzedniego audytu.

---

### 2. Przeprowadzić ograniczone poszukiwanie danych w dwóch torach

**Właściciel:** S; K zatwierdza zakres.  
**Zależności:** krok 1.

**Tor główny — Q-0004:**

Szukać serii łączących wcześniejszą kolejność podania, oznaczony świeży materiał, płukanie oraz pomiar zatrzymania. Pierwszeństwo mają dane z pomiarem starego A i B przed wyzwaniem świeżym A oraz kontrolami pojedynczych składników.

Budżet: **60 minut aktywnego wyszukiwania i najwyżej 30 merytorycznych kandydatów**, zależnie od tego, co nastąpi wcześniej.

**Tor pomocniczy — T-0006:**

Przeczytać wcześniejszy dziennik poszukiwań. Sprawdzić wyłącznie nowe ścieżki: inne wydanie dokumentu, oryginalny plik figury, depozyt liczbowy, archiwum instytucjonalne lub materiał powiązany z publikacją.

Budżet: **30 minut i najwyżej 15 nowych kandydatów**. Ponowne otwarcie tego samego skanu nie jest nowym źródłem.

**Dla obu torów:**

- Zapisywać dokładne zapytania, adresy, daty dostępu, odczytane części i przyczynę przyjęcia lub odrzucenia.
- Oddzielać źródło pierwotne od ponownej publikacji tej samej obserwacji.
- Zachować oryginalne pliki i ich hashe.
- Nie kontaktować się z autorami, nie kupować dostępu i nie zakładać, że brak wyniku wyszukiwania dowodzi nieistnienia danych.
- Przy kandydatach do nowego testu przekazywać K najpierw metadane protokołu, bez wartości odpowiedzi przyszłej serii testowej.

**Wynik:** dziennik wyszukiwania, katalog kandydatów i manifest źródeł.

**Odbiór:** każdy kandydat ma jednoznaczny identyfikator, udokumentowane pochodzenie i wskazane brakujące informacje.

**Warunek zatrzymania:** wyczerpanie budżetu kończy poszukiwanie. Brak danych kieruje pracę do projektu pomiaru; nie uruchamia nieograniczonej kolejnej rundy.

---

### 3. Zakwalifikować dane i wyznaczyć granice ich użyteczności

**Właściciel:** D; odbiór K.  
**Zależności:** krok 2.

D klasyfikuje kandydatów do jednej z trzech kategorii:

1. **Dane do nowego testu:** odpowiedni protokół, mierzalne świeże A, identyfikowalne przygotowania, dostępna kalibracja pomiaru i niewykorzystana cała seria testowa.
2. **Dane diagnostyczne:** przydatne, ale już znane, niekompletne albo bez warunków umożliwiających uczciwy test predykcyjny.
3. **Dane niekwalifikujące się:** brak identyfikacji próbki, jednostek, rozróżnienia starego i nowego materiału lub konieczność nieudokumentowanej transformacji.

**Minimalne sprawdzenia dla Q-0004:**

- Czy pomiar dotyczy świeżego A, a nie całkowitego materiału?
- Czy dawka, czasy podania i płukania oraz historia przygotowania są znane?
- Czy można ustalić ilości starego A i B na powierzchni i w cieczy przed wyzwaniem?
- Czy geometria i jednostki pozwalają zbudować scenariusz istniejącego modelu bez zgadywania?
- Czy podano kalibrację, granicę wykrywalności i rodzaj niepewności?
- Czy powtórzenia oznaczają niezależne przygotowania, czy wielokrotne odczyty jednej próbki?
- Czy etykiety zachowują porównywalną kinetykę? Brak takiej podstawy należy jawnie zapisać.

Dane do pomiaru samego efektu kolejności mogą być użyteczne mimo niepełnego stanu początkowego. Nie wolno jednak przedstawiać ich jako testu wyjaśnienia opartego na tym stanie.

**Wybór głównego zbioru:** pierwszeństwo ma kompletność wymaganych obserwacji, następnie dane liczbowe przed digitalizacją, następnie lepiej udokumentowana kalibracja. Remis rozstrzyga stabilny identyfikator źródła, nie wielkość efektu.

**Wynik:** tabela kwalifikacji, mapa braków i decyzja o głównym zbiorze.

**Odbiór:** K potrafi wskazać, które pytanie każdy zbiór może rozstrzygać i którego nie może.

**Brak zbioru:** uruchomić wariant bez danych empirycznych. Pozostałe kroki nadal obejmują kontrole, analizę i projekt pomiaru.

---

### 4. Zamrozić obserwablę, porównania i reguły dostępu do testu

**Właściciel:** K.  
**Zależności:** krok 3.

**Obserwabla główna:**

\[
R(t_w)=
\frac{\text{ilość świeżego A na powierzchni po ustalonym płukaniu}}
{\text{rzeczywiście dostarczona dawka świeżego A}}.
\]

Równolegle raportować ilość bezwzględną. Jednostką obserwacji jest niezależnie przygotowana powierzchnia lub agregat.

**Zamrozić trzy porównania:**

- A→B, B→A i równoczesne A+B przy dopasowanych dawkach i warunkach końcowych;
- prognozę istniejącego modelu z rzeczywistych historii i stanów przed wyzwaniem;
- kontrolę obliczeniową identycznego stanu przed wyzwaniem, która sprawdza, czy kod nie przypisuje skutku samej nazwie historii.

**Dla danych empirycznych:**

- Wybrać czas płukania z udokumentowanego protokołu pomiarowego; nie wybierać go według największej separacji krzywych.
- Domyślnie zatrzymać całe przygotowanie B→A jako test, a A→B, równoczesne A+B i kontrole jako kalibrację.
- Wszystkie odczyty i powtórzenia techniczne tej samej jednostki pozostają w jednym podzbiorze.
- Jeśli taki podział nie jest możliwy, zbiór służy analizie diagnostycznej, nie zastępuje się go korzystniejszym podziałem po obejrzeniu wyników.
- Ustalić próg zgodności na podstawie udokumentowanej charakterystyki pomiaru przed otwarciem testu. Brak uzasadnionego progu oznacza raport błędu bez werdyktu „zaliczony/niezaliczony”.
- Nie traktować SD, SEM, przedziału ufności i granic digitalizacji jako zamiennych wielkości.

D jako opiekun danych przechowuje część testową poza wejściami P i agenta kalibrującego. Odnotować faktyczny dostęp do danych. Jest to separacja procedury analizy, a nie nowy ślepy eksperyment laboratoryjny.

**Wariant syntetyczny:** zachować scenariusz C-0009 jako punkt odniesienia, łącznie z czasem odczytu 30 s. Nie przenosić jego parametrów ani tolerancji na prawdziwy materiał.

**Wynik:** osobny commit szczegółowego protokołu.

**Odbiór:** obserwabla, mianownik, podział, metryki, progi i postępowanie z brakami są zapisane przed dopasowaniem i oceną.

---

### 5. Zbudować minimalny interfejs analizy na sztucznych danych

**Właściciel:** P.  
**Zależności:** krok 4.

Wykorzystać istniejące `simulations.surface`. Nowa warstwa analityczna ma przygotowywać wejścia, uruchamiać model i oceniać obserwacje. Nie przepisuje solvera ani starego `lock/replay`.

**Docelowy interfejs modułu `analysis.fresh_challenge`:**

```text
validate --data DATA --protocol PROTOCOL
controls --protocol PROTOCOL --out NEW_DIRECTORY
lock --calibration DATA --protocol PROTOCOL --out NEW_DIRECTORY
score --locked LOCK --test DATA --out NEW_DIRECTORY
design --protocol PROTOCOL --out NEW_DIRECTORY
```

**Minimalny kontrakt danych obejmuje:**

- identyfikatory źródła, przygotowania i grupy powtórzeń;
- historię oraz fazy dopływu i płukania;
- jednostki, objętość, przepływ i znane warunki;
- stan starego A i B przed wyzwaniem;
- dawkę świeżego A;
- pomiary z czasami, rodzajem niepewności i oznaczeniem cenzorowania;
- pochodzenie każdej wartości oraz przypisanie do kalibracji lub testu.

Puste pole oznacza brak, nigdy zero. Wartości zmierzone, zaczerpnięte z literatury, dopasowane i założone muszą być rozróżnialne.

**Wymagania techniczne:**

- UTF-8 i jawne LF dla nowych CSV, JSON, Markdown i SVG, również na Windows.
- Odmowa nadpisania istniejącego katalogu wynikowego.
- Hash wejść, wersje zależności, commit i rzeczywiste kroki integracji w manifeście.
- `lock` nie przyjmuje danych testowych.
- `score` nie zmienia parametrów.
- Brak ekstrapolacji obserwacji i automatycznego uzupełniania braków.
- Nowe metadane pozostają w warstwie analitycznej, bez naruszania ścisłego kontraktu starego scenariusza.

**Wynik:** narzędzie, opis interfejsu i testy syntetyczne.

**Odbiór:** V potwierdza działanie na przypadkach o znanym wyniku, zanim P otrzyma dane rzeczywiste.

---

### 6. Zweryfikować model i ograniczyć koszt obliczeń

**Właściciel:** P wykonuje; V sprawdza niezależnie; K zatwierdza.  
**Zależności:** krok 5.

Stosować projektową umiejętność `verify-simulation` i istniejące środowisko odtwarzania.

**Obowiązkowe kontrole:**

- ręczne przeliczenie jednej dawki jako stężenie × przepływ × czas;
- bilans każdego znacznika: stan początkowy + dopływ = ciecz + powierzchnia + odpływ;
- zerowe wiązanie i zerowa pojemność;
- układ zamknięty i istniejąca kontrola równowagi;
- dokładne przełączanie faz i odczyty na granicach faz;
- odtworzenie po restarcie i identyczny stan przed świeżym wyzwaniem;
- odtworzenie wcześniejszych C-0007 i C-0009;
- zmniejszanie maksymalnego kroku przy niezmienionych danych i parametrach;
- rozdzielenie różnicy między przygotowaniami od błędu numerycznego.

**Zasady kosztu:**

- Najpierw pilot na trzech historiach i dwóch maksymalnych krokach czasowych.
- Zapisać rzeczywiste czasy, liczbę kroków i rozmiar wyników.
- Pełną serię uruchomić tylko wtedy, gdy pilot przechodzi kontrole.
- Limit początkowy: dwie godziny obliczeń CPU dla eksploracji parametrów. Po jego osiągnięciu zachować wykonane punkty i oznaczyć zakres jako niepełny; nie ogłaszać wniosku wymagającego niezbadanej części.
- Nie uruchamiać 2D/3D w tym planie. Jeżeli wymieszanie jest nieuzasadnione dla wybranych danych, wynik wskazuje ograniczenie modelu i potrzebę osobnej pracy przestrzennej.

**Wynik:** raport kontroli, budżet błędu numerycznego i koszt pilotażu.

**Odbiór:** żadna niewyjaśniona utrata bilansu ani zależność wniosku od kroku integracji.

**Błąd:** zachować pierwszy nieudany przypadek. Poprawić implementację; nie podnosić tolerancji dla uzyskania pozytywnego wyniku.

---

### 7. Przygotować prognozę albo warunkową analizę projektową

**Właściciel:** agent analityczny w osobnym kontekście; K nadzoruje.  
**Zależności:** kroki 3–6.

**Jeżeli istnieją odpowiednie dane kalibracyjne:**

- Używać wyłącznie istniejących parametrów pojemności i kinetyki A/B. Parametry zmierzone bezpośrednio pozostają ustalone.
- Dla parametrów nieznanych wymagać uzasadnionych zakresów pochodzących ze źródeł lub kontroli kalibracyjnych.
- Jako pierwszą, ograniczoną analizę stosować skończoną siatkę: dolna granica, środek i górna granica każdego zakresu; środek geometryczny dla dodatnich zakresów, arytmetyczny dla zakresów obejmujących zero. Maksymalnie pięć zmiennych parametrów daje 243 kombinacje.
- Wynik odnosić jawnie do zbadanej siatki. Nie przedstawiać jej obwiedni jako dowodu obejmującego wszystkie wartości ciągłe.
- Wybrać prognozę nominalną według zamrożonej funkcji błędu kalibracji; remisy rozstrzygać ustalonym porządkiem parametrów.
- Zachować wszystkie kombinacje zgodne z uprzednio ustalonym kryterium kalibracji. Ich rozrzut prognoz jest analizą wrażliwości, nie automatycznie przedziałem ufności.
- Dodać prostą prognozę odniesienia: średnią retencję kalibracyjną w tym samym czasie płukania, z równą wagą historii i następnie niezależnych przygotowań w obrębie historii.
- Zapisać prognozy i hashe w osobnym commicie przed otwarciem testu.

**Jeżeli danych lub zakresów brakuje:**

Wykonać wyłącznie analizę syntetyczną wokół istniejącego scenariusza: zmieniać pojedynczo pojemność i cztery stałe kinetyczne przez mnożniki 0,5; 1; 2, zachowując pozostałe wejścia. To analiza warunkowa, bez dopasowania do materiału. Jej celem jest ustalenie, które brakujące pomiary najbardziej ograniczają prognozę świeżej retencji.

**Wynik:** zamrożona prognoza albo raport warunkowej wrażliwości.

**Odbiór:** parametry nie zostały dobrane na podstawie testu; brak identyfikowalności pozostaje widoczny.

---

### 8. Ocenić nową serię i przygotować dokładnie określony następny pomiar

**Właściciel:** V otwiera test i liczy wynik; K interpretuje.  
**Zależności:** krok 7.

**Gdy nowy test jest dostępny:**

- Sprawdzić zgodność hashy przed obliczeniem.
- Raportować retencję bezwzględną i ułamkową, błąd modelu i odniesienia oraz liczbę niezależnych przygotowań.
- Techniczne powtórzenia najpierw sprowadzać do obserwacji przypisanej jednej jednostce; nie zwiększać nimi sztucznie mianownika.
- Braki i cenzorowanie obsługiwać według zamrożonego protokołu. Nie liczyć pełnego wyniku na korzystniejszym podzbiorze.
- Osobno ocenić obecność efektu kolejności i zdolność modelu do jego przewidzenia.
- Gdy model nie zgadza się z pomiarem, wskazać dopuszczalne alternatywy: błędny stan początkowy, transport, właściwości etykiet, niepełna kinetyka lub inna dostępność miejsc. Sam błąd prognozy nie identyfikuje mechanizmu.

**W każdym wariancie przygotować projekt pomiaru:**

- dla Q-0004: trzy historie, kontrole A-only, B-only i nieprzygotowanej powierzchni, stan przed wyzwaniem, wyróżnione świeże A, jego dawka, retencja i odpływ;
- dla Q-0006: co najmniej dwa wieki przygotowania i dwa przepływy, z pomiarami starego materiału na powierzchni, w cieczy i odpływie oraz nowego materiału na powierzchni;
- wskazać minimalną wymaganą dokładność jako funkcję przewidywanej separacji i błędu numerycznego; nie wymyślać liczby replik bez informacji o zmienności pomiaru;
- opracować szkic prośby o konkretne pliki, metadane i wyjaśnienia. Odbiorcę zweryfikować na oficjalnej stronie. Niczego nie wysyłać.

**Tor T-0006:** jeśli pozyskano lepsze źródło, zachować je jako nowy pakiet. Ewentualna ocena Figure 4 pozostaje retrospektywna i korzysta z niezmienionej prognozy oraz wcześniejszych kryteriów. Nie jest testem Q-0004.

**Wynik:** raport oceny lub udokumentowanego braku danych, projekt pomiaru i gotowy szkic korespondencji.

---

### 9. Przeprowadzić niezależny odbiór i uzupełnić rejestr

**Właściciel:** świeży V; rekordy zmienia wyłącznie K.  
**Zależności:** krok 8.

V otrzymuje przypięty commit, manifest wejść i komendy odtworzenia. Pracuje z czystego checkoutu i nowego środowiska.

**Zakres odbioru:**

- odtworzenie tabel i figur z wejść;
- niezależne przeliczenie jednej dawki, jednego bilansu i końcowej metryki;
- potwierdzenie podziału danych oraz chronologii zamrożenia prognozy;
- kontrola, czy procedura kalibracji nie otwiera danych testowych;
- testy jednostek, braków, duplikatów, niewłaściwych hashy i niedozwolonego nadpisania;
- zgodność niepewności z tym, co faktycznie podało źródło;
- brak zmian historycznych artefaktów;
- zgodność raportu z obliczeniami, w tym mianowników i ograniczeń;
- pełne wymagane testy oraz odtwarzanie nowych twierdzeń.

K następnie:

- dodaje nowe rekordy tylko dla wyników rzeczywiście uzyskanych;
- zachowuje wcześniejsze stwierdzenia, dopisując nowe dowody;
- aktualizuje przewodnik analizy i rekord iteracji;
- utrzymuje rozróżnienie wyniku syntetycznego, retrospektywnego i predykcyjnego;
- pozostawia Q-0004 otwarte, jeśli brak odpowiednich pomiarów;
- zamyka T-0006 tylko po spełnieniu jego pełnego warunku, a nie za samą kolejną próbę;
- pozostawia Q-0005 i Q-0006 otwarte, jeżeli ich własne wymagania nie zostały spełnione;
- po zmianach statusów uruchamia `python3 research.py stat`.

**Wynik:** raport niezależnego odbioru, spójne rekordy i jedna rekomendacja dalszej pracy wynikająca z ustalonej przeszkody.

**Odbiór:** brak niewyjaśnionych rozbieżności. Nieudana kontrola wraca do właściciela właściwego etapu; nie zmienia kryterium naukowego.

---

### 10. Zamknąć iterację, opublikować i zweryfikować stan zewnętrzny

**Właściciel:** K.  
**Zależności:** pozytywny odbiór kroku 9.

**Czynności:**

- Uzupełnić wynik, decyzję i dalsze pytanie w iteracji; zamknąć ją zgodnie z rzeczywistym rezultatem.
- Dodać wpis do changelogu opisujący znaczenie wyniku dla programu. Brak rozstrzygnięcia nie jest wynikiem przeciw hipotezie.
- Regenerować dokumenty wyłącznie narzędziami repozytorium.
- Przed każdym commitem wykonać `python3 build.py --check`.
- Przed wydaniem wykonać `python3 build.py --test`, wymagane kontrole symulacyjne i odtworzenie nowych twierdzeń.
- Zamknąć wersję narzędziem wydania, wypchnąć gałąź i utworzyć PR do `main`.
- Poczekać na wszystkie wymagane kontrole CI, w tym Windows. Nie normalizować błędnych artefaktów w teście po to, aby ukryć problem z zapisem pliku.
- Scalić merge commitem po przejściu CI. Nie wypychać tagu ręcznie.
- Potwierdzić SHA zdalnego `main`, tag pipeline’u oraz opublikowane artefakty.
- Sprawdzić, czy istniejący indeks odczytał właściwy SHA i zawiera nowy wynik wraz z ograniczeniami. Nie zmieniać kodu agregatora.
- Zachować cudze pliki przy aktualizacji lokalnego `main`.

**Raport końcowy ma podać:**

- co rozstrzygnięto;
- jakie dane i obliczenia to uzasadniają;
- co pozostało nierozstrzygnięte;
- które zadania pozostają otwarte;
- link do PR, wydania i odtwarzalnego wyniku;
- jeden następny krok o najwyższym priorytecie.

**Warunek zakończenia programu:** opublikowana, odtwarzalna odpowiedź na wybrany zakres — również wtedy, gdy odpowiedzią jest udokumentowana niewystarczalność danych i gotowy projekt pomiaru. Nie trzeba uzyskać pozytywnego wyniku modelu ani sztucznie zamknąć wszystkich pytań.
