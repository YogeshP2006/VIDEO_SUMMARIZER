import React, { useState } from 'react';
import {
  Play, FileText, Clock, BarChart3, Users,
  MessageSquare, ChevronDown, ChevronUp, Video, FileDown
} from 'lucide-react';
import { getDownloadUrl, getStreamUrl, getThumbnailUrl } from '../api';

function formatTimestamp(seconds = 0) {
  const safeSeconds = Number.isFinite(seconds) ? seconds : 0;
  const h = Math.floor(safeSeconds / 3600);
  const m = Math.floor((safeSeconds % 3600) / 60);
  const s = Math.floor(safeSeconds % 60);
  if (h > 0) {
    return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  }
  return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
}

function formatNumber(value, digits = 1, fallback = '0.0') {
  return Number.isFinite(value) ? value.toFixed(digits) : fallback;
}

function renderSummaryLine(line, index) {
  const trimmed = line.trim();

  if (!trimmed) {
    return <br key={index} />;
  }

  if (trimmed.startsWith('## ')) {
    return (
      <h4 key={index} className="text-primary-300 font-semibold text-sm mt-4 mb-1">
        {trimmed.replace(/^#+\s*/, '')}
      </h4>
    );
  }

  if (trimmed.startsWith('**') && trimmed.endsWith('**')) {
    return (
      <h4 key={index} className="text-primary-300 font-semibold text-sm mt-4 mb-1">
        {trimmed.replace(/\*\*/g, '')}
      </h4>
    );
  }

  if (/^[-*]\s+/.test(trimmed) || /^\u2022\s+/.test(trimmed)) {
    return (
      <p key={index} className="text-gray-300 text-sm ml-4 my-0.5">
        - {trimmed.replace(/^[-*]\s+/, '').replace(/^\u2022\s+/, '')}
      </p>
    );
  }

  return (
    <p key={index} className="text-gray-300 text-sm my-1">
      {trimmed}
    </p>
  );
}

function SceneCard({ scene, index, jobId }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="scene-card bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
      <div className="flex flex-col sm:flex-row">
        <div className="w-full sm:w-40 aspect-video sm:h-24 bg-gray-800 shrink-0 relative">
          <img
            src={getThumbnailUrl(jobId, index)}
            alt={`Scene ${index + 1}`}
            className="w-full h-full object-cover"
            onError={(e) => {
              e.currentTarget.style.display = 'none';
            }}
          />
          <div className="absolute bottom-1 left-1 px-1.5 py-0.5 bg-black/70 rounded text-xs font-mono text-gray-300">
            {formatTimestamp(scene.start)}
          </div>
        </div>

        <div className="flex-1 p-3 min-w-0">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h4 className="font-medium text-gray-200 text-sm">
                Scene {index + 1}
              </h4>
              <p className="text-xs text-gray-500 mt-0.5">
                {formatTimestamp(scene.start)} - {formatTimestamp(scene.end)}
                <span className="mx-1.5">|</span>
                {formatNumber(scene.duration)}s
              </p>
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <div className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                scene.importance_score >= 60 ? 'bg-green-900/50 text-green-300' :
                scene.importance_score >= 35 ? 'bg-yellow-900/50 text-yellow-300' :
                'bg-gray-800 text-gray-400'
              }`}>
                Score: {formatNumber(scene.importance_score, 0, '0')}
              </div>

              <button
                type="button"
                aria-label={expanded ? 'Collapse scene details' : 'Expand scene details'}
                onClick={() => setExpanded(!expanded)}
                className="p-1 hover:bg-gray-800 rounded transition-colors"
              >
                {expanded ? (
                  <ChevronUp className="w-4 h-4 text-gray-500" />
                ) : (
                  <ChevronDown className="w-4 h-4 text-gray-500" />
                )}
              </button>
            </div>
          </div>

          <p className="text-sm text-gray-400 mt-2 line-clamp-2">
            {scene.summary || 'No summary available'}
          </p>
        </div>
      </div>

      {expanded && (
        <div className="px-4 pb-4 border-t border-gray-800 mt-2 pt-3 space-y-3">
          <div className="flex flex-wrap gap-4 text-xs text-gray-500">
            <div className="flex items-center gap-1">
              <MessageSquare className="w-3.5 h-3.5" />
              Dialogue: {formatNumber(scene.dialogue_density)} w/s
            </div>
            <div className="flex items-center gap-1">
              <BarChart3 className="w-3.5 h-3.5" />
              Audio: {formatNumber((scene.audio_activity || 0) * 100, 0, '0')}%
            </div>
            {scene.face_count > 0 && (
              <div className="flex items-center gap-1">
                <Users className="w-3.5 h-3.5" />
                Faces: {scene.face_count}
              </div>
            )}
          </div>

          <div>
            <h5 className="text-xs font-medium text-gray-400 mb-1">Full Summary</h5>
            <p className="text-sm text-gray-300">{scene.summary || 'No summary available'}</p>
          </div>

          {scene.transcript && (
            <div>
              <h5 className="text-xs font-medium text-gray-400 mb-1">Transcript</h5>
              <p className="text-sm text-gray-500 bg-gray-950 p-3 rounded-lg font-mono leading-relaxed">
                "{scene.transcript}"
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function ResultsView({ job }) {
  const [showTranscript, setShowTranscript] = useState(false);

  if (!job || job.status !== 'complete') return null;

  const { results } = job;
  const scenes = results?.scenes || [];
  const transcript = results?.transcript;

  return (
    <div className="w-full max-w-4xl mx-auto space-y-8">
      <div className="flex flex-col sm:flex-row gap-3">
        {results?.summary_video && (
          <a
            href={getDownloadUrl('video', job.job_id)}
            className="flex-1 flex items-center justify-center gap-2 px-5 py-3
                       bg-primary-600 hover:bg-primary-500 text-white rounded-xl
                       font-medium transition-colors duration-200"
          >
            <Video className="w-5 h-5" />
            Download Summary Video
          </a>
        )}
        {results?.report && (
          <a
            href={getDownloadUrl('report', job.job_id)}
            className="flex-1 flex items-center justify-center gap-2 px-5 py-3
                       bg-gray-800 hover:bg-gray-700 text-gray-200 rounded-xl
                       font-medium transition-colors duration-200 border border-gray-700"
          >
            <FileDown className="w-5 h-5" />
            Download Summary Report
          </a>
        )}
      </div>

      {results?.summary_video && (
        <div className="bg-gray-900 border border-gray-800 rounded-2xl overflow-hidden">
          <div className="p-4 border-b border-gray-800">
            <h3 className="text-lg font-semibold text-gray-100 flex items-center gap-2">
              <Play className="w-5 h-5 text-primary-400" />
              Summary Video
            </h3>
          </div>
          <div className="aspect-video bg-black">
            <video
              controls
              className="w-full h-full"
              src={getStreamUrl(job.job_id)}
            >
              Your browser does not support video playback.
            </video>
          </div>
        </div>
      )}

      {results?.overall_summary && (
        <div className="bg-gray-900 border border-gray-800 rounded-2xl p-6">
          <h3 className="text-lg font-semibold text-gray-100 flex items-center gap-2 mb-4">
            <FileText className="w-5 h-5 text-primary-400" />
            Overall Summary
          </h3>
          <div className="prose prose-invert prose-sm max-w-none">
            {results.overall_summary.split('\n').map(renderSummaryLine)}
          </div>
        </div>
      )}

      {scenes.length > 0 && (
        <div>
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-gray-100 flex items-center gap-2">
              <Clock className="w-5 h-5 text-primary-400" />
              Key Scenes ({scenes.length})
            </h3>
          </div>
          <div className="space-y-3">
            {scenes.map((scene, idx) => (
              <SceneCard
                key={`${scene.start}-${scene.end}-${idx}`}
                scene={scene}
                index={idx}
                jobId={job.job_id}
              />
            ))}
          </div>
        </div>
      )}

      {transcript?.full_text && (
        <div className="bg-gray-900 border border-gray-800 rounded-2xl overflow-hidden">
          <button
            type="button"
            onClick={() => setShowTranscript(!showTranscript)}
            className="w-full p-4 flex items-center justify-between hover:bg-gray-800/50 transition-colors"
          >
            <h3 className="text-lg font-semibold text-gray-100 flex items-center gap-2">
              <MessageSquare className="w-5 h-5 text-primary-400" />
              Full Transcript
              <span className="text-sm font-normal text-gray-500">
                ({transcript.language}, {transcript.segments?.length || 0} segments)
              </span>
            </h3>
            {showTranscript ? (
              <ChevronUp className="w-5 h-5 text-gray-500" />
            ) : (
              <ChevronDown className="w-5 h-5 text-gray-500" />
            )}
          </button>

          {showTranscript && (
            <div className="p-4 border-t border-gray-800 max-h-96 overflow-y-auto">
              {transcript.segments?.map((seg, idx) => (
                <div key={idx} className="flex gap-3 py-1.5 hover:bg-gray-800/30 rounded px-2">
                  <span className="text-xs font-mono text-primary-500 shrink-0 w-16 pt-0.5">
                    {formatTimestamp(seg.start)}
                  </span>
                  <p className="text-sm text-gray-300">{seg.text}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
