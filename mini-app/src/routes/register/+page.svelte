<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { ArrowRight, MailCheck } from '@lucide/svelte';
  import { onMount, tick } from 'svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import { afterAuth, authLink } from '$lib/auth-links';
  import AuthFrame from '$lib/components/AuthFrame.svelte';

  type Challenge = { challenge: string; email: string; resend_in: number; demo_code?: string };
  type PendingRegistration = { challenge: string; email: string; resendAt: number; expiresAt: number; demoCode?: string };
  const storageKey = 'nori.registration';
  const app = useApp();
  let destination = $derived(afterAuth(page.url.searchParams.get('next')));
  let pending = $state<PendingRegistration | null>(null);
  let clock = $state(0);
  let seconds = $derived(pending ? Math.max(0, Math.ceil((pending.resendAt - clock) / 1000)) : 0);
  let name = $state('');
  let email = $state('');
  let password = $state('');
  let code = $state('');
  let demoCode = $derived(pending?.demoCode ?? '');
  let codeInput = $state<HTMLInputElement>();
  let action = $state<'register' | 'verify' | 'resend' | null>(null);
  let problem = $state('');
  let status = $state('');

  onMount(() => {
    clock = Date.now();
    try {
      const saved = JSON.parse(sessionStorage.getItem(storageKey) || 'null') as PendingRegistration | null;
      if (saved && saved.expiresAt > clock) {
        pending = saved;
        email = saved.email;
      }
    } catch {
      // Регистрация продолжает работать, когда браузер блокирует sessionStorage.
    }
    const timer = setInterval(() => { if (pending) clock = Date.now(); }, 1000);
    return () => clearInterval(timer);
  });

  function remember(value: PendingRegistration | null) {
    pending = value;
    try {
      if (value) sessionStorage.setItem(storageKey, JSON.stringify(value));
      else sessionStorage.removeItem(storageKey);
    } catch {
      // Пока форма открыта, текущий запрос хранится в её состоянии.
    }
  }

  async function showCode(result: Challenge) {
    clock = Date.now();
    remember({
      challenge: result.challenge, email: result.email,
      resendAt: clock + result.resend_in * 1000,
      expiresAt: pending?.expiresAt ?? clock + 30 * 60 * 1000,
      demoCode: result.demo_code
    });
    code = '';
    await tick();
    codeInput?.focus();
  }

  function changeEmail() {
    remember(null);
    problem = '';
    status = '';
    code = '';
  }

  async function register(event: SubmitEvent) {
    event.preventDefault();
    if (action) return;
    action = 'register';
    problem = '';
    try {
      const result = await api<Challenge>('auth/register', 'POST', { name, email, password });
      email = result.email;
      password = '';
      await showCode(result);
    } catch (error) {
      problem = errorMessage(error);
    } finally {
      action = null;
    }
  }

  async function verify(event: SubmitEvent) {
    event.preventDefault();
    if (!pending || action) return;
    action = 'verify';
    problem = '';
    status = '';
    try {
      const result = await api<{ authenticated: boolean }>('auth/verify', 'POST', { challenge: pending.challenge, code });
      remember(null);
      if (result.authenticated) {
        await app.loadSession();
        await goto(destination, { replaceState: true });
      } else {
        app.notice('Аккаунт уже зарегистрирован. Войдите с прежним паролем.');
        await goto(authLink('/login', destination), { replaceState: true });
      }
    } catch (error) {
      problem = errorMessage(error);
    } finally {
      action = null;
    }
  }

  async function resend() {
    if (!pending || action || seconds) return;
    action = 'resend';
    problem = '';
    status = '';
    try {
      const result = await api<Challenge>('auth/resend', 'POST', { challenge: pending.challenge });
      await showCode(result);
      status = result.demo_code ? 'Локальный код обновлён.' : 'Отправили новый код.';
    } catch (error) {
      problem = errorMessage(error);
    } finally {
      action = null;
    }
  }
</script>

<svelte:head><title>{pending ? 'Подтверждение почты' : 'Регистрация'} — Nori</title></svelte:head>

<AuthFrame
  title={pending ? 'Подтвердите почту' : 'Регистрация'}
  description={pending
    ? demoCode ? `Подтверждение адреса ${pending.email} в локальном режиме.` : `Введите шестизначный код для адреса ${pending.email}.`
    : 'Создайте аккаунт, чтобы сохранять корзину и видеть свои заказы.'}
>
  {#if app.profile && !action}
    <div class="stack">
      <p class="message">Вы вошли как {app.profile.email}.</p>
      <a class="button primary wide" href={destination}>Продолжить <ArrowRight size={17} /></a>
    </div>
  {:else if pending}
    <form class="stack" onsubmit={verify} aria-busy={!!action}>
      {#if demoCode}<p class="message demo-code">Код для локальной проверки <strong>{demoCode}</strong></p>{/if}
      <label class="field code-field">Код подтверждения
        <input
          type="text" name="code" inputmode="numeric" autocomplete="one-time-code"
          pattern={'[0-9]{6}'} maxlength="6" placeholder="000000" bind:this={codeInput} bind:value={code} required
        />
      </label>
      {#if status}<p class="message success" role="status">{status}</p>{/if}
      {#if problem}<p class="message error" role="alert">{problem}</p>{/if}
      <button class="button primary wide" type="submit" disabled={!!action}>
        <MailCheck size={18} /> {action === 'verify' ? 'Проверяем…' : 'Подтвердить почту'}
      </button>
      <div class="code-actions">
        <button class="button quiet" type="button" disabled={!!action || seconds > 0} onclick={resend}>
          {action === 'resend' ? 'Отправляем…' : seconds ? `Новый код через ${seconds} с` : 'Отправить код ещё раз'}
        </button>
        <button class="button quiet" type="button" disabled={!!action} onclick={changeEmail}>Изменить почту</button>
      </div>
    </form>
  {:else}
    <form class="stack" onsubmit={register} aria-busy={!!action}>
      <label class="field">Имя
        <input type="text" name="name" autocomplete="given-name" maxlength="50" bind:value={name} required />
      </label>
      <label class="field">Электронная почта
        <input type="email" name="email" placeholder="name@example.ru" autocomplete="username" maxlength="254" bind:value={email} required />
      </label>
      <label class="field">Пароль
        <input type="password" name="password" autocomplete="new-password" minlength="12" maxlength="128" bind:value={password} aria-describedby="password-hint" required />
        <small id="password-hint">От 12 символов.</small>
      </label>
      {#if problem}<p class="message error" role="alert">{problem}</p>{/if}
      <button class="button primary wide" type="submit" disabled={!!action}>{action ? 'Запрашиваем код…' : 'Получить код'} <ArrowRight size={17} /></button>
    </form>
    <p class="auth-link">Уже есть аккаунт? <a href={authLink('/login', destination)}>Войти</a></p>
  {/if}
</AuthFrame>

<style>
  .auth-link { margin-top: 16px; color: var(--muted); font-size: .87rem; line-height: 1.5; }
  .auth-link a { color: var(--accent); font-weight: 780; }
  .auth-link a:hover { text-decoration: underline; }
  .code-field input { letter-spacing: .34em; font-weight: 850; font-variant-numeric: tabular-nums; }
  .demo-code { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .demo-code strong { color: var(--text); font-size: 1rem; letter-spacing: .12em; }
  .code-actions { display: flex; flex-wrap: wrap; gap: 0 6px; justify-content: space-between; }
  .code-actions .button { font-size: .82rem; padding-inline: 4px; }
</style>
