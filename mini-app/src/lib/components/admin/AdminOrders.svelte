<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import { RefreshCw } from '@lucide/svelte';
  import { api, errorMessage } from '$lib/app.svelte';
  import type { OrderSummary } from '$lib/types';
  import OrderList from '../OrderList.svelte';
  import StateCard from '../StateCard.svelte';

  let { timeZone }: { timeZone?: string } = $props();
  const kinds = { active: 'Активные', new: 'Новые', today: 'Сегодня' };
  type Kind = keyof typeof kinds;
  let kind = $state<Kind>('active');
  let list = $state<{ orders: OrderSummary[]; counts: Record<Kind, number> }>();
  let loading = $state(false);
  let problem = $state('');

  async function load(requested: Kind, silently = false) {
    if (!silently) { loading = true; problem = ''; }
    try {
      const current = await api<NonNullable<typeof list>>(`admin/orders?kind=${requested}`);
      if (kind === requested) { list = current; problem = ''; }
    } catch (error) {
      if (kind === requested && !silently) problem = errorMessage(error);
    } finally {
      if (kind === requested && !silently) loading = false;
    }
  }

  $effect(() => {
    const requested = kind;
    untrack(() => { void load(requested); });
  });

  onMount(() => {
    const timer = setInterval(() => {
      if (!document.hidden && !loading) void load(kind, true);
    }, 20_000);
    return () => clearInterval(timer);
  });
</script>

<section class="stack">
  <div class="admin-filters">
    <div class="chips">
      {#each Object.entries(kinds) as [key, title]}
        <button type="button" class="chip" aria-pressed={kind === key} onclick={() => kind = key as Kind}>{title}{list ? ` · ${list.counts[key as Kind]}` : ''}</button>
      {/each}
    </div>
    <button class="icon-button" aria-label="Обновить список" onclick={() => load(kind)} disabled={loading}><RefreshCw size={17} /></button>
  </div>
  {#if problem}<StateCard title="Не удалось загрузить заказы" message={problem} action="Повторить" onAction={() => load(kind)} />
  {:else if loading || !list}<p class="message" role="status">Загружаем заказы…</p>
  {:else if list.orders.length}<OrderList orders={list.orders} {timeZone} base="/admin/orders" />
  {:else}<StateCard title="В этом списке пока нет заказов" />{/if}
</section>

<style>
  .admin-filters { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
  @media (max-width: 430px) { .chip { padding-inline: 9px; font-size: .77rem; } .chips { gap: 5px; } }
</style>
