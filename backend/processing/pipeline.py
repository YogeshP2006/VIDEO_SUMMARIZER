"""
Video processing pipeline orchestrator.
Coordinates all processing steps from upload to final output.
"""

import os
import logging
import time
import uuid
import json
import threading
import glob
from typing import Dict, Optional, Callable

from .transcriber import Transcriber
from .scene_detector import SceneDetector
from .summarizer import Summarizer
from .video_clipper import VideoClipper

logger = logging.getLogger(__name__)


class ProcessingJob:
    """Represents a video processing job with status tracking."""

    STATUS_QUEUED = "queued"
    STATUS_PROCESSING = "processing"
    STATUS_COMPLETE = "complete"
    STATUS_ERROR = "error"

    def __init__(self, job_id: str, video_path: str, filename: str):
        self.job_id = job_id
        self.video_path = video_path
        self.filename = filename
        self.status = self.STATUS_QUEUED
        self.progress = 0
        self.message = "Queued for processing"
        self.error = None
        self.created_at = time.time()
        self.completed_at = None

        # Results
        self.transcript = None
        self.scenes = None
        self.overall_summary = None
        self.summary_video_path = None
        self.report_path = None
        self.thumbnails = []

    def to_dict(self) -> Dict:
        """Convert job to dictionary for API response."""
        result = {
            "job_id": self.job_id,
            "filename": self.filename,
            "status": self.status,
            "progress": self.progress,
            "message": self.message,
            "error": self.error,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }

        if self.status == self.STATUS_COMPLETE:
            result["results"] = {
                "transcript": self.transcript,
                "scenes": self.scenes,
                "overall_summary": self.overall_summary,
                "summary_video": (
                    f"/api/download/video/{self.job_id}"
                    if self.summary_video_path
                    else None
                ),
                "report": (
                    f"/api/download/report/{self.job_id}"
                    if self.report_path
                    else None
                ),
                "thumbnails": [
                    f"/api/thumbnail/{self.job_id}/{i}"
                    for i in range(len(self.thumbnails))
                ],
            }

        return result


