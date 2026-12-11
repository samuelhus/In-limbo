// Losstaande hardware-testsketch voor de MAX7219-chain, ZONDER wifi/HTTP.
// Doel: bevestigen of een display-probleem in de bedrading zit of in de
// ledscherm.ino-firmware, los van elkaar testen (zie
// firmware/ledscherm/README.md, sectie "Problemen oplossen").
//
// Pin-/hardwareconstanten hieronder zijn bewust een eigen, vaste kopie i.p.v.
// een include van ../../config.h — dit is een wegwerp-diagnosetool die je
// standalone in de Arduino IDE moet kunnen openen zonder padproblemen. Hou ze
// in sync met config.h als je de bedrading wijzigt.

#include <MD_MAX72xx.h>

#define HARDWARE_TYPE MD_MAX72XX::FC16_HW
#define MAX_DEVICES   8 // beide modules terug aangesloten (2x 4 chips), HARDWARE_TYPE bevestigd via hardware_type_test.ino
#define DATA_PIN      23 // DIN
#define CLK_PIN       18 // CLK
#define CS_PIN        5  // CS/LOAD

MD_MAX72XX mx = MD_MAX72XX(HARDWARE_TYPE, DATA_PIN, CLK_PIN, CS_PIN, MAX_DEVICES);

const uint16_t TOTAL_COLUMNS = MAX_DEVICES * 8;

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("MAX7219-hardwaretest gestart");

  mx.begin();
  mx.control(MD_MAX72XX::INTENSITY, 4);
}

// Chip-ingebouwde testmodus: elke MAX7219 zet ZELF al zijn 64 LED's aan op
// volle helderheid, los van wat er in het scherm-geheugen staat. Als een
// module hier niet volledig oplicht, bereikt CLK/CS/voeding die module niet
// correct — dat wijst rechtstreeks naar een bedradingsfout, nog vóór er
// sprake is van correcte adressering.
void runChipTestMode() {
  Serial.println("Stap 1: chip-testmodus (verwacht: ALLE LED's van BEIDE modules aan)");
  mx.control(MD_MAX72XX::TEST, MD_MAX72XX::ON);
  delay(2000);
  mx.control(MD_MAX72XX::TEST, MD_MAX72XX::OFF);
  delay(500);
}

// Adresseringstest: één kolom per keer laten oplichten, van links naar
// rechts over de volledige 64 kolommen. Blijft de sweep ergens halverwege
// steken (bv. na kolom 31, het einde van module 1), dan bereikt de
// DOUT-naar-DIN-verbinding tussen module 1 en module 2 die tweede module niet.
void runColumnSweep() {
  Serial.println("Stap 2: kolom-sweep (verwacht: 1 lichtpunt wandelt vloeiend over de volle breedte)");
  mx.clear();
  for (uint16_t col = 0; col < TOTAL_COLUMNS; col++) {
    Serial.printf("  -> zet kolom %u aan (module %u, lokale kolom %u)\n", col, col / 8, col % 8);
    mx.setPoint(0, col, true);
    delay(300);
    mx.setPoint(0, col, false);
  }
}

// Rij-test op module 0, kolom 0 (die kolom licht al zichtbaar op). Beweegt
// het lichtpunt hier wél verticaal, dan zijn rijen en kolommen van dit
// bordje fysiek omgewisseld t.o.v. wat de library verwacht -- oplossing is
// dan r/c om te wisselen in de renderlogica, geen HARDWARE_TYPE-kwestie.
void runRowSweep() {
  Serial.println("Stap 3: rij-sweep op kolom 0 (verwacht: 1 lichtpunt wandelt verticaal over de 8 rijen)");
  mx.clear();
  for (uint8_t row = 0; row < 8; row++) {
    Serial.printf("  -> zet rij %u aan (kolom 0)\n", row);
    mx.setPoint(row, 0, true);
    delay(300);
    mx.setPoint(row, 0, false);
  }
}

// Broadcast-test: schrijft dezelfde rij-0-bitwaarde naar ALLE 8 chips in één
// transactie (via setRow met een device-bereik), i.p.v. setPoint's aanpak van
// telkens 1 chip echte data + 7 chips "no-op"-vulbytes in dezelfde transactie.
// Als goedkope/klooncontrollers no-op niet correct doorgeven in een gedeelde
// keten, zou dat precies verklaren waarom setPoint niets zichtbaars doet maar
// de chip-testmodus (die ECHTE data naar alle chips tegelijk stuurt) wel
// werkt. Verwacht bij succes: op ALLE 8 modules tegelijk beweegt een lichtpunt
// horizontaal binnen die module, in sync.
void runBroadcastRowTest() {
  Serial.println("Stap 4: broadcast rij-test (verwacht: op ELKE module tegelijk beweegt 1 lichtpunt)");
  mx.clear();
  for (uint8_t bit = 0; bit < 8; bit++) {
    uint8_t value = 1 << bit;
    Serial.printf("  -> broadcast rij 0 = 0x%02X naar alle modules\n", value);
    mx.setRow(0, MAX_DEVICES - 1, 0, value);
    delay(300);
  }
  mx.setRow(0, MAX_DEVICES - 1, 0, 0);
}

// Helderheidscontrole: TEST-modus dwingt ALTIJD maximale helderheid af,
// ongeacht de ingestelde intensiteit -- alle voorgaande stappen gebruikten
// intensiteit 4/15. Zet hier de VOLLEDIGE rij 0 over alle modules aan (een
// rechte lijn over de volle 64 pixels breed) op MAXIMALE helderheid, om uit
// te sluiten dat losse punten gewoon te zwak branden om op te merken.
void runMaxBrightnessFullRowTest() {
  Serial.println("Stap 5: volle rij op max helderheid (verwacht: 1 rechte lijn over de VOLLE breedte)");
  mx.control(MD_MAX72XX::INTENSITY, MAX_INTENSITY);
  mx.setRow(0, MAX_DEVICES - 1, 0, 0xFF);
  delay(3000);
  mx.setRow(0, MAX_DEVICES - 1, 0, 0);
  mx.control(MD_MAX72XX::INTENSITY, 4);
}

void loop() {
  runChipTestMode();
  runColumnSweep();
  runRowSweep();
  runBroadcastRowTest();
  runMaxBrightnessFullRowTest();
  delay(1000);
}
