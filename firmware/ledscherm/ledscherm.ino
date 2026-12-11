// CO2-infopaneel firmware (ESP32 + 2x MAX7219 dot-matrix, chained).
// Haalt periodiek het YTD CO2-cijfer op bij het In Limbo-platform en toont
// het statisch op een 64x8 LED-matrix. Zie prd/PRD_ledscherm.md voor de
// volledige requirements; sectieverwijzingen (§x.x) hieronder wijzen daarnaar.

#include <Arduino.h>
#include <math.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <MD_Parola.h>
#include <MD_MAX72XX.h>

#include "config.h"
#include "secrets.h"

MD_Parola myDisplay = MD_Parola(HARDWARE_TYPE, DATA_PIN, CLK_PIN, CS_PIN, MAX_DEVICES);

String lastGoodText = STARTUP_TEXT;
bool stale = false;
bool blinkState = false;
unsigned long lastFetchAttempt = 0;
unsigned long lastBlink = 0;
unsigned long lastWifiAttempt = 0;

// Formatteert een geheel getal met duizendtal-punten, bv. 4567 -> "4.567" (§6.3).
String formatThousands(long value) {
  if (value < 0) value = 0;
  String digits = String(value);
  String out;
  int len = digits.length();
  for (int i = 0; i < len; i++) {
    if (i > 0 && (len - i) % 3 == 0) out += '.';
    out += digits[i];
  }
  return out;
}

void renderValue(const String &text) {
  myDisplay.displayClear();
  myDisplay.print(text);
}

// Breedte (in kolommen) die 'text' zou innemen in het huidige lettertype,
// incl. 1px tussenruimte na elk teken -- zelfde telling als MD_Parola intern
// gebruikt om een rendering te bepalen.
uint16_t textWidthPx(const String &text) {
  uint16_t width = 0;
  uint8_t cBuf[8];
  for (uint16_t i = 0; i < text.length(); i++) {
    width += myDisplay.getGraphicObject()->getChar(text[i], sizeof(cBuf), cBuf) + 1;
  }
  return width;
}

// Voegt " kg" toe aan het geformatteerde getal, maar enkel als dat nog past
// op de 64-koloms-matrix -- anders blijft het kale getal staan (bv. zodra het
// YTD-totaal richting het 7-cijferbudget uit §4 van de PRD groeit).
String withUnitIfFits(const String &numberText) {
  String withUnit = numberText + " kg";
  const uint16_t displayWidthPx = MAX_DEVICES * 8;
  return (textWidthPx(withUnit) <= displayWidthPx) ? withUnit : numberText;
}

// Knippert een enkele pixel in de hoek om "niet live" aan te geven (§6.5).
void setStaleIndicator(bool on) {
  myDisplay.getGraphicObject()->setPoint(0, 0, on);
}

void connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Verbinden met wifi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  Serial.println("Verbonden, IP: " + WiFi.localIP().toString());
}

// Niet-blokkerende reconnect met een korte cooldown tussen pogingen (§6.1).
void ensureWifiConnected() {
  if (WiFi.status() == WL_CONNECTED) return;

  unsigned long now = millis();
  if (now - lastWifiAttempt < WIFI_RECONNECT_INTERVAL_MS) return;
  lastWifiAttempt = now;

  Serial.println("Wifi verbroken, opnieuw verbinden...");
  WiFi.disconnect();
  WiFi.reconnect();
}

// Haalt totalCo2Kg op via GET /api/impact/platform/ytd. Geeft true terug bij
// succes en vult outValue; anders blijft outValue ongewijzigd (§6.2, §6.5).
bool fetchYtd(double &outValue) {
  if (WiFi.status() != WL_CONNECTED) return false;

  WiFiClientSecure client;
  client.setInsecure(); // aanvaard risico, zie prd/PRD_ledscherm.md §12.2

  HTTPClient http;
  http.setConnectTimeout(HTTP_TIMEOUT_MS);
  http.setTimeout(HTTP_TIMEOUT_MS);

  if (!http.begin(client, API_HOST, API_PORT, API_PATH, true)) {
    Serial.println("HTTP begin() mislukt");
    return false;
  }

  int status = http.GET();
  if (status != HTTP_CODE_OK) {
    Serial.printf("Onverwachte HTTP-status: %d\n", status);
    http.end();
    return false;
  }

  // Filter: enkel totalCo2Kg parsen, de rest van de response (byCategory,
  // methodology, ...) interesseert het scherm niet en kost onnodig RAM.
  JsonDocument filter;
  filter["totalCo2Kg"] = true;

  JsonDocument doc;
  DeserializationError err =
      deserializeJson(doc, http.getStream(), DeserializationOption::Filter(filter));
  http.end();

  if (err) {
    Serial.print("JSON-parsefout: ");
    Serial.println(err.c_str());
    return false;
  }
  if (doc["totalCo2Kg"].isNull()) {
    Serial.println("Veld totalCo2Kg ontbreekt in response");
    return false;
  }

  outValue = doc["totalCo2Kg"].as<double>();
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(200);

  myDisplay.begin();
  myDisplay.setIntensity(DISPLAY_INTENSITY);
  myDisplay.setTextAlignment(PA_CENTER);
  renderValue(STARTUP_TEXT); // §6.6: tonen tot eerste fetch lukt

  connectWifi();
}

void loop() {
  ensureWifiConnected();

  unsigned long now = millis();

  if (lastFetchAttempt == 0 || now - lastFetchAttempt >= FETCH_INTERVAL_MS) {
    lastFetchAttempt = now;

    double value;
    if (fetchYtd(value)) {
      lastGoodText = withUnitIfFits(formatThousands(lround(value)));
      if (stale) {
        stale = false;
        setStaleIndicator(false);
      }
      renderValue(lastGoodText);
      Serial.println("Nieuw cijfer: " + lastGoodText);
    } else {
      stale = true;
      Serial.println("Fetch mislukt, laatst bekend cijfer blijft staan");
    }
  }

  if (stale && now - lastBlink >= STALE_BLINK_INTERVAL_MS) {
    lastBlink = now;
    blinkState = !blinkState;
    setStaleIndicator(blinkState);
  }
}
