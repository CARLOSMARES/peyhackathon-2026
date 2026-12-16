import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react';
import { GlassButton } from '@/components/liquid-glass/glass-button';
import { GlassCard } from '@/components/liquid-glass/glass-card';
import { GlassTabs } from '@/components/liquid-glass/glass-tabs';
import { AuthScreen } from './AuthScreen';
import { PublicQuotePage } from './PublicQuotePage';
import {
  ApiError,
  apiRequest,
  authStorageKey,
  type AccessToken,
  type Quote as ApiQuote,
  type User,
} from './api';

type QuoteStatus = 'Borrador' | 'Enviada' | 'Aprobada' | 'Anticipo recibido';
type Screen = 'resumen' | 'cotizaciones' | 'proyectos';
type Filter = 'Todas' | 'Borrador' | 'Enviada' | 'Aprobada' | 'Anticipo';

type Quote = {
  id: string;
  client: string;
  project: string;
  amount: number;
  deposit: number;
  status: QuoteStatus;
  apiStatus: ApiQuote['status'];
  amountPaid: number;
  createdAt: string;
  initials: string;
  color: string;
  date: string;
};

const avatarColors = ['coral', 'violet', 'blue', 'green', 'amber'];

function mapQuote(quote: ApiQuote): Quote {
  const initials = quote.customer_name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase();
  const status: QuoteStatus = quote.status === 'draft'
    ? 'Borrador'
    : quote.status === 'sent'
      ? 'Enviada'
      : quote.status === 'approved'
        ? 'Aprobada'
        : 'Anticipo recibido';
  return {
    id: quote.id,
    client: quote.customer_name,
    project: quote.project_description,
    amount: Number(quote.total_amount),
    deposit: Number(quote.deposit_amount),
    amountPaid: Number(quote.amount_paid),
    status,
    apiStatus: quote.status,
    initials,
    color: avatarColors[quote.id.charCodeAt(0) % avatarColors.length],
    date: new Intl.DateTimeFormat('es-MX', {
      day: 'numeric',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(quote.created_at)),
    createdAt: quote.created_at,
  };
}

const filters: { value: Filter; label: string }[] = [
  { value: 'Todas', label: 'Todas' },
  { value: 'Borrador', label: 'Borradores' },
  { value: 'Enviada', label: 'Enviadas' },
  { value: 'Aprobada', label: 'Aprobadas' },
  { value: 'Anticipo', label: 'En marcha' },
];

const formatMoney = (value: number) =>
  new Intl.NumberFormat('es-MX', {
    style: 'currency',
    currency: 'MXN',
    maximumFractionDigits: 0,
  }).format(value);

function Icon({
  name,
  size = 20,
}: {
  name: 'home' | 'quote' | 'folder' | 'search' | 'plus' | 'arrow' | 'clock' | 'check' | 'sparkle' | 'close' | 'bell' | 'more';
  size?: number;
}) {
  const paths: Record<typeof name, ReactNode> = {
    home: <><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /></>,
    quote: <><path d="M8 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-3" /><path d="M8 3v4h4M8 3l4 4m5-2 4 4-9 9-4 1 1-4 8-10Z" /><path d="M8 12h3M8 16h2" /></>,
    folder: <><path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z" /><path d="M3 10h18" /></>,
    search: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 4.5 4.5" /></>,
    plus: <><path d="M12 5v14M5 12h14" /></>,
    arrow: <><path d="M5 12h14M13 6l6 6-6 6" /></>,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    check: <path d="m5 12 4 4L19 6" />,
    sparkle: <><path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z" /><path d="m19 16 .9 2.1L22 19l-2.1.9L19 22l-.9-2.1L16 19l2.1-.9L19 16Z" /></>,
    close: <><path d="m6 6 12 12M18 6 6 18" /></>,
    bell: <><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" /><path d="M10 21h4" /></>,
    more: <><circle cx="5" cy="12" r="1" /><circle cx="12" cy="12" r="1" /><circle cx="19" cy="12" r="1" /></>,
  };

  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      {paths[name]}
    </svg>
  );
}

