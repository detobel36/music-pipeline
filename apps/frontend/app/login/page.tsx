'use client';

import { useAuth } from '@/components/auth-context';
import { useRouter } from 'next/navigation';
import { FormEvent, useEffect, useState } from 'react';

export default function LoginPage() {
  const router = useRouter();
  const { profiles, login, createAccount, session } = useAuth();
  const [mode, setMode] = useState<'login' | 'create'>('login');
  const [id, setId] = useState('');
  const [password, setPassword] = useState('');
  const [next, setNext] = useState('/dashboard');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (typeof window === 'undefined') {
      return;
    }

    const redirectTo = new URLSearchParams(window.location.search).get('next');
    if (redirectTo) {
      setNext(redirectTo);
    }
  }, []);

  useEffect(() => {
    if (session) {
      router.replace(next);
    }
  }, [next, router, session]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const profile = { id, password };
      console.log('profile', profile);
      if (mode === 'create') {
        await createAccount(profile);
      } else {
        await login(profile);
      }
      router.replace(next);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Authentication failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-shell">
      <div className="login-card">
        <section className="hero">
          <span className="eyebrow">Control Plane</span>
          <h2>Runtime-extensible ingestion for shared music operations.</h2>
          <p>
            Switch between users, import playlists, search YouTube, and watch jobs update live without rebuilding the
            frontend when plugins appear.
          </p>
        </section>

        <section className="panel stack">
          <div className="split">
            <div>
              <span className="eyebrow">Access</span>
              <h3>Simple multi-user login</h3>
            </div>
            <div className="tag-row">
              <button
                type="button"
                className={mode === 'login' ? 'button' : 'button-secondary'}
                onClick={() => setMode('login')}>
                Log in
              </button>
              <button
                type="button"
                className={mode === 'create' ? 'button' : 'button-secondary'}
                onClick={() => setMode('create')}>
                Create user
              </button>
            </div>
          </div>

          {profiles.length ? (
            <div className="grid two">
              {profiles.map((profile) => (
                <button
                  key={profile.id}
                  type="button"
                  className="profile-card"
                  onClick={() => {
                    setId(profile.id);
                    setPassword(profile.password);
                  }}>
                  <strong>{profile.id}</strong>
                  <p className="meta">Tap to prefill the saved credentials.</p>
                </button>
              ))}
            </div>
          ) : null}

          <form className="stack" onSubmit={onSubmit}>
            <input
              className="input"
              placeholder="User ID"
              value={id}
              onChange={(event) => setId(event.target.value)}
              required
            />
            <input
              className="input"
              placeholder="Password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
            {error ? <p className="meta">{error}</p> : null}
            <button className="button" type="submit" disabled={loading}>
              {loading ? 'Working...' : mode === 'create' ? 'Create and enter' : 'Enter dashboard'}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
