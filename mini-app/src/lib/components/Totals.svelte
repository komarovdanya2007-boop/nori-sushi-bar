<script lang="ts">
  import { money } from '$lib/format';
  import type { Delivery } from '$lib/types';

  let { totals, method }: {
    totals: { items_total: number; delivery_price: number; discount: number; total: number }; method: Delivery;
  } = $props();
</script>

<dl>
  <div><dt>Блюда</dt><dd>{money(totals.items_total)}</dd></div>
  {#if method === 'delivery'}
    <div><dt>Доставка</dt><dd>{totals.delivery_price ? money(totals.delivery_price) : 'Бесплатно'}</dd></div>
  {/if}
  {#if totals.discount}<div><dt>Скидка за самовывоз</dt><dd class="discount">−{money(totals.discount)}</dd></div>{/if}
  <div class="total"><dt>Итого</dt><dd>{money(totals.total)}</dd></div>
</dl>

<style>
  dl { display: grid; gap: 11px; margin: 0; }
  dl div { display: flex; justify-content: space-between; gap: 10px; font-size: .91rem; }
  dt { color: var(--muted); }
  dd { margin: 0; text-align: right; white-space: nowrap; font-weight: 750; font-variant-numeric: tabular-nums; }
  .discount { color: var(--green); }
  .total { border-top: 1px solid var(--border); margin-top: 3px; padding-top: 13px; font-size: 1.16rem; }
  .total dt { color: var(--text); font-weight: 820; }
</style>
