#include "esp_camera.h"
#include <WiFi.h>
#include <HTTPClient.h>

// ─── CONFIGURATION ────────────────────────────────────────────────────────────
const char* ssid        = "Aayushi Shah";
const char* password    = "9727710250";
const char* classifyURL = "http://192.168.2.6:5000/classify";
#define CAPTURE_INTERVAL 5000   // Capture every 5 seconds
// ──────────────────────────────────────────────────────────────────────────────

// AI Thinker ESP32-CAM pin map
#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27
#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5
#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22

// ─── CAMERA INIT ──────────────────────────────────────────────────────────────
bool initCamera() {
  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer   = LEDC_TIMER_0;
  config.pin_d0       = Y2_GPIO_NUM;
  config.pin_d1       = Y3_GPIO_NUM;
  config.pin_d2       = Y4_GPIO_NUM;
  config.pin_d3       = Y5_GPIO_NUM;
  config.pin_d4       = Y6_GPIO_NUM;
  config.pin_d5       = Y7_GPIO_NUM;
  config.pin_d6       = Y8_GPIO_NUM;
  config.pin_d7       = Y9_GPIO_NUM;
  config.pin_xclk     = XCLK_GPIO_NUM;
  config.pin_pclk     = PCLK_GPIO_NUM;
  config.pin_vsync    = VSYNC_GPIO_NUM;
  config.pin_href     = HREF_GPIO_NUM;
  config.pin_sscb_sda = SIOD_GPIO_NUM;
  config.pin_sscb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn     = PWDN_GPIO_NUM;
  config.pin_reset    = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;
  config.frame_size   = FRAMESIZE_VGA;
  config.jpeg_quality = 12;
  config.fb_count     = 1;

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.printf("[ERROR] Camera init failed: 0x%x\n", err);
    return false;
  }

  sensor_t* s = esp_camera_sensor_get();
  s->set_brightness(s, 0);
  s->set_contrast(s, 0);
  s->set_saturation(s, 0);
  s->set_whitebal(s, 1);
  s->set_exposure_ctrl(s, 1);
  s->set_gain_ctrl(s, 1);

  Serial.println("[OK] Camera initialized!");
  return true;
}

// ─── WIFI CONNECTION ──────────────────────────────────────────────────────────
void connectToWiFi() {
  Serial.println("─────────────────────────────────");
  Serial.print("[WIFI] Connecting to: ");
  Serial.println(ssid);

  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
    attempts++;
    if (attempts > 40) {
      Serial.println("\n[ERROR] WiFi failed! Restarting...");
      delay(5000);
      ESP.restart();
    }
  }

  Serial.println("\n[OK] WiFi connected!");
  Serial.print("  ESP32 IP : ");
  Serial.println(WiFi.localIP());
  Serial.print("  RSSI     : ");
  Serial.print(WiFi.RSSI());
  Serial.println(" dBm");
  Serial.print("  Server   : ");
  Serial.println(classifyURL);
  Serial.println("─────────────────────────────────");
}

// ─── TEST SERVER ──────────────────────────────────────────────────────────────
void testServerConnection() {
  Serial.println("[TEST] Pinging server...");
  HTTPClient http;
  http.begin("http://192.168.2.6:5000/test");
  http.setTimeout(10000);
  int code = http.GET();
  if (code == 200) {
    Serial.println("[TEST] Server reachable!");
    Serial.println("[TEST] Response: " + http.getString());
  } else {
    Serial.printf("[TEST] Server not reachable. Code: %d\n", code);
    Serial.println("[TEST] Make sure receiver_server.py is running!");
  }
  http.end();
}