class Pipeline:
    """Orchestrates the full video processing pipeline."""

    def __init__(self, config):
        """
        Initialize the pipeline with configuration.

        Args:
            config: Application configuration object
        """
        self.config = config
        self.jobs: Dict[str, ProcessingJob] = {}
        self._lock = threading.Lock()

        # Initialize processing components
        self.transcriber = Transcriber(
            model_size=config.WHISPER_MODEL,
            language=config.WHISPER_LANGUAGE,
        )

        self.scene_detector = SceneDetector(
            threshold=config.SCENE_THRESHOLD,
            min_scene_duration=config.MIN_SCENE_DURATION,
            max_scenes=config.MAX_SUMMARY_SCENES,
        )

        # Determine AI provider and key
        provider = config.AI_PROVIDER
        api_key = ""
        if provider == "openai":
            api_key = config.OPENAI_API_KEY
        elif provider == "gemini":
            api_key = config.GEMINI_API_KEY
        elif provider == "claude":
            api_key = config.CLAUDE_API_KEY

        self.summarizer = Summarizer(provider=provider, api_key=api_key)
        self.clipper = VideoClipper()

        self._load_existing_jobs()
        logger.info("Processing pipeline initialized")

    def _load_existing_jobs(self):
        """Load completed jobs from disk so assets remain accessible."""
        output_root = self.config.OUTPUT_FOLDER
        if not os.path.isdir(output_root):
            return

        loaded = 0
        for job_id in os.listdir(output_root):
            job_dir = os.path.join(output_root, job_id)
            if not os.path.isdir(job_dir):
                continue

            results_path = os.path.join(job_dir, "results.json")
            if not os.path.exists(results_path):
                continue

            try:
                with open(results_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                video_info = data.get("video_info", {})
                filename = video_info.get("filename", f"{job_id}.mp4")

                job = ProcessingJob(job_id, video_path="", filename=filename)
                job.status = ProcessingJob.STATUS_COMPLETE
                job.progress = 100
                job.message = "Loaded from disk"
                job.completed_at = os.path.getmtime(results_path)

                job.transcript = data.get("transcript")
                job.scenes = data.get("scenes")
                job.overall_summary = self._sanitize_loaded_summary(
                    data.get("overall_summary"),
                    job.transcript,
                    job.scenes,
                )

                summary_video = os.path.join(job_dir, "summary_video.mp4")
                if os.path.exists(summary_video):
                    job.summary_video_path = summary_video

                report_path = os.path.join(job_dir, "summary_report.txt")
                if os.path.exists(report_path):
                    job.report_path = report_path

                thumb_dir = os.path.join(job_dir, "thumbnails")
                if os.path.isdir(thumb_dir):
                    thumbs = sorted(
                        glob.glob(os.path.join(thumb_dir, "*.jpg"))
                        + glob.glob(os.path.join(thumb_dir, "*.jpeg"))
                        + glob.glob(os.path.join(thumb_dir, "*.png"))
                    )
                    job.thumbnails = thumbs

                if self._is_transcript_empty(job.transcript) and job.scenes:
                    job.scenes = self.scene_detector.enrich_scene_visuals_from_thumbnails(
                        job.scenes, job.thumbnails
                    )
                    for i, scene in enumerate(job.scenes):
                        scene["summary"] = self.summarizer.summarize_visual_scene(
                            scene, i + 1
                        )
                    duration = self._transcript_duration(job.transcript)
                    job.overall_summary = self.summarizer.summarize_visual_only(
                        duration, job.scenes
                    )
                    self._refresh_loaded_report(job_dir, job, video_info)

                with self._lock:
                    self.jobs[job_id] = job
                loaded += 1
            except Exception as exc:
                logger.warning(f"Failed to load job {job_id}: {exc}")

        if loaded:
            logger.info(f"Loaded {loaded} completed job(s) from disk")

    @staticmethod
    def _is_transcript_empty(transcript_data) -> bool:
        if not isinstance(transcript_data, dict):
            return True
        return not (transcript_data.get("full_text") or "").strip()

    @staticmethod
    def _transcript_duration(transcript_data) -> float:
        if not isinstance(transcript_data, dict):
            return 0.0
        try:
            return float(transcript_data.get("duration", 0) or 0)
        except (TypeError, ValueError):
            return 0.0

    def _refresh_loaded_report(self, job_dir: str, job: ProcessingJob, video_info: Dict):
        """Rewrite stale loaded report/results files with repaired summaries."""
        video_info = {
            "filename": video_info.get("filename", job.filename),
            "duration": video_info.get("duration", self._transcript_duration(job.transcript)),
            "language": video_info.get("language", "unknown"),
        }
        transcript_text = ""
        if isinstance(job.transcript, dict):
            transcript_text = job.transcript.get("full_text", "") or ""

        report_text = self.summarizer.generate_summary_report(
            job.overall_summary,
            job.scenes or [],
            transcript_text,
            video_info,
        )
        report_path = os.path.join(job_dir, "summary_report.txt")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report_text)
        job.report_path = report_path

        results_path = os.path.join(job_dir, "results.json")
        with open(results_path, "w", encoding="utf-8") as f:
            json.dump({
                "transcript": job.transcript,
                "scenes": job.scenes,
                "overall_summary": job.overall_summary,
                "video_info": video_info,
            }, f, indent=2, default=str)

    def _sanitize_loaded_summary(self, summary, transcript_data, scenes=None):
        """Repair older saved jobs that accidentally stored prompt text."""
        if not isinstance(summary, str):
            return summary

        if not self.summarizer._looks_like_prompt_leak(summary):
            return summary

        transcript = ""
        duration = 0
        if isinstance(transcript_data, dict):
            transcript = transcript_data.get("full_text", "") or ""
            duration = transcript_data.get("duration", 0) or 0

        logger.warning("Loaded summary looked like prompt text; replacing with fallback")
        if not transcript.strip():
            return self.summarizer.summarize_visual_only(duration, scenes or [])
        return self.summarizer._fallback_summary(transcript)

    def create_job(self, video_path: str, filename: str) -> ProcessingJob:
        """
        Create a new processing job.

        Args:
            video_path: Path to the uploaded video
            filename: Original filename

        Returns:
            New ProcessingJob instance
        """
        job_id = str(uuid.uuid4())[:8]
        job = ProcessingJob(job_id, video_path, filename)

        with self._lock:
            self.jobs[job_id] = job

        logger.info(f"Job created: {job_id} for {filename}")
        return job

    def get_job(self, job_id: str) -> Optional[ProcessingJob]:
        """Get a job by ID."""
        return self.jobs.get(job_id)

    def process_async(self, job: ProcessingJob):
        """
        Start processing a job in a background thread.

        Args:
            job: The processing job to execute
        """
        thread = threading.Thread(
            target=self._process, args=(job,), daemon=True
        )
        thread.start()

    def _update_progress(self, job: ProcessingJob):
        """Create a progress callback for a job."""
        def callback(message: str, progress: int):
            job.message = message
            job.progress = min(progress, 100)
            logger.info(f"[{job.job_id}] {progress}% - {message}")
        return callback

    def _process(self, job: ProcessingJob):
        """
        Execute the full processing pipeline.

        Steps:
        1. Transcribe video (Whisper)
        2. Detect scenes (OpenCV + audio analysis)
        3. Score and select important scenes
        4. Generate summaries (AI)
        5. Create summary video (FFmpeg)
        6. Generate report
        """
        job.status = ProcessingJob.STATUS_PROCESSING
        progress = self._update_progress(job)

        try:
            start_time = time.time()
            output_dir = os.path.join(
                self.config.OUTPUT_FOLDER, job.job_id
            )
            os.makedirs(output_dir, exist_ok=True)

            # Step 1: Transcribe
            progress("Starting transcription...", 5)
            transcript_data = self.transcriber.transcribe(
                job.video_path, progress_callback=progress
            )
            job.transcript = transcript_data

            # Step 2 & 3: Detect and score scenes
            progress("Detecting important scenes...", 45)
            scenes = self.scene_detector.detect_and_score(
                job.video_path,
                transcript_data["segments"],
                progress_callback=progress,
            )
            job.scenes = scenes

            # Generate thumbnails
            progress("Generating scene thumbnails...", 65)
            thumb_dir = os.path.join(output_dir, "thumbnails")
            thumbnails = self.scene_detector.generate_scene_thumbnails(
                job.video_path, scenes, thumb_dir
            )
            job.thumbnails = [t for t in thumbnails if t is not None]
            scenes = self.scene_detector.enrich_scene_visuals(
                job.video_path,
                scenes,
                progress_callback=progress,
            )
            job.scenes = scenes

            # Step 4: Generate summaries
            progress("Generating AI summaries...", 70)
            if transcript_data["full_text"].strip():
                overall_summary = self.summarizer.summarize_full_video(
                    transcript_data["full_text"],
                    transcript_data["duration"],
                    progress_callback=progress,
                    segments=transcript_data["segments"],
                )
            else:
                progress("Generating visual-only summary...", 70)
                overall_summary = self.summarizer.summarize_visual_only(
                    transcript_data["duration"],
                    scenes,
                )
            job.overall_summary = overall_summary

            if transcript_data["full_text"].strip():
                scenes = self.summarizer.summarize_all_scenes(
                    scenes,
                    transcript_data["segments"],
                    overall_summary,
                    progress_callback=progress,
                )
            else:
                progress("Generating visual scene summaries...", 75)
                for i, scene in enumerate(scenes):
                    scene["transcript"] = ""
                    scene["summary"] = self.summarizer.summarize_visual_scene(
                        scene, i + 1
                    )
            job.scenes = scenes

            # Step 5: Create summary video
            progress("Creating summary video...", 85)
            summary_video_path = os.path.join(output_dir, "summary_video.mp4")
            self.clipper.create_summary_video(
                job.video_path,
                scenes,
                summary_video_path,
                progress_callback=progress,
            )
            job.summary_video_path = summary_video_path

            # Step 6: Generate report
            progress("Generating summary report...", 96)
            video_info = {
                "filename": job.filename,
                "duration": transcript_data["duration"],
                "language": transcript_data["language"],
            }
            report_text = self.summarizer.generate_summary_report(
                overall_summary, scenes,
                transcript_data["full_text"], video_info
            )
            report_path = os.path.join(output_dir, "summary_report.txt")
            with open(report_path, "w", encoding="utf-8") as f:
                f.write(report_text)
            job.report_path = report_path

            # Also save JSON data
            json_path = os.path.join(output_dir, "results.json")
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump({
                    "transcript": transcript_data,
                    "scenes": scenes,
                    "overall_summary": overall_summary,
                    "video_info": video_info,
                }, f, indent=2, default=str)

            # Done
            elapsed = time.time() - start_time
            job.status = ProcessingJob.STATUS_COMPLETE
            job.progress = 100
            job.message = f"Processing complete in {elapsed:.1f}s"
            job.completed_at = time.time()

            logger.info(
                f"[{job.job_id}] Processing complete in {elapsed:.1f}s"
            )

        except Exception as e:
            logger.exception(f"[{job.job_id}] Processing failed: {e}")
            job.status = ProcessingJob.STATUS_ERROR
            job.error = str(e)
            job.message = f"Error: {str(e)}"
