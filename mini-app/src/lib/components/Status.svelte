<script lang="ts">
  import type { OrderSummary } from '$lib/types';
  let { order }: { order: OrderSummary } = $props();
</script>

<span class:positive={['done', 'ready', 'accepted'].includes(order.status)}
  class:negative={['rejected', 'cancelled'].includes(order.status)}>{order.status_title}</span>

<style>
  span { display: inline-flex; align-items: center; gap: 6px; border-radius: 999px; background: #32252a; color: #ffb7bd; font-size: .73rem; font-weight: 850; padding: 5px 9px; line-height: 1.3; }
  span::before { content: ''; width: 6px; height: 6px; flex: 0 0 6px; border-radius: 100%; background: currentColor; }
  .positive { background: #213129; color: var(--green); }
  .negative { background: #402027; color: #ffc0c7; }
</style>
