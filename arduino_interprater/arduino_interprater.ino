#include <FastLED.h>

#define LED_PIN 6
#define NUM_LEDS 300
#define LED_TYPE WS2812B
#define COLOR_ORDER GRB

CRGB leds[NUM_LEDS];

static_assert(sizeof(CRGB) == 3, "Expected 3 bytes per LED");

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(3000);

  FastLED.addLeds<LED_TYPE, LED_PIN, COLOR_ORDER>(leds, NUM_LEDS);
  FastLED.setBrightness(5);

  Serial.println("READY");
}

void loop() {
  if (Serial.available() == 0) return;

  size_t bytesReceived = Serial.readBytes(
    reinterpret_cast<char*>(leds),
    sizeof(leds)
  );

  if (bytesReceived != sizeof(leds)) {
    Serial.println("ERR: incomplete frame");
    return;
  }

  FastLED.show();
  Serial.println("OK");
}