function StatusPill({ status }: { status: QuoteStatus }) {
  const className = status === 'Anticipo recibido' ? 'paid' : status.toLowerCase().replace(' ', '-');
  return (
    <span className={`status-pill ${className}`}>
      <span className="status-dot" />
      {status}
    </span>
  );
}

function Avatar({ quote }: { quote: Quote }) {
  return <span className={`avatar ${quote.color}`}>{quote.initials}</span>;
}

export function App() {
  const shareToken = window.location.pathname.match(/^\/p\/([A-Za-z0-9_-]+)\/?$/)?.[1];
  return shareToken ? <PublicQuotePage token={shareToken} /> : <WorkspaceApp />;
}

function WorkspaceApp() {
  const [apiStatus, setApiStatus] = useState<'comprobando' | 'conectada' | 'sin conexión'>('comprobando');
  const [authStatus, setAuthStatus] = useState<'loading' | 'anonymous' | 'authenticated'>('loading');
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [sessionError, setSessionError] = useState('');
  const [quotes, setQuotes] = useState<Quote[]>([]);
  const [quotesLoading, setQuotesLoading] = useState(true);
  const [quotesError, setQuotesError] = useState('');
  const [quoteActionError, setQuoteActionError] = useState('');
  const [shareUrl, setShareUrl] = useState('');
  const [copyLabel, setCopyLabel] = useState('Copiar enlace');
  const [isSavingQuote, setIsSavingQuote] = useState(false);
  const [activeScreen, setActiveScreen] = useState<Screen>('resumen');
  const [filter, setFilter] = useState<Filter>('Todas');
  const [search, setSearch] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [clientName, setClientName] = useState('');
  const [projectName, setProjectName] = useState('');
  const [quoteAmount, setQuoteAmount] = useState('');
  const [depositAmount, setDepositAmount] = useState('');

  const loadQuotes = async (signal?: AbortSignal) => {
    const token = localStorage.getItem(authStorageKey);
    if (!token) return;
    try {
      const results = await apiRequest<ApiQuote[]>('/api/v1/quotes', { signal }, token);
      setQuotes(results.map(mapQuote));
      setQuotesError('');
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') return;
      setQuotesError(error instanceof Error ? error.message : 'No se pudieron cargar las cotizaciones.');
    } finally {
      setQuotesLoading(false);
    }
  };

  useEffect(() => {
    const controller = new AbortController();

    apiRequest<{ status: string }>('/api/health', { signal: controller.signal })
      .then(() => setApiStatus('conectada'))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return;
        setApiStatus('sin conexión');
      });

    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (authStatus !== 'authenticated') return;
    setQuotesLoading(true);
    const controller = new AbortController();
    void loadQuotes(controller.signal);
    return () => controller.abort();
  }, [authStatus]);

  useEffect(() => {
    let cancelled = false;
    const storedToken = localStorage.getItem(authStorageKey);
    if (!storedToken) {
      setAuthStatus('anonymous');
      return () => {
        cancelled = true;
      };
    }

    apiRequest<User>('/api/v1/users/me', {}, storedToken)
      .then((user) => {
        if (cancelled) return;
        setCurrentUser(user);
        setAuthStatus('authenticated');
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        if (error instanceof ApiError && error.status === 401) {
          localStorage.removeItem(authStorageKey);
        } else {
          setSessionError(
            error instanceof Error ? error.message : 'No se pudo validar la sesión.',
          );
        }
        setAuthStatus('anonymous');
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const handleAuthenticated = (session: AccessToken) => {
    localStorage.setItem(authStorageKey, session.access_token);
    setCurrentUser(session.user);
    setSessionError('');
    setAuthStatus('authenticated');
  };

  const logout = () => {
    localStorage.removeItem(authStorageKey);
    setCurrentUser(null);
    setQuotes([]);
    setSelectedId(null);
    setShareUrl('');
    setAuthStatus('anonymous');
  };

  const isAwaitingPayment = quotes.some((quote) => quote.apiStatus === 'approved');
  useEffect(() => {
    if (authStatus !== 'authenticated' || !isAwaitingPayment) return;
    const interval = window.setInterval(() => void loadQuotes(), 5000);
    return () => window.clearInterval(interval);
  }, [authStatus, isAwaitingPayment]);

  const fullName = `${currentUser?.first_name ?? ''} ${currentUser?.last_name ?? ''}`.trim();
  const initials = `${currentUser?.first_name?.[0] ?? ''}${currentUser?.last_name?.[0] ?? ''}`.toUpperCase();

  const selectedQuote = quotes.find((quote) => quote.id === selectedId) ?? null;
  const totalQuoted = quotes.reduce((total, quote) => total + quote.amount, 0);
  const activeProjects = quotes.filter((quote) => quote.status === 'Anticipo recibido').length;
  const pendingAdvance = quotes
    .filter((quote) => quote.apiStatus === 'approved')
    .reduce((total, quote) => total + Math.max(quote.deposit - quote.amountPaid, 0), 0);

  const visibleQuotes = useMemo(() => {
    const normalizedSearch = search.trim().toLocaleLowerCase('es-MX');
    return quotes.filter((quote) => {
      const matchesFilter =
        filter === 'Todas' ||
        (filter === 'Anticipo'
          ? quote.apiStatus === 'paid'
          : quote.status === filter);
      const matchesSearch =
        !normalizedSearch ||
        `${quote.client} ${quote.project} ${quote.id}`.toLocaleLowerCase('es-MX').includes(normalizedSearch);
      const matchesScreen =
        activeScreen !== 'proyectos' || quote.apiStatus === 'paid';
      return matchesFilter && matchesSearch && matchesScreen;
    });
  }, [activeScreen, filter, quotes, search]);

  const createQuote = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const amount = Number(quoteAmount);
    const deposit = Number(depositAmount);
    setQuoteActionError('');
    setIsSavingQuote(true);
    try {
      const token = localStorage.getItem(authStorageKey);
      if (!token) throw new Error('Tu sesión terminó. Inicia sesión de nuevo.');
      const created = await apiRequest<ApiQuote>('/api/v1/quotes', {
        method: 'POST',
        body: JSON.stringify({
          customer_name: clientName.trim(),
          project_description: projectName.trim(),
          total_amount: amount,
          deposit_amount: deposit,
        }),
      }, token);
      const newQuote = mapQuote(created);
      setQuotes((current) => [newQuote, ...current]);
      setFilter('Todas');
      setActiveScreen('cotizaciones');
      setSearch('');
      setIsCreateOpen(false);
      setClientName('');
      setProjectName('');
      setQuoteAmount('');
      setDepositAmount('');
      setSelectedId(newQuote.id);
    } catch (error) {
      setQuoteActionError(error instanceof Error ? error.message : 'No se pudo guardar la cotización.');
    } finally {
      setIsSavingQuote(false);
    }
  };

  const shareQuote = async (quote: Quote) => {
    setQuoteActionError('');
    setShareUrl('');
    setCopyLabel('Copiar enlace');
    setIsSavingQuote(true);
    try {
      const token = localStorage.getItem(authStorageKey);
      if (!token) throw new Error('Tu sesión terminó. Inicia sesión de nuevo.');
      const result = await apiRequest<{ share_token: string }>(
        `/api/v1/quotes/${quote.id}/share`,
        { method: 'POST' },
        token,
      );
      setShareUrl(`${window.location.origin}/p/${result.share_token}`);
      setQuotes((current) => current.map((item) =>
        item.id === quote.id ? { ...item, apiStatus: 'sent', status: 'Enviada' } : item,
      ));
    } catch (error) {
      setQuoteActionError(error instanceof Error ? error.message : 'No se pudo crear el enlace para compartir.');
    } finally {
      setIsSavingQuote(false);
    }
  };

  const copyShareUrl = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopyLabel('Enlace copiado');
    } catch {
      setCopyLabel('Selecciona y copia el enlace');
    }
  };

  const openNewQuote = () => {
    setIsCreateOpen(true);
    setClientName('');
    setProjectName('');
    setQuoteAmount('');
    setDepositAmount('');
  };

  const screenTitle = activeScreen === 'resumen' ? 'Resumen' : activeScreen === 'proyectos' ? 'Proyectos' : 'Cotizaciones';
  const tabValue = activeScreen === 'proyectos' ? 'Anticipo' : filter;

  useEffect(() => {
    setShareUrl('');
    setQuoteActionError('');
  }, [selectedId]);

  useEffect(() => {
    if (!selectedId && !isCreateOpen) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setSelectedId(null);
        setIsCreateOpen(false);
      }
    };
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, [isCreateOpen, selectedId]);

  if (authStatus === 'loading') {
    return <main className="auth-page"><p role="status">Comprobando tu sesión…</p></main>;
  }
  if (authStatus === 'anonymous') {
    return (
      <>
        {sessionError && <p className="session-error" role="alert">{sessionError}</p>}
        <AuthScreen onAuthenticated={handleAuthenticated} />
      </>
    );
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#" onClick={(event) => { event.preventDefault(); setActiveScreen('resumen'); }}>
          <span className="brand-mark">a<span>.</span></span>
          <span className="brand-word">arranca</span>
        </a>

        <div className="workspace-switcher">
          <span className="workspace-avatar">{initials}</span>
          <span className="workspace-copy"><strong>{fullName}</strong><small>Espacio personal</small></span>
          <span className="workspace-chevron">⌄</span>
        </div>

        <p className="nav-caption">ESPACIO DE TRABAJO</p>
        <nav className="main-nav" aria-label="Navegación principal">
          <button className={activeScreen === 'resumen' ? 'nav-item active' : 'nav-item'} onClick={() => setActiveScreen('resumen')}>
            <Icon name="home" /><span>Resumen</span>
          </button>
          <button className={activeScreen === 'cotizaciones' ? 'nav-item active' : 'nav-item'} onClick={() => setActiveScreen('cotizaciones')}>
            <Icon name="quote" /><span>Cotizaciones</span><span className="nav-count">{quotes.length}</span>
          </button>
          <button className={activeScreen === 'proyectos' ? 'nav-item active' : 'nav-item'} onClick={() => { setFilter('Anticipo'); setActiveScreen('proyectos'); }}>
            <Icon name="folder" /><span>Proyectos</span>
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="plan-card">
            <span className="plan-icon"><Icon name="sparkle" size={17} /></span>
            <strong>Tu negocio, en marcha</strong>
            <p>Las cotizaciones aprobadas se convierten en proyectos.</p>
            <button onClick={openNewQuote}>Crear cotización <Icon name="arrow" size={15} /></button>
          </div>
          <div className="profile-button">
            <span className="profile-avatar">{initials}</span>
            <span><strong>{fullName}</strong><small>{currentUser?.email}</small></span>
            <button type="button" className="logout-button" onClick={logout}>Salir</button>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumbs"><span>{fullName}</span><span className="breadcrumb-slash">/</span><strong>{screenTitle}</strong></div>
          <div className="topbar-actions">
            <span className={`api-indicator ${apiStatus === 'conectada' ? 'online' : apiStatus === 'sin conexión' ? 'offline' : ''}`} role="status">
              <span /> API {apiStatus}
            </span>
            <span className="demo-label">CoDi · PEY</span>
            <span className="icon-button notification-button" aria-hidden="true"><Icon name="bell" size={19} /><i /></span>
            <span className="topbar-avatar">{initials}</span>
          </div>
        </header>

        <div className="page-content">
          <section className="welcome-row">
            <div>
              <p className="date-label">{new Intl.DateTimeFormat('es-MX', { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date())}</p>
              <h1>{activeScreen === 'resumen' ? `Todo listo para avanzar, ${currentUser?.first_name ?? ''}.` : screenTitle}</h1>
              <p className="page-subtitle">
                {activeScreen === 'resumen' && 'Tus cotizaciones se convierten en trabajo real.'}
                {activeScreen === 'cotizaciones' && 'Crea, comparte y da seguimiento a tus propuestas.'}
                {activeScreen === 'proyectos' && 'El trabajo que ya arrancó con un anticipo confirmado.'}
              </p>
            </div>
            <GlassButton
              material="tinted"
              size="md"
              className="new-quote-button"
              icon={<Icon name="plus" size={18} />}
              iconPosition="start"
              onClick={openNewQuote}
            >
              Nueva cotización
            </GlassButton>
          </section>

          {activeScreen !== 'proyectos' && (
            <section className="metrics-grid" aria-label="Resumen de actividad">
              <GlassCard className="metric-card metric-primary" role="group" aria-label="Valor cotizado">
                <div className="metric-topline"><span>VALOR COTIZADO</span><span className="metric-icon blue"><Icon name="quote" size={17} /></span></div>
                <strong className="metric-value">{formatMoney(totalQuoted)}</strong>
                <div className="metric-bottom"><span>en {quotes.length} cotizaciones</span><span className="metric-note">Guardado en tu cuenta</span></div>
              </GlassCard>
              <GlassCard className="metric-card" role="group" aria-label="Por cobrar">
                <div className="metric-topline"><span>ANTICIPOS POR COBRAR</span><span className="metric-icon orange"><Icon name="clock" size={17} /></span></div>
                <strong className="metric-value">{formatMoney(pendingAdvance)}</strong>
                <div className="metric-bottom"><span>pendiente de confirmación CoDi</span><span className="metric-note">{quotes.filter((quote) => quote.apiStatus === 'approved').length} anticipos</span></div>
              </GlassCard>
              <GlassCard className="metric-card" role="group" aria-label="Proyectos en marcha">
                <div className="metric-topline"><span>PROYECTOS EN MARCHA</span><span className="metric-icon green"><Icon name="check" size={18} /></span></div>
                <strong className="metric-value">{String(activeProjects).padStart(2, '0')}</strong>
                <div className="metric-bottom"><span>anticipo confirmado</span><span className="metric-note positive">● En ejecución</span></div>
              </GlassCard>
            </section>
          )}

          {activeScreen === 'resumen' && (
            <section className="dashboard-grid">
              <div className="content-panel quotes-panel">
                <div className="panel-heading">
                  <div><h2>Actividad reciente</h2><p>El siguiente paso de cada propuesta.</p></div>
                  <button className="text-link" onClick={() => setActiveScreen('cotizaciones')}>Ver todas <Icon name="arrow" size={15} /></button>
                </div>
                {quotesLoading
                  ? <p className="data-loading" role="status">Cargando tus cotizaciones…</p>
                  : <QuoteList quotes={quotes.slice(0, 4)} onSelect={setSelectedId} compact />}
                {quotesError && <p className="auth-error" role="alert">{quotesError} <button className="inline-retry" onClick={() => void loadQuotes()}>Reintentar</button></p>}
                <div className="demo-note"><span className="note-dot" /> Cotizaciones guardadas en tu cuenta</div>
              </div>
              <div className="content-panel flow-panel">
                <div className="panel-heading"><div><h2>De cotización a proyecto</h2><p>Un flujo, sin pasos perdidos.</p></div><span className="flow-icon"><Icon name="sparkle" size={19} /></span></div>
                <div className="flow-steps">
                  <div className="flow-step complete"><span className="step-marker"><Icon name="check" size={13} /></span><span><strong>Cotización aprobada</strong><small>El cliente acepta la propuesta</small></span><span className="step-state">LISTO</span></div>
                  <span className="step-connector" />
                  <div className="flow-step current"><span className="step-marker"><Icon name="clock" size={13} /></span><span><strong>Anticipo por CoDi</strong><small>El cliente escanea el QR de Pey</small></span><span className="step-state">SIGUIENTE</span></div>
                  <span className="step-connector" />
                  <div className="flow-step"><span className="step-marker"><Icon name="folder" size={13} /></span><span><strong>Proyecto en marcha</strong><small>El trabajo inicia al confirmar el pago</small></span></div>
                </div>
                <div className="flow-footer"><span>El proyecto se activa solo al confirmar el anticipo.</span><Icon name="arrow" size={16} /></div>
              </div>
            </section>
          )}

          {(activeScreen === 'cotizaciones' || activeScreen === 'proyectos') && (
            <section className="content-panel full-list-panel">
              <div className="list-toolbar">
                <div className="filter-tabs">
                  <GlassTabs
                    aria-label="Filtrar cotizaciones"
                    size="md"
                    value={tabValue}
                    onValueChange={(value) => {
                      setFilter(value);
                      if (activeScreen === 'proyectos' && value !== 'Anticipo') setActiveScreen('cotizaciones');
                    }}
                    options={filters}
                  />
                </div>
                <label className="search-field">
                  <Icon name="search" size={17} />
                  <input aria-label="Buscar cotizaciones" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Buscar cliente o proyecto" />
                  {search && <button aria-label="Limpiar búsqueda" onClick={() => setSearch('')}><Icon name="close" size={15} /></button>}
                </label>
              </div>
              {quotesLoading
                ? <p className="data-loading" role="status">Cargando tus cotizaciones…</p>
                : <QuoteList quotes={visibleQuotes} onSelect={setSelectedId} emptyMessage={activeScreen === 'proyectos' ? 'Los proyectos aparecerán después de confirmar un anticipo.' : 'Crea tu primera cotización para empezar.'} />}
              {quotesError && <p className="auth-error" role="alert">{quotesError} <button className="inline-retry" onClick={() => void loadQuotes()}>Reintentar</button></p>}
              <div className="demo-note"><span className="note-dot" /> Actualización automática al confirmar pagos</div>
            </section>
          )}

          <footer className="page-footer"><span>ARRANCA <span className="footer-dot">·</span> QUOTE. APPROVE. START.</span><span>Las buenas ideas empiezan con una conversación.</span></footer>
        </div>
      </main>

      {selectedQuote && (
        <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setSelectedId(null); }}>
          <section className="quote-dialog" role="dialog" aria-modal="true" aria-labelledby="quote-dialog-title">
            <button className="dialog-close" aria-label="Cerrar" onClick={() => setSelectedId(null)}><Icon name="close" size={19} /></button>
            <div className="dialog-kicker">AR-{selectedQuote.id.slice(0, 6).toUpperCase()} <span>·</span> COTIZACIÓN</div>
            <div className="dialog-client"><Avatar quote={selectedQuote} /><div><h2 id="quote-dialog-title">{selectedQuote.client}</h2><p>{selectedQuote.project}</p></div></div>
            <StatusPill status={selectedQuote.status} />
            <div className="quote-amounts"><div><span>INVERSIÓN TOTAL</span><strong>{formatMoney(selectedQuote.amount)}</strong></div><div><span>ANTICIPO PARA INICIAR</span><strong>{formatMoney(selectedQuote.deposit)}</strong></div></div>
            <div className="demo-callout"><Icon name="sparkle" size={17} /><span><strong>Confirmación automática</strong><br />El proyecto solo se activa cuando el webhook firmado de Pey confirma el anticipo.</span></div>
            {selectedQuote.amountPaid > 0 && (
              <p className="payment-progress">
                Recibido {formatMoney(selectedQuote.amountPaid)} de {formatMoney(selectedQuote.deposit)}
              </p>
            )}
            <div className="dialog-actions">
              {(selectedQuote.apiStatus === 'draft' || selectedQuote.apiStatus === 'sent') && (
                <GlassButton material="tinted" className="dialog-primary" onClick={() => void shareQuote(selectedQuote)}>
                  {isSavingQuote ? 'Generando enlace…' : selectedQuote.apiStatus === 'draft' ? 'Compartir con el cliente' : 'Generar nuevo enlace'}
                  <Icon name="arrow" size={16} />
                </GlassButton>
              )}
              {shareUrl && (
                <div className="share-link">
                  <label htmlFor="share-link-input">Enlace de aprobación</label>
                  <div>
                    <input id="share-link-input" readOnly value={shareUrl} onFocus={(event) => event.currentTarget.select()} />
                    <button type="button" onClick={() => void copyShareUrl()}>{copyLabel}</button>
                  </div>
                </div>
              )}
              {selectedQuote.apiStatus === 'sent' && <p className="quote-state-note">Esperando a que tu cliente revise y acepte la propuesta.</p>}
              {selectedQuote.apiStatus === 'approved' && <p className="quote-state-note">Cotización aceptada. Esperando la confirmación del anticipo por CoDi.</p>}
              {selectedQuote.status === 'Anticipo recibido' && <span className="project-started"><span className="project-check"><Icon name="check" size={14} /></span>Proyecto iniciado al confirmar el anticipo</span>}
            </div>
            {quoteActionError && <p className="auth-error" role="alert">{quoteActionError}</p>}
          </section>
        </div>
      )}

      {isCreateOpen && (
        <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setIsCreateOpen(false); }}>
          <section className="quote-dialog create-dialog" role="dialog" aria-modal="true" aria-labelledby="create-dialog-title">
            <button className="dialog-close" aria-label="Cerrar" onClick={() => setIsCreateOpen(false)}><Icon name="close" size={19} /></button>
            <div className="dialog-kicker">EMPIEZA ALGO BUENO</div>
            <h2 id="create-dialog-title">Nueva cotización</h2>
            <p className="create-intro">Prepara la propuesta y comparte un enlace para que tu cliente la acepte.</p>
            <form className="quote-form" onSubmit={createQuote}>
              <label>Nombre del cliente<input required autoFocus value={clientName} onChange={(event) => setClientName(event.target.value)} placeholder="Ej. Clínica Dentalia" /></label>
              <label>¿Qué proyecto necesita?<input required value={projectName} onChange={(event) => setProjectName(event.target.value)} placeholder="Ej. Página web para clínica" /></label>
              <div className="amount-fields">
                <label>Inversión total <span className="input-prefix"><span>$</span><input aria-label="Inversión total en MXN" required type="number" min="0.01" max="1000000" step="0.01" value={quoteAmount} onChange={(event) => setQuoteAmount(event.target.value)} placeholder="12,000.00" /></span></label>
                <label>Anticipo <span className="input-prefix"><span>$</span><input aria-label="Anticipo en MXN" required type="number" min="0.01" max={quoteAmount || 1000000} step="0.01" value={depositAmount} onChange={(event) => setDepositAmount(event.target.value)} placeholder="3,000.00" /></span></label>
              </div>
              <p className="form-hint">El proyecto se activa automáticamente cuando el pago del anticipo se confirma.</p>
              {quoteActionError && <p className="auth-error" role="alert">{quoteActionError}</p>}
              <GlassButton type="submit" disabled={isSavingQuote} material="tinted" className="dialog-primary create-submit"><Icon name="plus" size={17} /> {isSavingQuote ? 'Guardando…' : 'Crear borrador'}</GlassButton>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}

