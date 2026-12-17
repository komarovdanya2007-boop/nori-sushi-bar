<script lang="ts">
  import { untrack } from 'svelte';
  import { api, errorMessage } from '$lib/app.svelte';
  import { money } from '$lib/format';
  import StateCard from '../StateCard.svelte';

  type Stats = {
    orders_count: number; done_count: number; cancelled_count: number; revenue: number; avg_check: number;
    top: { title: string; qty: number; amount: number }[];
  };
  const periods = [{ days: 1, title: 'Сегодня' }, { days: 7, title: '7 дней' }, { days: 30, title: '30 дней' }];
  let days = $state(1);
  let stats = $state<Stats>();
  let problem = $state('');

  async function load(requested: number) {
    stats = undefined;
    problem = '';
    try {
      const current = await api<Stats>(`admin/stats?days=${requested}`);
      if (days === requested) stats = current;
    } catch (error) {
      if (days === requested) problem = errorMessage(error);
    }
  }

  $effect(() => {
    const requested = days;
    untrack(() => { void load(requested); });
  });
</script>

<section class="stack">
  <div class="chips">
    {#each periods as period}<button type="button" class="chip" aria-pressed={days === period.days} onclick={() => days = period.days}>{period.title}</button>{/each}
  </div>
  {#if stats}
    <dl class="stats">
      <div class="panel"><dt>Выручка</dt><dd>{money(stats.revenue)}</dd></div>
      <div class="panel"><dt>Средний чек</dt><dd>{money(stats.avg_check)}</dd></div>
      <div class="panel"><dt>Всего заказов</dt><dd>{stats.orders_count}</dd></div>
      <div class="panel"><dt>Выполнено</dt><dd>{stats.done_count}</dd></div>
      <div class="panel"><dt>Отменено и отклонено</dt><dd>{stats.cancelled_count}</dd></div>
    </dl>
    <div class="panel">
      <h2>Топ блюд</h2>
      {#if stats.top.length}
        <table>
          <thead><tr><th scope="col">Блюдо</th><th scope="col">Порций</th><th scope="col">Сумма</th></tr></thead>
          <tbody>{#each stats.top as item}<tr><th scope="row">{item.title}</th><td>{item.qty}</td><td class="money">{money(item.amount)}</td></tr>{/each}</tbody>
        </table>
      {:else}<p class="muted">За выбранный период данных пока нет.</p>{/if}
    </div>
  {:else if problem}
    <StateCard title="Не удалось загрузить статистику" message={problem} action="Повторить" onAction={() => load(days)} />
  {:else}<p class="message" role="status">Загружаем статистику…</p>{/if}
</section>

<style>
  .stats { margin: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }
  dt { color: var(--muted); font-size: .86rem; line-height: 1.4; }
  dd { margin: 5px 0 0; font-size: 1.4rem; font-weight: 850; }
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: 8px 4px; text-align: left; font-size: .84rem; border-bottom: 1px solid var(--border); }
  thead th { color: var(--muted); }
  td:last-child, thead th:last-child { text-align: right; }
  tbody tr:last-child > * { border-bottom: none; }
  @media (max-width: 430px) { .stats { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
</style>
