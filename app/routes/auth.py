from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserResponse, UserPublicKeyResponse
from app.schemas.auth import LoginPhase1Request, LoginPhase1Response, LoginPhase2Request, Token
from app.utils.security import hash_password, verify_password
from app.services.auth_service import (
    create_temp_token, 
    create_access_token, 
    register_session, 
    revoke_session, 
    get_temp_user, 
    get_current_user
)
from app.services.eye_service import verify_eye_sequence
from typing import List

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    # Check if username exists
    existing_user = db.query(User).filter(User.username == user_in.username).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    # Check if email exists
    existing_email = db.query(User).filter(User.email == user_in.email).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Hash password and create user
    hashed = hash_password(user_in.password)
    new_user = User(
        username=user_in.username,
        email=user_in.email,
        password_hash=hashed,
        public_key=user_in.public_key
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user

@router.post("/login-phase1", response_model=LoginPhase1Response)
def login_phase1(login_in: LoginPhase1Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == login_in.username).first()
    if not user or not verify_password(login_in.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password"
        )
    
    # Check if user has enrolled their eye template
    if not user.eye_template:
        # If no eye template enrolled yet (should only happen if registration flow was interrupted),
        # return a status telling the client they must complete enrollment.
        # But we still issue a temp token with eye_auth_pending so they can enroll.
        temp_token = create_temp_token(user.id, user.username)
        return LoginPhase1Response(status="pending_eye_enrollment", temp_token=temp_token)

    # Issue a temporary token indicating password verified, pending eye check
    temp_token = create_temp_token(user.id, user.username)
    return LoginPhase1Response(status="pending_eye_auth", temp_token=temp_token)

@router.post("/login-phase2", response_model=Token)
def login_phase2(login_in: LoginPhase2Request, db: Session = Depends(get_db)):
    # Validate the temporary token and retrieve the user
    user = get_temp_user(login_in.temp_token, db)
    
    # Verify the presented eye pattern sequence
    if not user.eye_template:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Eye biometric template is not enrolled for this user. Please enroll first."
        )

    matched = verify_eye_sequence(db, user.id, login_in.eye_sequence)
    if not matched:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Eye biometric authentication failed. Pattern mismatch."
        )
    
    # Generate final full access token
    access_token = create_access_token(user.id, user.username)
    
    # Register the session in the database
    register_session(db, user.id, access_token)
    
    return Token(access_token=access_token, username=user.username)

@router.post("/logout")
def logout(authorization: str = Header(...), db: Session = Depends(get_db)):
    # Extract token
    try:
        token = authorization.split(" ")[1]
        revoke_session(db, token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid authorization header format"
        )
    return {"detail": "Successfully logged out"}

@router.get("/users", response_model=List[UserResponse])
def get_all_users(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """List all registered users except the current logged-in user."""
    users = db.query(User).filter(User.id != current_user.id).all()
    return users

@router.get("/users/{username}/public-key", response_model=UserPublicKeyResponse)
def get_user_public_key(username: str, db: Session = Depends(get_db)):
    """Fetch the RSA public key of a user by username."""
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return UserPublicKeyResponse(username=user.username, public_key=user.public_key)
