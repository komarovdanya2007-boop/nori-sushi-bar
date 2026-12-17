import { goto } from '$app/navigation';
import { getContext, setContext } from 'svelte';
import { authLink } from './auth-links';
import type { Cart, CartAction, Session } from './types';

export class RequestError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export function errorMessage(error: unknown) {
  return error instanceof RequestError ? error.message : 'Не удалось выполнить действие. Попробуйте ещё раз.';
}

export async function api<T>(path: string, method = 'GET', body?: object): Promise<T> {
  const headers = new Headers();
  const form = body instanceof FormData;
  if (body && !form) headers.set('Content-Type', 'application/json');
  const result = await fetch(`/api/${path}`, { method, headers, body: form ? body : JSON.stringify(body) });
  const content = await result.json().catch(() => null);
  if (!result.ok || !content) {
    throw new RequestError(result.status, content?.error || 'Сервис временно недоступен. Попробуйте ещё раз.');
  }
  return content as T;
}

const appKey = Symbol('nori');
type Phase = 'loading' | 'ready' | 'guest' | 'error';

function createApp() {
  let session = $state<Session | null>(null);
  let phase = $state<Phase>('loading');
  let issue = $state('');
  let alert = $state<{ text: string; error: boolean } | null>(null);
  let cartBusy = $state(false);
  let timer: ReturnType<typeof setTimeout>;
  let cartVersion = 0;
  let sessionVersion = 0;

  function notice(text: string, error = false) {
    clearTimeout(timer);
    alert = { text, error };
    timer = setTimeout(() => { alert = null; }, error ? 5600 : 2800);
  }

  async function loadSession() {
    const version = ++sessionVersion;
    phase = 'loading';
    issue = '';
    try {
      const current = await api<Session>('session');
      if (version !== sessionVersion) return;
      cartVersion += 1;
      session = current;
      phase = 'ready';
    } catch (error) {
      if (version !== sessionVersion) return;
      session = null;
      phase = error instanceof RequestError && error.status === 401 ? 'guest' : 'error';
      issue = errorMessage(error);
    }
  }

  async function signOut() {
    await api('auth/logout', 'POST');
    sessionVersion += 1;
    cartVersion += 1;
    session = null;
    phase = 'guest';
    issue = '';
  }

  function setMailing(enabled: boolean) {
    if (session) session.profile.mailing_opt_in = enabled;
  }

  function setCart(cart: Cart) {
    cartVersion += 1;
    if (session) session.cart = cart;
  }

  async function refreshCart() {
    const version = cartVersion;
    try {
      const current = await api<Cart>('cart');
      if (version === cartVersion) setCart(current);
    } catch (error) {
      notice(errorMessage(error), true);
    }
  }

  async function mutate(action: CartAction, product_id?: number, qty?: number, success?: string) {
    if (phase === 'guest') {
      await goto(authLink('/login', location.pathname + location.search));
      return false;
    }
    if (phase !== 'ready') {
      notice(issue || 'Проверяем вход. Попробуйте через секунду.', true);
      return false;
    }
    if (cartBusy) return false;
    cartBusy = true;
    const version = sessionVersion;
    try {
      const current = await api<Cart>('cart', 'POST', { action, product_id, qty });
      if (version !== sessionVersion) return false;
      setCart(current);
      if (success) notice(success);
      return true;
    } catch (error) {
      if (version !== sessionVersion) return false;
      if (error instanceof RequestError && error.status === 401) {
        await loadSession();
        await goto(authLink('/login', location.pathname + location.search));
        return false;
      }
      notice(errorMessage(error), true);
      return false;
    } finally {
      cartBusy = false;
    }
  }

  return {
    get profile() { return session?.profile; },
    get cart() { return session?.cart; },
    get cartBusy() { return cartBusy; },
    get phase() { return phase; },
    get issue() { return issue; },
    get alert() { return alert; },
    loadSession, signOut, setMailing, notice, mutate, setCart, refreshCart
  };
}

export function provideApp() {
  return setContext(appKey, createApp());
}

export function useApp() {
  return getContext<ReturnType<typeof createApp>>(appKey);
}