function QuoteList({
  quotes,
  onSelect,
  compact = false,
  emptyMessage,
}: {
  quotes: Quote[];
  onSelect: (id: string) => void;
  compact?: boolean;
  emptyMessage?: string;
}) {
  if (!quotes.length) {
    return <div className="empty-state"><span className="empty-icon"><Icon name="quote" size={21} /></span><strong>Todo está al día</strong><p>{emptyMessage ?? 'Crea una cotización para empezar.'}</p></div>;
  }

  return (
    <div className={`quote-list ${compact ? 'compact' : ''}`}>
      {!compact && <div className="quote-list-header"><span>CLIENTE</span><span>ESTADO</span><span>INVERSIÓN</span><span>FECHA</span><span /></div>}
      {quotes.map((quote) => (
        <button className="quote-row" key={quote.id} onClick={() => onSelect(quote.id)}>
          <span className="quote-client"><Avatar quote={quote} /><span className="client-info"><strong>{quote.client}</strong><small>{quote.project} <span className="quote-reference">· AR-{quote.id.slice(0, 6).toUpperCase()}</span></small></span></span>
          <span className="quote-status"><StatusPill status={quote.status} /></span>
          <span className="quote-money"><strong>{formatMoney(quote.amount)}</strong><small>Anticipo {formatMoney(quote.deposit)}</small></span>
          <span className="quote-date">{quote.date}</span>
          <span className="quote-action" aria-hidden="true"><Icon name="arrow" size={16} /></span>
        </button>
      ))}
    </div>
  );
}
