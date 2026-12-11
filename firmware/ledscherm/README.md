# firmware/ledscherm — CO2-infopaneel

Firmware voor het fysieke LED CO2-infopaneel (ESP32 + 2x MAX7219
dot-matrixmodule) dat het YTD CO2-cijfer van In Limbo toont. Volledige
requirements, hardwarekeuzes en aanvaarde risico's staan in
[`prd/PRD_ledscherm.md`](../../prd/PRD_ledscherm.md) — dit README beperkt zich
tot bouw-/flashinstructies.

Dit is een gewone **Arduino IDE-sketch**: de map heet `ledscherm` en bevat
`ledscherm.ino` — open dat bestand rechtstreeks in de Arduino IDE, de
bijhorende tabs (`config.h`, `secrets.h`) worden automatisch mee geopend.

## Waarom dit in de monorepo staat i.p.v. een apart repo

Dit is een fysiek toestel met een eigen firmware-toolchain (Arduino IDE),
volledig los van de web-app z'n build/deploy-pipeline (geen npm/pip, geen
CI-hook hier). Toch is het bewust **in deze monorepo** geplaatst i.p.v. een
apart repo:

- De firmware heeft precies één afhankelijkheid: het responseformaat van
  `GET /api/impact/platform/ytd` (`backend/routes/impact.py:40`). Die
  koppeling is makkelijker te bewaken als beide in dezelfde repo staan — een
  wijziging aan dat endpoint is dan zichtbaar naast de firmware die ervan
  afhangt, i.p.v. verspreid over twee repo's die uit sync kunnen raken.
- Eén klein toestel rechtvaardigt geen apart repo, aparte issue-tracker of
  aparte toegangsrechten — de map is zelfstandig genoeg (eigen sketch, eigen
  `.gitignore` voor `secrets.h`) om gewoon een submap te blijven.

De map is verder volledig geïsoleerd: niets in `backend/` of `frontend/`
verwijst hiernaar, en niets hier wordt meegenomen in hun build/test-commando's.

## Hardware

Zie PRD §5 en §10 voor de volledige onderdelenlijst, prijzen en
bedradingskeuze. Kort:

| Onderdeel | Pin (ESP32) |
|---|---|
| DIN | GPIO23 |
| CLK | GPIO18 |
| CS/LOAD | GPIO5 |

(Controleer de pin-lay-out van je specifieke DevKit-bordje — deze GPIO's zijn
vrij op de meeste WROOM-32 DevKits, maar niet gegarandeerd identiek op elk
bordje.)

## Eenmalige setup van de Arduino IDE

1. **ESP32-bordondersteuning installeren**: Bestand > Voorkeuren
   ("Preferences") > veld "Additional Boards Manager URLs" aanvullen met:

   ```
   https://espressif.github.io/arduino-esp32/package_esp32_index.json
   ```

   Daarna Tools > Board > Boards Manager..., zoek op "esp32" en installeer
   het pakket **esp32 by Espressif Systems**.

2. **Libraries installeren** via Tools > Manage Libraries... (Library
   Manager), telkens de exacte naam opzoeken en installeren:
   - `MD_Parola` (auteur MajicDesigns)
   - `MD_MAX72XX` (auteur MajicDesigns)
   - `ArduinoJson` (auteur Benoit Blanchon)

3. **CH340-driver**: als je bordje niet als seriële poort verschijnt in
   Tools > Port, installeer dan de CH340-driver voor je OS (de meeste
   goedkope ESP32 WROOM DevKits met USB-C gebruiken deze USB-naar-serieel-chip).

## Flashen

1. Open `ledscherm.ino` in de Arduino IDE (via `firmware/ledscherm/ledscherm.ino`).
2. Kopieer `secrets.h.example` naar `secrets.h` (in dezelfde map, of via
   het "+"-tabblad in de IDE) en vul je wifi-SSID/wachtwoord in. Dit bestand
   wordt nooit ingecheckt (zie `.gitignore`).
3. Sluit de ESP32 aan via USB-C.
4. Tools > Board > **ESP32 Dev Module** selecteren.
5. Tools > Port > de seriële poort van je bordje selecteren.
6. Klik Upload (pijltje-icoon).
7. Tools > Serial Monitor, baudrate **115200**, om de eerste opstart te
   volgen (wifi-verbinding, eerste fetch).

## Problemen oplossen

### Upload faalt met "Failed to connect to ESP32: No serial data received"

De ESP32 reageert niet op de sync-sequentie van `esptool` bij het begin van
de upload. Probeer in deze volgorde:

1. **BOOT-knop ingedrukt houden** tijdens het "Connecting..."-gedeelte van de
   upload (loslaten zodra de upload écht start). Goedkope/klonen DevKits
   missen soms het automatische reset-circuit dat de IDE normaal gebruikt om
   het bordje zelf in flashmodus te zetten.
