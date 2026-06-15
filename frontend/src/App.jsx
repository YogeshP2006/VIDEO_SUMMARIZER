import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Bot, Clapperboard, Film, Mic2, Zap, RefreshCw } from 'lucide-react';
import VideoUpload from './components/VideoUpload';
import ProcessingStatus from './components/ProcessingStatus';
import ResultsView from './components/ResultsView';
import { uploadVideo, getJobStatus } from './api';

const VIEWS = {
  UPLOAD: 'upload',
  PROCESSING: 'processing',
  RESULTS: 'results',
};

const FEATURES = [
  {
    icon: Mic2,
    title: 'Smart Transcription',
    desc: 'Whisper AI extracts accurate transcripts with timestamps, handling accents and background noise.',
  },
  {
    icon: Clapperboard,
    title: 'Scene Detection',
    desc: 'OpenCV analyzes visual changes, audio intensity, and faces to identify the most important moments.',
  },
  {
    icon: Bot,
    title: 'AI Summaries',
    desc: 'GPT-powered analysis generates concise summaries of the full video and each key scene.',
  },
];

export default function App() {
  const [view, setView] = useState(VIEWS.UPLOAD);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [job, setJob] = useState(null);
  const [error, setError] = useState(null);
  const pollRef = useRef(null);

  const pollStatus = useCallback(async (jobId) => {
    try {
      const data = await getJobStatus(jobId);
      setJob(data);

      if (data.status === 'complete') {
        setView(VIEWS.RESULTS);
        clearInterval(pollRef.current);
      } else if (data.status === 'error') {
        clearInterval(pollRef.current);
      }
    } catch (err) {
      console.error('Poll error:', err);
    }
  }, []);

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const handleUpload = async (file) => {
    setIsUploading(true);
    setUploadProgress(0);
    setError(null);

    try {
      const result = await uploadVideo(file, (pct) => setUploadProgress(pct));

      setIsUploading(false);
      setView(VIEWS.PROCESSING);
      setJob({
        job_id: result.job_id,
        filename: result.filename,
        status: 'processing',
        progress: 5,
        message: 'Processing started...',
      });

      pollRef.current = setInterval(() => pollStatus(result.job_id), 2000);
    } catch (err) {
      setIsUploading(false);
      const msg = err.response?.data?.error || err.message || 'Upload failed';
      setError(msg);
    }
  };

  const handleReset = () => {
    if (pollRef.current) clearInterval(pollRef.current);
    setView(VIEWS.UPLOAD);
    setJob(null);
    setError(null);
    setIsUploading(false);
    setUploadProgress(0);
  };

  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b border-gray-800 bg-gray-950/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-primary-600/20 rounded-xl">
              <Film className="w-6 h-6 text-primary-400" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-gray-100">
                AI Video Summarizer
              </h1>
              <p className="text-xs text-gray-500">
                Powered by Whisper + OpenAI + OpenCV
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {view !== VIEWS.UPLOAD && (
              <button
                onClick={handleReset}
                className="flex items-center gap-2 px-4 py-2 bg-gray-800 hover:bg-gray-700
                           text-gray-300 rounded-lg text-sm font-medium transition-colors"
              >
                <RefreshCw className="w-4 h-4" />
                New Video
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-6xl mx-auto w-full px-4 sm:px-6 py-12">
        {view === VIEWS.UPLOAD && (
          <div className="flex flex-col items-center">
            <div className="text-center mb-10">
              <h2 className="text-3xl sm:text-4xl font-bold text-gray-100 mb-3">
                Summarize Any Video
                <span className="text-primary-400"> Instantly</span>
              </h2>
              <p className="text-gray-400 max-w-xl mx-auto">
                Upload a video and our AI will extract the transcript, detect key scenes,
                generate summaries, and produce a concise summary video - all automatically.
              </p>
            </div>

            <VideoUpload
              onUpload={handleUpload}
              isUploading={isUploading}
              uploadProgress={uploadProgress}
            />

            {error && (
              <div className="mt-4 p-3 bg-red-950/50 border border-red-800 rounded-lg max-w-2xl w-full">
                <p className="text-sm text-red-300">{error}</p>
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 mt-16 w-full max-w-3xl">
              {FEATURES.map((feature) => {
                const Icon = feature.icon;
                return (
                  <div
                    key={feature.title}
                    className="p-5 bg-gray-900/50 border border-gray-800 rounded-xl text-center"
                  >
                    <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-primary-600/15">
                      <Icon className="h-5 w-5 text-primary-300" />
                    </div>
                    <h3 className="font-semibold text-gray-200 mb-1">
                      {feature.title}
                    </h3>
                    <p className="text-sm text-gray-500">{feature.desc}</p>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {view === VIEWS.PROCESSING && (
          <div className="flex flex-col items-center">
            <div className="text-center mb-8">
              <h2 className="text-2xl font-bold text-gray-100 mb-2">
                Processing Your Video
              </h2>
              <p className="text-gray-400">
                {job?.filename || 'Video'} is being analyzed. This may take a few minutes.
              </p>
            </div>
            <ProcessingStatus job={job} />
          </div>
        )}

        {view === VIEWS.RESULTS && (
          <div>
            <div className="text-center mb-8">
              <h2 className="text-2xl font-bold text-gray-100 mb-2 flex items-center justify-center gap-2">
                <Zap className="w-6 h-6 text-yellow-400" />
                Summary Ready!
              </h2>
              <p className="text-gray-400">
                Your video has been analyzed and summarized successfully.
              </p>
            </div>
            <ResultsView job={job} />
          </div>
        )}
      </main>

      <footer className="border-t border-gray-800 py-6">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 flex items-center justify-between">
          <p className="text-sm text-gray-600">
            AI Video Summarizer - Built with Whisper, OpenAI, OpenCV & FFmpeg
          </p>
          <div className="flex items-center gap-1 text-xs text-gray-600">
            <Zap className="w-3 h-3" /> v1.0.0
          </div>
        </div>
      </footer>
    </div>
  );
}
