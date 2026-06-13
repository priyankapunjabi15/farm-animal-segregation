#include <Servo.h>

// ─── CONFIGURATION ────────────────────────────────────────────────────────────
#define SERVO_PIN        9    // Single servo signal pin
#define SERVO_REST       0    // Gate closed angle
#define SERVO_OPEN      90    // Gate open angle
#define GATE_OPEN_TIME 5000   // Gate stays open for 5 seconds
#define BAUD_RATE      9600   // Must match servo_controller.py
// ──────────────────────────────────────────────────────────────────────────────

Servo servo;
String inputBuffer = "";
bool gateOpen = false;   // Track gate state

// ─── GATE CONTROL ─────────────────────────────────────────────────────────────
void openGate(String animal) {
  if (gateOpen) {
    // Gate already open — ignore command
    Serial.println("[GATE] Already open — ignoring command");
    Serial.println("GATE_BUSY");   // Tell PC gate is busy
    return;
  }

  gateOpen = true;

  Serial.println("[GATE] Opening gate for: " + animal);
  Serial.println("[GATE] Servo moving to open position");
  servo.write(SERVO_OPEN);

  Serial.println("[GATE] Gate open — waiting 5 seconds for animal to pass...");

  // Count down so you can see progress in Serial Monitor
  for (int i = 5; i > 0; i--) {
    Serial.print("[GATE] Closing in ");
    Serial.print(i);
    Serial.println(" seconds...");
    delay(1000);
  }

  Serial.println("[GATE] Closing gate...");
  servo.write(SERVO_REST);
  delay(500);   // Give servo time to reach rest position

  gateOpen = false;

  Serial.println("[GATE] Gate closed successfully");
  Serial.println("GATE_CLOSED");   // Signal to PC that gate is closed
}

void resetGate() {
  servo.write(SERVO_REST);
  gateOpen = false;
  Serial.println("[RESET] Gate reset to closed position");
  Serial.println("GATE_CLOSED");
}

// ─── PROCESS COMMAND ──────────────────────────────────────────────────────────
void processCommand(String cmd) {
  cmd.trim();
  cmd.toUpperCase();

  Serial.println("\n─────────────────────────────");
  Serial.print("[CMD] Received: ");
  Serial.println(cmd);

  if (cmd == "COW") {
    openGate("COW");

  } else if (cmd == "SHEEP") {
    openGate("SHEEP");

  } else if (cmd == "NONE") {
    Serial.println("[CMD] NONE — no gate action");

  } else if (cmd == "PING") {
    Serial.println("PONG");

  } else if (cmd == "RESET") {
    resetGate();

  } else {
    Serial.print("[CMD] Unknown command: ");
    Serial.println(cmd);
  }

  Serial.println("─────────────────────────────");
}

// ─── SETUP ────────────────────────────────────────────────────────────────────
void setup() {
  Serial.begin(BAUD_RATE);
  delay(1000);

  servo.attach(SERVO_PIN);
  servo.write(SERVO_REST);
  gateOpen = false;

  Serial.println("\n==============================");
  Serial.println("  Arduino Gate Controller");
  Serial.println("==============================");
  Serial.println("[OK] Servo on Pin 9");
  Serial.println("[OK] Gate closed at start");
  Serial.println("[INFO] COW/SHEEP → opens gate for 5 seconds");
  Serial.println("[INFO] NONE      → no action");
  Serial.println("[INFO] RESET     → force close gate");
  Serial.println("[READY] Waiting for commands...");
  Serial.println("==============================\n");
}

// ─── LOOP ─────────────────────────────────────────────────────────────────────
void loop() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n') {
      if (inputBuffer.length() > 0) {
        processCommand(inputBuffer);
        inputBuffer = "";
      }
    } else {
      inputBuffer += c;
    }
  }
}