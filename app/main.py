from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from app.config import settings
from app.database import engine, Base
from app.routes import auth, eye_enroll, chat

# Create all database tables on start (SQLite-specific convenience)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Final Year Project: End-to-End Encrypted Chat Application Integrated with Eye Movement Authentication.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(auth.router)
app.include_router(eye_enroll.router)
app.include_router(chat.router)

# Ensure the static directories exist
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(os.path.join(STATIC_DIR, "css"), exist_ok=True)
os.makedirs(os.path.join(STATIC_DIR, "js"), exist_ok=True)

# Mount the static files folder (for css, js, assets)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Clean SPA-like HTML page routing
@app.get("/")
def get_index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))

@app.get("/register")
def get_register():
    return FileResponse(os.path.join(STATIC_DIR, "register.html"))

@app.get("/enroll")
def get_enroll():
    return FileResponse(os.path.join(STATIC_DIR, "enroll.html"))

@app.get("/login")
def get_login():
    return FileResponse(os.path.join(STATIC_DIR, "login.html"))

@app.get("/chat")
def get_chat():
    return FileResponse(os.path.join(STATIC_DIR, "chat.html"))

@app.get("/profile")
def get_profile():
    return FileResponse(os.path.join(STATIC_DIR, "profile.html"))

@app.get("/settings")
def get_settings():
    return FileResponse(os.path.join(STATIC_DIR, "settings.html"))
