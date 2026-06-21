# IrisCrypt: E2EE Chat App with Eye Movement Authentication

IrisCrypt is a zero-knowledge, end-to-end encrypted (E2EE) real-time chat application protected by a two-factor security scheme combining standard passwords and unique biometric eye-movement sequences. 

This project was built from scratch as a Software Engineering / Cybersecurity final year project.

---

## 🚀 Key Features

*   **Zero-Knowledge E2EE Architecture**: All message encryption (AES-256-GCM) and key wrapping (RSA-OAEP 2048-bit) occur client-side in the browser via the native Web Crypto API. The server never sees your raw message content or your RSA private key.
*   **Webcam-based Eye Gesture Password**: Integrates real-time gaze tracking and blink detection using OpenCV and MediaPipe Face Mesh on the backend via WebSockets. Users lock and unlock their vault using a custom sequence of eye movements (e.g. `LEFT → RIGHT → UP → BLINK → CENTER`).
*   **Real-Time Socket Tunneling**: Real-time communication powered by FastAPI WebSockets. Supports online status indicators, live typing indicators, delivery receipts (sent vs. delivered), and read receipts.
*   **Offline Message Delivery**: Any messages sent while a contact is offline are queued securely in the database and automatically delivered when they establish a socket connection.
*   **Local Message Search**: Because messages are fully encrypted on the server, search queries are processed locally in the user's browser, decrypting messages on the fly and filtering the UI.
*   **Cryptographic Key Backup**: Users can export/download their locally stored private key as a text file and import it on other devices/browsers to restore chat history decryption capabilities.

---

## 🛠️ Technology Stack

*   **Frontend**: HTML5, CSS3 (Glassmorphic Dark Theme), Vanilla JavaScript (Web Crypto API), jQuery
*   **Backend**: FastAPI (Python), WebSockets
*   **Computer Vision**: OpenCV, MediaPipe Face Mesh (Refined Landmarks)
*   **Database**: SQLite, SQLAlchemy ORM
*   **Cryptography**: AES-256-GCM, RSA-OAEP 2048, bcrypt Hashing, JWT Sessions

---

## 📂 Project Structure

```
eye_movement_security/
├── app/
│   ├── eye_tracking/
│   │   ├── __init__.py
│   │   └── tracker.py            # MediaPipe gaze & blink state engine
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py               # User credentials & public keys
│   │   ├── eye_template.py       # Encrypted eye gesture templates
│   │   ├── message.py            # Encrypted chat history
│   │   └── session.py            # Active JWT session mapping
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── auth.py               # Auth API (Register, login phase 1 & 2)
│   │   ├── eye_enroll.py         # Biometric setup & frame WS stream
│   │   └── chat.py               # Chat room REST API & socket WS
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── eye_template.py
│   │   ├── message.py
│   │   └── user.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── auth_service.py       # Session keys & JWT handlers
│   │   └── eye_service.py        # Biometric sequence matching
│   ├── static/                   # Frontend Web application
│   │   ├── css/
│   │   │   └── style.css         # Glassmorphism dark properties
│   │   ├── js/
│   │   │   └── app.js            # Web Crypto E2EE & WS client
│   │   ├── chat.html             # Dashboard
│   │   ├── enroll.html           # Calibration scanner
│   │   ├── index.html            # Landing promo
│   │   ├── login.html            # 2-Phase authentication
│   │   ├── profile.html          # Key backup
│   │   ├── register.html         # local keygen
│   │   └── settings.html         # Audit logs
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── crypto_backend.py     # AES-256-GCM server-side utils
│   │   └── security.py           # Bcrypt & XSS HTML sanitizer
│   ├── config.py                 # Pydantic Settings
│   ├── database.py               # Database engine connection
│   └── main.py                   # FastAPI app entry point
├── tests/
│   └── test_app.py               # Complete Pytest testing suite
├── requirements.txt              # Dependencies
└── README.md                     # Documentation
```

---

## ⚙️ Installation & Setup Guide

### 1. Prerequisites
Ensure you have **Python 3.10+** (3.12 recommended) installed on your system.

### 2. Clone the Repository
Clone or copy the project files to your workspace directory.

### 3. Create a Virtual Environment
Initialize a clean Python virtual environment inside the workspace:
```bash
python -m venv venv
```

Activate the virtual environment:
*   **Windows (PowerShell)**:
    ```powershell
    .\venv\Scripts\Activate.ps1
    ```
*   **macOS / Linux**:
    ```bash
    source venv/bin/activate
    ```

### 4. Install Dependencies
Install all required modules:
```bash
pip install -r requirements.txt
```

---

## 🏃 Running the Application

Start the FastAPI ASGI development server:
```bash
uvicorn app.main:app --reload
```

The server will initialize and auto-create the SQLite database (`eye_secure_chat.db`). 

Open your web browser and navigate to:
👉 **[http://localhost:8000/](http://localhost:8000/)**

To inspect the automated interactive Swagger API documentation:
👉 **[http://localhost:8000/docs](http://localhost:8000/docs)**

---

## 🧪 Running Automated Tests

Run the full pytest suite (covering unit tests, integration tests, E2EE cryptography checks, and real-time WebSocket assertions):
```bash
python -m pytest
```

---

## 🔒 Security Implementation Details

1.  **Zero-Knowledge Key Pair Generation**: During registration, the frontend generates an RSA-OAEP 2048-bit key pair. The **Public Key** is uploaded to the server to allow other users to encrypt messages for you. The **Private Key** is stored in the browser's `localStorage` and never leaves your device.
2.  **Symmetric E2EE Messaging**: When you send a message, the client generates a random, cryptographically secure 256-bit AES symmetric key. The message is encrypted with this AES key using `AES-GCM`. The AES key is then wrapped (encrypted) twice: once with the receiver's RSA public key (so only they can read it), and once with your own public key (so you can view your sent messages in history).
3.  **Two-Factor Biometric Authorization**: Password authentication (Phase 1) is followed by webcam eye tracking (Phase 2). Only when the exact sequence of eye gestures matches the encrypted template registered in the database, does the server issue the final JWT session token.
4.  **Database Template Protection**: User biometric eye sequences are encrypted in the database using AES-256-GCM via a server-side master key (`EYE_TEMPLATE_ENCRYPTION_KEY`), preventing data leakage in the event of SQL compromise.
5.  **Audit Logs**: Session verification, password logins, and biometric attempts are recorded to the local settings logs for auditing.
6.  **XSS & CSRF Mitigation**: Input strings are escaped in the security utility class using character escaping. FastAPI CORS controls prevent Cross-Origin Request Forgeries.
