import React, { useState, useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { Upload, Film, FileVideo, AlertCircle } from 'lucide-react';

const ACCEPTED_TYPES = {
  'video/mp4': ['.mp4'],
  'video/quicktime': ['.mov'],
  'video/x-msvideo': ['.avi'],
  'video/x-matroska': ['.mkv'],
  'video/webm': ['.webm'],
};

const MAX_SIZE = 500 * 1024 * 1024; // 500 MB

export default function VideoUpload({ onUpload, isUploading, uploadProgress }) {
  const [error, setError] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);

  const onDrop = useCallback((acceptedFiles, rejectedFiles) => {
    setError(null);

    if (rejectedFiles.length > 0) {
      const rejection = rejectedFiles[0];
      if (rejection.errors[0]?.code === 'file-too-large') {
        setError('File is too large. Maximum size is 500 MB.');
      } else if (rejection.errors[0]?.code === 'file-invalid-type') {
        setError('Invalid file type. Please upload MP4, MOV, AVI, MKV, or WebM.');
      } else {
        setError(rejection.errors[0]?.message || 'Invalid file');
      }
      return;
    }

    if (acceptedFiles.length > 0) {
      setSelectedFile(acceptedFiles[0]);
    }
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPTED_TYPES,
    maxSize: MAX_SIZE,
    multiple: false,
    disabled: isUploading,
  });

  const handleSubmit = () => {
    if (selectedFile && onUpload) {
      onUpload(selectedFile);
    }
  };

  const formatFileSize = (bytes) => {
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="w-full max-w-2xl mx-auto">
      {/* Dropzone */}
      <div
        {...getRootProps()}
        className={`
          relative border-2 border-dashed rounded-2xl p-12 text-center cursor-pointer
          transition-all duration-300 ease-out
          ${isDragActive
            ? 'dropzone-active border-primary-400'
            : 'border-gray-700 hover:border-gray-500 hover:bg-gray-900/50'
          }
          ${isUploading ? 'pointer-events-none opacity-60' : ''}
        `}
      >
        <input {...getInputProps()} />

        <div className="flex flex-col items-center gap-4">
          {isDragActive ? (
            <>
              <Film className="w-16 h-16 text-primary-400 animate-bounce" />
              <p className="text-xl font-medium text-primary-300">
                Drop your video here
              </p>
            </>
          ) : (
            <>
              <div className="p-4 bg-gray-800/80 rounded-2xl">
                <Upload className="w-12 h-12 text-gray-400" />
              </div>
              <div>
                <p className="text-lg font-medium text-gray-200">
                  Drag & drop your video file
                </p>
                <p className="text-sm text-gray-500 mt-1">
                  or click to browse files
                </p>
              </div>
              <div className="flex gap-2 mt-2">
                {['MP4', 'MOV', 'AVI', 'MKV', 'WebM'].map((fmt) => (
                  <span
                    key={fmt}
                    className="px-2 py-1 text-xs font-medium bg-gray-800 text-gray-400 rounded-md"
                  >
                    {fmt}
                  </span>
                ))}
              </div>
              <p className="text-xs text-gray-600 mt-1">Max file size: 500 MB</p>
            </>
          )}
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="mt-4 p-3 bg-red-950/50 border border-red-800 rounded-lg flex items-center gap-2">
          <AlertCircle className="w-5 h-5 text-red-400 shrink-0" />
          <p className="text-sm text-red-300">{error}</p>
        </div>
      )}

      {/* Selected File */}
      {selectedFile && !isUploading && (
        <div className="mt-6 p-4 bg-gray-900 border border-gray-800 rounded-xl">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <FileVideo className="w-10 h-10 text-primary-400" />
              <div>
                <p className="font-medium text-gray-200 truncate max-w-xs">
                  {selectedFile.name}
                </p>
                <p className="text-sm text-gray-500">
                  {formatFileSize(selectedFile.size)}
                </p>
              </div>
            </div>
            <button
              onClick={handleSubmit}
              className="px-6 py-2.5 bg-primary-600 hover:bg-primary-500 text-white rounded-lg
                         font-medium transition-colors duration-200 flex items-center gap-2"
            >
              <Film className="w-4 h-4" />
              Summarize
            </button>
          </div>
        </div>
      )}

      {/* Upload Progress */}
      {isUploading && (
        <div className="mt-6 p-4 bg-gray-900 border border-gray-800 rounded-xl">
          <div className="flex items-center gap-3 mb-3">
            <div className="animate-spin rounded-full h-5 w-5 border-2 border-primary-400 border-t-transparent" />
            <p className="text-sm font-medium text-gray-300">
              Uploading video... {uploadProgress}%
            </p>
          </div>
          <div className="w-full bg-gray-800 rounded-full h-2 overflow-hidden">
            <div
              className="h-full bg-primary-500 rounded-full transition-all duration-300 progress-shimmer"
              style={{ width: `${uploadProgress}%` }}
            />
          </div>
        </div>
      )}
    </div>
  );
}
