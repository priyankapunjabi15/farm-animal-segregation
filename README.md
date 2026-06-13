# IoT-Enabled Farm Animal Segregation System

## Overview
This project is an edge-enabled IoT system designed for real-time farm animal segregation. It captures live video feeds, runs inference using a lightweight classification model, and actuates physical segregation mechanisms based on the results.

## System Architecture
The system bridges embedded hardware with machine learning using the following workflow:
* **Edge Hardware:** An ESP32-CAM captures images and transmits them over a local network.
* **Communication Protocol:** The hardware communicates with the server via an HTTP interface for fast, reliable local transmission.
* **Backend & Inference:** A Python-based Flask server (`receiver_server.py`) receives the data and runs it through a custom-trained MobileNetV2 model for real-time animal classification.
* **Actuation:** Based on the classification, the server sends signals to an Arduino via serial communication (`servo_controller.py` -> `arduino_servo.ino`) to control the physical sorting gates. 

*Note: The physical implementation relies entirely on computer vision and edge-to-server HTTP communication, eliminating the need for secondary proximity sensors.*

## Project Structure
* `/model`: Scripts for dataset preparation, training the MobileNetV2 model, and evaluation.
* `/server`: The Flask backend for receiving HTTP image payloads and triggering actuation.
* `/hardware`: Embedded C code for the ESP32-CAM and Arduino actuation logic.

## Tech Stack
* **Languages:** Python, Embedded C
* **Hardware:** ESP32-CAM, Arduino Uno, Servo Motors
* **Software:** OpenCV, TensorFlow/Keras (MobileNetV2), Flask