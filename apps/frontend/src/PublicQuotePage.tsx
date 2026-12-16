import { useCallback, useEffect, useState } from 'react';
import { apiRequest, type PublicQuote } from './api';

const money = (amount: string | number) =>
  new Intl.NumberFormat('es-MX', {
    style: 'currency',
    currency: 'MXN',
    minimumFractionDigits: 2,
  }).format(Number(amount));

export function PublicQuotePage({ token }: { token: string }) {
  const [quote, setQuote] = useState<PublicQuote | null>(null);
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isWorking, setIsWorking] = useState(false);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const current = await apiRequest<PublicQuote>(
        `/api/v1/public/quotes/${encodeURIComponent(token)}`,
        { signal },
      );
      setQuote(current);
      setError('');
    } catch (requestError) {
      if (requestError instanceof DOMException && requestError.name === 'AbortError') return;
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'No se pudo cargar la cotización.',
      );
    } finally {
      setIsLoading(false);
    }
  }, [token]);

  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    return () => controller.abort();
  }, [refresh]);

  useEffect(() => {
    if (quote?.status !== 'approved') return;
    const interval = window.setInterval(() => void refresh(), 5000);
    return () => window.clearInterval(interval);
  }, [quote?.status, refresh]);

  const acceptAndRequestQr = async () => {
    setError('');
    setIsWorking(true);
    try {
      const accepted = await apiRequest<PublicQuote>(
        `/api/v1/public/quotes/${encodeURIComponent(token)}/accept`,
        { method: 'POST' },
      );
      setQuote(accepted);
      if (accepted.status !== 'paid') {
        const withQr = await apiRequest<PublicQuote>(
          `/api/v1/public/quotes/${encodeURIComponent(token)}/payment-qr`,
          { method: 'POST' },
        );
        setQuote(withQr);
      }
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'No se pudo procesar la aceptación.',
      );
      await refresh();
    } finally {
      setIsWorking(false);
    }
  };

  const requestQr = async () => {
    setError('');
    setIsWorking(true);
    try {
      const updated = await apiRequest<PublicQuote>(
        `/api/v1/public/quotes/${encodeURIComponent(token)}/payment-qr`,
        { method: 'POST' },
      );
      setQuote(updated);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'No se pudo crear el QR.');
    } finally {
      setIsWorking(false);
    }
  };

  const statusLabel = quote?.status === 'sent'
    ? 'Propuesta para revisar'
    : quote?.status === 'paid'
      ? 'Anticipo confirmado'
      : quote?.status === 'approved'
        ? 'Aceptada · esperando anticipo'
        : 'Cotización';

  return (
    <main className="public-quote-page">
      <article className="public-quote-card">
        <a className="auth-brand" href="/" aria-label="Arranca">
          <span className="brand-mark">a<span>.</span></span>
          <span className="brand-word">arranca</span>
        </a>
        {isLoading ? (
          <p className="public-quote-loading" role="status">Cargando cotización…</p>
        ) : !quote ? (
          <section className="public-quote-message" role="alert">
            <h1>No encontramos esta cotización</h1>
            <p>{error || 'El enlace puede haber sido reemplazado. Pídele a tu proveedor uno nuevo.'}</p>
          </section>
        ) : (
          <>
            <p className="auth-eyebrow">{statusLabel.toUpperCase()}</p>
            <h1>{quote.project_description}</h1>
            <p className="public-quote-customer">Preparada para {quote.customer_name}</p>

            <dl className="public-quote-amounts">
              <div><dt>Inversión total</dt><dd>{money(quote.total_amount)}</dd></div>
              <div><dt>Anticipo para arrancar</dt><dd>{money(quote.deposit_amount)}</dd></div>
            </dl>

            {quote.status === 'sent' && (
              <>
                <p className="public-quote-copy">
                  Al aceptar, se generará una solicitud de pago CoDi para el anticipo.
                  El trabajo comienza cuando el pago se confirma.
                </p>
                <button className="auth-submit" disabled={isWorking} onClick={acceptAndRequestQr}>
                  {isWorking ? 'Preparando…' : 'Aceptar y pagar anticipo'}
                </button>
              </>
            )}

            {quote.status === 'approved' && (
              <section className="public-payment" aria-live="polite">
                {Number(quote.amount_paid) > 0 && (
                  <p className="payment-progress">
                    Recibido {money(quote.amount_paid)} de {money(quote.deposit_amount)}
                  </p>
                )}
                {quote.payment_qr ? (
                  <>
                    <img
                      className="codi-qr-image"
                      src={quote.payment_qr.image_data}
                      alt={`Código QR CoDi para pagar ${money(quote.payment_qr.amount)}`}
                    />
                    <p className="public-quote-copy">
                      Escanea el código con la app de tu banco y confirma el pago.
                      Esta página se actualizará cuando Pey notifique la transferencia.
                    </p>
                    <p className="qr-expiration">
                      Válido hasta {new Intl.DateTimeFormat('es-MX', {
                        dateStyle: 'medium',
                        timeStyle: 'short',
                      }).format(new Date(quote.payment_qr.expires_at))}
                    </p>
                  </>
                ) : (
                  <>
                    <p className="public-quote-copy">
                      La cotización está aceptada. Genera un código CoDi para pagar el anticipo.
                    </p>
                    <button className="auth-submit" disabled={isWorking} onClick={requestQr}>
                      {isWorking ? 'Generando código…' : 'Generar código QR CoDi'}
                    </button>
                  </>
                )}
              </section>
            )}

            {quote.status === 'paid' && (
              <section className="payment-confirmed" role="status">
                <span aria-hidden="true">✓</span>
                <strong>¡El proyecto ya puede arrancar!</strong>
                <p>
                  Pey confirmó el anticipo de {money(quote.amount_paid)}.
                  El equipo recibió la notificación de pago.
                </p>
                {Number(quote.amount_paid) > Number(quote.deposit_amount) && (
                  <small>
                    El pago recibido supera el anticipo en{' '}
                    {money(Number(quote.amount_paid) - Number(quote.deposit_amount))}.
                    Contacta al proveedor para revisar el excedente.
                  </small>
                )}
              </section>
            )}
          </>
        )}
        {error && quote && <p className="auth-error" role="alert">{error}</p>}
        <p className="auth-security">Pago CoDi procesado por el API de Pey. Nunca compartas tus claves bancarias.</p>
      </article>
    </main>
  );
}
