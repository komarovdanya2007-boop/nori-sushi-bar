<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { ArrowLeft, CircleCheck, RefreshCw, RotateCcw } from '@lucide/svelte';
  import { untrack } from 'svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import RequireUser from '$lib/components/RequireUser.svelte';
  import StateCard from '$lib/components/StateCard.svelte';
  import Status from '$lib/components/Status.svelte';
  import OrderDetails from '$lib/components/OrderDetails.svelte';
  import { dateLabel } from '$lib/format';
  import type { Cart, Order } from '$lib/types';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const app = useApp();
  let id = $derived(page.params.id);
  let placed = $derived(page.url.searchParams.get('placed') === '1');
  let order = $state<Order>();
  let problem = $state('');
  let confirmCancel = $state(false);
  let loading = $state(false);
  let working = $state(false);

  async function load(requested = id) {
    loading = true;
    problem = '';
    try {
      const current = await api<Order>(`orders/${requested}`);
      if (requested === id) order = current;
    } catch (error) {
      if (requested === id) problem = errorMessage(error);
    } finally {
      if (requested === id) loading = false;
    }
  }

  $effect(() => {
    const requested = id;
    if (app.phase === 'ready') {
      order = undefined;
      confirmCancel = false;
      untrack(() => { void load(requested); });
    }
  });

  async function perform(action: 'cancel' | 'repeat') {
    if (working) return;
    working = true;
    problem = '';
    try {
      if (action === 'cancel') {
        order = await api<Order>(`orders/${id}/cancel`, 'POST');
        confirmCancel = false;
        app.notice('Заказ отменён');
      } else {
        const result = await api<{ cart: Cart; added: number; skipped: string[] }>(`orders/${id}/repeat`, 'POST');
        app.setCart(result.cart);
        await goto('/cart');
        app.notice(result.skipped.length ? `Пропущены недоступные блюда: ${result.skipped.join(', ')}` : 'Блюда добавлены в корзину', result.skipped.length > 0);
      }
    } catch (error) {
      app.notice(errorMessage(error), true);
      if (action === 'cancel') await load();
    } finally {
      working = false;
    }
  }
</script>

<svelte:head><title>Заказ №{id} — Nori</title></svelte:head>

<div class="container page">
  <a class="text-link back-link" href="/orders"><ArrowLeft size={17} />Мои заказы</a>
  <div class="page-heading between">
    <h1>Заказ №{id}</h1>
    {#if order}<button type="button" class="icon-button" aria-label="Обновить заказ" onclick={() => load()} disabled={loading || working}><RefreshCw size={18} /></button>{/if}
  </div>
  <RequireUser>
    {#if order}
      <div class="stack">
        {#if placed && order.status === 'new'}
          <p class="message success"><CircleCheck size={18} /> Заказ оформлен. Статус можно проверить на этой странице.</p>
        {/if}
        <div class="inline-actions"><Status {order} /><span class="muted">{dateLabel(order.created_at, data.catalog?.shop.timezone)}</span></div>
        {#if problem}<p class="message error" role="alert">{problem}</p>{/if}
        <OrderDetails {order} pickupAddress={data.catalog?.shop.address} />
        {#if confirmCancel && order.status === 'new'}
          <div class="panel stack">
            <p>Отменить заказ №{order.id}?</p>
            <div class="inline-actions">
              <button class="button danger" disabled={working} onclick={() => perform('cancel')}>Да, отменить</button>
              <button class="button secondary" disabled={working} onclick={() => confirmCancel = false}>Оставить заказ</button>
            </div>
          </div>
        {:else}
          <div class="inline-actions">
            <button type="button" class="button primary" disabled={working} onclick={() => perform('repeat')}><RotateCcw size={17} />Повторить заказ</button>
            {#if order.status === 'new'}<button type="button" class="button secondary" disabled={working} onclick={() => confirmCancel = true}>Отменить заказ</button>{/if}
          </div>
        {/if}
      </div>
    {:else if problem}
      <StateCard title="Не удалось открыть заказ" message={problem} action="К заказам" href="/orders" />
    {:else}
      <p class="message" role="status">Загружаем заказ…</p>
    {/if}
  </RequireUser>
</div>

<style>
  .success { display: flex; align-items: center; gap: 9px; }
  .muted { font-size: .86rem; }
</style>
