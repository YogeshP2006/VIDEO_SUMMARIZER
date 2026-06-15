import React from 'react';
import { Loader2, CheckCircle2, AlertCircle, Clock, Brain, Scissors, FileText } from 'lucide-react';

const STEPS = [
  { key: 'upload', label: 'Upload Complete', icon: CheckCircle2, range: [0, 5] },
  { key: 'transcribe', label: 'Transcribing Audio', icon: Brain, range: [5, 40] },
  { key: 'scenes', label: 'Detecting Scenes', icon: Clock, range: [40, 70] },
  { key: 'summarize', label: 'AI Summarization', icon: Brain, range: [70, 85] },
  { key: 'clip', label: 'Creating Video', icon: Scissors, range: [85, 96] },
  { key: 'report', label: 'Generating Report', icon: FileText, range: [96, 100] },
];

export default function ProcessingStatus({ job }) {
  if (!job) return null;

  const { status, progress, message, error } = job;
  const isError = status === 'error';
  const isComplete = status === 'complete';

  const currentStepIndex = STEPS.findIndex(
    (step) => progress >= step.range[0] && progress < step.range[1]
  );

  return (
    <div className="w-full max-w-2xl mx-auto">
      <div className="bg-gray-900 border border-gray-800 rounded-2xl p-6">
        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-3">
            {isError ? (
              <AlertCircle className="w-6 h-6 text-red-400" />
            ) : isComplete ? (
              <CheckCircle2 className="w-6 h-6 text-green-400" />
            ) : (
              <Loader2 className="w-6 h-6 text-primary-400 animate-spin" />
            )}
            <h3 className="text-lg font-semibold text-gray-100">
              {isError ? 'Processing Failed' : isComplete ? 'Processing Complete' : 'Processing Video'}
            </h3>
          </div>
          <span className={`text-2xl font-bold ${
            isError ? 'text-red-400' : isComplete ? 'text-green-400' : 'text-primary-400'
          }`}>
            {progress}%
          </span>
        </div>

        {/* Progress Bar */}
        <div className="w-full bg-gray-800 rounded-full h-3 mb-6 overflow-hidden">
          <div
            className={`h-full rounded-full transition-all duration-500 ease-out ${
              isError ? 'bg-red-500' : isComplete ? 'bg-green-500' : 'bg-primary-500 progress-shimmer'
            }`}
            style={{ width: `${progress}%` }}
          />
        </div>

        {/* Status Message */}
        <p className={`text-sm mb-6 ${isError ? 'text-red-300' : 'text-gray-400'}`}>
          {message}
        </p>

        {/* Error Details */}
        {isError && error && (
          <div className="p-3 bg-red-950/50 border border-red-800 rounded-lg mb-6">
            <p className="text-sm text-red-300">{error}</p>
          </div>
        )}

        {/* Steps */}
        <div className="space-y-3">
          {STEPS.map((step, idx) => {
            const Icon = step.icon;
            const isActive = idx === currentStepIndex && !isComplete && !isError;
            const isDone = progress >= step.range[1] || isComplete;
            const isPending = !isDone && !isActive;

            return (
              <div
                key={step.key}
                className={`flex items-center gap-3 p-2 rounded-lg transition-colors ${
                  isActive ? 'bg-primary-950/40' : ''
                }`}
              >
                {isDone ? (
                  <CheckCircle2 className="w-5 h-5 text-green-400 shrink-0" />
                ) : isActive ? (
                  <Loader2 className="w-5 h-5 text-primary-400 animate-spin shrink-0" />
                ) : (
                  <div className="w-5 h-5 rounded-full border-2 border-gray-700 shrink-0" />
                )}
                <span className={`text-sm ${
                  isDone ? 'text-gray-300' : isActive ? 'text-primary-300 font-medium' : 'text-gray-600'
                }`}>
                  {step.label}
                </span>
                {isActive && (
                  <span className="ml-auto text-xs text-primary-500">
                    In progress...
                  </span>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
