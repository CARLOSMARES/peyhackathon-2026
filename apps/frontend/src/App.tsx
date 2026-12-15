import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react';
import { GlassButton } from '@/components/liquid-glass/glass-button';
import { GlassCard } from '@/components/liquid-glass/glass-card';
import { GlassTabs } from '@/components/liquid-glass/glass-tabs';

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
  initials: string;
  color: string;
  date: string;
};

const initialQuotes: Quote[] = [
  { id: 'AR-024', client: 'Marea Café', project: 'Sitio web y menú digital', amount: 28500, deposit: 8500, status: 'Anticipo recibido', initials: 'MC', color: 'coral', date: 'Hoy, 10:42' },
  { id: 'AR-023', client: 'Flor de Sal', project: 'Identidad de marca', amount: 18900, deposit: 5700, status: 'Enviada', initials: 'FS', color: 'violet', date: 'Ayer, 16:20' },
  { id: 'AR-022', client: 'Dentalia', project: 'Página web para clínica', amount: 12000, deposit: 3000, status: 'Aprobada', initials: 'D', color: 'blue', date: 'Ayer, 12:08' },
  { id: 'AR-021', client: 'Casa Olivo', project: 'Tienda en línea', amount: 45000, deposit: 13500, status: 'Borrador', initials: 'CO', color: 'green', date: '12 dic, 2026' },
  { id: 'AR-020', client: 'Nube Studio', project: 'Campaña de lanzamiento', amount: 9800, deposit: 2900, status: 'Anticipo recibido', initials: 'NS', color: 'amber', date: '11 dic, 2026' },
];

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
  const [apiStatus, setApiStatus] = useState<'comprobando' | 'conectada' | 'sin conexión'>('comprobando');
  const [quotes, setQuotes] = useState(initialQuotes);
  const [activeScreen, setActiveScreen] = useState<Screen>('resumen');
  const [filter, setFilter] = useState<Filter>('Todas');
  const [search, setSearch] = useState('');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [clientName, setClientName] = useState('');
  const [projectName, setProjectName] = useState('');
  const [quoteAmount, setQuoteAmount] = useState('');
  const [depositAmount, setDepositAmount] = useState('');

  useEffect(() => {
    const apiUrl = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';
    const controller = new AbortController();

    fetch(`${apiUrl}/api/health`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`API respondió ${response.status}`);
        return response.json();
      })
      .then(() => setApiStatus('conectada'))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return;
        setApiStatus('sin conexión');
      });

    return () => controller.abort();
  }, []);

  const selectedQuote = quotes.find((quote) => quote.id === selectedId) ?? null;
  const totalQuoted = quotes.reduce((total, quote) => total + quote.amount, 0);
  const activeProjects = quotes.filter((quote) => quote.status === 'Anticipo recibido').length;
  const pendingAdvance = quotes
    .filter((quote) => quote.status === 'Aprobada')
    .reduce((total, quote) => total + quote.deposit, 0);

  const visibleQuotes = useMemo(() => {
    const normalizedSearch = search.trim().toLocaleLowerCase('es-MX');
    return quotes.filter((quote) => {
      const matchesFilter =
        filter === 'Todas' ||
        (filter === 'Anticipo' ? quote.status === 'Anticipo recibido' : quote.status === filter);
      const matchesSearch =
        !normalizedSearch ||
        `${quote.client} ${quote.project} ${quote.id}`.toLocaleLowerCase('es-MX').includes(normalizedSearch);
      const matchesScreen =
        activeScreen !== 'proyectos' || quote.status === 'Anticipo recibido';
      return matchesFilter && matchesSearch && matchesScreen;
    });
  }, [activeScreen, filter, quotes, search]);

  const updateQuoteStatus = (id: string, status: QuoteStatus) => {
    setQuotes((current) => current.map((quote) => (quote.id === id ? { ...quote, status } : quote)));
  };

  const createQuote = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const amount = Number(quoteAmount);
    const deposit = Number(depositAmount);
    if (!clientName.trim() || !projectName.trim() || !Number.isFinite(amount) || !Number.isFinite(deposit) || amount <= 0 || deposit <= 0 || deposit > amount) return;

    const newQuote: Quote = {
      id: `AR-${String(25 + quotes.length - initialQuotes.length).padStart(3, '0')}`,
      client: clientName.trim(),
      project: projectName.trim(),
      amount,
      deposit,
      status: 'Borrador',
      initials: clientName.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase(),
      color: 'blue',
      date: 'Ahora',
    };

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

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#" onClick={(event) => { event.preventDefault(); setActiveScreen('resumen'); }}>
          <span className="brand-mark">a<span>.</span></span>
          <span className="brand-word">arranca</span>
        </a>

        <div className="workspace-switcher">
          <span className="workspace-avatar">M</span>
          <span className="workspace-copy"><strong>Estudio Marea</strong><small>Plan profesional</small></span>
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
            <span className="profile-avatar">MR</span>
            <span><strong>Mariana Reyes</strong><small>Administradora</small></span>
            <Icon name="more" size={18} />
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumbs"><span>Estudio Marea</span><span className="breadcrumb-slash">/</span><strong>{screenTitle}</strong></div>
          <div className="topbar-actions">
            <span className={`api-indicator ${apiStatus === 'conectada' ? 'online' : apiStatus === 'sin conexión' ? 'offline' : ''}`} role="status">
              <span /> API {apiStatus}
            </span>
            <span className="demo-label">MODO DEMO</span>
            <span className="icon-button notification-button" aria-hidden="true"><Icon name="bell" size={19} /><i /></span>
            <span className="topbar-avatar">MR</span>
          </div>
        </header>

        <div className="page-content">
          <section className="welcome-row">
            <div>
              <p className="date-label">{new Intl.DateTimeFormat('es-MX', { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date())}</p>
              <h1>{activeScreen === 'resumen' ? 'Todo listo para avanzar, Mariana.' : screenTitle}</h1>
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
                <div className="metric-bottom"><span>en propuestas activas</span><span className="metric-change"><span>↗</span> +12.8%</span></div>
                <span className="metric-sparkline" aria-hidden="true"><i /><i /><i /><i /><i /><i /><i /><i /><i /><i /><i /></span>
              </GlassCard>
              <GlassCard className="metric-card" role="group" aria-label="Por cobrar">
                <div className="metric-topline"><span>ANTICIPOS POR COBRAR</span><span className="metric-icon orange"><Icon name="clock" size={17} /></span></div>
                <strong className="metric-value">{formatMoney(pendingAdvance)}</strong>
                <div className="metric-bottom"><span>cuando el cliente confirme</span><span className="metric-note">1 aprobación</span></div>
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
                <QuoteList quotes={quotes.slice(0, 4)} onSelect={setSelectedId} compact />
                <div className="demo-note"><span className="note-dot" /> Datos de ejemplo · los cambios no se guardan en la API</div>
              </div>
              <div className="content-panel flow-panel">
                <div className="panel-heading"><div><h2>De cotización a proyecto</h2><p>Un flujo, sin pasos perdidos.</p></div><span className="flow-icon"><Icon name="sparkle" size={19} /></span></div>
                <div className="flow-steps">
                  <div className="flow-step complete"><span className="step-marker"><Icon name="check" size={13} /></span><span><strong>Cotización aprobada</strong><small>El cliente acepta la propuesta</small></span><span className="step-state">LISTO</span></div>
                  <span className="step-connector" />
                  <div className="flow-step current"><span className="step-marker"><Icon name="clock" size={13} /></span><span><strong>Anticipo por CoDi</strong><small>Pago seguro con pey</small></span><span className="step-state">SIGUIENTE</span></div>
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
              <QuoteList quotes={visibleQuotes} onSelect={setSelectedId} emptyMessage={activeScreen === 'proyectos' ? 'Los proyectos aparecerán después de confirmar un anticipo.' : 'No encontramos cotizaciones con esos filtros.'} />
              <div className="demo-note"><span className="note-dot" /> Datos de ejemplo · los cambios no se guardan en la API</div>
            </section>
          )}

          <footer className="page-footer"><span>ARRANCA <span className="footer-dot">·</span> QUOTE. APPROVE. START.</span><span>Las buenas ideas empiezan con una conversación.</span></footer>
        </div>
      </main>

      {selectedQuote && (
        <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setSelectedId(null); }}>
          <section className="quote-dialog" role="dialog" aria-modal="true" aria-labelledby="quote-dialog-title">
            <button className="dialog-close" aria-label="Cerrar" onClick={() => setSelectedId(null)}><Icon name="close" size={19} /></button>
            <div className="dialog-kicker">{selectedQuote.id} <span>·</span> COTIZACIÓN</div>
            <div className="dialog-client"><Avatar quote={selectedQuote} /><div><h2 id="quote-dialog-title">{selectedQuote.client}</h2><p>{selectedQuote.project}</p></div></div>
            <StatusPill status={selectedQuote.status} />
            <div className="quote-amounts"><div><span>INVERSIÓN TOTAL</span><strong>{formatMoney(selectedQuote.amount)}</strong></div><div><span>ANTICIPO · 30%</span><strong>{formatMoney(selectedQuote.deposit)}</strong></div></div>
            <div className="demo-callout"><Icon name="sparkle" size={17} /><span><strong>Demostración interactiva</strong><br />Los cambios de estado son locales; no se envía una cotización ni se procesa ningún pago real.</span></div>
            <div className="dialog-actions">
              {selectedQuote.status === 'Borrador' && <GlassButton material="tinted" className="dialog-primary" onClick={() => updateQuoteStatus(selectedQuote.id, 'Enviada')}>Simular envío al cliente <Icon name="arrow" size={16} /></GlassButton>}
              {selectedQuote.status === 'Enviada' && <GlassButton material="tinted" className="dialog-primary" onClick={() => updateQuoteStatus(selectedQuote.id, 'Aprobada')}>Simular aprobación <Icon name="check" size={16} /></GlassButton>}
              {selectedQuote.status === 'Aprobada' && <GlassButton material="tinted" className="dialog-primary" onClick={() => updateQuoteStatus(selectedQuote.id, 'Anticipo recibido')}>Simular anticipo confirmado <Icon name="check" size={16} /></GlassButton>}
              {selectedQuote.status === 'Anticipo recibido' && <span className="project-started"><span className="project-check"><Icon name="check" size={14} /></span>Proyecto iniciado al confirmar el anticipo</span>}
            </div>
          </section>
        </div>
      )}

      {isCreateOpen && (
        <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setIsCreateOpen(false); }}>
          <section className="quote-dialog create-dialog" role="dialog" aria-modal="true" aria-labelledby="create-dialog-title">
            <button className="dialog-close" aria-label="Cerrar" onClick={() => setIsCreateOpen(false)}><Icon name="close" size={19} /></button>
            <div className="dialog-kicker">EMPIEZA ALGO BUENO</div>
            <h2 id="create-dialog-title">Nueva cotización</h2>
            <p className="create-intro">Prepara una propuesta para revisar con tu cliente.</p>
            <form className="quote-form" onSubmit={createQuote}>
              <label>Nombre del cliente<input required autoFocus value={clientName} onChange={(event) => setClientName(event.target.value)} placeholder="Ej. Clínica Dentalia" /></label>
              <label>¿Qué proyecto necesita?<input required value={projectName} onChange={(event) => setProjectName(event.target.value)} placeholder="Ej. Página web para clínica" /></label>
              <div className="amount-fields">
                <label>Inversión total <span className="input-prefix"><span>$</span><input aria-label="Inversión total en MXN" required type="number" min="1" step="1" value={quoteAmount} onChange={(event) => setQuoteAmount(event.target.value)} placeholder="12,000" /></span></label>
                <label>Anticipo <span className="input-prefix"><span>$</span><input aria-label="Anticipo en MXN" required type="number" min="1" max={quoteAmount || undefined} step="1" value={depositAmount} onChange={(event) => setDepositAmount(event.target.value)} placeholder="3,000" /></span></label>
              </div>
              <p className="form-hint">Esta cotización se guarda solo en la sesión de demostración.</p>
              <GlassButton type="submit" material="tinted" className="dialog-primary create-submit"><Icon name="plus" size={17} /> Crear borrador</GlassButton>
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
          <span className="quote-client"><Avatar quote={quote} /><span className="client-info"><strong>{quote.client}</strong><small>{quote.project} <span className="quote-reference">· {quote.id}</span></small></span></span>
          <span className="quote-status"><StatusPill status={quote.status} /></span>
          <span className="quote-money"><strong>{formatMoney(quote.amount)}</strong><small>Anticipo {formatMoney(quote.deposit)}</small></span>
          <span className="quote-date">{quote.date}</span>
          <span className="quote-action" aria-hidden="true"><Icon name="arrow" size={16} /></span>
        </button>
      ))}
    </div>
  );
}
