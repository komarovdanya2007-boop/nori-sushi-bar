<script lang="ts">
  import { page } from '$app/state';
  import { untrack } from 'svelte';
  import { ArrowLeft, RefreshCw } from '@lucide/svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import { dateLabel } from '$lib/format';
  import OrderDetails from '$lib/components/OrderDetails.svelte';
  import RequireUser from '$lib/components/RequireUser.svelte';
  import StateCard from '$lib/components/StateCard.svelte';
  import Status from '$lib/components/Status.svelte';
  import type { AdminOrder } from '$lib/types';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const app = useApp();
  const actions: Record<string, string> = {
    accepted: 'Принять заказ', rejected: 'Отклонить', cooking: 'Готовим', cancelled: 'Отменить заказ',
    delivering: 'Передать на доставку', ready: 'Готов к выдаче', done: 'Завершить заказ'
  };
  let id = $derived(page.params.id);
  let order = $state<AdminOrder>();
  let problem = $state('');
  let waiting = $state(false);
  let reasonFor = $state('');
  let reason = $state('');

  async function load(requested = id) {
    problem = '';
    try {
      const current = await api<AdminOrder>(`admin/orders/${requested}`);
      if (requested === id) order = current;
    } catch (error) {
      if (requested === id) problem = errorMessage(error);
    }
  }

  $effect(() => {
    const requested = id;
    if (app.profile?.is_admin) {
      order = undefined;
      reasonFor = '';
      untrack(() => { void load(requested); });
    }
  });

  function choose(action: string) {
    if (action === 'cancelled' || action === 'rejected') {
      reasonFor = action;
      reason = '';
    } else {
      void update(action);
    }
  }

  async function update(target: string) {
    if (!order || waiting) return;
    waiting = true;
    try {
      order = await api<AdminOrder>(`admin/orders/${id}`, 'PATCH', {
        status: target, expected: order.status, reason: reasonFor ? reason : undefined
      });
      app.notice('Статус обновлён');
    } catch (error) {
      app.notice(errorMessage(error), true);
      await load();
    } finally {
      reasonFor = '';
      waiting = false;
    }
  }
</script>

<svelte:head><title>Заявка №{id} — Nori</title></svelte:head>

<div class="container page">
  <a class="text-link back-link" href="/admin?view=orders"><ArrowLeft size={17} />Заказы</a>
  <div class="page-heading between">
    <h1>Заявка №{id}</h1>
    {#if order}<button type="button" class="icon-button" aria-label="Обновить заявку" onclick={() => load()} disabled={waiting}><RefreshCw size={18} /></button>{/if}
  </div>
  <RequireUser admin>
    {#if order}
      <section class="stack">
        <div class="inline-actions"><Status {order} /><span class="muted">{dateLabel(order.created_at, data.catalog?.shop.timezone)}</span></div>
        {#if problem}<p class="message error">{problem}</p>{/if}
        <OrderDetails {order} pickupAddress={data.catalog?.shop.address} email={order.email} />
        {#if reasonFor}
          <form class="panel stack" onsubmit={(event) => { event.preventDefault(); void update(reasonFor); }}>
            <label class="field">Причина<input type="text" maxlength="200" required bind:value={reason} /></label>
            <div class="chips">
              {#each order.reasons as option}
                <button type="button" class="chip" aria-pressed={reason === option} onclick={() => reason = option}>{option}</button>
              {/each}
            </div>
            <div class="inline-actions">
              <button type="submit" class="button danger" disabled={waiting}>{actions[reasonFor]}</button>
              <button type="button" class="button secondary" disabled={waiting} onclick={() => reasonFor = ''}>Назад</button>
            </div>
          </form>
        {:else if order.targets.length}
          <div class="inline-actions">
            {#each order.targets as target}
              <button type="button" class={`button ${target === 'rejected' || target === 'cancelled' ? 'danger' : 'primary'}`}
                disabled={waiting} onclick={() => choose(target)}>{actions[target]}</button>
            {/each}
          </div>
        {/if}
      </section>
    {:else if problem}
      <StateCard title="Заявка недоступна" message={problem} action="К заказам" href="/admin?view=orders" />
    {:else}<p class="message" role="status">Загружаем заявку…</p>{/if}
  </RequireUser>
</div>
