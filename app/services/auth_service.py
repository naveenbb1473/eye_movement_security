import datetime
from datetime import timedelta
from typing import Optional
import jwt
from fastapi import HTTPException, status, Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.models.user import User
from app.models.session import Session as UserSession
from app.schemas.auth import TokenData
from app.utils.security import verify_password

# Standard OAuth2 scheme, referencing our login routes
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login-phase1")

def create_jwt_token(data: dict, expires_delta: timedelta, scope: str) -> str:
    """Generate a JWT token with custom expiry and scope."""
    to_encode = data.copy()
    expire = datetime.datetime.utcnow() + expires_delta
    to_encode.update({"exp": expire, "scope": scope})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def create_access_token(user_id: int, username: str) -> str:
    """Generate the final authenticated access token."""
    return create_jwt_token(
        data={"sub": str(user_id), "username": username},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        scope="full"
    )

def create_temp_token(user_id: int, username: str) -> str:
    """Generate the temporary pending-eye-auth token."""
    return create_jwt_token(
        data={"sub": str(user_id), "username": username},
        expires_delta=timedelta(minutes=settings.TEMP_TOKEN_EXPIRE_MINUTES),
        scope="eye_auth_pending"
    )

def decode_token(token: str) -> dict:
    """Decode a JWT token and validate its structure/expiry."""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

def verify_token_scope(token: str, expected_scope: str) -> TokenData:
    """Decode token and check if the scope matches expected value."""
    payload = decode_token(token)
    user_id_str: str = payload.get("sub")
    username: str = payload.get("username")
    scope: str = payload.get("scope")
    
    if user_id_str is None or username is None or scope != expected_scope:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token scope or permissions",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return TokenData(user_id=int(user_id_str), username=username, scope=scope)

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """Dependency to retrieve the current user with full credentials (Phase 2 completed)."""
    token_data = verify_token_scope(token, "full")
    
    # Check if the token is active in the sessions table
    session_exists = db.query(UserSession).filter(UserSession.jwt_token == token).first()
    if not session_exists:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been terminated. Please login again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    user = db.query(User).filter(User.id == token_data.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user

def get_temp_user(token: str, db: Session) -> User:
    """Helper to retrieve user details during Phase 2 (eye authentication stage)."""
    token_data = verify_token_scope(token, "eye_auth_pending")
    user = db.query(User).filter(User.id == token_data.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user

def register_session(db: Session, user_id: int, token: str):
    """Save active session in the database."""
    session = UserSession(user_id=user_id, jwt_token=token)
    db.add(session)
    db.commit()

def revoke_session(db: Session, token: str):
    """Revoke/Delete active session on logout."""
    session = db.query(UserSession).filter(UserSession.jwt_token == token).first()
    if session:
        db.delete(session)
        db.commit()
