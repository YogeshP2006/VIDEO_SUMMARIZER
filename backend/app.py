"""
Flask application for the AI Video Summarizer API.
Provides REST endpoints for video upload, processing status, streaming, and downloads.
"""

import logging
import os
import shutil

from flask import Flask, jsonify, request, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename

from config import Config
from processing.pipeline import Pipeline


def _ensure_ffmpeg_on_path():
    """Auto-detect FFmpeg in common Windows install locations and add it to PATH."""
    if shutil.which("ffmpeg"):
        return

    search_dirs = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Packages"),
        r"C:\ffmpeg",
        r"C:\Program Files\ffmpeg",
        os.path.join(os.environ.get("USERPROFILE", ""), "ffmpeg"),
    ]
    for base in search_dirs:
        if not os.path.isdir(base):
            continue
        for root, _, files in os.walk(base):
            if "ffmpeg.exe" in files:
                os.environ["PATH"] = root + os.pathsep + os.environ.get("PATH", "")
                logging.getLogger(__name__).info("Added FFmpeg to PATH: %s", root)
                return


_ensure_ffmpeg_on_path()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("app.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)
CORS(app, origins=["http://localhost:3000", "http://localhost:5173"])

Config.init_folders()
pipeline = Pipeline(Config)


def allowed_file(filename: str) -> bool:
    """Check whether a filename has an allowed video extension."""
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS
    )


@app.route("/api/health", methods=["GET"])
def health_check():
    """Health check endpoint."""
    return jsonify({
        "status": "healthy",
        "version": "1.0.0",
        "ai_provider": Config.AI_PROVIDER,
        "whisper_model": Config.WHISPER_MODEL,
    })


@app.route("/api/upload", methods=["POST"])
def upload_video():
    """
    Upload a video file for processing.

    Expects multipart/form-data with a "video" field.
    Returns a job ID for tracking processing progress.
    """
    if "video" not in request.files:
        return jsonify({"error": "No video file provided"}), 400

    file = request.files["video"]

    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    if not allowed_file(file.filename):
        return jsonify({
            "error": f"File type not allowed. Supported: {', '.join(Config.ALLOWED_EXTENSIONS)}"
        }), 400

    try:
        filename = secure_filename(file.filename)
        upload_path = os.path.join(Config.UPLOAD_FOLDER, filename)

        base, ext = os.path.splitext(upload_path)
        counter = 1
        while os.path.exists(upload_path):
            upload_path = f"{base}_{counter}{ext}"
            counter += 1

        file.save(upload_path)
        file_size = os.path.getsize(upload_path) / (1024 * 1024)
        logger.info("File uploaded: %s (%.1f MB)", filename, file_size)

        job = pipeline.create_job(upload_path, filename)
        pipeline.process_async(job)

        return jsonify({
            "message": "Video uploaded successfully. Processing started.",
            "job_id": job.job_id,
            "filename": filename,
            "file_size_mb": round(file_size, 1),
        }), 202
    except Exception as exc:
        logger.exception("Upload failed")
        return jsonify({
            "error": "Upload failed",
            "details": str(exc),
        }), 500


@app.route("/api/status/<job_id>", methods=["GET"])
def get_job_status(job_id: str):
    """Get the processing status of a job."""
    job = pipeline.get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    return jsonify(job.to_dict())


@app.route("/api/jobs", methods=["GET"])
def list_jobs():
    """List all processing jobs."""
    jobs = [job.to_dict() for job in pipeline.jobs.values()]
    jobs.sort(key=lambda x: x["created_at"], reverse=True)
    return jsonify({"jobs": jobs})


@app.route("/api/download/video/<job_id>", methods=["GET"])
def download_summary_video(job_id: str):
    """Download the summarized video."""
    job = pipeline.get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    if job.status != "complete" or not job.summary_video_path:
        return jsonify({"error": "Summary video not ready"}), 404

    if not os.path.exists(job.summary_video_path):
        return jsonify({"error": "Summary video file not found"}), 404

    return send_file(
        job.summary_video_path,
        as_attachment=True,
        download_name=f"summary_{job.filename}",
        mimetype="video/mp4",
    )


@app.route("/api/download/report/<job_id>", methods=["GET"])
def download_report(job_id: str):
    """Download the summary text report."""
    job = pipeline.get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    if job.status != "complete" or not job.report_path:
        return jsonify({"error": "Report not ready"}), 404

    if not os.path.exists(job.report_path):
        return jsonify({"error": "Report file not found"}), 404

    return send_file(
        job.report_path,
        as_attachment=True,
        download_name=f"summary_report_{job.filename}.txt",
        mimetype="text/plain",
    )


@app.route("/api/thumbnail/<job_id>/<int:index>", methods=["GET"])
def get_thumbnail(job_id: str, index: int):
    """Get a scene thumbnail image."""
    job = pipeline.get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    if index < 0 or index >= len(job.thumbnails) or not job.thumbnails[index]:
        return jsonify({"error": "Thumbnail not found"}), 404

    return send_file(job.thumbnails[index], mimetype="image/jpeg")


@app.route("/api/stream/video/<job_id>", methods=["GET"])
def stream_summary_video(job_id: str):
    """Stream the summarized video for in-browser playback."""
    job = pipeline.get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    if job.status != "complete" or not job.summary_video_path:
        return jsonify({"error": "Summary video not ready"}), 404

    return send_file(
        job.summary_video_path,
        mimetype="video/mp4",
        conditional=True,
    )


@app.errorhandler(413)
def too_large(_error):
    max_mb = Config.MAX_CONTENT_LENGTH / (1024 * 1024)
    return jsonify({
        "error": f"File too large. Maximum size: {max_mb:.0f} MB"
    }), 413


@app.errorhandler(404)
def not_found(_error):
    return jsonify({"error": "Resource not found"}), 404


@app.errorhandler(500)
def server_error(_error):
    logger.exception("Internal server error")
    return jsonify({"error": "Internal server error"}), 500


if __name__ == "__main__":
    logger.info("Starting Video Summarizer API on port %s", Config.PORT)
    logger.info("AI Provider: %s", Config.AI_PROVIDER)
    logger.info("Whisper Model: %s", Config.WHISPER_MODEL)
    logger.info("Upload folder: %s", Config.UPLOAD_FOLDER)
    logger.info("Output folder: %s", Config.OUTPUT_FOLDER)

    app.run(
        host="0.0.0.0",
        port=Config.PORT,
        debug=Config.DEBUG,
    )
