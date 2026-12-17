<script lang="ts">
  import { ChevronRight, ReceiptText } from '@lucide/svelte';
  import { dateLabel, deliveryNames, money } from '$lib/format';
  import type { OrderSummary } from '$lib/types';
  import Status from './Status.svelte';

  let { orders, timeZone, base = '/orders' }: { orders: OrderSummary[]; timeZone?: string; base?: string } = $props();
</script>

<ul class="order-list">
  {#each orders as order (order.id)}
    <li>
      <a href={`${base}/${order.id}`}>
        <span class="order-icon"><ReceiptText size={22} strokeWidth={1.6} /></span>
        <span class="order-label">
          <strong>Заказ №{order.id}</strong>
          <small>{dateLabel(order.created_at, timeZone)} · {deliveryNames[order.delivery_type]}{order.name ? ` · ${order.name}` : ''}</small>
        </span>
        <span class="state"><Status {order} /></span>
        <strong class="money">{money(order.total)}</strong>
        <ChevronRight class="chevron" size={18} />
      </a>
    </li>
  {/each}
</ul>

<style>
  .order-list { list-style: none; display: grid; gap: 9px; padding: 0; margin: 0; }
  a { display: grid; grid-template-columns: auto minmax(0, 1fr) auto auto auto; gap: 12px; align-items: center; min-height: 74px; padding: 11px 15px; border: 1px solid var(--border); background: var(--surface); border-radius: 13px; }
  a:hover { border-color: #70404b; }
  .order-icon { color: var(--accent); background: var(--red-tint); display: grid; place-items: center; border-radius: 10px; height: 40px; width: 40px; }
  .order-label { min-width: 0; overflow-wrap: anywhere; }
  .order-label small { display: block; color: var(--muted); font-size: .78rem; margin-top: 3px; }
  a > strong { min-width: 62px; text-align: right; }
  a :global(.chevron) { color: var(--muted); }
  @media (max-width: 590px) {
    a { grid-template-columns: minmax(0, 1fr) auto; gap: 6px 10px; padding-inline: 12px; }
    .order-icon, a :global(.chevron) { display: none; }
    .state { grid-row: 2; grid-column: 1; }
  }
</style>
