import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';

describe('App', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('muestra la página y refleja el estado de la API', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: 'ok' })
    }));

    render(<App />);

    expect(screen.getByRole('heading', { name: 'Hola, Peyhackathon' })).toBeTruthy();
    expect(await screen.findByText('API: conectado')).toBeTruthy();
  });
});
