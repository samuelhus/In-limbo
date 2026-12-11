// Losstaande scroll-testsketch, ZONDER wifi/HTTP. Laat doorlopend tekst over
// het scherm scrollen op de bevestigde HARDWARE_TYPE/bedrading (zie
// test/hardware_type_test en test/display_test), als laatste visuele check
// vóór je teruggaat naar de echte firmware (ledscherm.ino toont zelf enkel
// statische tekst, geen scroll -- dit is puur een extra hardwarecheck).
//
// Letters zijn een strengere test dan cijfers: een gespiegelde "2" valt
// nauwelijks op, een gespiegelde "E" of "R" wel meteen.
//
// Pin-/hardwareconstanten zijn bewust een eigen, vaste kopie i.p.v. een
// include van ../../config.h (wegwerp-diagnosetool, standalone in de
// Arduino IDE). Hou ze in sync met config.h als je de bedrading wijzigt.

#include <MD_Parola.h>
#include <MD_MAX72xx.h>

#define HARDWARE_TYPE MD_MAX72XX::FC16_HW
#define MAX_DEVICES   8 // beide modules (2x 4 chips)
#define DATA_PIN      23 // DIN
#define CLK_PIN       18 // CLK
#define CS_PIN        5  // CS/LOAD

#define SCROLL_SPEED  40 // ms per stap, lager = sneller
#define SCROLL_PAUSE  500 // ms pauze tussen herhalingen

MD_Parola display = MD_Parola(HARDWARE_TYPE, DATA_PIN, CLK_PIN, CS_PIN, MAX_DEVICES);

const char SCROLL_TEXT[] = "IN LIMBO - ABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789 ";

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("Scroll-test gestart");

  display.begin();
  display.setIntensity(4);
  display.setTextAlignment(PA_LEFT);
  display.displayScroll(SCROLL_TEXT, PA_LEFT, PA_SCROLL_LEFT, SCROLL_SPEED);
}

void loop() {
  if (display.displayAnimate()) {
    display.displayReset();
  }
}
