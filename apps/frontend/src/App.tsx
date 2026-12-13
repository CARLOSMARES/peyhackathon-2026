import { useEffect, useState } from 'react';
import { greeting } from '@peyhackathon/shared-js';

type ApiStatus = 'comprobando' | 'conectado' | 'sin conexión';

export function App() {
  const [apiStatus, setApiStatus] = useState<ApiStatus>('comprobando');

  useEffect(() => {
    const apiUrl = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';
    fetch(`${apiUrl}/api/health`)
      .then((response) => {
        if (!response.ok) throw new Error(`API respondió ${response.status}`);
        return response.json();
      })
      .then(() => setApiStatus('conectado'))
      .catch(() => setApiStatus('sin conexión'));
  }, []);

  return (
    <main className="shell">
      <p className="eyebrow">MONOREPO · REACT + PYTHON</p>
      <h1>{greeting('Peyhackathon')}</h1>
      <p className="description">
        Frontend React, API FastAPI y PostgreSQL, listos para desarrollo local y despliegue.
      </p>
      <div className="status" role="status">
        <span className={`indicator ${apiStatus === 'conectado' ? 'online' : ''}`} />
        API: {apiStatus}
      </div>
    </main>
  );
}
