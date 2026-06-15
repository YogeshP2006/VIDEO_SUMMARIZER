"""
Transcription module using OpenAI Whisper.
Handles speech-to-text conversion with support for:
- Multiple languages and accents
- Background noise handling via audio preprocessing
- Multi-speaker content
- Timestamp-aligned segments
- Hallucination filtering and confidence scoring
"""

import os
import logging
import whisper
import numpy as np
import subprocess
import json
import tempfile
import re
import threading

logger = logging.getLogger(__name__)


class Transcriber:
    """Handles video/audio transcription using Whisper."""

    # Common Whisper hallucination patterns
    HALLUCINATION_PATTERNS = [
        r"^(thanks for watching|thank you for watching|please subscribe)",
        r"^(subtitles by|captions by|translated by)",
        r"^(\[music\]|\[applause\]|\[laughter\])\s*$",
        r"^\.+$",
        r"^\s*$",
    ]

    def __init__(self, model_size: str = "base", language: str = "auto"):
        """
        Initialize the Whisper transcriber.

        Args:
            model_size: Whisper model size (tiny, base, small, medium, large)
        """
        self.model_size = model_size
        self.language = (language or "auto").strip().lower()
        self.model = None
        self._model_lock = threading.Lock()
        self._hallucination_re = [
            re.compile(p, re.IGNORECASE) for p in self.HALLUCINATION_PATTERNS
        ]
        logger.info(f"Transcriber initialized with model size: {model_size}")

    def _load_model(self):
        """Lazy-load the Whisper model."""
        if self.model is None:
            with self._model_lock:
                if self.model is None:
                    logger.info(f"Loading Whisper model: {self.model_size}")
                    self.model = whisper.load_model(self.model_size)
                    logger.info("Whisper model loaded successfully")

    def extract_audio(self, video_path: str, output_path: str = None):
        """
        Extract audio from video file using FFmpeg with noise reduction filters.

        Applies:
        - High-pass filter at 200Hz to remove low-frequency rumble
        - Low-pass filter at 3000Hz to focus on speech frequencies
        - Adaptive noise reduction (afftdn)
        - Volume normalization (loudnorm)

        Args:
            video_path: Path to the video file
            output_path: Path for the output audio file

        Returns:
            Path to the extracted audio file
        """
        if output_path is None:
            output_path = os.path.splitext(video_path)[0] + "_audio.wav"

        logger.info(f"Extracting audio from: {video_path}")

        if not self._has_audio_stream(video_path):
            logger.warning("No audio stream found in video; skipping extraction")
            return None

        # Audio filter chain for cleaner speech
        audio_filters = (
            "highpass=f=200,"         # Remove low-frequency noise/rumble
            "lowpass=f=3000,"         # Focus on speech frequency range
            "afftdn=nf=-25,"          # Adaptive FFT-based noise reduction
            "loudnorm=I=-16:TP=-1.5"  # EBU R128 loudness normalization
        )

        cmd = [
            "ffmpeg", "-y",
            "-i", video_path,
            "-vn",                    # No video
            "-acodec", "pcm_s16le",   # PCM 16-bit
            "-ar", "16000",           # 16kHz sample rate (Whisper optimal)
            "-ac", "1",               # Mono
            "-af", audio_filters,     # Apply noise reduction filters
            output_path
        ]

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300
            )
            if result.returncode != 0:
                # Retry without filters if they fail
                logger.warning(
                    f"FFmpeg with filters failed, retrying without: {result.stderr}"
                )
                cmd_simple = [
                    "ffmpeg", "-y",
                    "-i", video_path,
                    "-vn", "-acodec", "pcm_s16le",
                    "-ar", "16000", "-ac", "1",
                    output_path,
                ]
                result = subprocess.run(
                    cmd_simple, capture_output=True, text=True, timeout=300
                )
                if result.returncode != 0:
                    logger.error(f"FFmpeg error: {result.stderr}")
                    raise RuntimeError(f"Audio extraction failed: {result.stderr}")
        except FileNotFoundError:
            raise RuntimeError(
                "FFmpeg not found. Please install FFmpeg and add it to PATH."
            )

        logger.info(f"Audio extracted to: {output_path}")
        return output_path

    def _has_audio_stream(self, video_path: str) -> bool:
        """Check if the input video contains an audio stream."""
        cmd = [
            "ffprobe",
            "-v", "error",
            "-select_streams", "a",
            "-show_entries", "stream=codec_type",
            "-of", "json",
            video_path,
        ]

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=20
            )
            if result.returncode != 0:
                return False

            data = json.loads(result.stdout or "{}")
            return bool(data.get("streams"))
        except Exception:
            return False

    def _get_video_duration(self, video_path: str) -> float:
        """Get video duration in seconds using ffprobe."""
        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "json",
            video_path,
        ]

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=20
            )
            if result.returncode != 0:
                return 0.0
            data = json.loads(result.stdout or "{}")
            duration = data.get("format", {}).get("duration", 0)
            return float(duration) if duration else 0.0
        except Exception:
            return 0.0

    def _is_hallucination(self, text: str) -> bool:
        """Check if a segment is likely a Whisper hallucination."""
        cleaned = text.strip()
        if not cleaned:
            return True
        for pattern in self._hallucination_re:
            if pattern.search(cleaned):
                return True
        return False

    def _filter_segments(self, segments: list) -> list:
        """
        Filter out low-quality and hallucinated segments.

        Removes:
        - Segments with very low average word probability (<0.35)
        - Known hallucination patterns
        - Segments with abnormal compression (repetitive text)
        """
        filtered = []
        for seg in segments:
            text = seg.get("text", "").strip()

            # Skip empty
            if not text:
                continue

            # Skip hallucinations
            if self._is_hallucination(text):
                logger.debug(f"Filtered hallucination: {text[:60]}")
                continue

            # Check word-level confidence if available
            words = seg.get("words", [])
            if words:
                avg_prob = np.mean([w.get("probability", 0) for w in words])
                if avg_prob < 0.35:
                    logger.debug(
                        f"Filtered low-confidence segment (avg_prob={avg_prob:.2f}): {text[:60]}"
                    )
                    continue

            # Check for repetitive text (compression issue)
            words_list = text.lower().split()
            if len(words_list) > 4:
                unique_ratio = len(set(words_list)) / len(words_list)
                if unique_ratio < 0.3:
                    logger.debug(f"Filtered repetitive segment: {text[:60]}")
                    continue

            filtered.append(seg)

        logger.info(
            f"Segment filtering: {len(segments)} -> {len(filtered)} "
            f"({len(segments) - len(filtered)} removed)"
        )
        return filtered

    def transcribe(self, video_path: str, progress_callback=None) -> dict:
        """
        Transcribe a video file to text with timestamps.

        Uses enhanced Whisper settings for maximum accuracy:
        - Beam search (beam_size=5) for better decoding
        - Temperature fallback for robust handling of difficult audio
        - Condition on previous text for context continuity
        - Compression ratio and log probability thresholds to filter hallucinations
        - Post-processing to remove low-confidence segments

        Args:
            video_path: Path to the video file
            progress_callback: Optional callback for progress updates

        Returns:
            Dictionary containing:
                - full_text: Complete transcript
                - segments: List of timestamped segments
                - language: Detected language
                - duration: Total duration
        """
        self._load_model()

        # Extract audio with noise reduction
        if progress_callback:
            progress_callback("Extracting and cleaning audio...", 10)

        audio_path = self.extract_audio(video_path)

        if not audio_path:
            duration = self._get_video_duration(video_path)
            if progress_callback:
                progress_callback(
                    "No audio stream detected; skipping transcription.", 40
                )
            return {
                "full_text": "",
                "segments": [],
                "language": "unknown",
                "duration": duration,
                "language_confidence": 0.0,
            }

        try:
            if self.language != "auto":
                detected_language = self.language
                language_prob = 1.0
                logger.info(f"Using configured language: {detected_language}")
            else:
                # First pass: detect language for better accuracy
                if progress_callback:
                    progress_callback("Detecting language...", 15)

                logger.info("Detecting audio language...")
                audio = whisper.load_audio(audio_path)
                audio_trimmed = whisper.pad_or_trim(audio)
                # Use model's expected n_mels dimension (80 for most models, 128 for large-v3)
                n_mels = getattr(self.model.dims, "n_mels", 80)
                mel = whisper.log_mel_spectrogram(audio_trimmed, n_mels=n_mels).to(self.model.device)
                with self._model_lock:
                    _, probs = self.model.detect_language(mel)
                detected_language = max(probs, key=probs.get)
                language_prob = probs[detected_language]
                logger.info(
                    f"Detected language: {detected_language} "
                    f"(confidence: {language_prob:.2f})"
                )

            # Build initial prompt for domain conditioning
            initial_prompt = (
                "This is a transcription of a video. "
                "Transcribe the speech accurately with proper punctuation, "
                "capitalization, and formatting."
            )

            # Transcribe with enhanced Whisper settings
            if progress_callback:
                progress_callback("Transcribing audio with Whisper (enhanced accuracy)...", 20)

            logger.info("Starting enhanced Whisper transcription...")
            with self._model_lock:
                result = self.model.transcribe(
                    audio_path,
                    verbose=False,
                    word_timestamps=True,
                    task="transcribe",
                    fp16=False,  # Use FP32 for CPU compatibility

                    # --- Accuracy enhancements ---
                    language=detected_language,
                    beam_size=5,                        # Beam search for better decoding
                    best_of=5,                          # Sample multiple candidates, pick best
                    temperature=(0.0, 0.2, 0.4, 0.6, 0.8, 1.0),  # Temperature fallback
                    condition_on_previous_text=True,    # Use previous context for continuity
                    compression_ratio_threshold=2.4,    # Filter hallucinated repetitions
                    logprob_threshold=-1.0,             # Filter low-probability outputs
                    no_speech_threshold=0.6,            # Better silence detection
                    initial_prompt=initial_prompt,      # Prime the model
                )

            # Process segments
            raw_segments = []
            for seg in result.get("segments", []):
                segment = {
                    "id": seg["id"],
                    "start": round(seg["start"], 2),
                    "end": round(seg["end"], 2),
                    "text": seg["text"].strip(),
                    "avg_logprob": seg.get("avg_logprob", 0),
                    "compression_ratio": seg.get("compression_ratio", 0),
                    "no_speech_prob": seg.get("no_speech_prob", 0),
                    "words": [],
                }

                # Include word-level timestamps if available
                if "words" in seg:
                    for word in seg["words"]:
                        segment["words"].append({
                            "word": word.get("word", "").strip(),
                            "start": round(word.get("start", 0), 2),
                            "end": round(word.get("end", 0), 2),
                            "probability": round(word.get("probability", 0), 3),
                        })

                raw_segments.append(segment)

            # Post-process: filter low-quality segments
            segments = self._filter_segments(raw_segments)

            # Rebuild full text from filtered segments
            full_text = " ".join(seg["text"] for seg in segments if seg["text"])

            transcript = {
                "full_text": full_text,
                "segments": segments,
                "language": detected_language,
                "duration": (
                    segments[-1]["end"] if segments
                    else self._get_video_duration(video_path)
                ),
                "language_confidence": round(language_prob, 3),
            }

            if progress_callback:
                progress_callback("Transcription complete", 40)

            logger.info(
                f"Transcription complete: {len(segments)} segments "
                f"(from {len(raw_segments)} raw), "
                f"language={detected_language} ({language_prob:.2f}), "
                f"duration={transcript['duration']}s"
            )

            return transcript

        finally:
            # Clean up extracted audio
            if audio_path and os.path.exists(audio_path):
                os.remove(audio_path)

    def get_transcript_for_timerange(
        self, segments: list, start: float, end: float
    ) -> str:
        """
        Get transcript text for a specific time range.

        Args:
            segments: List of transcript segments
            start: Start time in seconds
            end: End time in seconds

        Returns:
            Combined text for the time range
        """
        texts = []
        for seg in segments:
            seg_start = seg["start"]
            seg_end = seg["end"]

            # Check for overlap
            if seg_start < end and seg_end > start:
                texts.append(seg["text"])

        return " ".join(texts)

    @staticmethod
    def format_timestamp(seconds: float) -> str:
        """Format seconds to HH:MM:SS format."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        return f"{minutes:02d}:{secs:02d}"
