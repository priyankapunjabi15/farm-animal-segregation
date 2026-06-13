# servo_controller.py
# Runs on port 5001
# Receives prediction from receiver_server.py
# Sends serial command to Arduino Uno via USB

# servo_controller.py
# Waits for Arduino to confirm gate closed
# before returning response to classification server

import serial
import serial.tools.list_ports
import time
from flask import Flask, request, jsonify

# ─── CONFIGURATION ────────────────────────────────────────────────────────────
ARDUINO_PORT    = "COM5"    # ← CHANGE to your Arduino COM port
BAUD_RATE       = 9600
HOST            = "0.0.0.0"
PORT            = 5001
GATE_TIMEOUT    = 15        # Max seconds to wait for GATE_CLOSED confirmation
# ──────────────────────────────────────────────────────────────────────────────

app = Flask(__name__)
arduino = None

# ─── FIND ARDUINO ─────────────────────────────────────────────────────────────
def find_arduino_port():
    ports = serial.tools.list_ports.comports()
    print("\n[SERIAL] Scanning COM ports:")
    for p in ports:
        print(f"  {p.device} — {p.description}")
        if any(name in p.description for name in
               ["Arduino", "CH340", "USB Serial", "USB-SERIAL"]):
            print(f"  → Auto-detected: {p.device}")
            return p.device
    return None

# ─── CONNECT TO ARDUINO ───────────────────────────────────────────────────────
def connect_arduino():
    global arduino
    port = find_arduino_port()
    if not port:
        print(f"[SERIAL] Auto-detect failed — trying: {ARDUINO_PORT}")
        port = ARDUINO_PORT

    try:
        arduino = serial.Serial(port, BAUD_RATE, timeout=1)
        time.sleep(2)
        print(f"✅ Arduino connected: {port} at {BAUD_RATE} baud")
        return True
    except Exception as e:
        print(f"❌ Arduino connection failed: {e}")
        return False

# ─── SEND COMMAND AND WAIT FOR GATE CONFIRMATION ──────────────────────────────
def send_and_wait(command):
    """
    Send command to Arduino and block until
    GATE_CLOSED or GATE_BUSY is received.
    Returns (success, gate_status, arduino_lines)
    """
    global arduino
    if arduino is None or not arduino.is_open:
        print("[SERIAL] Not connected — reconnecting...")
        connect_arduino()

    try:
        # Send command
        cmd_str = command.upper().strip() + "\n"
        arduino.write(cmd_str.encode("utf-8"))
        arduino.flush()
        print(f"[SERIAL] Sent: '{command.upper()}'")

        # For NONE/PING/RESET — no need to wait for gate
        if command.upper() in ["NONE", "PING", "RESET"]:
            time.sleep(0.5)
            lines = []
            while arduino.in_waiting > 0:
                line = arduino.readline().decode("utf-8").strip()
                if line:
                    lines.append(line)
                    print(f"[ARDUINO] {line}")
            return True, "NO_GATE_ACTION", lines

        # For COW/SHEEP — wait for GATE_CLOSED confirmation
        print(f"[GATE] Waiting for gate to open and close...")
        print(f"[GATE] Maximum wait time: {GATE_TIMEOUT} seconds")

        start_time   = time.time()
        gate_status  = "UNKNOWN"
        all_lines    = []

        while True:
            elapsed = time.time() - start_time

            # Timeout check
            if elapsed > GATE_TIMEOUT:
                print(f"[GATE] Timeout after {GATE_TIMEOUT}s — assuming closed")
                gate_status = "TIMEOUT"
                break

            # Read available lines from Arduino
            if arduino.in_waiting > 0:
                line = arduino.readline().decode("utf-8").strip()
                if line:
                    all_lines.append(line)
                    print(f"[ARDUINO] {line}")

                    if "GATE_CLOSED" in line:
                        gate_status = "GATE_CLOSED"
                        print("[GATE] ✅ Gate closed confirmed by Arduino")
                        break

                    elif "GATE_BUSY" in line:
                        gate_status = "GATE_BUSY"
                        print("[GATE] ⚠️ Gate was already open")
                        break

            time.sleep(0.1)   # Small delay to avoid busy loop

        return True, gate_status, all_lines

    except Exception as e:
        print(f"[SERIAL] Error: {e}")
        arduino = None
        return False, "ERROR", []

# ─── SERVO ENDPOINT ───────────────────────────────────────────────────────────
@app.route("/servo", methods=["POST"])
def servo():
    data = request.get_json()
    if not data or "command" not in data:
        return jsonify({"error": "No command in request"}), 400

    command = data["command"].upper().strip()
    print(f"\n─────────────────────────────────")
    print(f"[SERVO] Command received: {command}")

    valid = ["COW", "SHEEP", "NONE", "PING", "RESET"]
    if command not in valid:
        return jsonify({"error": f"Invalid command. Use: {valid}"}), 400

    success, gate_status, arduino_lines = send_and_wait(command)

    if success:
        print(f"[SERVO] Gate status: {gate_status}")
        return jsonify({
            "status"      : "sent",
            "command"     : command,
            "gate_status" : gate_status,
            "arduino"     : arduino_lines
        }), 200
    else:
        return jsonify({
            "status"  : "failed",
            "command" : command,
            "error"   : "Could not send to Arduino"
        }), 500

# ─── MANUAL TEST ENDPOINT ─────────────────────────────────────────────────────
@app.route("/test_servo/<command>", methods=["GET"])
def test_servo(command):
    """
    Test from browser:
    http://localhost:5001/test_servo/COW
    http://localhost:5001/test_servo/SHEEP
    http://localhost:5001/test_servo/RESET
    """
    success, gate_status, response = send_and_wait(command)
    if success:
        return jsonify({
            "status"      : "sent",
            "command"     : command,
            "gate_status" : gate_status
        }), 200
    else:
        return jsonify({"status": "failed"}), 500

# ─── HEALTH ENDPOINT ──────────────────────────────────────────────────────────
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status"  : "running",
        "arduino" : "connected" if arduino and arduino.is_open
                    else "disconnected",
        "port"    : ARDUINO_PORT,
        "baud"    : BAUD_RATE
    }), 200

# ─── START ────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("="*50)
    print("  Servo/Gate Controller — Port 5001")
    print("="*50)

    connect_arduino()

    print(f"\n✅ Gate controller starting on port {PORT}...")
    print(f"\n   Manual test URLs:")
    print(f"   http://localhost:{PORT}/test_servo/COW")
    print(f"   http://localhost:{PORT}/test_servo/SHEEP")
    print(f"   http://localhost:{PORT}/test_servo/RESET")
    print("\nWaiting for commands...\n")

    app.run(host=HOST, port=PORT, debug=False,
            threaded=False,       # ← IMPORTANT: False prevents parallel requests
            use_reloader=False)   # while gate is operating