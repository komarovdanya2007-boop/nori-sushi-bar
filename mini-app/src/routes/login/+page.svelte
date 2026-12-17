<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { ArrowRight } from '@lucide/svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import { afterAuth, authLink } from '$lib/auth-links';
  import AuthFrame from '$lib/components/AuthFrame.svelte';

  const app = useApp();
  let destination = $derived(afterAuth(page.url.searchParams.get('next')));
  let email = $state('');
  let password = $state('');
  let waiting = $state(false);
  let problem = $state('');

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (waiting) return;
    waiting = true;
    problem = '';
    try {
      await api('auth/login', 'POST', { email, password });
      password = '';
      await app.loadSession();
      await goto(destination, { replaceState: true });
    } catch (error) {
      problem = errorMessage(error);
    } finally {
      waiting = false;
    }
  }
</script>

<svelte:head><title>Вход — Nori</title></svelte:head>

<AuthFrame title="Вход" description="Введите почту и пароль от аккаунта Nori.">
  {#if app.profile && !waiting}
    <div class="stack">
      <p class="message">Вы вошли как {app.profile.email}.</p>
      <a class="button primary wide" href={destination}>Продолжить <ArrowRight size={17} /></a>
    </div>
  {:else}
    <form class="stack" onsubmit={submit} aria-busy={waiting}>
      <label class="field">Электронная почта
        <input type="email" name="email" placeholder="name@example.ru" autocomplete="username" maxlength="254" bind:value={email} required />
      </label>
      <label class="field">Пароль
        <input type="password" name="password" autocomplete="current-password" maxlength="128" bind:value={password} required />
      </label>
      {#if problem}<p class="message error" role="alert">{problem}</p>{/if}
      <button class="button primary wide" type="submit" disabled={waiting}>{waiting ? 'Входим…' : 'Войти'} <ArrowRight size={17} /></button>
    </form>
    <p class="auth-link">Нет аккаунта? <a href={authLink('/register', destination)}>Зарегистрироваться</a></p>
  {/if}
</AuthFrame>

<style>
  .auth-link { margin-top: 16px; color: var(--muted); font-size: .87rem; line-height: 1.5; }
  .auth-link a { color: var(--accent); font-weight: 780; }
  .auth-link a:hover { text-decoration: underline; }
</style>
