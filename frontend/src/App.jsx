import { useCallback, useEffect, useRef, useState } from 'react';
import { api, getToken, setToken } from './api/http.js';
import { emptyDb, loadWorkspace } from './store.js';
import { Workspace } from './context/Workspace.jsx';
import Auth from './Auth.jsx';
import Admin from './Admin.jsx';
import Etudiant from './Etudiant.jsx';
import FirstPassword from './FirstPassword.jsx';

export default function App() {
  const [user, setUser] = useState(null);
  const [invitation, setInvitation] = useState(() => new URLSearchParams(window.location.hash.slice(1)).get('invitation'));
  useEffect(() => { if (invitation) window.history.replaceState(null, '', window.location.pathname + window.location.search); }, [invitation]);
  const [db, setDb] = useState(emptyDb);
  const [starting, setStarting] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const sequence = useRef(0);
  const active = useRef(null);
  const logout = useCallback(() => {
    sequence.current++; active.current?.abort(); setToken(null);
    setUser(null); setDb(emptyDb()); setError(''); setLoading(false);
  }, []);
  const restore = useCallback(async () => {
    setStarting(true); setError('');
    try { if (getToken()) setUser(await api('/auth/me')); }
    catch (e) { if (e.status !== 401) setError(e.message); }
    finally { setStarting(false); }
  }, []);
  useEffect(() => {
    restore();
    window.addEventListener('session-expired', logout);
    return () => { active.current?.abort(); window.removeEventListener('session-expired', logout); };
  }, [restore, logout]);
  const refresh = useCallback(async () => {
    if (!user) return;
    active.current?.abort(); const controller = new AbortController(); active.current = controller;
    const current = ++sequence.current;
    setLoading(true); setError('');
    try {
      const currentUser = await api('/auth/me', { signal: controller.signal });
      if (current !== sequence.current) return;
      if (currentUser.role !== user.role || currentUser.id_utilisateur !== user.id_utilisateur) setDb(emptyDb());
      setUser((previous) => JSON.stringify(previous) === JSON.stringify(currentUser) ? previous : currentUser);
      if (currentUser.changement_password_requis) { setDb(emptyDb()); return; }
      const data = await loadWorkspace(currentUser, controller.signal);
      if (current === sequence.current) setDb(data);
    } catch (e) {
      if (e.name !== 'AbortError' && current === sequence.current) setError(e.message);
    } finally { if (current === sequence.current) setLoading(false); }
  }, [user]);
  useEffect(() => { if (user) refresh(); }, [user, refresh]);
  if (invitation) return <FirstPassword token={invitation} onDone={() => { setInvitation(null); logout(); }} />;
  if (starting) return <div className="card" role="status">Vérification de la session…</div>;
  if (!user) return <>{error && <div className="card error" role="alert">{error} <button onClick={restore}>Réessayer</button></div>}<Auth onLogin={setUser} /></>;
  if (user.changement_password_requis) return <FirstPassword user={user} onDone={logout} logout={logout} />;
  return <Workspace.Provider value={{ db, user, refresh, loading }}>
    {error && <div className="card error" role="alert">{error} <button onClick={refresh}>Recharger les données</button></div>}
    {loading && <div className="loading" role="status">Actualisation des données…</div>}
    {user.role === 'alumni' ? <Etudiant logout={logout} /> : <Admin logout={logout} />}
  </Workspace.Provider>;
}