2. Sluit de **Seriële Monitor** en elk ander programma dat de COM-poort
   bezet kan houden — een poort kan maar door één proces tegelijk geopend
   worden.
3. Probeer een **andere USB-kabel**: veel goedkope kabels zijn "charge-only"
   (geen datalijnen).
4. Probeer een andere USB-poort, en verlaag eventueel Tools > Upload Speed
   (bv. naar 115200) als een hogere snelheid niet stabiel blijkt.

### Display toont niet de verwachte tekst, maar bv. één los brandend LED-je

Dit wijst op een **bedradingsprobleem** op de MAX7219-chain, niet op een
firmwarebug — de renderlogica in `ledscherm.ino` is te eenvoudig om zo'n
specifiek symptoom te veroorzaken. De klassieke fout bij het zelf bedraden
van zo'n chain: enkel **DIN** wordt echt van module naar module doorgelust;
**VCC, GND, CLK en CS/LOAD moeten parallel naar beide modules**, rechtstreeks
vanaf de ESP32:

| Signaal | Bedrading |
|---|---|
| VCC, GND | parallel naar **beide** modules |
| CLK, CS/LOAD | parallel naar **beide** modules (gedeelde bus) |
| DIN | enkel dit signaal geketend: ESP32 → module 1 DIN, module 1 **DOUT** → module 2 DIN |

Controleer, in volgorde van waarschijnlijkheid: voeding op beide modules,
CLK/CS op beide modules (niet enkel module 1), de DOUT→DIN-soldeerverbinding
tussen module 1 en 2, en de fysieke oriëntatie van beide modules (dezelfde
richting gemonteerd).

Gebruik `test/display_test/display_test.ino` (losstaand, geen wifi/HTTP
nodig) om dit te isoleren van de echte firmware:

1. **Chip-testmodus** (stap 1 in het testsketch): elke MAX7219 zet zélf al
   zijn LED's aan, los van de adressering. Licht een module hier niet
   volledig op, dan bereikt CLK/CS/voeding die module niet — bevestigt een
   bedradingsfout vóór er zelfs sprake is van correcte data.
2. **Kolom-sweep** (stap 2): één lichtpunt wandelt over de volle 64 kolommen.
   Stopt de sweep halverwege (bv. na kolom 31, het einde van module 1), dan
   bereikt de DOUT→DIN-verbinding module 2 niet.

Toont de testsketch hetzelfde defect: bedrading nakijken zoals hierboven,
geen firmwarewijziging nodig. Werkt de testsketch wel correct: het probleem
zit dan specifiek in `ledscherm.ino` — meld dat, want dat is dan onverwacht.

### Scherm toont tekst, maar gespiegeld/ondersteboven/door elkaar gehusseld

Dit wijst niet op een bedradingsprobleem (stap 1-2 hierboven slagen dan
meestal gewoon), maar op een verkeerde `HARDWARE_TYPE` in `config.h`. De
`MD_MAX72XX`-library ondersteunt 4 varianten (`PAROLA_HW`, `GENERIC_HW`,
`ICSTATION_HW`, `FC16_HW`) omdat goedkope klonenbordjes onderling verschillen
in hoe de 4 chips van een "4-in-1"-module intern bedraad zijn — welke variant
bij jouw exemplaar hoort is niet af te leiden uit het uiterlijk van het
bordje, enkel door uit te proberen.

Gebruik `test/hardware_type_test/hardware_type_test.ino` (losstaand, geen
wifi/HTTP nodig, test enkel de module die nu aangesloten is): doorloopt
automatisch alle 4 varianten en toont telkens "1234". Noteer bij welke
variant de cijfers rechtop en leesbaar staan, en zet die waarde in
`HARDWARE_TYPE` in `config.h` (en, voor de volledigheid, in
`test/display_test/display_test.ino`, dat los van `config.h` zijn eigen kopie
bijhoudt — zie het commentaar bovenaan dat bestand).

## Configuratie aanpassen

Niet-geheime instellingen (pinout, helderheid, fetch-interval, API-host)
staan in `config.h`, niet in de sketch zelf. De helderheid
(`DISPLAY_INTENSITY`, 0-15) is bewust een vaste waarde die je na montage ter
plaatse finetunet op basis van het omgevingslicht (PRD §6.4) — pas aan en
herflash.

## v1-beperkingen

Geen OTA-updates: elke firmwarewijziging vereist een herflash via USB-C. Geen
historiek, geen remote monitoring, geen alerting bij langdurige uitval — zie
PRD §11 voor de volledige out-of-scope-lijst.
