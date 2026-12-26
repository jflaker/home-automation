/*
 * Garage Door Sensor & Auto-Close Node (ESP32)
 * - Reads digital IR proximity / break-beam / reed switch on PIN_SENSOR
 * - Drives VERY dim LED above garage man-door on PIN_LED (PWM dimmable)
 * - Pulses opto-isolated relay on PIN_RELAY for 500ms on MQTT "CLOSE"
 *
 * Libraries needed: WiFi (built-in), PubSubClient
 */

#include <WiFi.h>
#include <PubSubClient.h>

const char* WIFI_SSID = "YOUR_WIFI_SSID";
const char* WIFI_PASS = "YOUR_WIFI_PASSWORD";
const char* MQTT_HOST = "192.168.1.100"; // Linux hub IP
const int   MQTT_PORT = 1883;

const int PIN_SENSOR = 18; // Digital sensor input (INPUT_PULLUP; adjust polarity below)
const int PIN_LED    = 25; // Very dim indoor LED (plus 4.7k-10k series resistor)
const int PIN_RELAY  = 26; // Opto-isolated relay trigger

const bool SENSOR_ACTIVE_LOW = true; // true = LOW means door OPEN (typical NPN IR / NC reed)
const int  DIM_PWM_LEVEL     = 12;   // 0-255 (very dim indoor glow)

WiFiClient wifiClient;
PubSubClient mqtt(wifiClient);

bool doorOpen = false;
bool faultBlink = false;
int  stableCount = 0;
bool candidateOpen = false;
unsigned long lastSample = 0;
unsigned long lastBlink = 0;
bool blinkState = false;

void pulseRelay() {
  digitalWrite(PIN_RELAY, HIGH);
  delay(500);
  digitalWrite(PIN_RELAY, LOW);
}

void mqttCallback(char* topic, byte* payload, unsigned int length) {
  String msg;
  for (unsigned int i = 0; i < length; i++) msg += (char)payload[i];
  msg.trim();

  if (String(topic) == "home/garage/cmd" && msg == "CLOSE" && doorOpen) {
    pulseRelay();
  } else if (String(topic) == "home/garage/led" && msg == "FAULT_BLINK") {
    faultBlink = true;
  }
}

void ensureConnected() {
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    while (WiFi.status() != WL_CONNECTED) delay(500);
  }
  while (!mqtt.connected()) {
    if (mqtt.connect("garage-door-node")) {
      mqtt.subscribe("home/garage/cmd");
      mqtt.subscribe("home/garage/led");
      mqtt.publish("home/garage/state", doorOpen ? "open" : "closed", true);
    } else {
      delay(2000);
    }
  }
}

void setup() {
  pinMode(PIN_SENSOR, INPUT_PULLUP);
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, LOW);
  analogWrite(PIN_LED, 0);

  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(mqttCallback);
}

void loop() {
  ensureConnected();
  mqtt.loop();

  unsigned long now = millis();
  if (now - lastSample >= 1000) {
    lastSample = now;
    bool rawOpen = SENSOR_ACTIVE_LOW ? (digitalRead(PIN_SENSOR) == LOW)
                                     : (digitalRead(PIN_SENSOR) == HIGH);
    if (rawOpen == candidateOpen) {
      stableCount++;
    } else {
      candidateOpen = rawOpen;
      stableCount = 1;
    }

    if (stableCount >= 3 && candidateOpen != doorOpen) {
      doorOpen = candidateOpen;
      if (!doorOpen) faultBlink = false;
      mqtt.publish("home/garage/state", doorOpen ? "open" : "closed", true);
    }
  }

  if (!doorOpen) {
    analogWrite(PIN_LED, 0);
  } else if (faultBlink) {
    if (now - lastBlink >= 600) {
      lastBlink = now;
      blinkState = !blinkState;
      analogWrite(PIN_LED, blinkState ? DIM_PWM_LEVEL : 0);
    }
  } else {
    analogWrite(PIN_LED, DIM_PWM_LEVEL);
  }
}
