// Losstaande diagnosesketch om vast te stellen welke MD_MAX72XX-HARDWARE_TYPE
// bij deze specifieke klonenbordjes hoort, los van wifi/HTTP en los van
// config.h/ledscherm.ino (zie firmware/ledscherm/README.md, sectie
// "Problemen oplossen").
//
// Context: de twee 4-in-1 MAX7219-modules zijn ontkoppeld; dit test enkel de
// ene module die nu nog aangesloten is (4 chips). config.h staat momenteel op
// FC16_HW, maar test/display_test/display_test.ino stond nog op ICSTATION_HW
// van een eerdere, niet afgeronde test -- dit sketch doorloopt gewoon alle 4
// mogelijke waarden i.p.v. te gokken.
//
// Gebruik: flash, open Serial Monitor (115200). Elke 6s schakelt de sketch
// naar de volgende HARDWARE_TYPE en toont "1234" gecentreerd op het scherm.
// Noteer bij welke variant de cijfers CORRECT leesbaar zijn (rechtop, van
// links naar rechts, niet gespiegeld/omgekeerd/door elkaar gehusseld) -- dat
// is de waarde die je in config.h moet zetten.

#include <MD_Parola.h>
#include <MD_MAX72XX.h>

#define DATA_PIN    23 // DIN
#define CLK_PIN     18 // CLK
#define CS_PIN      5  // CS/LOAD
#define MAX_DEVICES 4  // 1 module (4 chips) -- module 2 is nu losgekoppeld

struct HwOption {
  MD_MAX72XX::moduleType_t type;
  const char *name;
};

const HwOption HW_OPTIONS[] = {
  {MD_MAX72XX::PAROLA_HW,    "PAROLA_HW"},
  {MD_MAX72XX::GENERIC_HW,   "GENERIC_HW"},
  {MD_MAX72XX::ICSTATION_HW, "ICSTATION_HW"},
  {MD_MAX72XX::FC16_HW,      "FC16_HW"},
};
const uint8_t HW_OPTION_COUNT = sizeof(HW_OPTIONS) / sizeof(HW_OPTIONS[0]);

// Dynamisch heraangemaakt per variant: HARDWARE_TYPE wordt in de MD_Parola-
// constructor meegegeven, er is geen manier om 'm achteraf te wijzigen op
// eenzelfde instantie.
MD_Parola *display = nullptr;

void showOption(uint8_t index) {
  const HwOption &opt = HW_OPTIONS[index];

  Serial.println();
  Serial.printf("=== Test %u/%u: HARDWARE_TYPE = %s ===\n", index + 1, HW_OPTION_COUNT, opt.name);
  Serial.println("Verwacht bij de JUISTE variant: \"1234\" rechtop en leesbaar van links naar rechts.");
  Serial.println("Fout: gespiegeld, ondersteboven, verspringende/door elkaar gehusselde segmenten.");

  delete display;
  display = new MD_Parola(opt.type, DATA_PIN, CLK_PIN, CS_PIN, MAX_DEVICES);
  display->begin();
  display->setIntensity(4);
  display->setTextAlignment(PA_CENTER);
  display->displayClear();
  display->print("1234");
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("HARDWARE_TYPE-test gestart (1 module, 4 chips, losstaand van config.h)");
  showOption(0);
}

void loop() {
  static uint8_t index = 0;
  static unsigned long lastSwitch = 0;
  const unsigned long INTERVAL_MS = 6000;

  if (millis() - lastSwitch >= INTERVAL_MS) {
    lastSwitch = millis();
    index = (index + 1) % HW_OPTION_COUNT;
    showOption(index);
  }
}