// ─── CAPTURE AND SEND ─────────────────────────────────────────────────────────
void captureAndSend() {
  Serial.println("\n[CAM] Capturing image...");

  camera_fb_t* fb = esp_camera_fb_get();
  if (!fb) {
    Serial.println("[ERROR] Capture failed! Check ribbon cable.");
    delay(2000);
    return;
  }

  Serial.printf("[CAM] Image size: %d bytes\n", fb->len);

  // Reconnect WiFi if dropped
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[WIFI] Dropped — reconnecting...");
    connectToWiFi();
  }

  // Build multipart POST body
  String boundary  = "ESP32CAMBoundary";
  String bodyStart = "--" + boundary + "\r\n"
                   + "Content-Disposition: form-data; "
                   + "name=\"image\"; filename=\"capture.jpg\"\r\n"
                   + "Content-Type: image/jpeg\r\n\r\n";
  String bodyEnd   = "\r\n--" + boundary + "--\r\n";
  int totalLen     = bodyStart.length() + fb->len + bodyEnd.length();

  HTTPClient http;
  http.begin(classifyURL);
  http.addHeader("Content-Type",
                 "multipart/form-data; boundary=" + boundary);
  http.addHeader("Content-Length", String(totalLen));
  http.setTimeout(15000);

  // Allocate buffer and combine parts
  uint8_t* buf = (uint8_t*)malloc(totalLen);
  if (!buf) {
    Serial.println("[ERROR] Not enough memory for buffer!");
    esp_camera_fb_return(fb);
    return;
  }

  memcpy(buf,
         bodyStart.c_str(),
         bodyStart.length());
  memcpy(buf + bodyStart.length(),
         fb->buf,
         fb->len);
  memcpy(buf + bodyStart.length() + fb->len,
         bodyEnd.c_str(),
         bodyEnd.length());

  esp_camera_fb_return(fb);   // Release camera buffer

  Serial.println("[HTTP] Sending to server...");
  int httpCode = http.POST(buf, totalLen);
  free(buf);

  Serial.printf("[HTTP] Response code: %d\n", httpCode);

  if (httpCode == 200) {
    String response = http.getString();
    Serial.println("[HTTP] Response: " + response);

    // Display result cleanly
    Serial.println("┌──────────────────────────────────┐");
    if (response.indexOf("\"cow\"") >= 0) {
      Serial.println("│ RESULT :  COW DETECTED │");
    } else if (response.indexOf("\"sheep\"") >= 0) {
      Serial.println("│ RESULT :  SHEEP DETECTED │");
    } else {
      Serial.println("│ RESULT :  NONE DETECTED │");
    }
    Serial.println("└──────────────────────────────────┘");

  } else if (httpCode == -1) {
    Serial.println("[ERROR] HTTP -1: Cannot reach server!");
    Serial.print("  ESP32 IP : ");
    Serial.println(WiFi.localIP());
    Serial.println("  Checks:");
    Serial.println("  1. receiver_server.py running?");
    Serial.println("  2. PC IP correct in classifyURL?");
    Serial.println("  3. Port 5000 open in firewall?");

  } else if (httpCode == 400) {
    Serial.println("[ERROR] 400 Bad Request");
    Serial.println("  Response: " + http.getString());

  } else if (httpCode == 500) {
    Serial.println("[ERROR] 500 Server Error");
    Serial.println("  Response: " + http.getString());

  } else {
    Serial.printf("[ERROR] Unexpected code: %d\n", httpCode);
    Serial.println("  Response: " + http.getString());
  }

  http.end();
}

// ─── SETUP ────────────────────────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  Serial.setDebugOutput(false);
  delay(3000);

  Serial.println("\n==========================================");
  Serial.println("   ESP32-CAM — Cow/Sheep Classifier");
  Serial.println("==========================================\n");

  // Initialize camera
  Serial.println("[DEBUG] Initializing camera...");
  delay(2000);
  if (!initCamera()) {
    Serial.println("[ERROR] Camera failed. Restarting...");
    delay(5000);
    ESP.restart();
  }

  // Connect to WiFi
  connectToWiFi();

  // Test server reachability
  testServerConnection();

  Serial.println("\n[READY] System ready!");
  Serial.printf("[INFO] Capturing every %d seconds\n\n",
                CAPTURE_INTERVAL / 1000);
}

// ─── LOOP ─────────────────────────────────────────────────────────────────────
void loop() {
  captureAndSend();
  Serial.printf("[WAIT] Next capture in %d seconds...\n\n",
                CAPTURE_INTERVAL / 1000);
  delay(CAPTURE_INTERVAL);
}
