/*
 * Solar Mailbox Mail-Presence Node (ESP32 - Optional Linux Hub Reporting)
 * - Strictly solar + supercap / LiFePO4 buffer at the mailbox
 * - Reads IR break-beam receiver on PIN_IR_RX (HIGH = beam broken = mail present)
 * - Drives external high-brightness blinking LED on PIN_LED
 * - Publishes "present" / "empty" to Linux hub MQTT topic home/mailbox/state
 *   (Swap Wi-Fi/MQTT block for LoRa TX if metal mailbox blocks Wi-Fi at 40 ft)
 */

#include <WiFi.h>
#include <PubSubClient.h>

const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";
const char* MQTT_HOST = "192.168.1.100"; // Linux hub IP
const int   MQTT_PORT = 1883;

const int PIN_IR_RX = 18; // IR break-beam receiver signal (INPUT_PULLUP; HIGH = broken)
const int PIN_LED   = 25; // External blinking LED on house-facing side of mailbox

WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

bool lastMailState = false;
bool firstRun = true;
unsigned long lastBlink = 0;
bool ledOn = false;

void publishState(bool mailPresent) {
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 8000) delay(200);
  if (WiFi.status() == WL_CONNECTED) {
    mqtt.setServer(MQTT_HOST, MQTT_PORT);
    if (mqtt.connect("mailbox-node")) {
      mqtt.publish("home/mailbox/state", mailPresent ? "present" : "empty", true);
      mqtt.loop();
      delay(150);
      mqtt.disconnect();
    }
  }
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}

void setup() {
  pinMode(PIN_IR_RX, INPUT_PULLUP);
  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);
}

void loop() {
  bool mailPresent = (digitalRead(PIN_IR_RX) == HIGH);

  if (firstRun || mailPresent != lastMailState) {
    firstRun = false;
    lastMailState = mailPresent;
    publishState(mailPresent);
  }

  // Blink external LED when mail is present
  if (mailPresent) {
    if (millis() - lastBlink >= 400) {
      lastBlink = millis();
      ledOn = !ledOn;
      digitalWrite(PIN_LED, ledOn ? HIGH : LOW);
    }
  } else {
    digitalWrite(PIN_LED, LOW);
    delay(250);
  }
}
