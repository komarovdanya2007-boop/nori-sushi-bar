<script lang="ts">
  import { Minus, Plus } from '@lucide/svelte';

  let { count, increment, decrement, busy = false, min = 1, max = 99, label = 'Количество' }: {
    count: number; increment: () => void; decrement: () => void; busy?: boolean; min?: number; max?: number; label?: string;
  } = $props();
</script>

<div class="quantity" role="group" aria-label={label}>
  <button type="button" aria-label="Уменьшить количество" disabled={busy || count <= min} onclick={decrement}><Minus size={16} /></button>
  <span aria-live="polite">{count}</span>
  <button type="button" aria-label="Увеличить количество" disabled={busy || count >= max} onclick={increment}><Plus size={16} /></button>
</div>

<style>
  .quantity { display: inline-flex; align-items: center; border: 1px solid var(--border); border-radius: 11px; background: #1d171a; width: max-content; }
  button { display: grid; place-items: center; border: 0; border-radius: 10px; height: 44px; width: 44px; background: transparent; color: var(--text); }
  button:hover:not(:disabled) { background: var(--red-tint); color: var(--accent); }
  span { font-size: .92rem; font-variant-numeric: tabular-nums; min-width: 24px; font-weight: 850; text-align: center; }
</style>
