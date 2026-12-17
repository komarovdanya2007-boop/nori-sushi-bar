<script lang="ts">
  import { goto } from '$app/navigation';
  import { ArrowRight, LogOut, UserRound } from '@lucide/svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import RequireUser from '$lib/components/RequireUser.svelte';

  const app = useApp();
  let waiting = $state(false);
  let problem = $state('');

  async function updateMailing(event: Event) {
    const input = event.currentTarget as HTMLInputElement;
    if (waiting) return;
    waiting = true;
    problem = '';
    try {
      const { mailing_opt_in } = await api<{ mailing_opt_in: boolean }>('account', 'PATCH', { mailing_opt_in: input.checked });
      app.setMailing(mailing_opt_in);
      app.notice('Настройки писем сохранены');
    } catch (error) {
      input.checked = !!app.profile?.mailing_opt_in;
      problem = errorMessage(error);
    } finally {
      waiting = false;
    }
  }

  async function leave() {
    if (waiting) return;
    waiting = true;
    problem = '';
    try {
      await app.signOut();
      await goto('/', { replaceState: true });
    } catch (error) {
      problem = errorMessage(error);
    } finally {
      waiting = false;
    }
  }
</script>

<svelte:head><title>Аккаунт — Nori</title></svelte:head>

<div class="container page">
  <div class="page-heading"><h1>Аккаунт</h1></div>
  <RequireUser>
    {#if app.profile}
      <div class="columns">
        <section class="panel stack">
          <div class="account-name">
            <span class="account-icon"><UserRound size={23} strokeWidth={1.7} /></span>
            <div><h2>{app.profile.name || 'Профиль'}</h2><p>{app.profile.email}</p></div>
          </div>
          {#if app.profile.phone || app.profile.last_address}
            <dl class="detail-list">
              {#if app.profile.phone}<div><dt>Телефон</dt><dd>{app.profile.phone}</dd></div>{/if}
              {#if app.profile.last_address}<div><dt>Адрес</dt><dd>{app.profile.last_address}</dd></div>{/if}
            </dl>
          {/if}
          <label class="check">
            <input type="checkbox" checked={app.profile.mailing_opt_in} disabled={waiting} onchange={updateMailing} />
            Получать новости Nori по почте
          </label>
          {#if problem}<p class="message error" role="alert">{problem}</p>{/if}
          <div><button class="button secondary" type="button" disabled={waiting} onclick={leave}><LogOut size={17} />Выйти</button></div>
        </section>
        <div class="panel stack">
          <a class="button primary wide" href="/orders">Мои заказы <ArrowRight size={17} /></a>
          {#if app.profile.is_admin}<a class="button secondary wide" href="/admin">Админка</a>{/if}
        </div>
      </div>
    {/if}
  </RequireUser>
</div>

<style>
  .account-name { display: flex; gap: 12px; align-items: center; min-width: 0; }
  .account-icon { display: grid; place-items: center; flex: 0 0 46px; height: 46px; border-radius: 12px; background: var(--red-tint); color: var(--accent); }
  .account-name h2 { margin: 0; overflow-wrap: anywhere; }
  .account-name p { margin-top: 3px; color: var(--muted); font-size: .9rem; overflow-wrap: anywhere; }
</style>
