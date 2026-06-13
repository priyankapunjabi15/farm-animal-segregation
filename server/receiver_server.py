# receiver_server.py
# Receives image from ESP32-CAM
# Runs MobileNetV2 model
# Forwards prediction to servo_controller.py

import io
import numpy as np
import tensorflow as tf
from PIL import Image
from flask import Flask, request, jsonify
import requests

# ─── CONFIGURATION ────────────────────────────────────────────────────────────
MODEL_PATH       = r"C:\Users\Priyanka\Desktop\PRIYANKA\ACADEMICS\PY\models\cow_sheep_classifier_final.keras"
IMG_SIZE         = (224, 224)
CLASS_NAMES      = ["cow", "sheep"]
THRESHOLD        = 0.70
HOST             = "0.0.0.0"
PORT             = 5000
SERVO_SERVER_URL = "http://localhost:5001/servo"
# ──────────────────────────────────────────────────────────────────────────────

print("="*50)
print("  Classification Server — Port 5000")
print("="*50)
print(f"\nLoading model...")

try:
    model = tf.keras.models.load_model(MODEL_PATH)
    print(f"✅ Model loaded successfully!")
    print(f"   Input  : {model.input_shape}")
    print(f"   Output : {model.output_shape}")
except Exception as e:
    print(f" Model load FAILED: {e}")
    exit(1)

app = Flask(__name__)

# ─── IMAGE PREPROCESSING ──────────────────────────────────────────────────────
def preprocess_image(image_bytes):
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img = img.resize(IMG_SIZE)
        arr = np.array(img, dtype=np.float32) / 255.0
        arr = np.expand_dims(arr, axis=0)
        return arr, None
    except Exception as e:
        return None, str(e)

# ─── CLASSIFY ENDPOINT ────────────────────────────────────────────────────────
@app.route("/classify", methods=["POST"])
def classify():
    print("\n─────────────────────────────────────────")
    print("[CLASSIFY] Request received")
    print(f"[CLASSIFY] Content-Type   : {request.content_type}")
    print(f"[CLASSIFY] Content-Length : {request.content_length} bytes")

    image_bytes = None

    # Accept multipart form data
    if request.content_type and "multipart" in request.content_type:
        if "image" not in request.files:
            print("[ERROR] No image field in multipart form")
            return jsonify({"error": "No image field"}), 400
        image_bytes = request.files["image"].read()
        print("[CLASSIFY] Image received via multipart")

    # Accept raw bytes
    elif request.data and len(request.data) > 0:
        image_bytes = request.data
        print("[CLASSIFY] Image received via raw POST")

    else:
        print("[ERROR] No image data in request")
        return jsonify({"error": "No image in request"}), 400

    if not image_bytes or len(image_bytes) == 0:
        print("[ERROR] Empty image received")
        return jsonify({"error": "Empty image"}), 400

    print(f"[CLASSIFY] Image size: {len(image_bytes)} bytes")

    # Preprocess image
    arr, err = preprocess_image(image_bytes)
    if err:
        print(f"[ERROR] Preprocessing failed: {err}")
        return jsonify({"error": f"Preprocessing failed: {err}"}), 500

    # Run model prediction
    try:
        preds      = model.predict(arr, verbose=0)[0]
        confidence = float(np.max(preds))
        pred_idx   = int(np.argmax(preds))
        label      = CLASS_NAMES[pred_idx] if confidence >= THRESHOLD else "none"
    except Exception as e:
        print(f"[ERROR] Prediction failed: {e}")
        return jsonify({"error": f"Prediction failed: {e}"}), 500

    # Print result
    print(f"\n{'='*40}")
    print(f"  PREDICTION : {label.upper()}")
    print(f"  CONFIDENCE : {confidence:.2%}")
    print(f"  COW PROB   : {preds[0]:.4f}")
    print(f"  SHEEP PROB : {preds[1]:.4f}")
    print(f"{'='*40}")

    # Forward to servo controller
    try:
        servo_resp = requests.post(
            SERVO_SERVER_URL,
            json={"command": label.upper()},
            timeout=15
        )
        print(f"[SERVO] Command '{label.upper()}' sent")
        print(f"[SERVO] Response: {servo_resp.json()}")
    except Exception as e:
        print(f"[SERVO] Could not reach servo controller: {e}")
        print("[SERVO] Make sure servo_controller.py is running!")

    # Return result to ESP32
    result = {
        "prediction" : label,
        "confidence" : round(confidence, 4),
        "cow_prob"   : round(float(preds[0]), 4),
        "sheep_prob" : round(float(preds[1]), 4),
        "threshold"  : THRESHOLD
    }

    return jsonify(result), 200

# ─── TEST ENDPOINT ────────────────────────────────────────────────────────────
@app.route("/test", methods=["GET"])
def test():
    print("[TEST] Ping from ESP32 received")
    return "ESP32-CAM Server is running!", 200

# ─── HEALTH ENDPOINT ──────────────────────────────────────────────────────────
@app.route("/health", methods=["GET"])
def health():
    return jsonify({
        "status"    : "running",
        "model"     : "loaded",
        "classes"   : CLASS_NAMES,
        "threshold" : THRESHOLD
    }), 200

# ─── START ────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print(f"\n Classification server starting on port {PORT}...")
    print(f"   Servo controller : {SERVO_SERVER_URL}")
    print("\nWaiting for ESP32-CAM images...\n")
    app.run(host=HOST, port=PORT, debug=False,
            threaded=True, use_reloader=False)