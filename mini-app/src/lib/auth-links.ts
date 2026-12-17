const site = 'https://nori.invalid';

export function afterAuth(value: string | null, fallback = '/account') {
  if (!value?.startsWith('/') || value.startsWith('//') || value.includes('\\')) return fallback;
  try {
    const url = new URL(value, site);
    if (url.origin !== site || /^\/(login|register|api)(\/|$)/.test(url.pathname)) return fallback;
    return url.pathname + url.search + url.hash;
  } catch {
    return fallback;
  }
}

export function authLink(route: '/login' | '/register', destination: string) {
  const next = afterAuth(destination);
  return next === '/account' ? route : `${route}?${new URLSearchParams({ next })}`;
}
