# 🎬 AI Video Summarizer

An AI-powered application that takes a video file as input and automatically extracts transcripts, detects key scenes, generates concise summaries, and produces a summarized video — all through a clean web UI.

## ✨ Features

| Feature | Technology |
|---|---|
| **Speech-to-Text** | OpenAI Whisper (handles accents, noise, multi-speaker) |
| **Scene Detection** | OpenCV (visual changes, face detection) |
| **Audio Analysis** | FFmpeg (intensity, silence detection) |
| **AI Summarization** | OpenAI GPT / Google Gemini / Anthropic Claude |
| **Video Clipping** | FFmpeg (scene extraction, concatenation) |
| **Web Interface** | React + Tailwind CSS (upload, view, download) |

### What It Produces

- ✅ **Full transcript** with word-level timestamps
- ✅ **Overall summary** of the entire video
- ✅ **Scene-wise summaries** for each important scene
- ✅ **Summarized video** containing only key scenes
- ✅ **Downloadable text report** with everything combined
- ✅ **Scene thumbnails** and importance scores

### Scene Scoring Criteria

Each scene is scored (0–100) based on:
- **Dialogue density** — more speech = higher importance
- **Audio activity** — non-silent segments score higher
- **Scene change intensity** — strong visual transitions
- **Face detection** — scenes with faces are prioritized
- **Duration preference** — moderate-length scenes preferred

---

## 🛠️ Tech Stack

```
Backend:   Python 3.9+ / Flask
Frontend:  React 18 / Vite / Tailwind CSS
AI:        Whisper (transcription) + GPT-4o-mini/Gemini/Claude (summarization)
Video:     OpenCV (analysis) + FFmpeg (processing)
```

---

## 📋 Prerequisites

1. **Python 3.9+** — [python.org](https://python.org)
2. **Node.js 18+** — [nodejs.org](https://nodejs.org)
3. **FFmpeg** — [ffmpeg.org/download](https://ffmpeg.org/download.html)
   - Must be added to your system PATH
4. **AI API Key** (at least one):
   - [OpenAI](https://platform.openai.com/api-keys) (recommended)
   - [Google Gemini](https://makersuite.google.com/app/apikey)
   - [Anthropic Claude](https://console.anthropic.com/)

---

## 🚀 Quick Start

### Windows

```bash
# 1. Run setup (one-time)
setup.bat

# 2. Edit backend\.env and add your API key

# 3. Start the application
start.bat

# 4. Open http://localhost:3000
```

### macOS / Linux

```bash
# 1. Make scripts executable
chmod +x setup.sh start.sh

# 2. Run setup (one-time)
./setup.sh

# 3. Edit backend/.env and add your API key

# 4. Start the application
./start.sh

# 5. Open http://localhost:3000
```

### Manual Setup

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env      # Edit .env with your API key
python app.py

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

---

## ⚙️ Configuration

Edit `backend/.env`:

```env
# Choose AI provider: openai, gemini, or claude
AI_PROVIDER=openai
OPENAI_API_KEY=sk-your-key-here

# Whisper model: tiny (fast) / base (balanced) / small / medium / large (accurate)
WHISPER_MODEL=base

# Max video file size in MB
MAX_CONTENT_LENGTH_MB=500
```

### Whisper Model Comparison

| Model | Size | Speed | Accuracy | RAM |
|-------|------|-------|----------|-----|
| tiny | 39 MB | ⚡⚡⚡⚡ | ★★☆☆☆ | ~1 GB |
| base | 74 MB | ⚡⚡⚡ | ★★★☆☆ | ~1 GB |
| small | 244 MB | ⚡⚡ | ★★★★☆ | ~2 GB |
| medium | 769 MB | ⚡ | ★★★★☆ | ~5 GB |
| large | 1550 MB | 🐢 | ★★★★★ | ~10 GB |

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check |
| `POST` | `/api/upload` | Upload video file (multipart form) |
| `GET` | `/api/status/:jobId` | Get processing status & results |
| `GET` | `/api/jobs` | List all jobs |
| `GET` | `/api/download/video/:jobId` | Download summary video |
| `GET` | `/api/download/report/:jobId` | Download text report |
| `GET` | `/api/stream/video/:jobId` | Stream summary video |
| `GET` | `/api/thumbnail/:jobId/:index` | Get scene thumbnail |

---

## 📁 Project Structure

```
video-summarizer/
├── backend/
│   ├── app.py                    # Flask API server
│   ├── config.py                 # Configuration
│   ├── requirements.txt          # Python dependencies
│   ├── .env.example              # Environment template
│   └── processing/
│       ├── pipeline.py           # Processing orchestrator
│       ├── transcriber.py        # Whisper transcription
│       ├── scene_detector.py     # OpenCV scene detection
│       ├── summarizer.py         # AI summarization
│       └── video_clipper.py      # FFmpeg video clipping
├── frontend/
│   ├── src/
│   │   ├── App.jsx               # Main application
│   │   ├── api.js                # API client
│   │   ├── main.jsx              # Entry point
│   │   ├── index.css             # Global styles
│   │   └── components/
│   │       ├── VideoUpload.jsx   # Drag & drop uploader
│   │       ├── ProcessingStatus.jsx  # Progress tracker
│   │       └── ResultsView.jsx   # Results display
│   ├── package.json
│   ├── vite.config.js
│   └── tailwind.config.js
├── setup.bat / setup.sh          # Setup scripts
├── start.bat / start.sh          # Launch scripts
├── .gitignore
└── README.md
```

---

## 🔍 How It Works

```
┌─────────┐     ┌──────────┐     ┌──────────────┐     ┌─────────────┐
│  Upload  │────▶│ Whisper  │────▶│ Scene Detect │────▶│  AI Summary │
│  Video   │     │ Speech→  │     │ OpenCV +     │     │ GPT/Gemini/ │
│          │     │ Text     │     │ Audio        │     │ Claude      │
└─────────┘     └──────────┘     └──────────────┘     └──────┬──────┘
                                                             │
                     ┌───────────────┐     ┌─────────────────┘
                     │  Text Report  │◀────│
                     │  + Download   │     │
                     └───────────────┘     ▼
                                    ┌──────────────┐
                                    │ FFmpeg Clip  │
                                    │ + Concat     │
                                    └──────┬───────┘
                                           ▼
                                    ┌──────────────┐
                                    │ Summary      │
                                    │ Video        │
                                    └──────────────┘
```

1. **Upload**: User uploads a video through the web UI
2. **Transcribe**: Whisper extracts the full transcript with timestamps
3. **Detect**: OpenCV finds scene boundaries; audio analysis finds intensity spikes
4. **Score**: Scenes are scored by dialogue density, audio activity, faces, and more
5. **Summarize**: AI generates an overall summary and per-scene summaries
6. **Clip**: FFmpeg extracts important scenes and concatenates them
7. **Report**: A text report with timestamps is generated
8. **Deliver**: User can watch, read, and download everything

---

## 📝 Supported Formats

- **Video**: MP4, MOV, AVI, MKV, WebM, WMV, FLV
- **Max Size**: 500 MB (configurable)
- **Output**: MP4 (H.264 + AAC), TXT report

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Open a Pull Request

---

## 📄 License

MIT License — feel free to use, modify, and distribute.
