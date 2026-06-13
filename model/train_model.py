# train_model.py
# PURPOSE: Train a MobileNetV2-based cow/sheep classifier using Transfer Learning

import os
import numpy as np
import matplotlib.pyplot as plt
import tensorflow as tf
from tensorflow.keras import layers, models, optimizers
from tensorflow.keras.applications import MobileNetV2
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.callbacks import (ModelCheckpoint, EarlyStopping,
                                        ReduceLROnPlateau, TensorBoard)
import datetime

# ─── CONFIGURATION ────────────────────────────────────────────────────────────
DATASET_DIR  = r"C:\Users\Lenovo\Documents\PY\dataset"  # ← CHANGE THIS
MODEL_DIR    = r"C:\Users\Lenovo\Documents\PY\models"   # ← CHANGE THIS (will be created)
IMG_SIZE     = (224, 224)              # MobileNetV2 default input size
BATCH_SIZE   = 32
EPOCHS_FROZEN   = 10    # Epochs with MobileNetV2 base frozen
EPOCHS_FINETUNE = 20    # Additional epochs with top layers unfrozen
LEARNING_RATE   = 1e-3
FINETUNE_LR     = 1e-5
CLASS_NAMES  = ["cow", "sheep", "none"]  # "none" used at inference only
NUM_CLASSES  = 2   # Training on 2 classes; "none" is handled at inference
# ──────────────────────────────────────────────────────────────────────────────

os.makedirs(MODEL_DIR, exist_ok=True)

# ─── STEP 1: DATA GENERATORS ──────────────────────────────────────────────────
# Training generator with augmentation
train_datagen = ImageDataGenerator(
    rescale=1.0 / 255,           # Normalize pixel values to [0, 1]
    rotation_range=20,           # Randomly rotate images ±20°
    width_shift_range=0.15,      # Randomly shift horizontally ±15%
    height_shift_range=0.15,     # Randomly shift vertically ±15%
    shear_range=0.10,            # Shear transformation
    zoom_range=0.15,             # Random zoom ±15%
    horizontal_flip=True,        # Flip images left-right
    brightness_range=[0.8, 1.2], # Vary brightness (simulates lighting changes)
    fill_mode="nearest"          # Fill empty pixels after transformation
)

# Validation/Test generators — NO augmentation, only normalization
val_datagen = ImageDataGenerator(rescale=1.0 / 255)

train_gen = train_datagen.flow_from_directory(
    os.path.join(DATASET_DIR, "train"),
    target_size=IMG_SIZE,
    batch_size=BATCH_SIZE,
    class_mode="categorical",    # One-hot labels [1,0] or [0,1]
    shuffle=True,
    seed=42
)

val_gen = val_datagen.flow_from_directory(
    os.path.join(DATASET_DIR, "val"),
    target_size=IMG_SIZE,
    batch_size=BATCH_SIZE,
    class_mode="categorical",
    shuffle=False
)

print(f"\nClass indices: {train_gen.class_indices}")
# Expected: {'cow': 0, 'sheep': 1}

# ─── STEP 2: BUILD THE MODEL ──────────────────────────────────────────────────
def build_model(num_classes, input_shape=(224, 224, 3)):
    """
    Build a transfer-learning model:
    - MobileNetV2 as feature extractor (pretrained on ImageNet)
    - Custom classification head on top
    """
    # Load MobileNetV2 without its top classification layers
    base_model = MobileNetV2(
        input_shape=input_shape,
        include_top=False,       # Remove ImageNet classification head
        weights="imagenet"       # Use pretrained weights
    )
    base_model.trainable = False  # Freeze base model initially

    # Build the full model
    inputs = tf.keras.Input(shape=input_shape)
    x = base_model(inputs, training=False)  # training=False keeps BatchNorm frozen
    x = layers.GlobalAveragePooling2D()(x)  # Pool spatial dimensions → (batch, 1280)
    x = layers.Dense(256, activation="relu")(x)
    x = layers.Dropout(0.4)(x)              # Regularization to prevent overfitting
    x = layers.Dense(128, activation="relu")(x)
    x = layers.Dropout(0.3)(x)
    outputs = layers.Dense(num_classes, activation="softmax")(x)  # Probability per class

    model = models.Model(inputs, outputs)
    return model, base_model

model, base_model = build_model(NUM_CLASSES)
model.summary()

# ─── STEP 3: COMPILE & CALLBACKS ──────────────────────────────────────────────
model.compile(
    optimizer=optimizers.Adam(learning_rate=LEARNING_RATE),
    loss="categorical_crossentropy",
    metrics=["accuracy"]
)

