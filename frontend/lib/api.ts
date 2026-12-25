/**
 * api.ts - Backend API Client
 *
 * Centralized Axios instance and typed wrapper functions for
 * communicating with the FastAPI backend. The base URL is read from
 * the NEXT_PUBLIC_API_URL environment variable, falling back to
 * http://127.0.0.1:8000 during local development.
 */

import axios from 'axios';

// Backend base URL (configurable via NEXT_PUBLIC_API_URL env var)
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

// Shared Axios instance pre-configured for JSON requests
export const api = axios.create({
  baseURL: API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export type Role = 'viewer' | 'operator';

export const getSession = (token: string) =>
  api.get<{ role: Role }>('/api/session', {
    headers: { Authorization: `Bearer ${token}` },
  });

// --- Recovery Pipeline API functions ---

// Fetch aggregate dashboard metrics (at-risk, recovered, rates, exceptions)
export const getDashboard = () => api.get('/api/dashboard');

// Fetch a paginated/filtered list of transactions (params: { status?, limit?, offset? })
export const getTransactions = (params?: any) => api.get('/api/transactions', { params });

// Fetch full details for a single transaction (incl. actions and audit log)
export const getTransactionDetails = (id: number) => api.get(`/api/transactions/${id}`);

// Advance the AI recovery pipeline one step for the given transaction
export const processTransaction = (id: number) => api.post(`/api/transactions/${id}/process`);

// Manually mark a transaction as recovered (simulated recovery)
export const markRecovered = (id: number) => api.put(`/api/transactions/${id}/mark-recovered`);

// Generate `count` sample transactions for demoing the dashboard (default: 70)
export const seedData = (count: number = 70) => api.post(`/api/seed?count=${count}`);

// Fetch the active recovery policy rules from the backend
export const getPolicyRules = () => api.get('/api/policy-rules');
