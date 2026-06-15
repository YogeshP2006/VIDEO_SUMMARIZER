"""
AI Summarization module.
Supports multiple AI providers:
- OpenAI (GPT-4o)
- Google Gemini
- Anthropic Claude

Generates:
- Overall video summary with structured sections
- Scene-wise summaries with context awareness
- Key takeaways and topic extraction
- Chunked processing for long transcripts
"""

import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class Summarizer:
    """AI-powered text summarization with enhanced accuracy."""

    # Max characters per chunk for API calls
    CHUNK_SIZE = 10000
    # Overlap between chunks to preserve context
    CHUNK_OVERLAP = 500

    def __init__(self, provider: str = "openai", api_key: str = ""):
        """
        Initialize the summarizer with the chosen AI provider.

        Args:
            provider: AI provider (openai, gemini, claude)
            api_key: API key for the chosen provider
        """
        self.provider = provider.lower()
        self.api_key = api_key
        self.client = None
        logger.info(f"Summarizer initialized with provider: {self.provider}")

    def _init_client(self):
        """Initialize the AI client based on provider."""
        if self.client is not None:
            return

        if self.provider == "openai":
            try:
                from openai import OpenAI
                self.client = OpenAI(api_key=self.api_key)
            except ImportError:
                raise RuntimeError("openai package required: pip install openai")

        elif self.provider == "gemini":
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self.client = genai.GenerativeModel("gemini-pro")
            except ImportError:
                raise RuntimeError(
                    "google-generativeai package required: pip install google-generativeai"
                )

        elif self.provider == "claude":
            try:
                import anthropic
                self.client = anthropic.Anthropic(api_key=self.api_key)
            except ImportError:
                raise RuntimeError("anthropic package required: pip install anthropic")

        else:
            raise ValueError(f"Unsupported AI provider: {self.provider}")

    def _has_valid_api_key(self) -> bool:
        """Check if the API key is a real key, not a placeholder."""
        if not self.api_key:
            return False
        placeholders = [
            "your_", "api_key_here", "enter_your", "replace_with",
            "sk-xxxx", "placeholder", "dummy", "test_key",
        ]
        key_lower = self.api_key.lower().strip()
        return not any(p in key_lower for p in placeholders) and len(key_lower) > 10

    def _call_ai(
        self, prompt: str, system_message: str = "", max_tokens: int = 4000,
        fallback_text: str = ""
    ) -> str:
        """
        Call the AI provider with a prompt.

        Args:
            prompt: User prompt
            system_message: System instruction
            max_tokens: Maximum tokens for response
            fallback_text: Raw transcript text to use for fallback summary
                          (prevents prompt instructions from leaking into output)

        Returns:
            AI response text
        """
        # Check for valid API key before making the call
        if not self._has_valid_api_key():
            logger.warning(
                f"No valid API key for {self.provider}. "
                "Using local fallback summarization. "
                "Set a real API key in .env for AI-powered summaries."
            )
            return self._fallback_summary(fallback_text or prompt)

        self._init_client()

        try:
            if self.provider == "openai":
                messages = []
                if system_message:
                    messages.append({"role": "system", "content": system_message})
                messages.append({"role": "user", "content": prompt})

                response = self.client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=0.2,  # Lower temperature for more factual output
                    top_p=0.9,
                )
                result = response.choices[0].message.content.strip()
                if self._looks_like_prompt_leak(result):
                    logger.warning("AI response looked like prompt text; using fallback summary")
                    return self._fallback_summary(fallback_text)
                return result

            elif self.provider == "gemini":
                full_prompt = (
                    f"{system_message}\n\n{prompt}" if system_message else prompt
                )
                response = self.client.generate_content(full_prompt)
                result = response.text.strip()
                if self._looks_like_prompt_leak(result):
                    logger.warning("AI response looked like prompt text; using fallback summary")
                    return self._fallback_summary(fallback_text)
                return result

            elif self.provider == "claude":
                response = self.client.messages.create(
                    model="claude-sonnet-4-20250514",
                    max_tokens=max_tokens,
                    system=system_message
                    or "You are a helpful video analysis assistant.",
                    messages=[{"role": "user", "content": prompt}],
                )
                result = response.content[0].text.strip()
                if self._looks_like_prompt_leak(result):
                    logger.warning("AI response looked like prompt text; using fallback summary")
                    return self._fallback_summary(fallback_text)
                return result

        except Exception as e:
            logger.error(f"AI call failed: {e}")
            return self._fallback_summary(fallback_text or prompt)

    def _looks_like_prompt_leak(self, text: str) -> bool:
        """Detect instruction text accidentally returned as a summary."""
        if not text:
            return False

        lowered = text.lower()
        prompt_markers = [
            "you are given the transcript of a video",
            "provide a structured summary with these sections",
            "write a clear 3-4 sentence summary",
            "base your summary only on what is actually said",
            "transcript:",
        ]
        return sum(1 for marker in prompt_markers if marker in lowered) >= 2

    def _extract_transcript_from_prompt(self, text: str) -> str:
        """Recover transcript text if prompt instructions were passed by mistake."""
        if not text:
            return ""

        lowered = text.lower()
        marker = "transcript:"
        start = lowered.find(marker)
        if start < 0:
            return text.strip()

        transcript = text[start + len(marker):]
        stop_markers = [
            "\nprovide a structured summary",
            "\n## overview",
            "\nimportant:",
        ]
        transcript_lower = transcript.lower()
        stop_positions = [
            transcript_lower.find(marker)
            for marker in stop_markers
            if transcript_lower.find(marker) >= 0
        ]
        if stop_positions:
            transcript = transcript[:min(stop_positions)]

        return transcript.strip()

    def _fallback_summary(self, text: str) -> str:
        """
        Generate a structured extractive summary when AI API is unavailable.
        Produces a proper overview from the transcript text only.

        Args:
            text: Raw transcript text (NOT the prompt)

        Returns:
            Structured local summary
        """
        logger.warning("Using fallback extractive summarization (no AI API key)")
        text = self._extract_transcript_from_prompt(text)

        if not text or not text.strip():
            return (
                "## Overview\n"
                "No spoken content was detected in this video, so a transcript-based summary cannot be generated.\n\n"
                "## Key Points\n"
                "- No dialogue or narration was found in the transcript.\n"
                "- The summary video may match the uploaded clip if the whole video is selected as visually important.\n\n"
                "## Key Takeaways\n"
                "- Upload a video with audible speech or narration for a text summary."
            )

        # Clean the text — remove timestamp markers like [00:00]
        import re
        clean_text = re.sub(r'\[\d{1,2}:\d{2}(:\d{2})?\]\s*', '', text).strip()

        # Split into sentences
        raw_sentences = re.split(r'(?<=[.!?])\s+', clean_text)
        sentences = [s.strip() for s in raw_sentences if len(s.strip()) > 10]

        if not sentences:
            sentences = [clean_text]

        # Build a concise overview from the first 1-2 sentences
        overview_text = " ".join(sentences[:2])

        # Extract key phrases by finding sentences with important signal words
        key_sentences = []
        signal_words = [
            "important", "key", "main", "essential", "because", "therefore",
            "however", "must", "need", "should", "learn", "understand",
            "remember", "note", "significant", "critical", "first", "second",
        ]
        for sent in sentences:
            sent_lower = sent.lower()
            score = sum(1 for w in signal_words if w in sent_lower)
            score += len(sent.split()) / 10  # Longer sentences often carry more info
            key_sentences.append((score, sent))

        key_sentences.sort(reverse=True)

        # Build structured summary
        parts = []
        parts.append("## Overview")
        parts.append(f"This video discusses: {overview_text}")
        parts.append("")

        # Key Points — top unique sentences by importance score (up to 3)
        parts.append("## Key Points")
        used_in_points = set()
        point_count = 0
        for _, sent in key_sentences:
            normalized = sent.lower().strip()
            if normalized not in used_in_points and point_count < 3:
                used_in_points.add(normalized)
                if not sent.endswith(('.', '!', '?')):
                    sent = sent + '.'
                parts.append(f"- {sent}")
                point_count += 1

        if point_count == 0:
            s = sentences[0]
            if not s.endswith(('.', '!', '?')):
                s = s + '.'
            parts.append(f"- {s}")

        parts.append("")

        # Key Takeaways — sentences NOT already listed in Key Points.
        # If all sentences are exhausted (short video), distill the single
        # most impactful statement as the central message instead of repeating.
        parts.append("## Key Takeaways")
        takeaway_sentences = [
            sent for _, sent in key_sentences
            if sent.lower().strip() not in used_in_points
        ]

        if takeaway_sentences:
            for sent in takeaway_sentences[:2]:
                if not sent.endswith(('.', '!', '?')):
                    sent = sent + '.'
                parts.append(f"- {sent}")
        else:
            # No new sentences — surface the single core message
            core = key_sentences[0][1] if key_sentences else sentences[0]
            if not core.endswith(('.', '!', '?')):
                core = core + '.'
            parts.append(f"- {core}")
            
        return "\n".join(parts)

    def summarize_visual_only(self, duration: float, scenes: List[Dict]) -> str:
        """
        Summarize a video when no spoken transcript is available.

        This uses only measurable visual-scene metadata, so it avoids pretending
        to know semantic details that were never transcribed or captioned.
        """
        duration_str = self._format_duration(duration)
        scene_count = len(scenes or [])

        if not scenes:
            return (
                "## Overview\n"
                f"This is a {duration_str} video with no detected spoken transcript. "
                "No key visual scenes were selected, so only limited metadata is available.\n\n"
                "## Key Points\n"
                "- No dialogue or narration was detected.\n"
                "- No important visual scene range was selected for summarization.\n\n"
                "## Key Takeaways\n"
                "- Use a video with audible speech for a transcript-based summary."
            )

        sorted_scenes = sorted(
            scenes,
            key=lambda scene: scene.get("importance_score", 0),
            reverse=True,
        )
        top_scene = sorted_scenes[0]
        start = self._format_timestamp(float(top_scene.get("start", 0)))
        end = self._format_timestamp(float(top_scene.get("end", duration or 0)))
        top_score = float(top_scene.get("importance_score", 0))
        face_total = sum(int(scene.get("face_count", 0) or 0) for scene in scenes)
        visual_summaries = [
            scene.get("visual_summary", "").strip()
            for scene in scenes
            if scene.get("visual_summary")
        ]
        dominant_colors = [
            scene.get("visual_dominant_color")
            for scene in scenes
            if scene.get("visual_dominant_color")
        ]
        scene_word = "scene" if scene_count == 1 else "scenes"

        if scene_count == 1:
            selection_text = (
                "The selected summary scene covers nearly the whole video, "
                "so the summary video may look the same as the upload."
            )
        else:
            selection_text = (
                f"The summary video is built from {scene_count} selected visual scenes."
            )

        parts = [
            "## Overview",
            (
                f"This is a {duration_str} visual-only video summary. "
                "No spoken dialogue or narration was detected, so the text summary is based on scene detection metadata instead of a transcript. "
                f"The system selected {scene_count} important {scene_word} for the summary video."
            ),
            "",
            "## Key Points",
            "- No spoken transcript was available for language-based summarization.",
            f"- Highest-ranked visual scene: {start} - {end} with an importance score of {top_score:.0f}.",
            f"- {selection_text}",
        ]

        if visual_summaries:
            parts.append(f"- Visual description: {visual_summaries[0]}")
        if dominant_colors:
            color_list = ", ".join(sorted(set(dominant_colors))[:3])
            parts.append(f"- Dominant color tone(s) detected: {color_list}.")

        if face_total > 0:
            parts.append(f"- Face detection found {face_total} face instance(s) across selected scenes.")
        else:
            parts.append("- No faces were detected in the selected scene metadata.")

        parts.extend([
            "",
            "## Key Takeaways",
            "- The summary video was generated from visual scene selection, not from spoken content.",
            "- Add clear audio or narration if you want a detailed transcript-based summary.",
        ])

        return "\n".join(parts)

    def summarize_visual_scene(self, scene: Dict, scene_number: int) -> str:
        """Create a scene summary from visual metadata only."""
        start = self._format_timestamp(float(scene.get("start", 0) or 0))
        end = self._format_timestamp(float(scene.get("end", 0) or 0))
        visual = scene.get("visual_summary")
        if visual:
            return f"Scene {scene_number} [{start} - {end}]: {visual}"
        duration = float(scene.get("duration", 0) or 0)
        return (
            f"Scene {scene_number} [{start} - {end}]: "
            f"Visual-only scene ({duration:.0f}s); no spoken dialogue was detected."
        )

    def _fallback_scene_summary(self, text: str) -> str:
        """Provide a concise fallback summary for a single scene."""
        if not text or not text.strip():
            return "No spoken dialogue in this scene."

        # Split into sentences and keep the top 1-2 for brevity
        import re
        raw_sentences = re.split(r'(?<=[.!?])\s+', text.strip())
        sentences = [s.strip() for s in raw_sentences if len(s.strip()) > 10]
        if not sentences:
            return text.strip()
        if len(sentences) == 1:
            return sentences[0]
        return f"{sentences[0]} {sentences[1]}"

    def _chunk_transcript(self, transcript: str) -> List[str]:
        """
        Split a long transcript into overlapping chunks for processing.

        Args:
            transcript: Full transcript text

        Returns:
            List of text chunks with overlap for context preservation
        """
        if len(transcript) <= self.CHUNK_SIZE:
            return [transcript]

        chunks = []
        start = 0
        while start < len(transcript):
            end = start + self.CHUNK_SIZE

            # Try to break at a sentence boundary
            if end < len(transcript):
                # Look for sentence-ending punctuation near the boundary
                for boundary_char in [".", "!", "?", "\n"]:
                    boundary = transcript.rfind(boundary_char, start + self.CHUNK_SIZE - 500, end)
                    if boundary > start:
                        end = boundary + 1
                        break

            chunks.append(transcript[start:end].strip())
            start = end - self.CHUNK_OVERLAP  # Overlap for context

        logger.info(f"Transcript split into {len(chunks)} chunks")
        return chunks

    def _format_timestamped_transcript(
        self, segments: List[Dict], max_chars: int = 30000
    ) -> str:
        """
        Format transcript segments with timestamps for better AI context.

        Args:
            segments: Transcript segments with start/end times
            max_chars: Maximum character limit

        Returns:
            Formatted transcript with timestamps
        """
        lines = []
        total_chars = 0

        for seg in segments:
            timestamp = self._format_timestamp(seg["start"])
            text = seg.get("text", "").strip()
            if not text:
                continue

            line = f"[{timestamp}] {text}"
            total_chars += len(line) + 1

            if total_chars > max_chars:
                lines.append("[... transcript continues ...]")
                break

            lines.append(line)

        return "\n".join(lines)

    def summarize_full_video(
        self, transcript: str, duration: float, progress_callback=None,
        segments: List[Dict] = None
    ) -> str:
        """
        Generate an overall summary of the entire video.
        Uses chunked summarization for long transcripts.

        Args:
            transcript: Full video transcript
            duration: Video duration in seconds
            progress_callback: Optional progress callback
            segments: Optional transcript segments with timestamps

        Returns:
            Overall video summary
        """
        if progress_callback:
            progress_callback("Generating overall video summary...", 70)

        duration_str = self._format_duration(duration)

        system_msg = (
            "You are a professional video content analyst with expertise in "
            "extracting key information from transcripts. You produce accurate, "
            "well-structured summaries that faithfully represent the original "
            "content. NEVER invent or hallucinate information not present in "
            "the transcript. If something is unclear, say so rather than "
            "making assumptions."
        )

        # Use timestamped format if segments available
        if segments:
            formatted_transcript = self._format_timestamped_transcript(
                segments, max_chars=28000
            )
        else:
            formatted_transcript = transcript[:28000]
            if len(transcript) > 28000:
                formatted_transcript += "\n[... transcript truncated ...]"

        # For very long transcripts, use chunked summarization
        if len(transcript) > 30000:
            summary = self._chunked_summarize(
                transcript, duration_str, system_msg, progress_callback
            )
        else:
            prompt = f"""You are given the transcript of a video. Analyze it carefully 
and provide an accurate, comprehensive summary.

VIDEO DURATION: {duration_str}

TRANSCRIPT:
{formatted_transcript}

Provide a structured summary with these sections:

## Overview
Write a clear 3-4 sentence summary of what the video is about. Include the main 
topic, the speaker's purpose/intent, and the target audience if apparent.

## Key Points
List the 4-6 most important points discussed in the video. Each point should be 
a clear, complete sentence. Only include points actually discussed in the transcript.

## Key Takeaways
List 2-4 actionable takeaways or main conclusions from the video.

## Topics Covered
List the main topics/themes covered as bullet points.

IMPORTANT: Base your summary ONLY on what is actually said in the transcript. 
Do not add information or make assumptions beyond what is explicitly stated."""

            summary = self._call_ai(
                prompt, system_msg, max_tokens=4000,
                fallback_text=transcript,
            )

        if not summary or not summary.strip():
            summary = self._fallback_summary(transcript)

        logger.info("Overall video summary generated")
        return summary

    def _chunked_summarize(
        self,
        transcript: str,
        duration_str: str,
        system_msg: str,
        progress_callback=None,
    ) -> str:
        """
        Summarize a long transcript by chunking, summarizing parts, then merging.

        Args:
            transcript: Full transcript
            duration_str: Formatted duration string
            system_msg: System message for AI
            progress_callback: Optional callback

        Returns:
            Merged summary
        """
        chunks = self._chunk_transcript(transcript)
        chunk_summaries = []

        for i, chunk in enumerate(chunks):
            if progress_callback:
                pct = 70 + int((i / len(chunks)) * 5)
                progress_callback(
                    f"Summarizing transcript chunk {i+1}/{len(chunks)}...", pct
                )

            chunk_prompt = f"""Summarize this section of a video transcript concisely. 
Extract the key points, facts, and arguments presented.

This is chunk {i+1} of {len(chunks)} from the full transcript.

TRANSCRIPT SECTION:
{chunk}

Provide a concise but thorough summary of the key content in this section. 
Include specific details, names, numbers, and facts mentioned."""

            chunk_summary = self._call_ai(
                chunk_prompt, system_msg, max_tokens=1500,
                fallback_text=chunk,
            )
            chunk_summaries.append(f"[Part {i+1}] {chunk_summary}")

        # Merge chunk summaries into final summary
        merged_input = "\n\n".join(chunk_summaries)

        merge_prompt = f"""Below are summaries of different sections of a video transcript.
Combine them into one cohesive, well-structured summary.

VIDEO DURATION: {duration_str}

SECTION SUMMARIES:
{merged_input}

Create a unified summary with these sections:

## Overview
Write a clear 3-4 sentence summary of the entire video.

## Key Points
List the 4-6 most important points from across all sections.

## Key Takeaways
List 2-4 main takeaways or conclusions.

## Topics Covered
List the main topics/themes as bullet points.

IMPORTANT: Deduplicate information and present a coherent narrative. 
Do not repeat the same points. Synthesize information across sections."""

        return self._call_ai(
            merge_prompt, system_msg, max_tokens=4000,
            fallback_text=merged_input,
        )

    def summarize_scene(
        self,
        scene_transcript: str,
        scene_number: int,
        start_time: float,
        end_time: float,
        context: str = "",
    ) -> str:
        """
        Generate a summary for a specific scene.

        Args:
            scene_transcript: Transcript text for the scene
            scene_number: Scene number
            start_time: Scene start time in seconds
            end_time: Scene end time in seconds
            context: Optional context about the overall video

        Returns:
            Scene summary
        """
        start_str = self._format_timestamp(start_time)
        end_str = self._format_timestamp(end_time)
        duration = end_time - start_time

        if not scene_transcript.strip():
            return (
                f"Scene {scene_number} [{start_str} - {end_str}]: "
                f"Non-verbal/visual scene ({duration:.0f}s)"
            )

        system_msg = (
            "You are a video content analyst. Summarize the given scene "
            "accurately in 2-4 concise sentences. Focus on the actual "
            "content: key information, actions, arguments, or dialogue. "
            "Do NOT make up details not present in the transcript."
        )

        prompt = f"""Summarize this scene from a video accurately:

Scene {scene_number} | Timestamp: {start_str} - {end_str} | Duration: {duration:.1f}s

SCENE TRANSCRIPT:
\"\"\"{scene_transcript}\"\"\"

{f"OVERALL VIDEO CONTEXT: {context}" if context else ""}

Write a concise 2-4 sentence summary of what is discussed/happening in this scene.
Include specific details, names, or key terms mentioned. Only describe what is 
actually said in the transcript."""

        if not self._has_valid_api_key():
            return self._fallback_scene_summary(scene_transcript)

        result = self._call_ai(
            prompt, system_msg, max_tokens=500,
            fallback_text=scene_transcript,
        )

        if not result or not result.strip():
            return self._fallback_scene_summary(scene_transcript)

        return result

    def summarize_all_scenes(
        self,
        scenes: List[Dict],
        transcript_segments: List[Dict],
        video_context: str = "",
        progress_callback=None,
    ) -> List[Dict]:
        """
        Generate summaries for all important scenes using batch processing.

        Args:
            scenes: List of important scenes
            transcript_segments: Full transcript segments
            video_context: Overall video context
            progress_callback: Optional progress callback

        Returns:
            Scenes with added summaries
        """
        if progress_callback:
            progress_callback("Generating scene summaries...", 75)

        total = len(scenes)

        # Try batch summarization for efficiency (groups of 3-4 scenes)
        batch_size = 3
        for batch_start in range(0, total, batch_size):
            batch_end = min(batch_start + batch_size, total)
            batch_scenes = scenes[batch_start:batch_end]

            # Prepare batch data
            batch_texts = []
            for i, scene in enumerate(batch_scenes):
                idx = batch_start + i
                scene_text = self._get_scene_transcript(
                    transcript_segments, scene["start"], scene["end"]
                )
                scene["transcript"] = scene_text
                batch_texts.append((idx, scene_text, scene))

            # Try batch summarization
            if len(batch_texts) > 1:
                batch_result = self._batch_summarize_scenes(
                    batch_texts, video_context
                )
                if batch_result:
                    for idx, summary in batch_result:
                        scenes[idx]["summary"] = summary or self._fallback_scene_summary(
                            scenes[idx].get("transcript", "")
                        )
                    if progress_callback:
                        pct = 75 + int((batch_end / total) * 10)
                        progress_callback(
                            f"Summarized scenes {batch_start+1}-{batch_end}/{total}...",
                            pct,
                        )
                    continue

            # Fallback: summarize individually
            for i, (idx, scene_text, scene) in enumerate(batch_texts):
                scene["summary"] = self.summarize_scene(
                    scene_text,
                    idx + 1,
                    scene["start"],
                    scene["end"],
                    video_context,
                )
                if progress_callback:
                    pct = 75 + int(((batch_start + i + 1) / total) * 10)
                    progress_callback(
                        f"Summarizing scene {batch_start+i+1}/{total}...", pct
                    )
                logger.info(f"Scene {batch_start+i+1}/{total} summarized")

        return scenes

    def _batch_summarize_scenes(
        self,
        batch: List[tuple],
        video_context: str = "",
    ) -> Optional[List[tuple]]:
        """
        Summarize multiple scenes in a single API call for efficiency and context.

        Args:
            batch: List of (index, transcript_text, scene_dict) tuples
            video_context: Overall video context

        Returns:
            List of (index, summary) tuples, or None if batch fails
        """
        try:
            system_msg = (
                "You are a video content analyst. You will summarize multiple "
                "scenes from a video. Each summary should be 2-4 accurate, "
                "concise sentences based ONLY on the transcript provided."
            )

            scenes_text = []
            for idx, text, scene in batch:
                start_str = self._format_timestamp(scene["start"])
                end_str = self._format_timestamp(scene["end"])
                if text.strip():
                    scenes_text.append(
                        f"=== SCENE {idx+1} [{start_str} - {end_str}] ===\n{text}"
                    )
                else:
                    scenes_text.append(
                        f"=== SCENE {idx+1} [{start_str} - {end_str}] ===\n[No dialogue]"
                    )

            prompt = f"""Summarize each of the following scenes from a video.
{f"VIDEO CONTEXT: {video_context}" if video_context else ""}

{chr(10).join(scenes_text)}

For each scene, provide a summary in this exact format:
SCENE <number>: <2-4 sentence summary>

Only include information actually present in each scene's transcript."""

            batch_transcript = "\n".join(
                text for _, text, _ in batch if text.strip()
            )
            result = self._call_ai(
                prompt, system_msg, max_tokens=2000,
                fallback_text=batch_transcript,
            )

            # Parse batch results
            summaries = []
            for idx, text, scene in batch:
                # Find the summary for this scene number
                marker = f"SCENE {idx+1}:"
                pos = result.find(marker)
                if pos >= 0:
                    start = pos + len(marker)
                    # Find the next scene marker or end
                    next_pos = result.find("\nSCENE ", start)
                    summary = result[start:next_pos].strip() if next_pos > 0 else result[start:].strip()
                    summaries.append((idx, summary))
                else:
                    # Couldn't parse - will fall back to individual
                    return None

            return summaries

        except Exception as e:
            logger.warning(f"Batch scene summarization failed: {e}")
            return None

    def _get_scene_transcript(
        self, segments: List[Dict], start: float, end: float
    ) -> str:
        """Get transcript text for a time range."""
        texts = []
        for seg in segments:
            if seg["start"] < end and seg["end"] > start:
                texts.append(seg["text"])
        return " ".join(texts)

    @staticmethod
    def _format_timestamp(seconds: float) -> str:
        """Format seconds to HH:MM:SS."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        return f"{minutes:02d}:{secs:02d}"

    @staticmethod
    def _format_duration(seconds: float) -> str:
        """Format duration to human-readable string."""
        if seconds < 60:
            return f"{seconds:.0f} seconds"
        elif seconds < 3600:
            mins = seconds / 60
            return f"{mins:.1f} minutes"
        else:
            hours = seconds / 3600
            return f"{hours:.1f} hours"

    def generate_summary_report(
        self,
        overall_summary: str,
        scenes: List[Dict],
        transcript: str,
        video_info: Dict,
    ) -> str:
        """
        Generate a complete text report.

        Args:
            overall_summary: Overall video summary
            scenes: Scenes with summaries
            transcript: Full transcript
            video_info: Video metadata

        Returns:
            Formatted text report
        """
        def _safe_text(value, fallback: str) -> str:
            if value is None:
                return fallback
            if isinstance(value, str):
                return value
            return str(value)

        def _safe_float(value, fallback: float = 0.0) -> float:
            try:
                if value is None:
                    return fallback
                return float(value)
            except (TypeError, ValueError):
                return fallback

        report = []
        report.append("=" * 70)
        report.append("VIDEO SUMMARY REPORT")
        report.append("=" * 70)
        report.append("")

        # Video Info
        report.append("VIDEO INFORMATION")
        report.append("-" * 40)
        report.append(f"File: {video_info.get('filename', 'Unknown')}")
        report.append(
            f"Duration: {self._format_duration(_safe_float(video_info.get('duration', 0)))}"
        )
        report.append(
            f"Language: {video_info.get('language', 'Unknown')}"
        )
        report.append(f"Scenes Detected: {len(scenes)}")
        report.append("")

        # Overall Summary
        report.append("OVERALL SUMMARY")
        report.append("-" * 40)
        report.append(_safe_text(overall_summary, "No summary available."))
        report.append("")

        # Scene Summaries
        report.append("SCENE-BY-SCENE BREAKDOWN")
        report.append("-" * 40)
        for i, scene in enumerate(scenes):
            start_str = self._format_timestamp(_safe_float(scene.get("start", 0.0)))
            end_str = self._format_timestamp(_safe_float(scene.get("end", 0.0)))
            score = _safe_float(scene.get("importance_score", 0.0))
            report.append(
                f"\nScene {i+1} [{start_str} - {end_str}] "
                f"(Score: {score:.1f})"
            )
            report.append(
                f"  Summary: {_safe_text(scene.get('summary'), 'N/A')}"
            )
            if scene.get("face_count", 0) > 0:
                report.append(f"  Faces detected: {scene['face_count']}")
            report.append(
                f"  Dialogue density: {_safe_float(scene.get('dialogue_density', 0.0)):.1f} words/sec"
            )

        report.append("")

        # Full Transcript
        report.append("FULL TRANSCRIPT")
        report.append("-" * 40)
        report.append(_safe_text(transcript, ""))
        report.append("")
        report.append("=" * 70)
        report.append("Generated by AI Video Summarizer")
        report.append("=" * 70)

        return "\n".join(str(line) for line in report)
