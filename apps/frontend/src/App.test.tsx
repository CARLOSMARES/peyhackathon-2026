import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from './App';

describe('App', () => {
  beforeEach(() => {
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('muestra el tablero y refleja el estado de la API', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: 'ok' })
    }));

    render(<App />);

    expect(screen.getByRole('heading', { name: 'Todo listo para avanzar, Mariana.' })).toBeTruthy();
    expect(await screen.findByText('API conectada')).toBeTruthy();
    expect(screen.getByText('Datos de ejemplo · los cambios no se guardan en la API')).toBeTruthy();
  });

  it('crea un borrador de cotización en el modo demostración', () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: 'ok' }) }));
    render(<App />);

    fireEvent.click(screen.getByRole('button', { name: 'Nueva cotización' }));
    fireEvent.change(screen.getByLabelText('Nombre del cliente'), { target: { value: 'Clínica Sol' } });
    fireEvent.change(screen.getByLabelText('¿Qué proyecto necesita?'), { target: { value: 'Sitio web' } });
    fireEvent.change(screen.getByLabelText('Inversión total en MXN'), { target: { value: '15000' } });
    fireEvent.change(screen.getByLabelText('Anticipo en MXN'), { target: { value: '4500' } });
    fireEvent.click(screen.getByRole('button', { name: 'Crear borrador' }));

    expect(screen.getByRole('heading', { name: 'Clínica Sol' })).toBeTruthy();
    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByText('Sitio web')).toBeTruthy();
    expect(within(dialog).getByText('Borrador')).toBeTruthy();
  });

  it('activa un proyecto solo después de confirmar el anticipo', () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: 'ok' }) }));
    render(<App />);

    fireEvent.click(screen.getByRole('button', { name: /Cotizaciones/ }));
    fireEvent.click(screen.getByRole('button', { name: /Dentalia/ }));
    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByText('Aprobada')).toBeTruthy();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Simular anticipo confirmado' }));

    expect(within(dialog).getByText('Anticipo recibido')).toBeTruthy();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Cerrar' }));
    fireEvent.click(screen.getByRole('button', { name: 'Proyectos' }));

    expect(screen.getByRole('button', { name: /Dentalia/ })).toBeTruthy();
  });
});
