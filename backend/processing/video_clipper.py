"""
Video clipping module using FFmpeg.
Creates summarized videos by combining important scenes.
"""

import os
import logging
import subprocess
import tempfile
from typing import List, Dict

logger = logging.getLogger(__name__)


class VideoClipper:
    """Creates summarized videos from important scenes."""

    def __init__(self):
        """Initialize the video clipper."""
        self._verify_ffmpeg()

    def _verify_ffmpeg(self):
        """Verify FFmpeg is available."""
        try:
            result = subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                version = result.stdout.split("\n")[0]
                logger.info(f"FFmpeg available: {version}")
            else:
                logger.warning("FFmpeg returned non-zero exit code")
        except FileNotFoundError:
            raise RuntimeError(
                "FFmpeg not found. Please install FFmpeg and add it to PATH.\n"
                "Download: https://ffmpeg.org/download.html"
            )

    def extract_clip(
        self,
        video_path: str,
        start: float,
        end: float,
        output_path: str,
        fade: bool = True,
    ) -> str:
        """
        Extract a clip from a video.

        Args:
            video_path: Source video path
            start: Start time in seconds
            end: End time in seconds
            output_path: Output clip path
            fade: Apply fade in/out transitions

        Returns:
            Path to the extracted clip
        """
        duration = end - start

        has_audio = self._get_video_info(video_path).get("has_audio", True)

        cmd = [
            "ffmpeg", "-y",
            "-ss", str(start),
            "-i", video_path,
            "-t", str(duration),
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
        ]

        if has_audio:
            cmd.extend(["-c:a", "aac"])
        else:
            cmd.append("-an")

        if fade and has_audio:
            fade_duration = min(0.5, duration / 4)
            vfilter = (
                f"fade=t=in:st=0:d={fade_duration},"
                f"fade=t=out:st={duration - fade_duration}:d={fade_duration}"
            )
            afilter = (
                f"afade=t=in:st=0:d={fade_duration},"
                f"afade=t=out:st={duration - fade_duration}:d={fade_duration}"
            )
            cmd.extend(["-vf", vfilter, "-af", afilter])
        elif fade:
            fade_duration = min(0.5, duration / 4)
            vfilter = (
                f"fade=t=in:st=0:d={fade_duration},"
                f"fade=t=out:st={duration - fade_duration}:d={fade_duration}"
            )
            cmd.extend(["-vf", vfilter])

        cmd.append(output_path)

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=120
            )
            if result.returncode != 0:
                logger.error(f"FFmpeg clip error: {result.stderr}")
                raise RuntimeError(f"Clip extraction failed: {result.stderr}")
        except subprocess.TimeoutExpired:
            raise RuntimeError("Clip extraction timed out")

        logger.info(f"Clip extracted: {start:.1f}s - {end:.1f}s -> {output_path}")
        return output_path

    def create_summary_video(
        self,
        video_path: str,
        scenes: List[Dict],
        output_path: str,
        progress_callback=None,
    ) -> str:
        """
        Create a summarized video from important scenes.

        Uses FFmpeg's concat demuxer for efficient concatenation.

        Args:
            video_path: Source video path
            scenes: List of important scenes with start/end times
            output_path: Output video path
            progress_callback: Optional progress callback

        Returns:
            Path to the summarized video
        """
        if not scenes:
            raise ValueError("No scenes provided for video creation")

        if progress_callback:
            progress_callback("Creating summarized video...", 85)

        logger.info(f"Creating summary video from {len(scenes)} scenes")

        # Get video properties for consistent output
        video_info = self._get_video_info(video_path)
        width = video_info.get("width", 1280)
        height = video_info.get("height", 720)
        has_audio = video_info.get("has_audio", True)

        # Ensure even dimensions
        width = width if width % 2 == 0 else width + 1
        height = height if height % 2 == 0 else height + 1

        temp_dir = tempfile.mkdtemp()
        clip_paths = []

        try:
            # Extract individual clips
            for i, scene in enumerate(scenes):
                if progress_callback:
                    pct = 85 + int((i / len(scenes)) * 10)
                    progress_callback(
                        f"Extracting clip {i+1}/{len(scenes)}...", pct
                    )

                clip_path = os.path.join(temp_dir, f"clip_{i:03d}.mp4")

                # Use complex filter to normalize all clips
                cmd = [
                    "ffmpeg", "-y",
                    "-ss", str(scene["start"]),
                    "-i", video_path,
                    "-t", str(scene["end"] - scene["start"]),
                    "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                           f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2",
                    "-c:v", "libx264",
                    "-preset", "fast",
                    "-crf", "23",
                    "-r", str(video_info.get("fps", 30)),
                ]

                if has_audio:
                    cmd.extend(["-c:a", "aac", "-ar", "44100", "-ac", "2"])
                else:
                    cmd.append("-an")

                cmd.append(clip_path)

                result = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=120
                )
                if result.returncode == 0:
                    clip_paths.append(clip_path)
                else:
                    logger.warning(
                        f"Failed to extract clip {i}: {result.stderr[:200]}"
                    )

            if not clip_paths:
                raise RuntimeError("No clips were successfully extracted")

            # Create concat file
            concat_path = os.path.join(temp_dir, "concat.txt")
            with open(concat_path, "w") as f:
                for path in clip_paths:
                    # Escape single quotes and backslashes for FFmpeg
                    escaped = path.replace("\\", "/").replace("'", "'\\''")
                    f.write(f"file '{escaped}'\n")

            # Concatenate clips
            if progress_callback:
                progress_callback("Concatenating clips...", 93)

            cmd = [
                "ffmpeg", "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", concat_path,
                "-c:v", "libx264",
            ]

            if has_audio:
                cmd.extend(["-c:a", "aac"])
            else:
                cmd.append("-an")

            cmd.extend([
                "-preset", "fast",
                "-crf", "23",
                "-movflags", "+faststart",
                output_path,
            ])

            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=300
            )
            if result.returncode != 0:
                logger.error(f"Concat error: {result.stderr}")
                raise RuntimeError(f"Video concatenation failed: {result.stderr}")

            if progress_callback:
                progress_callback("Summary video created!", 95)

            # Get output file size
            file_size = os.path.getsize(output_path) / (1024 * 1024)
            logger.info(
                f"Summary video created: {output_path} ({file_size:.1f} MB)"
            )

            return output_path

        finally:
            # Clean up temp clips
            import shutil
            try:
                shutil.rmtree(temp_dir)
            except OSError:
                pass

    def _get_video_info(self, video_path: str) -> Dict:
        """
        Get video metadata using FFprobe.

        Args:
            video_path: Path to the video file

        Returns:
            Dictionary with video properties
        """
        cmd = [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_streams",
            "-show_format",
            video_path
        ]

        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=30
            )
            if result.returncode == 0:
                data = __import__("json").loads(result.stdout)

                info = {
                    "duration": float(
                        data.get("format", {}).get("duration", 0)
                    ),
                    "size": int(
                        data.get("format", {}).get("size", 0)
                    ),
                    "has_audio": False,
                }

                for stream in data.get("streams", []):
                    if stream.get("codec_type") == "audio":
                        info["has_audio"] = True
                    if stream.get("codec_type") == "video":
                        info["width"] = int(stream.get("width", 1280))
                        info["height"] = int(stream.get("height", 720))
                        # Parse fps from r_frame_rate
                        fps_str = stream.get("r_frame_rate", "30/1")
                        try:
                            num, den = fps_str.split("/")
                            info["fps"] = round(int(num) / int(den), 2)
                        except (ValueError, ZeroDivisionError):
                            info["fps"] = 30
                        info["codec"] = stream.get("codec_name", "unknown")
                        # Continue to capture audio presence too

                return info
        except Exception as e:
            logger.warning(f"FFprobe failed: {e}")

        return {
            "width": 1280,
            "height": 720,
            "fps": 30,
            "duration": 0,
            "has_audio": False,
        }
