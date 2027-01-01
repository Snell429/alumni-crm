const configured = import.meta.env?.VITE_API_URL?.trim();
const BASE = (configured || '/api/v1').replace(/\/$/, '');
const TOKEN_KEY = 'alumni-crm-session';

export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}
export const getToken = () => { try { return sessionStorage.getItem(TOKEN_KEY); } catch { return null; } };
export const setToken = (token) => { try { token ? sessionStorage.setItem(TOKEN_KEY, token) : sessionStorage.removeItem(TOKEN_KEY); } catch { /* session non persistante */ } memoryToken = token; };
let memoryToken = getToken();

export function errorMessage(detail) {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((e) => `${e.loc?.filter((p) => p !== 'body').join(' → ') || 'Champ'} : ${e.msg}`).join(' ; ');
  return 'La requête a échoué.';
}

export async function api(path, { method = 'GET', body, signal, blob = false, auth = true } = {}) {
  const headers = {};
  const usedToken = memoryToken;
  if (auth && usedToken) headers.Authorization = `Bearer ${usedToken}`;
  if (body !== undefined && !(body instanceof FormData) && !(body instanceof URLSearchParams)) {
    headers['Content-Type'] = 'application/json'; body = JSON.stringify(body);
  }
  let response;
  try { response = await fetch(BASE + path, { method, headers, body, signal, credentials: 'omit' }); }
  catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError('Connexion au serveur impossible. Vérifiez que FastAPI est démarré sur le port 8000.', 0);
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    if (response.status === 401 && auth && usedToken === memoryToken) {
      setToken(null);
      if (typeof window !== 'undefined') window.dispatchEvent(new Event('session-expired'));
    }
    throw new ApiError(errorMessage(data.detail) || `Erreur ${response.status}`, response.status);
  }
  if (response.status === 204) return null;
  return blob ? response.blob() : response.json();
}

export const queryString = (params = {}) => {
  const entries = Object.entries(params).filter(([, value]) => value !== '' && value !== undefined && value !== null);
  return entries.length ? '?' + new URLSearchParams(entries) : '';
};

export async function allPages(path, { signal } = {}) {
  const rows = [];
  for (let skip = 0; skip <= 10000; skip += 200) {
    const page = await api(path + queryString({ skip, limit: 200 }), { signal });
    const items = Array.isArray(page) ? page : page.items;
    if (!Array.isArray(items)) throw new ApiError('Réponse serveur inattendue.', 502);
    rows.push(...items);
    if (rows.length > 10000 || (!Array.isArray(page) && page.total > 10000))
      throw new ApiError('Cet espace dépasse 10 000 lignes par rubrique. Un chargement ciblé est nécessaire ; aucune liste partielle n’a été affichée.', 413);
    if (items.length < 200 || (!Array.isArray(page) && rows.length >= page.total)) return rows;
  }
  throw new ApiError('Chargement trop volumineux.', 413);
}

export function saveDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const anchor = Object.assign(document.createElement('a'), { href: url, download: filename });
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
