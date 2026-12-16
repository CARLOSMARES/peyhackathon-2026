export type User = {
  id: string;
  first_name: string;
  last_name: string;
  email: string;
  phone: string | null;
  avatar_url: string | null;
  email_verified_at: string | null;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
  updated_at: string;
};

export type AccessToken = {
  access_token: string;
  token_type: 'bearer';
  expires_in: number;
  user: User;
};

export type QuoteStatus = 'draft' | 'sent' | 'approved' | 'paid';

export type Quote = {
  id: string;
  customer_name: string;
  project_description: string;
  total_amount: string;
  deposit_amount: string;
  status: QuoteStatus;
  amount_paid: string;
  created_at: string;
  updated_at: string;
  approved_at: string | null;
  project_started_at: string | null;
};

export type PublicQuote = {
  customer_name: string;
  project_description: string;
  total_amount: string;
  deposit_amount: string;
  status: QuoteStatus;
  amount_paid: string;
  project_started_at: string | null;
  payment_qr: {
    image_data: string;
    amount: string;
    expires_at: string;
  } | null;
};

const productionApiUrl = import.meta.env.PROD
  ? 'https://peyhackathon-2026-api.vercel.app'
  : '';
const apiBaseUrl = (import.meta.env.VITE_API_URL || productionApiUrl).replace(/\/+$/, '');

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  accessToken?: string,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`);

  const response = await fetch(`${apiBaseUrl}${path}`, { ...options, headers });
  if (!response.ok) {
    let message = `La solicitud falló (${response.status}).`;
    try {
      const body: { detail?: unknown } = await response.json();
      if (typeof body.detail === 'string') message = body.detail;
    } catch {
      // Keep the HTTP status message when the server does not return JSON.
    }
    throw new ApiError(message, response.status);
  }
  return response.json() as Promise<T>;
}

export const authStorageKey = 'arranca.accessToken';
