import { useState, type FormEvent } from 'react';
import { apiRequest, type AccessToken } from './api';

type Props = {
  onAuthenticated: (session: AccessToken) => void;
};

export function AuthScreen({ onAuthenticated }: Props) {
  const [isRegistering, setIsRegistering] = useState(false);
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError('');
    setIsSubmitting(true);

    try {
      if (isRegistering) {
        await apiRequest('/api/v1/users', {
          method: 'POST',
          body: JSON.stringify({
            first_name: firstName,
            last_name: lastName,
            email,
            password,
          }),
        });
      }

      const session = await apiRequest<AccessToken>('/api/v1/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });
      onAuthenticated(session);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : 'No se pudo completar la solicitud. Intenta de nuevo.',
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const switchMode = () => {
    setIsRegistering((current) => !current);
    setError('');
  };

  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="auth-title">
        <a className="auth-brand" href="/" aria-label="Arranca">
          <span className="brand-mark">a<span>.</span></span>
          <span className="brand-word">arranca</span>
        </a>
        <p className="auth-eyebrow">{isRegistering ? 'EMPIEZA AQUÍ' : 'QUÉ BUENO VERTE'}</p>
        <h1 id="auth-title">{isRegistering ? 'Crea tu cuenta' : 'Inicia sesión'}</h1>
        <p className="auth-description">
          {isRegistering
            ? 'Organiza tu negocio y convierte ideas en proyectos.'
            : 'Entra a tu espacio de trabajo y sigue avanzando.'}
        </p>

        <form className="auth-form" onSubmit={submit}>
          {isRegistering && (
            <div className="auth-name-fields">
              <label>
                Nombre
                <input
                  autoComplete="given-name"
                  required
                  value={firstName}
                  onChange={(event) => setFirstName(event.target.value)}
                  placeholder="Mariana"
                />
              </label>
              <label>
                Apellido
                <input
                  autoComplete="family-name"
                  required
                  value={lastName}
                  onChange={(event) => setLastName(event.target.value)}
                  placeholder="Reyes"
                />
              </label>
            </div>
          )}
          <label>
            Correo electrónico
            <input
              autoComplete="email"
              type="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="tu@correo.com"
            />
          </label>
          <label>
            Contraseña
            <input
              autoComplete={isRegistering ? 'new-password' : 'current-password'}
              type="password"
              minLength={isRegistering ? 8 : undefined}
              maxLength={128}
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder={isRegistering ? 'Mínimo 8 caracteres' : 'Tu contraseña'}
            />
          </label>
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button className="auth-submit" type="submit" disabled={isSubmitting}>
            {isSubmitting ? 'Un momento…' : isRegistering ? 'Crear cuenta' : 'Entrar a mi cuenta'}
          </button>
        </form>

        <p className="auth-switch">
          {isRegistering ? '¿Ya tienes una cuenta?' : '¿Aún no tienes cuenta?'}{' '}
          <button type="button" onClick={switchMode}>
            {isRegistering ? 'Inicia sesión' : 'Crea una cuenta'}
          </button>
        </p>
        <p className="auth-security">Tu sesión se protege con autenticación segura.</p>
      </section>
    </main>
  );
}
