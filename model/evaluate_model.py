# evaluate_model.py
# PURPOSE: Load trained model and evaluate on test set with detailed metrics

import os
import numpy as np
import matplotlib.pyplot as plt
import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from sklearn.metrics import (classification_report, confusion_matrix,
                             ConfusionMatrixDisplay)

# ─── CONFIGURATION ────────────────────────────────────────────────────────────
DATASET_DIR = r"C:\Users\Lenovo\Documents\PY\dataset"                             # ← CHANGE
MODEL_PATH = r"C:\Users\Lenovo\Documents\PY\models\cow_sheep_classifier_final.keras"            # ← CHANGE
IMG_SIZE    = (224, 224)
BATCH_SIZE  = 32
CONFIDENCE_THRESHOLD = 0.70   # Below this → classified as "none"
# ──────────────────────────────────────────────────────────────────────────────

# Load model
print("Loading model...")
model = tf.keras.models.load_model(MODEL_PATH)
print("✅ Model loaded successfully")

# Create test data generator
test_datagen = ImageDataGenerator(rescale=1.0 / 255)
test_gen = test_datagen.flow_from_directory(
    os.path.join(DATASET_DIR, "test"),
    target_size=IMG_SIZE,
    batch_size=BATCH_SIZE,
    class_mode="categorical",
    shuffle=False   # IMPORTANT: Don't shuffle so labels align with predictions
)

class_indices = test_gen.class_indices
class_names   = list(class_indices.keys())  # ["cow", "sheep"]
print(f"Classes: {class_names}")

# ─── GET PREDICTIONS ──────────────────────────────────────────────────────────
print("\nRunning predictions on test set...")
y_pred_probs = model.predict(test_gen, verbose=1)        # Shape: (N, 2)
y_pred       = np.argmax(y_pred_probs, axis=1)           # Predicted class index
y_true       = test_gen.classes                          # True class indices

# Apply confidence threshold — anything below → "none"
max_confidences = np.max(y_pred_probs, axis=1)
low_confidence_mask = max_confidences < CONFIDENCE_THRESHOLD

# ─── STANDARD EVALUATION ──────────────────────────────────────────────────────
print("\n" + "="*60)
print("CLASSIFICATION REPORT (cow vs sheep only)")
print("="*60)
print(classification_report(y_true, y_pred, target_names=class_names))

# ─── CONFUSION MATRIX ─────────────────────────────────────────────────────────
cm = confusion_matrix(y_true, y_pred)
disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=class_names)
fig, ax = plt.subplots(figsize=(6, 5))
disp.plot(ax=ax, colorbar=False, cmap="Blues")
ax.set_title("Confusion Matrix — Test Set")
plt.tight_layout()
plt.savefig("confusion_matrix.png", dpi=150)
plt.show()
print("Confusion matrix saved.")

# ─── LOW CONFIDENCE ANALYSIS ──────────────────────────────────────────────────
print(f"\n[Confidence Threshold: {CONFIDENCE_THRESHOLD}]")
print(f"Images below threshold (would be classified as 'none'): "
      f"{low_confidence_mask.sum()} / {len(y_pred)}")

# ─── VISUALIZE PREDICTIONS ────────────────────────────────────────────────────
def show_sample_predictions(generator, model, class_names, n=16, threshold=0.70):
    """Show a grid of sample images with their predictions."""
    generator.reset()
    images, labels = next(generator)
    preds = model.predict(images, verbose=0)

    n = min(n, len(images))
    cols = 4
    rows = (n + cols - 1) // cols

    fig, axes = plt.subplots(rows, cols, figsize=(14, rows * 3.5))
    axes = axes.flatten()

    for i in range(n):
        img   = images[i]
        true  = class_names[np.argmax(labels[i])]
        conf  = np.max(preds[i])
        pred_idx  = np.argmax(preds[i])
        pred_name = class_names[pred_idx] if conf >= threshold else "none"

        axes[i].imshow(img)
        color = "green" if pred_name == true else "red"
        axes[i].set_title(
            f"True: {true}\nPred: {pred_name} ({conf:.2f})",
            color=color, fontsize=9
        )
        axes[i].axis("off")

    # Hide unused subplots
    for j in range(n, len(axes)):
        axes[j].axis("off")

    plt.suptitle("Sample Predictions (green=correct, red=wrong)", fontsize=12)
    plt.tight_layout()
    plt.savefig("sample_predictions.png", dpi=150)
    plt.show()

print("\nGenerating sample prediction visualizations...")
show_sample_predictions(test_gen, model, class_names, n=16, threshold=CONFIDENCE_THRESHOLD)

print("\n Evaluation complete!")