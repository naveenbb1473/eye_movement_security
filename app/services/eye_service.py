from typing import List
from sqlalchemy.orm import Session
from app.config import settings
from app.models.eye_template import EyeTemplate
from app.utils.crypto_backend import encrypt_aes_256_gcm, decrypt_aes_256_gcm

def enroll_eye_sequence(db: Session, user_id: int, sequence: List[str]) -> EyeTemplate:
    """
    Encrypt and store the user's eye movement sequence biometric template.
    Returns: EyeTemplate
    """
    # Convert sequence list to a clean comma-separated string, e.g. "LEFT,RIGHT,UP,BLINK,CENTER"
    sequence_str = ",".join(sequence)
    
    # Encrypt the template using our master key
    encrypted_template = encrypt_aes_256_gcm(sequence_str, settings.EYE_TEMPLATE_ENCRYPTION_KEY)
    
    # Check if a template already exists for this user (overwrite/update it)
    existing_template = db.query(EyeTemplate).filter(EyeTemplate.user_id == user_id).first()
    if existing_template:
        existing_template.eye_sequence = encrypted_template
        db.commit()
        db.refresh(existing_template)
        return existing_template
    
    db_template = EyeTemplate(user_id=user_id, eye_sequence=encrypted_template)
    db.add(db_template)
    db.commit()
    db.refresh(db_template)
    return db_template

def verify_eye_sequence(db: Session, user_id: int, input_sequence: List[str]) -> bool:
    """
    Retrieve and decrypt the stored eye template, then verify it against the input sequence.
    """
    db_template = db.query(EyeTemplate).filter(EyeTemplate.user_id == user_id).first()
    if not db_template:
        return False
        
    try:
        # Decrypt the template
        decrypted_str = decrypt_aes_256_gcm(db_template.eye_sequence, settings.EYE_TEMPLATE_ENCRYPTION_KEY)
        stored_sequence = decrypted_str.split(",")
        
        # Verify length and sequence matching (case-insensitive and trimmed)
        if len(stored_sequence) != len(input_sequence):
            return False
            
        for s, inp in zip(stored_sequence, input_sequence):
            if s.strip().upper() != inp.strip().upper():
                return False
                
        return True
    except Exception as e:
        # Handle decryption failure or tamper warnings
        print(f"Error during eye verification: {e}")
        return False
