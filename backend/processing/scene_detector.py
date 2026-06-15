"""
Scene detection module using OpenCV and audio analysis.
Detects important scenes based on:
- Visual scene changes (content-aware detection)
- Audio intensity / energy spikes
- Dialogue importance scoring
- Face detection (optional)
"""

import os
import logging
import cv2
import numpy as np
import subprocess
import json
import tempfile
from typing import List, Dict, Tuple, Optional

logger = logging.getLogger(__name__)


class SceneDetector:
    """Detects and scores scenes in a video."""

    def __init__(
        self,
        threshold: float = 27.0,
        min_scene_duration: float = 2.0,
        max_scenes: int = 15,
    ):

        self.threshold = threshold
        self.min_scene_duration = min_scene_duration
        self.max_scenes = max_scenes

        # Load face detection cascade
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.face_cascade = cv2.CascadeClassifier(cascade_path)

        logger.info(
            f"SceneDetector initialized: threshold={threshold}, "
            f"min_duration={min_scene_duration}s, max_scenes={max_scenes}"
        )

    def detect_scenes(
        self, video_path: str, progress_callback=None
    ) -> List[Dict]:
        """
        Detect scene boundaries in a video using content-aware detection.

        Args:
            video_path: Path to the video file
            progress_callback: Optional progress callback

        Returns:
            List of scene dictionaries with start/end times
        """
        if progress_callback:
            progress_callback("Analyzing video for scene changes...", 45)

        logger.info(f"Detecting scenes in: {video_path}")

        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video: {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0

        logger.info(f"Video: {total_frames} frames, {fps} FPS, {duration:.1f}s")

        scenes = []
        prev_frame = None
        scene_start = 0.0
        frame_idx = 0
        scene_scores = []

        # Sample every N frames for efficiency on long videos
        sample_interval = max(1, int(fps / 4))  # ~4 samples per second

        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_idx % sample_interval == 0:
                # Convert to grayscale and resize for faster processing
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                gray = cv2.resize(gray, (320, 240))

                if prev_frame is not None:
                    # Calculate frame difference
                    diff = cv2.absdiff(prev_frame, gray)
                    mean_diff = np.mean(diff)

                    current_time = frame_idx / fps

                    if mean_diff > self.threshold:
                        scene_duration = current_time - scene_start
                        if scene_duration >= self.min_scene_duration:
                            scenes.append({
                                "start": round(scene_start, 2),
                                "end": round(current_time, 2),
                                "duration": round(scene_duration, 2),
                                "change_score": round(float(mean_diff), 2),
                            })
                        scene_start = current_time

                prev_frame = gray

            frame_idx += 1

            # Progress update
            if progress_callback and frame_idx % (total_frames // 10 + 1) == 0:
                pct = 45 + int((frame_idx / total_frames) * 15)
                progress_callback(f"Analyzing scenes... {frame_idx}/{total_frames}", pct)

        # Add final scene. Keep very short videos usable by falling back to
        # one full-video scene when nothing meets the configured duration.
        final_time = frame_idx / fps
        if final_time - scene_start >= self.min_scene_duration:
            scenes.append({
                "start": round(scene_start, 2),
                "end": round(final_time, 2),
                "duration": round(final_time - scene_start, 2),
                "change_score": 0,
            })
        elif not scenes and final_time > 0:
            scenes.append({
                "start": 0.0,
                "end": round(final_time, 2),
                "duration": round(final_time, 2),
                "change_score": 0,
            })

        cap.release()

        logger.info(f"Detected {len(scenes)} raw scenes")
        return scenes

    def analyze_audio_intensity(
        self, video_path: str, progress_callback=None
    ) -> List[Dict]:
        """
        Analyze audio intensity to find high-energy segments.

        Args:
            video_path: Path to the video file
            progress_callback: Optional progress callback

        Returns:
            List of high-intensity audio segments
        """
        if progress_callback:
            progress_callback("Analyzing audio intensity...", 55)

        logger.info("Analyzing audio intensity...")

        if not self._has_audio_stream(video_path):
            logger.info("No audio stream found; skipping audio intensity analysis")
            return []

        # Extract audio using FFmpeg for analysis
        temp_audio = tempfile.mktemp(suffix=".wav")

        try:
            cmd = [
                "ffmpeg", "-y", "-i", video_path,
                "-vn", "-acodec", "pcm_s16le",
                "-ar", "16000", "-ac", "1",
                temp_audio
            ]
            subprocess.run(cmd, capture_output=True, timeout=120)

            # Use FFmpeg to get volume levels
            cmd = [
                "ffmpeg", "-i", temp_audio,
                "-af", "silencedetect=noise=-30dB:d=0.5",
                "-f", "null", "-"
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

            # Parse silence detection output to find loud segments
            stderr = result.stderr
            silence_periods = []
            lines = stderr.split("\n")

            silence_start = None
            for line in lines:
                if "silence_start:" in line:
                    try:
                        silence_start = float(
                            line.split("silence_start:")[1].strip().split()[0]
                        )
                    except (ValueError, IndexError):
                        pass
                elif "silence_end:" in line and silence_start is not None:
                    try:
                        parts = line.split("silence_end:")[1].strip().split()
                        silence_end = float(parts[0])
                        silence_periods.append({
                            "start": silence_start,
                            "end": silence_end,
                        })
                        silence_start = None
                    except (ValueError, IndexError):
                        pass

            logger.info(f"Found {len(silence_periods)} silence periods")
            return silence_periods

        except Exception as e:
            logger.warning(f"Audio intensity analysis failed: {e}")
            return []
        finally:
            if os.path.exists(temp_audio):
                os.remove(temp_audio)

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

    def detect_faces_in_scene(
        self, video_path: str, timestamp: float
    ) -> int:
        """
        Detect faces in a frame at a given timestamp.

        Args:
            video_path: Path to the video file
            timestamp: Time in seconds

        Returns:
            Number of faces detected
        """
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(timestamp * fps))

        ret, frame = cap.read()
        cap.release()

        if not ret:
            return 0

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(30, 30)
        )

        return len(faces)

    def generate_scene_thumbnails(
        self, video_path: str, scenes: List[Dict], output_dir: str
    ) -> List[str]:
        """
        Generate thumbnail images for each scene.

        Args:
            video_path: Path to the video file
            scenes: List of scene dictionaries
            output_dir: Directory to save thumbnails

        Returns:
            List of thumbnail file paths
        """
        os.makedirs(output_dir, exist_ok=True)
        thumbnails = []

        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)

        for i, scene in enumerate(scenes):
            # Capture frame at 1/3 into the scene
            target_time = scene["start"] + (scene["duration"] / 3)
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(target_time * fps))

            ret, frame = cap.read()
            if ret:
                # Resize thumbnail
                thumb = cv2.resize(frame, (320, 180))
                thumb_path = os.path.join(output_dir, f"scene_{i:03d}.jpg")
                cv2.imwrite(thumb_path, thumb)
                thumbnails.append(thumb_path)
            else:
                thumbnails.append(None)

        cap.release()
        return thumbnails

    def enrich_scene_visuals(
        self,
        video_path: str,
        scenes: List[Dict],
        progress_callback=None,
    ) -> List[Dict]:
        """Attach lightweight visual descriptions to selected scenes."""
        if not scenes:
            return scenes

        if progress_callback:
            progress_callback("Analyzing selected scene visuals...", 68)

        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30

        try:
            for i, scene in enumerate(scenes):
                sample_times = self._scene_sample_times(scene)
                frames = []

                for timestamp in sample_times:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, int(timestamp * fps))
                    ret, frame = cap.read()
                    if ret:
                        frames.append(frame)

                self._add_visual_metadata(scene, frames)

                if progress_callback:
                    pct = 68 + int(((i + 1) / len(scenes)) * 2)
                    progress_callback(
                        f"Analyzed scene visuals {i+1}/{len(scenes)}", pct
                    )
        finally:
            cap.release()

        return scenes

    def enrich_scene_visuals_from_thumbnails(
        self, scenes: List[Dict], thumbnails: List[str]
    ) -> List[Dict]:
        """Attach visual descriptions to loaded jobs using saved thumbnails."""
        for scene, thumb_path in zip(scenes or [], thumbnails or []):
            if not thumb_path or not os.path.exists(thumb_path):
                continue
            frame = cv2.imread(thumb_path)
            if frame is not None:
                self._add_visual_metadata(scene, [frame])
        return scenes

    def _scene_sample_times(self, scene: Dict) -> List[float]:
        start = float(scene.get("start", 0) or 0)
        end = float(scene.get("end", start) or start)
        duration = max(end - start, 0.1)
        return [
            start + duration * 0.2,
            start + duration * 0.5,
            start + duration * 0.8,
        ]

    def _add_visual_metadata(self, scene: Dict, frames: List[np.ndarray]) -> None:
        if not frames:
            scene["visual_summary"] = "No representative frame could be analyzed for this scene."
            scene["visual_tags"] = ["visual analysis unavailable"]
            return

        brightness_values = []
        contrast_values = []
        hue_values = []
        face_counts = []
        gray_frames = []

        for frame in frames:
            resized = cv2.resize(frame, (320, 180))
            gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
            hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)

            brightness_values.append(float(np.mean(gray)))
            contrast_values.append(float(np.std(gray)))
            hue_values.append(float(np.mean(hsv[:, :, 0])))
            gray_frames.append(gray)

            faces = self.face_cascade.detectMultiScale(
                gray, scaleFactor=1.1, minNeighbors=5, minSize=(24, 24)
            )
            face_counts.append(len(faces))

        motion_score = 0.0
        if len(gray_frames) > 1:
            diffs = [
                float(np.mean(cv2.absdiff(gray_frames[i - 1], gray_frames[i])))
                for i in range(1, len(gray_frames))
            ]
            motion_score = float(np.mean(diffs))

        brightness = float(np.mean(brightness_values))
        contrast = float(np.mean(contrast_values))
        hue = float(np.mean(hue_values))
        face_count = max(face_counts) if face_counts else int(scene.get("face_count", 0) or 0)

        brightness_label = self._brightness_label(brightness)
        contrast_label = self._contrast_label(contrast)
        color_label = self._hue_label(hue)
        motion_label = self._motion_label(motion_score)

        scene["face_count"] = max(int(scene.get("face_count", 0) or 0), face_count)
        scene["visual_brightness"] = round(brightness, 1)
        scene["visual_contrast"] = round(contrast, 1)
        scene["visual_motion_score"] = round(motion_score, 1)
        scene["visual_dominant_color"] = color_label
        scene["visual_tags"] = [
            brightness_label,
            contrast_label,
            color_label,
            motion_label,
        ]

        face_text = (
            f"{scene['face_count']} face(s) visible"
            if scene["face_count"] > 0
            else "no faces detected"
        )
        scene["visual_summary"] = (
            f"{brightness_label.capitalize()} scene with {contrast_label} contrast, "
            f"a dominant {color_label} color tone, {motion_label}, and {face_text}."
        )

    @staticmethod
    def _brightness_label(value: float) -> str:
        if value < 60:
            return "dark"
        if value < 120:
            return "dim"
        if value < 190:
            return "well-lit"
        return "very bright"

    @staticmethod
    def _contrast_label(value: float) -> str:
        if value < 35:
            return "low"
        if value < 70:
            return "moderate"
        return "high"

    @staticmethod
    def _motion_label(value: float) -> str:
        if value < 8:
            return "little visual movement"
        if value < 25:
            return "moderate visual movement"
        return "strong visual movement"

    @staticmethod
    def _hue_label(value: float) -> str:
        if value < 10 or value >= 170:
            return "red"
        if value < 25:
            return "orange"
        if value < 40:
            return "yellow"
        if value < 85:
            return "green"
        if value < 125:
            return "blue"
        if value < 150:
            return "purple"
        return "pink"

    def score_scenes(
        self,
        scenes: List[Dict],
        transcript_segments: List[Dict],
        silence_periods: List[Dict],
        video_path: str,
        progress_callback=None,
    ) -> List[Dict]:
        """
        Score and rank scenes based on multiple criteria.

        Scoring factors:
        - Dialogue density (more speech = more important)
        - Audio activity (non-silent = more important)
        - Face presence (faces = more important)
        - Scene change intensity
        - Duration (moderate length preferred)

        Args:
            scenes: Raw detected scenes
            transcript_segments: Whisper transcript segments
            silence_periods: Silence analysis results
            video_path: Path to the video file
            progress_callback: Optional progress callback

        Returns:
            Sorted list of scored scenes
        """
        if progress_callback:
            progress_callback("Scoring and ranking scenes...", 60)

        logger.info(f"Scoring {len(scenes)} scenes...")

        for i, scene in enumerate(scenes):
            score = 0.0
            start = scene["start"]
            end = scene["end"]
            duration = scene["duration"]

            # 1. Dialogue Density Score (0-40 points)
            words_in_scene = 0
            for seg in transcript_segments:
                if seg["start"] < end and seg["end"] > start:
                    overlap_start = max(seg["start"], start)
                    overlap_end = min(seg["end"], end)
                    overlap_ratio = (overlap_end - overlap_start) / (
                        seg["end"] - seg["start"]
                    )
                    words_in_scene += len(seg["text"].split()) * overlap_ratio

            dialogue_density = words_in_scene / max(duration, 1)
            scene["dialogue_density"] = round(dialogue_density, 2)
            score += min(dialogue_density * 10, 40)

            # 2. Audio Activity Score (0-20 points)
            active_time = duration
            for silence in silence_periods:
                overlap_start = max(silence["start"], start)
                overlap_end = min(silence["end"], end)
                if overlap_start < overlap_end:
                    active_time -= overlap_end - overlap_start

            audio_ratio = active_time / max(duration, 1)
            scene["audio_activity"] = round(audio_ratio, 2)
            score += audio_ratio * 20

            # 3. Scene Change Score (0-15 points)
            change_score = min(scene.get("change_score", 0) / 50, 1.0)
            score += change_score * 15

            # 4. Face Detection Score (0-15 points)
            try:
                mid_time = start + duration / 2
                face_count = self.detect_faces_in_scene(video_path, mid_time)
                scene["face_count"] = face_count
                score += min(face_count * 5, 15)
            except Exception:
                scene["face_count"] = 0

            # 5. Duration Preference (0-10 points)
            # Prefer scenes between 5-30 seconds
            if 5 <= duration <= 30:
                score += 10
            elif 3 <= duration <= 60:
                score += 5
            else:
                score += 2

            scene["importance_score"] = round(score, 2)

            if progress_callback and i % 5 == 0:
                pct = 60 + int((i / len(scenes)) * 10)
                progress_callback(f"Scoring scene {i+1}/{len(scenes)}", pct)

        # Sort by importance score (descending)
        scenes.sort(key=lambda x: x["importance_score"], reverse=True)

        # Select top scenes
        selected = scenes[: self.max_scenes]

        # Re-sort by time for chronological order
        selected.sort(key=lambda x: x["start"])

        logger.info(
            f"Selected {len(selected)} important scenes from {len(scenes)} total"
        )

        return selected

    def detect_and_score(
        self,
        video_path: str,
        transcript_segments: List[Dict],
        progress_callback=None,
    ) -> List[Dict]:
        """
        Full pipeline: detect scenes, analyze audio, score and select.

        Args:
            video_path: Path to the video file
            transcript_segments: Whisper transcript segments
            progress_callback: Optional progress callback

        Returns:
            List of important scenes with scores
        """
        # Detect scene changes
        scenes = self.detect_scenes(video_path, progress_callback)

        # Analyze audio intensity
        silence_periods = self.analyze_audio_intensity(
            video_path, progress_callback
        )

        # Score and rank scenes
        important_scenes = self.score_scenes(
            scenes, transcript_segments, silence_periods,
            video_path, progress_callback
        )

        return important_scenes
