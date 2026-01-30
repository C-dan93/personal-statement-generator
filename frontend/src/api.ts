import axios from 'axios';

const API_BASE_URL = 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Document API
export const getDocumentTypes = async () => {
  const response = await api.get('/api/document-types');
  return response.data;
};

export const uploadDocument = async (file: File, documentType: string) => {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('document_type', documentType);
  
  const response = await api.post('/api/documents/upload', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const replaceDocument = async (existingId: number, file: File, documentType: string) => {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('document_type', documentType);
  
  const response = await api.post(`/api/documents/replace/${existingId}`, formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const deleteDocument = async (documentId: number) => {
  const response = await api.delete(`/api/documents/${documentId}`);
  return response.data;
};

export const getDocuments = async () => {
  const response = await api.get('/api/documents');
  return response.data;
};

// Job API
export const createJob = async (jobData: {
  title: string;
  company?: string;
  description: string;
}) => {
  const response = await api.post('/api/jobs', jobData);
  return response.data;
};

export const getJobs = async () => {
  const response = await api.get('/api/jobs');
  return response.data;
};

export const deleteJob = async (jobId: number) => {
  const response = await api.delete(`/api/jobs/${jobId}`);
  return response.data;
};

// Generate Statement API
export const generateStatement = async (jobId: number) => {
  const response = await api.post('/api/generate', { job_id: jobId });
  return response.data;
};

// Health Check
export const checkHealth = async () => {
  const response = await api.get('/api/health');
  return response.data;
};

// Profile API
export const getProfile = async () => {
  const response = await api.get('/api/profile');
  return response.data;
};

export const updateProfile = async (profileId: number, profileData: any) => {
  const response = await api.put(`/api/profile/${profileId}`, profileData);
  return response.data;
};

export const rebuildProfile = async () => {
  const response = await api.post('/api/profile/rebuild');
  return response.data;
};

// Statement API
export const getStatementsForJob = async (jobId: number) => {
  const response = await api.get(`/api/statements/${jobId}`);
  return response.data;
};

export const refineStatement = async (statementId: number, feedback: string) => {
  const response = await api.post('/api/refine', {
    statement_id: statementId,
    feedback: feedback
  });
  return response.data;
};