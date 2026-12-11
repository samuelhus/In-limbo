#pragma once

// Niet-geheime configuratie voor het CO2-infopaneel. Wifi-credentials staan
// apart in secrets.h (niet ingecheckt, zie secrets.h.example).
// Zie prd/PRD_ledscherm.md voor de achterliggende requirements per sectie.

// --- Display-bedrading (2x MAX7219 4-in-1, gechained, §5) ---
// Elk "4-in-1"-bordje bevat 4 losse MAX7219-chips (één per 8x8-blok),
// intern al gechained -- MAX_DEVICES telt dus chips, niet bordjes:
// 2 bordjes x 4 chips = 8.
#define HARDWARE_TYPE MD_MAX72XX::FC16_HW
#define MAX_DEVICES   8
#define DATA_PIN      23 // DIN
#define CLK_PIN       18 // CLK
#define CS_PIN        5  // CS/LOAD

// --- Weergave (§6.4, §6.6) ---
#define DISPLAY_INTENSITY 4 // 0-15, na installatie ter plaatse finetunen
#define STARTUP_TEXT      "<1312>"

// --- Backend (§4, §6.2) ---
#define API_HOST "inlimbo.brussels"
#define API_PATH "/api/impact/platform/ytd"
#define API_PORT 443

#define FETCH_INTERVAL_MS ((unsigned long)300000) // 5 minuten
#define HTTP_TIMEOUT_MS   ((unsigned long)10000)  // 10s

// --- "Niet live"-indicator (§6.5) ---
#define STALE_BLINK_INTERVAL_MS ((unsigned long)500)

// --- Wifi-reconnect ---
#define WIFI_RECONNECT_INTERVAL_MS ((unsigned long)5000)
