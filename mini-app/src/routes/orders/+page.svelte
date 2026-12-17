<script lang="ts">
  import { RefreshCw } from '@lucide/svelte';
  import { untrack } from 'svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import OrderList from '$lib/components/OrderList.svelte';
  import RequireUser from '$lib/components/RequireUser.svelte';
  import StateCard from '$lib/components/StateCard.svelte';
  import type { OrderSummary } from '$lib/types';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const app = useApp();
  let orders = $state<OrderSummary[]>();
  let problem = $state('');
  let loading = $state(false);

  async function load() {
    if (loading) return;
    loading = true;
    problem = '';
    try {
      orders = (await api<{ orders: OrderSummary[] }>('orders')).orders;
    } catch (error) {
      problem = errorMessage(error);
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    if (app.phase === 'ready') untrack(() => { void load(); });
  });
</script>

<svelte:head><title>Мои заказы — Nori</title></svelte:head>

<div class="container page">
  <div class="page-heading between">
    <h1>Мои заказы</h1>
    {#if app.phase === 'ready'}<button type="button" class="icon-button" aria-label="Обновить заказы" onclick={load} disabled={loading}><RefreshCw size={18} /></button>{/if}
  </div>
  <RequireUser>
    {#if problem}<StateCard title="Не удалось загрузить заказы" message={problem} action="Повторить" onAction={load} />
    {:else if orders?.length}<OrderList {orders} timeZone={data.catalog?.shop.timezone} />
    {:else if orders}<StateCard title="Заказов пока нет" message="Здесь появятся ваши заказы и их статусы." action="Посмотреть меню" href="/catalog" />
    {:else}<p class="message" role="status">Загружаем заказы…</p>{/if}
  </RequireUser>
</div>
