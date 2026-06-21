import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import json
import base64

from app.main import app
from app.database import Base, get_db
from app.config import settings
from app.utils.security import hash_password, verify_password, sanitize_text
from app.utils.crypto_backend import encrypt_aes_256_gcm, decrypt_aes_256_gcm
from app.services.eye_service import enroll_eye_sequence, verify_eye_sequence

# Set up test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_eye_secure.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Override database dependency in FastAPI
def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    import os
    # Clean up any leftover database file from crashed runs
    if os.path.exists("./test_eye_secure.db"):
        try:
            os.remove("./test_eye_secure.db")
        except Exception:
            pass
            
    # Create tables
    Base.metadata.create_all(bind=engine)
    yield
    # Drop tables
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    
    # Final cleanup
    if os.path.exists("./test_eye_secure.db"):
        try:
            os.remove("./test_eye_secure.db")
        except Exception:
            pass

client = TestClient(app)

# ==========================================
# 1. SECURITY & CRYPTOGRAPHY TESTS
# ==========================================
def test_password_hashing():
    pwd = "secure_password_123"
    hashed = hash_password(pwd)
    assert hashed != pwd
    assert verify_password(pwd, hashed) is True
    assert verify_password("wrong_password", hashed) is False

def test_xss_sanitization():
    xss_payload = "<script>alert('xss')</script>Hello & welcome!"
    sanitized = sanitize_text(xss_payload)
    assert "<script>" not in sanitized
    assert "&lt;script&gt;" in sanitized
    assert "&amp;" in sanitized

def test_server_aes_256_gcm():
    plaintext = "Secret eye sequence: LEFT,RIGHT,UP"
    key = "3q2W9z$B&E)H@McQfTjWnZr4u7x!A%C*"
    encrypted = encrypt_aes_256_gcm(plaintext, key)
    assert encrypted != plaintext
    
    decrypted = decrypt_aes_256_gcm(encrypted, key)
    assert decrypted == plaintext

# ==========================================
# 2. USER AUTHENTICATION & ENROLLMENT TESTS
# ==========================================
def test_user_registration_and_login_flow():
    # User registration payload
    mock_public_key = "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAv6..."
    reg_data = {
        "username": "test_user_alice",
        "email": "alice@test.com",
        "password": "alicepassword123",
        "public_key": mock_public_key
    }
    
    # 1. Register User
    response = client.post("/api/auth/register", json=reg_data)
    assert response.status_code == 201
    res_json = response.json()
    assert res_json["username"] == "test_user_alice"
    assert "id" in res_json

    # 2. Login Phase 1 (Password verified)
    login_data = {
        "username": "test_user_alice",
        "password": "alicepassword123"
    }
    response_p1 = client.post("/api/auth/login-phase1", json=login_data)
    assert response_p1.status_code == 200
    res_p1_json = response_p1.json()
    assert res_p1_json["status"] == "pending_eye_enrollment" # Should detect missing eye template initially
    temp_token = res_p1_json["temp_token"]
    assert temp_token is not None

    # 3. Enroll Eye Biometrics Sequence
    # Connect database session directly to verify service layers
    db = TestingSessionLocal()
    user_id = res_json["id"]
    eye_seq = ["LEFT", "RIGHT", "UP", "BLINK"]
    
    # Enroll sequence template
    template_res = enroll_eye_sequence(db, user_id, eye_seq)
    assert template_res is not None
    
    # Verify sequence matching logic
    assert verify_eye_sequence(db, user_id, ["LEFT", "RIGHT", "UP", "BLINK"]) is True
    assert verify_eye_sequence(db, user_id, ["LEFT", "RIGHT", "UP"]) is False # Wrong length
    assert verify_eye_sequence(db, user_id, ["LEFT", "LEFT", "UP", "BLINK"]) is False # Mismatch
    db.close()

    # 4. Login Phase 1 Again (Now status should be pending_eye_auth since template exists)
    response_p1_retry = client.post("/api/auth/login-phase1", json=login_data)
    assert response_p1_retry.status_code == 200
    res_p1_retry_json = response_p1_retry.json()
    assert res_p1_retry_json["status"] == "pending_eye_auth"
    new_temp_token = res_p1_retry_json["temp_token"]

    # 5. Login Phase 2 (Submit matching eye sequence)
    login_p2_data = {
        "temp_token": new_temp_token,
        "eye_sequence": ["LEFT", "RIGHT", "UP", "BLINK"]
    }
    response_p2 = client.post("/api/auth/login-phase2", json=login_p2_data)
    assert response_p2.status_code == 200
    res_p2_json = response_p2.json()
    assert "access_token" in res_p2_json
    assert res_p2_json["username"] == "test_user_alice"

# ==========================================
# 3. REAL-TIME WEBSOCKET CHAT FLOW TESTS
# ==========================================
def test_websocket_chat():
    # Setup second user for conversation
    db = TestingSessionLocal()
    mock_pk = "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAv6..."
    
    # Create Bob
    bob_hashed_pwd = hash_password("bobpassword123")
    from app.models.user import User as DBUser
    bob_user = DBUser(username="test_user_bob", email="bob@test.com", password_hash=bob_hashed_pwd, public_key=mock_pk)
    db.add(bob_user)
    db.commit()
    db.refresh(bob_user)
    
    # Enroll Bob's eye sequence so he's fully registered
    enroll_eye_sequence(db, bob_user.id, ["LEFT", "RIGHT", "UP", "BLINK"])
    bob_id = bob_user.id
    db.close()
    
    # Get Tokens via normal login flow
    # Bob Phase 1
    resp_bob_p1 = client.post("/api/auth/login-phase1", json={"username": "test_user_bob", "password": "bobpassword123"})
    temp_bob = resp_bob_p1.json()["temp_token"]
    # Bob Phase 2
    resp_bob_p2 = client.post("/api/auth/login-phase2", json={"temp_token": temp_bob, "eye_sequence": ["LEFT", "RIGHT", "UP", "BLINK"]})
    bob_token = resp_bob_p2.json()["access_token"]

    # Alice Phase 1
    resp_alice_p1 = client.post("/api/auth/login-phase1", json={"username": "test_user_alice", "password": "alicepassword123"})
    temp_alice = resp_alice_p1.json()["temp_token"]
    # Alice Phase 2
    resp_alice_p2 = client.post("/api/auth/login-phase2", json={"temp_token": temp_alice, "eye_sequence": ["LEFT", "RIGHT", "UP", "BLINK"]})
    alice_token = resp_alice_p2.json()["access_token"]

    # 1. Connect Alice while Bob is offline
    with client.websocket_connect(f"/api/chat/ws?token={alice_token}") as ws_alice:
        # Alice sends message to Bob (offline)
        message_payload = {
            "type": "message",
            "receiver_id": bob_id,
            "encrypted_message": "base64_iv:base64_ciphertext_data",
            "encrypted_aes_key": json.dumps({"sender": "enc_aes_alice", "recipient": "enc_aes_bob"})
        }
        ws_alice.send_json(message_payload)
        
        # Alice receives status_update ("sent") confirmation because Bob is offline
        status_confirm = ws_alice.receive_json()
        assert status_confirm["type"] == "status_update"
        assert status_confirm["status"] == "sent"

    # 2. Connect Bob (offline messages should be delivered on connection)
    with client.websocket_connect(f"/api/chat/ws?token={bob_token}") as ws_bob:
        # Bob receives Alice's message immediately on connection
        data = ws_bob.receive_json()
        assert data["type"] == "message"
        assert data["encrypted_message"] == "base64_iv:base64_ciphertext_data"
        assert data["status"] == "delivered"


