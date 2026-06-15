import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration."""

    # Flask
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-in-production")
    DEBUG = os.getenv("FLASK_DEBUG", "True").lower() == "true"
    PORT = int(os.getenv("FLASK_PORT", 5000))

    # File Upload
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH_MB", 500)) * 1024 * 1024
    UPLOAD_FOLDER = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), os.getenv("UPLOAD_FOLDER", "uploads")
    )
    OUTPUT_FOLDER = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), os.getenv("OUTPUT_FOLDER", "outputs")
    )
    ALLOWED_EXTENSIONS = {"mp4", "mov", "avi", "mkv", "webm", "wmv", "flv"}

    # AI Provider
    AI_PROVIDER = os.getenv("AI_PROVIDER", "openai")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    CLAUDE_API_KEY = os.getenv("CLAUDE_API_KEY", "")

    # Whisper
    WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
    WHISPER_LANGUAGE = os.getenv("WHISPER_LANGUAGE", "auto")

    # Scene Detection
    SCENE_THRESHOLD = float(os.getenv("SCENE_THRESHOLD", 27.0))
    MIN_SCENE_DURATION = float(os.getenv("MIN_SCENE_DURATION", 2.0))

    # Summary
    MAX_SUMMARY_SCENES = int(os.getenv("MAX_SUMMARY_SCENES", 15))

    @staticmethod
    def init_folders():
        os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
        os.makedirs(Config.OUTPUT_FOLDER, exist_ok=True)
