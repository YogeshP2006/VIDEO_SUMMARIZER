import axios from 'axios';

const API_BASE = '/api';

const api = axios.create({
  baseURL: API_BASE,
  timeout: 600000, // 10 min for large uploads
});

export const uploadVideo = async (file, onProgress) => {
  const formData = new FormData();
  formData.append('video', file);

  const response = await api.post('/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (progressEvent) => {
      if (onProgress) {
        const pct = Math.round((progressEvent.loaded * 100) / progressEvent.total);
        onProgress(pct);
      }
    },
  });

  return response.data;
};

export const getJobStatus = async (jobId) => {
  const response = await api.get(`/status/${jobId}`);
  return response.data;
};

export const listJobs = async () => {
  const response = await api.get('/jobs');
  return response.data;
};

export const getDownloadUrl = (type, jobId) => {
  return `${API_BASE}/download/${type}/${jobId}`;
};

export const getStreamUrl = (jobId) => {
  return `${API_BASE}/stream/video/${jobId}`;
};

export const getThumbnailUrl = (jobId, index) => {
  return `${API_BASE}/thumbnail/${jobId}/${index}`;
};

export const healthCheck = async () => {
  const response = await api.get('/health');
  return response.data;
};

export default api;
