import { dev } from '$app/environment';
import { json, type RequestHandler } from '@sveltejs/kit';
import { backend } from '$lib/server/backend';

const limit = 6 * 1024 * 1024;
const loopback = new Set(['localhost', '127.0.0.1', '[::1]']);
const localPeer = new Set(['127.0.0.1', '::1', '::ffff:127.0.0.1']);

const proxy: RequestHandler = async ({ params, request, url, getClientAddress }) => {
  const path = params.path ?? '';
  if (!/^[a-z0-9_./-]+$/.test(path) || path.split('/').some((part) => !part || part === '..' || part === '.')) {
    return json({ error: 'Раздел не найден.' }, { status: 404 });
  }
  const hasBody = request.method !== 'GET' && request.method !== 'HEAD';
  const origin = request.headers.get('origin');
  if (hasBody && origin && origin !== url.origin) {
    return json({ error: 'Откройте приложение заново.' }, { status: 403 });
  }
  if (Number(request.headers.get('content-length')) > limit) {
    return json({ error: 'Размер запроса слишком большой.' }, { status: 413 });
  }

  const headers = new Headers();
  for (const name of ['cookie', 'content-type', 'if-none-match', 'if-modified-since']) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const peer = getClientAddress();
  headers.set('x-sushi-client-ip', peer);
  if (dev && loopback.has(url.hostname) && localPeer.has(peer)) {
    headers.set('x-sushi-demo', '1');
  }
  try {
    const body = hasBody && request.body ? await request.arrayBuffer() : undefined;
    if (body && body.byteLength > limit) {
      return json({ error: 'Размер запроса слишком большой.' }, { status: 413 });
    }
    const upstream = await backend(`/api/${path}${url.search}`, {
      method: request.method, headers, body, signal: AbortSignal.timeout(30_000)
    });
    const outgoing = new Headers();
    for (const name of ['content-type', 'cache-control', 'etag', 'last-modified', 'x-content-type-options']) {
      const value = upstream.headers.get(name);
      if (value) outgoing.set(name, value);
    }
    for (const cookie of upstream.headers.getSetCookie()) outgoing.append('Set-Cookie', cookie);
    return new Response(upstream.body, { status: upstream.status, headers: outgoing });
  } catch {
    return json({ error: 'Сервис временно недоступен. Попробуйте ещё раз.' }, { status: 503 });
  }
};

export const GET = proxy;
export const HEAD = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
