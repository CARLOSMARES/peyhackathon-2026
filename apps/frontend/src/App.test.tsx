import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';
import { authStorageKey, type AccessToken, type PublicQuote, type Quote, type User } from './api';

const user: User = {
  id: 'user-id',
  first_name: 'Mariana',
  last_name: 'Reyes',
  email: 'mariana@example.com',
  phone: null,
  avatar_url: null,
  email_verified_at: null,
  is_active: true,
  last_login_at: null,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
};

const quote: Quote = {
  id: '8c92dbbc-128d-4cce-b9f9-23ccf59bcb20',
  customer_name: 'Clínica Sol',
  project_description: 'Sitio web',
  total_amount: '15000.00',
  deposit_amount: '4500.00',
  status: 'draft',
  amount_paid: '0.00',
  created_at: '2026-12-15T12:00:00Z',
  updated_at: '2026-12-15T12:00:00Z',
  approved_at: null,
  project_started_at: null,
};

function mockAuthenticatedFetch(quotes: Quote[] = [quote]) {
  localStorage.setItem(authStorageKey, 'test-token');
  const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
    const path = String(input);
    if (path.endsWith('/api/health')) {
      return Promise.resolve({ ok: true, json: async () => ({ status: 'ok' }) });
    }
    if (path.endsWith('/api/v1/users/me')) {
      return Promise.resolve({ ok: true, json: async () => user });
    }
    if (path.endsWith('/api/v1/quotes')) {
      return Promise.resolve({ ok: true, json: async () => quotes });
    }
    if (path.endsWith('/share')) {
      return Promise.resolve({ ok: true, json: async () => ({ share_token: 'secure-share-token' }) });
    }
    return Promise.resolve({ ok: false, status: 404, json: async () => ({ detail: 'No encontrado' }) });
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('App', () => {
  beforeEach(() => {
    localStorage.clear();
    window.history.replaceState({}, '', '/');
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    localStorage.clear();
    window.history.replaceState({}, '', '/');
  });

  it('carga cotizaciones reales del usuario y cierra su sesión', async () => {
    const fetchMock = mockAuthenticatedFetch();
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Todo listo para avanzar, Mariana.' })).toBeTruthy();
    expect(await screen.findByText('API conectada')).toBeTruthy();
    expect(screen.getByRole('button', { name: /Clínica Sol/ })).toBeTruthy();
    expect(screen.queryByText(/Datos de ejemplo/)).toBeNull();
    const profileRequest = fetchMock.mock.calls.find(([url]) => String(url).endsWith('/api/v1/users/me'));
    expect(new Headers(profileRequest?.[1]?.headers).get('Authorization')).toBe('Bearer test-token');

    fireEvent.click(screen.getByRole('button', { name: 'Salir' }));
    expect(await screen.findByRole('heading', { name: 'Inicia sesión' })).toBeTruthy();
    expect(localStorage.getItem(authStorageKey)).toBeNull();
  });

  it('crea y persiste un borrador de cotización en el backend', async () => {
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, options?: RequestInit) => {
      const path = String(input);
      if (path.endsWith('/api/health')) {
        return Promise.resolve({ ok: true, json: async () => ({ status: 'ok' }) });
      }
      if (path.endsWith('/api/v1/users/me')) {
        return Promise.resolve({ ok: true, json: async () => user });
      }
      if (path.endsWith('/api/v1/quotes') && options?.method === 'POST') {
        return Promise.resolve({ ok: true, json: async () => quote });
      }
      return Promise.resolve({ ok: true, json: async () => [] });
    });
    localStorage.setItem(authStorageKey, 'test-token');
    vi.stubGlobal('fetch', fetchMock);
    render(<App />);

    fireEvent.click(await screen.findByRole('button', { name: 'Nueva cotización' }));
    fireEvent.change(screen.getByLabelText('Nombre del cliente'), { target: { value: 'Clínica Sol' } });
    fireEvent.change(screen.getByLabelText('¿Qué proyecto necesita?'), { target: { value: 'Sitio web' } });
    fireEvent.change(screen.getByLabelText('Inversión total en MXN'), { target: { value: '15000' } });
    fireEvent.change(screen.getByLabelText('Anticipo en MXN'), { target: { value: '4500' } });
    fireEvent.click(screen.getByRole('button', { name: 'Crear borrador' }));

    expect(await screen.findByRole('heading', { name: 'Clínica Sol' })).toBeTruthy();
    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByRole('heading', { name: 'Clínica Sol' })).toBeTruthy();
    expect(within(dialog).getByText('Borrador')).toBeTruthy();
    const createRequest = fetchMock.mock.calls.find(([url, options]) =>
      String(url).endsWith('/api/v1/quotes') && options?.method === 'POST',
    );
    expect(JSON.parse(String(createRequest?.[1]?.body))).toEqual({
      customer_name: 'Clínica Sol',
      project_description: 'Sitio web',
      total_amount: 15000,
      deposit_amount: 4500,
    });
  });

  it('genera un enlace público para que el cliente apruebe la cotización', async () => {
    mockAuthenticatedFetch();
    render(<App />);

    fireEvent.click(await screen.findByRole('button', { name: /Clínica Sol/ }));
    const dialog = screen.getByRole('dialog');
    fireEvent.click(within(dialog).getByRole('button', { name: 'Compartir con el cliente' }));

    expect(await within(dialog).findByLabelText('Enlace de aprobación')).toBeTruthy();
    expect((within(dialog).getByLabelText('Enlace de aprobación') as HTMLInputElement).value)
      .toBe(`${window.location.origin}/p/secure-share-token`);
    expect(within(dialog).getByText('Esperando a que tu cliente revise y acepte la propuesta.')).toBeTruthy();
  });

  it('permite aceptar la propuesta y muestra el QR CoDi desde la ruta pública', async () => {
    const paymentQr: PublicQuote = {
      customer_name: quote.customer_name,
      project_description: quote.project_description,
      total_amount: quote.total_amount,
      deposit_amount: quote.deposit_amount,
      status: 'approved',
      amount_paid: '0.00',
      project_started_at: null,
      payment_qr: {
        image_data: 'data:image/png;base64,qr-image',
        amount: quote.deposit_amount,
        expires_at: '2026-12-15T13:00:00Z',
      },
    };
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith('/payment-qr') || path.endsWith('/accept')) {
        return Promise.resolve({ ok: true, json: async () => paymentQr });
      }
      return Promise.resolve({
        ok: true,
        json: async () => ({
          ...paymentQr,
          status: 'sent',
          payment_qr: null,
        }),
      });
    });
    vi.stubGlobal('fetch', fetchMock);
    window.history.replaceState({}, '', '/p/secure-share-token');
    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Sitio web' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Aceptar y pagar anticipo' }));

    expect(await screen.findByRole('img', { name: 'Código QR CoDi para pagar $4,500.00' })).toBeTruthy();
    expect(screen.getByText(/Esta página se actualizará cuando Pey notifique la transferencia/)).toBeTruthy();
    expect(fetchMock.mock.calls.some(([url, options]) =>
      String(url).endsWith('/accept') && options?.method === 'POST',
    )).toBe(true);
    expect(fetchMock.mock.calls.some(([url, options]) =>
      String(url).endsWith('/payment-qr') && options?.method === 'POST',
    )).toBe(true);
  });

  it('inicia sesión y usa el token recibido para cargar el espacio', async () => {
    const session: AccessToken = {
      access_token: 'login-token',
      token_type: 'bearer',
      expires_in: 3600,
      user,
    };
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith('/api/health')) {
        return Promise.resolve({ ok: true, json: async () => ({ status: 'ok' }) });
      }
      if (path.endsWith('/api/v1/auth/login')) {
        return Promise.resolve({ ok: true, json: async () => session });
      }
      if (path.endsWith('/api/v1/users/me')) {
        return Promise.resolve({ ok: true, json: async () => user });
      }
      return Promise.resolve({ ok: true, json: async () => [] });
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<App />);

    fireEvent.change(await screen.findByLabelText('Correo electrónico'), {
      target: { value: 'mariana@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Contraseña'), {
      target: { value: 'clave-segura-123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Entrar a mi cuenta' }));

    expect(await screen.findByRole('heading', { name: 'Todo listo para avanzar, Mariana.' })).toBeTruthy();
    expect(localStorage.getItem(authStorageKey)).toBe('login-token');
    const loginRequest = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith('/api/v1/auth/login'),
    );
    expect(JSON.parse(String(loginRequest?.[1]?.body))).toEqual({
      email: 'mariana@example.com',
      password: 'clave-segura-123',
    });
    const quotesRequest = fetchMock.mock.calls.find(([url]) =>
      String(url).endsWith('/api/v1/quotes'),
    );
    expect(new Headers(quotesRequest?.[1]?.headers).get('Authorization')).toBe('Bearer login-token');
  });

  it('muestra errores de autenticación sin guardar una sesión', async () => {
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      if (String(input).endsWith('/api/health')) {
        return Promise.resolve({ ok: true, json: async () => ({ status: 'ok' }) });
      }
      return Promise.resolve({
        ok: false,
        status: 401,
        json: async () => ({ detail: 'Correo electrónico o contraseña incorrectos.' }),
      });
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<App />);

    fireEvent.change(await screen.findByLabelText('Correo electrónico'), {
      target: { value: 'mariana@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Contraseña'), {
      target: { value: 'contraseña-incorrecta' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Entrar a mi cuenta' }));

    expect((await screen.findByRole('alert')).textContent).toContain(
      'Correo electrónico o contraseña incorrectos.',
    );
    expect(screen.getByRole('heading', { name: 'Inicia sesión' })).toBeTruthy();
    expect(localStorage.getItem(authStorageKey)).toBeNull();
  });

  it('registra una cuenta y abre el espacio con la sesión devuelta por la API', async () => {
    const session: AccessToken = {
      access_token: 'fresh-token',
      token_type: 'bearer',
      expires_in: 3600,
      user,
    };
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL) => {
      const path = String(input);
      if (path.endsWith('/api/health')) {
        return Promise.resolve({ ok: true, json: async () => ({ status: 'ok' }) });
      }
      if (path.endsWith('/api/v1/users')) {
        return Promise.resolve({ ok: true, json: async () => user });
      }
      if (path.endsWith('/api/v1/auth/login')) {
        return Promise.resolve({ ok: true, json: async () => session });
      }
      if (path.endsWith('/api/v1/users/me')) {
        return Promise.resolve({ ok: true, json: async () => user });
      }
      return Promise.resolve({ ok: true, json: async () => [] });
    });
    vi.stubGlobal('fetch', fetchMock);
    render(<App />);

    fireEvent.click(await screen.findByRole('button', { name: 'Crea una cuenta' }));
    fireEvent.change(screen.getByLabelText('Nombre'), { target: { value: 'Mariana' } });
    fireEvent.change(screen.getByLabelText('Apellido'), { target: { value: 'Reyes' } });
    fireEvent.change(screen.getByLabelText('Correo electrónico'), { target: { value: 'mariana@example.com' } });
    fireEvent.change(screen.getByLabelText('Contraseña'), { target: { value: 'clave-segura-123' } });
    fireEvent.click(screen.getByRole('button', { name: 'Crear cuenta' }));

    expect(await screen.findByRole('heading', { name: 'Todo listo para avanzar, Mariana.' })).toBeTruthy();
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/api/v1/users'))).toBe(true);
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/api/v1/auth/login'))).toBe(true);
    expect(localStorage.getItem(authStorageKey)).toBe('fresh-token');
  });
});
