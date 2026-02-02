// API client for Smart Proposal Maker

import axios, { AxiosError, AxiosInstance, AxiosRequestConfig } from 'axios';
import { ApiError } from '../types';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8001';

class ApiClient {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: `${API_URL}/api/v1`,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // Request interceptor to add auth token
    this.client.interceptors.request.use((config) => {
      const token = localStorage.getItem('access_token');
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    });

    // Response interceptor for error handling
    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError<ApiError>) => {
        if (error.response?.status === 401) {
          // Token expired or invalid
          localStorage.removeItem('access_token');
          localStorage.removeItem('user');
          window.location.href = '/login';
        }
        return Promise.reject(error);
      }
    );
  }

  // Auth
  async login(email: string, password: string) {
    const formData = new FormData();
    formData.append('username', email);
    formData.append('password', password);
    
    const response = await this.client.post('/auth/login', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  }

  async getMe() {
    const response = await this.client.get('/auth/me');
    return response.data;
  }

  async listUsers() {
    const response = await this.client.get('/auth/users');
    return response.data;
  }

  // Templates
  async listTemplates() {
    const response = await this.client.get('/templates');
    return response.data;
  }

  async getTemplate(id: string) {
    const response = await this.client.get(`/templates/${id}`);
    return response.data;
  }

  async createTemplate(data: any) {
    const response = await this.client.post('/templates', data);
    return response.data;
  }

  async uploadTemplateFile(id: string, file: File) {
    const formData = new FormData();
    formData.append('file', file);
    
    const response = await this.client.post(`/templates/${id}/upload`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  }

  // RFPs
  async listRFPs() {
    const response = await this.client.get('/rfps');
    return response.data;
  }

  async getRFP(id: string) {
    const response = await this.client.get(`/rfps/${id}`);
    return response.data;
  }

  async uploadRFP(file: File, title?: string, customerName?: string) {
    const formData = new FormData();
    formData.append('file', file);
    if (title) formData.append('title', title);
    if (customerName) formData.append('customer_name', customerName);
    
    const response = await this.client.post('/rfps/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return response.data;
  }

  async reprocessRFP(id: string) {
    const response = await this.client.post(`/rfps/${id}/reprocess`);
    return response.data;
  }

  async getRFPCompliance(id: string) {
    const response = await this.client.get(`/rfps/${id}/compliance`);
    return response.data;
  }

  // Proposals
  async listProposals(status?: string) {
    const params = status ? { status } : {};
    const response = await this.client.get('/proposals', { params });
    return response.data;
  }

  async getProposal(id: string) {
    const response = await this.client.get(`/proposals/${id}`);
    return response.data;
  }

  async createProposal(data: {
    title: string;
    template_id: string;
    rfp_id: string;
    supervisor_id: string;
    reference_ids?: string[];
  }) {
    const response = await this.client.post('/proposals', data);
    return response.data;
  }

  async updateProposal(id: string, data: any) {
    const response = await this.client.put(`/proposals/${id}`, data);
    return response.data;
  }

  async generateProposalSections(id: string, sections?: string[]) {
    const response = await this.client.post(`/proposals/${id}/generate`, { sections });
    return response.data;
  }

  async lockProposal(id: string) {
    const response = await this.client.post(`/proposals/${id}/lock`);
    return response.data;
  }

  async unlockProposal(id: string) {
    const response = await this.client.post(`/proposals/${id}/unlock`);
    return response.data;
  }

  async submitProposal(id: string) {
    const response = await this.client.post(`/proposals/${id}/submit`);
    return response.data;
  }

  async reviewProposal(id: string, status: string, comment?: string) {
    const response = await this.client.post(`/proposals/${id}/review`, {
      status,
      comment,
    });
    return response.data;
  }

  async addComment(proposalId: string, sectionId: string, content: string) {
    const response = await this.client.post(`/proposals/${proposalId}/comments`, {
      section_id: sectionId,
      content,
    });
    return response.data;
  }

  async exportProposal(id: string, format: 'docx' | 'pdf' | 'pptx') {
    const response = await this.client.post(`/proposals/${id}/export`, { format });
    return response.data;
  }

  async getDownloadUrl(id: string) {
    const response = await this.client.get(`/proposals/${id}/download`);
    return response.data;
  }

  // System
  async getProviders() {
    const response = await this.client.get('/system/providers');
    return response.data;
  }

  async getConfig() {
    const response = await this.client.get('/system/config');
    return response.data;
  }

  async healthCheck() {
    const response = await this.client.get('/system/health');
    return response.data;
  }
}

export const api = new ApiClient();
