import base64
import os
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

def encrypt_aes_256_gcm(plaintext: str, key_str: str) -> str:
    """
    Encrypt plaintext using AES-256-GCM.
    Returns: base64(iv + ciphertext + tag)
    """
    # Key must be 32 bytes for AES-256. Pad or encode key_str to 32 bytes.
    key = key_str.encode('utf-8')[:32].ljust(32, b'\0')
    
    # 12-byte IV for GCM
    iv = os.urandom(12)
    
    encryptor = Cipher(
        algorithms.AES(key),
        modes.GCM(iv),
        backend=default_backend()
    ).encryptor()
    
    ciphertext = encryptor.update(plaintext.encode('utf-8')) + encryptor.finalize()
    
    # Pack IV, ciphertext, and tag together
    packed = iv + ciphertext + encryptor.tag
    return base64.b64encode(packed).decode('utf-8')

def decrypt_aes_256_gcm(encrypted_base64: str, key_str: str) -> str:
    """
    Decrypt AES-256-GCM ciphertext.
    Expects: base64(iv + ciphertext + tag)
    """
    key = key_str.encode('utf-8')[:32].ljust(32, b'\0')
    packed = base64.b64decode(encrypted_base64.encode('utf-8'))
    
    # Extract IV (12 bytes), tag (16 bytes), and ciphertext (remaining)
    iv = packed[:12]
    tag = packed[-16:]
    ciphertext = packed[12:-16]
    
    decryptor = Cipher(
        algorithms.AES(key),
        modes.GCM(iv, tag),
        backend=default_backend()
    ).decryptor()
    
    plaintext_bytes = decryptor.update(ciphertext) + decryptor.finalize()
    return plaintext_bytes.decode('utf-8')
