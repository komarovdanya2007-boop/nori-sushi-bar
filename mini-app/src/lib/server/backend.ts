import { env } from '$env/dynamic/private';

export function backend(path: string, options: RequestInit = {}) {
  const address = new URL(path, env.MINI_API_URL || 'http://127.0.0.1:8081');
  return fetch(address, { ...options, redirect: 'error' });
}