# Callback: Save the best model based on val_accuracy
checkpoint_path = os.path.join(MODEL_DIR, "best_model.keras")
checkpoint_cb = ModelCheckpoint(
    checkpoint_path,
    monitor="val_accuracy",
    save_best_only=True,
    verbose=1
)

# Callback: Stop training if validation accuracy stops improving
early_stop_cb = EarlyStopping(
    monitor="val_accuracy",
    patience=5,              # Wait 5 epochs before stopping
    restore_best_weights=True,
    verbose=1
)

# Callback: Reduce learning rate when validation loss plateaus
reduce_lr_cb = ReduceLROnPlateau(
    monitor="val_loss",
    factor=0.5,              # Multiply LR by 0.5
    patience=3,
    min_lr=1e-7,
    verbose=1
)

# Callback: TensorBoard logging
log_dir = os.path.join(MODEL_DIR, "logs", datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
tensorboard_cb = TensorBoard(log_dir=log_dir, histogram_freq=1)

callbacks = [checkpoint_cb, early_stop_cb, reduce_lr_cb, tensorboard_cb]

# ─── STEP 4: PHASE 1 — TRAIN WITH FROZEN BASE ────────────────────────────────
print("\n" + "="*60)
print("PHASE 1: Training classification head (base frozen)")
print("="*60)

history1 = model.fit(
    train_gen,
    epochs=EPOCHS_FROZEN,
    validation_data=val_gen,
    callbacks=callbacks,
    verbose=1
)

# ─── STEP 5: PHASE 2 — FINE-TUNING (UNFREEZE TOP LAYERS) ─────────────────────
print("\n" + "="*60)
print("PHASE 2: Fine-tuning (unfreezing top MobileNetV2 layers)")
print("="*60)

# Unfreeze the top 30 layers of MobileNetV2 for fine-tuning
# MobileNetV2 has ~154 layers; we unfreeze the final block
base_model.trainable = True
fine_tune_from = len(base_model.layers) - 30
for layer in base_model.layers[:fine_tune_from]:
    layer.trainable = False

# Recompile with much lower learning rate to avoid destroying pretrained weights
model.compile(
    optimizer=optimizers.Adam(learning_rate=FINETUNE_LR),
    loss="categorical_crossentropy",
    metrics=["accuracy"]
)

history2 = model.fit(
    train_gen,
    epochs=EPOCHS_FINETUNE,
    validation_data=val_gen,
    callbacks=callbacks,
    verbose=1
)

# ─── STEP 6: SAVE FINAL MODEL ─────────────────────────────────────────────────
final_model_path = os.path.join(MODEL_DIR, "cow_sheep_classifier_final.keras")
model.save(final_model_path)
print(f"\n Model saved to: {final_model_path}")

# Also save in TensorFlow SavedModel format (for serving)
saved_model_path = os.path.join(MODEL_DIR, "cow_sheep_classifier_savedmodel.keras")
model.save(saved_model_path)

# ─── STEP 7: PLOT TRAINING HISTORY ───────────────────────────────────────────
def plot_history(h1, h2):
    """Combine histories from phase 1 and phase 2 and plot."""
    acc     = h1.history["accuracy"]     + h2.history["accuracy"]
    val_acc = h1.history["val_accuracy"] + h2.history["val_accuracy"]
    loss    = h1.history["loss"]         + h2.history["loss"]
    val_loss= h1.history["val_loss"]     + h2.history["val_loss"]
    total_epochs = len(acc)
    divider = len(h1.history["accuracy"])  # Where Phase 2 begins

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    ax1.plot(acc,     label="Train Accuracy")
    ax1.plot(val_acc, label="Val Accuracy")
    ax1.axvline(x=divider, color="gray", linestyle="--", label="Fine-tune starts")
    ax1.set_title("Model Accuracy")
    ax1.set_xlabel("Epoch")
    ax1.set_ylabel("Accuracy")
    ax1.legend()
    ax1.grid(True)

    ax2.plot(loss,     label="Train Loss")
    ax2.plot(val_loss, label="Val Loss")
    ax2.axvline(x=divider, color="gray", linestyle="--", label="Fine-tune starts")
    ax2.set_title("Model Loss")
    ax2.set_xlabel("Epoch")
    ax2.set_ylabel("Loss")
    ax2.legend()
    ax2.grid(True)

    plt.tight_layout()
    save_path = os.path.join(MODEL_DIR, "training_history.png")
    plt.savefig(save_path, dpi=150)
    plt.show()
    print(f"Training plot saved to: {save_path}")

plot_history(history1, history2)
print("\n Training complete!")