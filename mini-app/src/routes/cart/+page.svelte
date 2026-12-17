<script lang="ts">
  import { ArrowRight, Bike, ShoppingBag, Store, Trash2 } from '@lucide/svelte';
  import { useApp } from '$lib/app.svelte';
  import { money } from '$lib/format';
  import type { Delivery } from '$lib/types';
  import RequireUser from '$lib/components/RequireUser.svelte';
  import StateCard from '$lib/components/StateCard.svelte';
  import Quantity from '$lib/components/Quantity.svelte';
  import Totals from '$lib/components/Totals.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const app = useApp();
  let method = $state<Delivery>('delivery');
  let confirmClear = $state(false);
  let items = $derived(app.cart?.items ?? []);
  let price = $derived(app.cart?.totals[method]);
  let unavailable = $derived(items.some((item) => !item.available));

  $effect(() => {
    if (app.phase === 'ready') void app.refreshCart();
  });

  async function clear() {
    if (await app.mutate('clear', undefined, undefined, 'Корзина очищена')) confirmClear = false;
  }
</script>

<svelte:head><title>Корзина — Nori</title></svelte:head>

<div class="container page">
  <div class="page-heading"><h1>Корзина</h1></div>
  {#snippet bag()}<ShoppingBag size={28} strokeWidth={1.6} />{/snippet}
  <RequireUser>
    {#if items.length && price}
      <div class="columns">
        <div class="stack">
          <div class="panel basket">
            {#each items as item (item.product_id)}
              <article class="basket-row">
                <img src={item.image} alt="" width="90" height="76" loading="lazy" />
                <div class="basket-name">
                  {#if item.available}<a href={`/catalog/${item.product_id}`}>{item.title}</a>
                  {:else}<strong>{item.title}</strong>{/if}
                  <small>{item.available ? `${money(item.price)} за порцию` : 'Сейчас недоступно'}</small>
                </div>
                <div class="basket-actions">
                  {#if item.available}
                    <Quantity count={item.qty} min={0} label={item.title} busy={app.cartBusy}
                      increment={() => { void app.mutate('add', item.product_id, 1); }}
                      decrement={() => { void app.mutate('decrease', item.product_id); }} />
                    <strong class="money">{money(item.qty * item.price)}</strong>
                  {/if}
                  <button class="icon-button remove" type="button" aria-label={`Удалить: ${item.title}`}
                    disabled={app.cartBusy} onclick={() => app.mutate('remove', item.product_id)}><Trash2 size={17} /></button>
                </div>
              </article>
            {/each}
          </div>
          {#if confirmClear}
            <div class="panel stack">
              <p>Удалить все блюда из корзины?</p>
              <div class="inline-actions">
                <button class="button danger" disabled={app.cartBusy} onclick={clear}>Очистить корзину</button>
                <button class="button secondary" onclick={() => confirmClear = false}>Оставить</button>
              </div>
            </div>
          {:else}
            <div class="between basket-links">
              <a class="text-link" href="/catalog">Продолжить покупки <ArrowRight size={17} /></a>
              <button class="button quiet" onclick={() => confirmClear = true}>Очистить</button>
            </div>
          {/if}
        </div>
        <div class="panel stack">
          <h2>Ваш заказ</h2>
          <div class="chips">
            <button type="button" class="chip" aria-pressed={method === 'delivery'} onclick={() => method = 'delivery'}><Bike size={16} />Доставка</button>
            <button type="button" class="chip" aria-pressed={method === 'pickup'} onclick={() => method = 'pickup'}><Store size={16} />Самовывоз</button>
          </div>
          <Totals totals={price} {method} />
          {#if unavailable}<p class="message error">Перед оформлением уберите недоступные блюда.</p>
          {:else if price.shortfall}<p class="message">Для доставки добавьте блюда ещё на {money(price.shortfall)} или выберите самовывоз.</p>{/if}
          {#if data.catalog?.shop.closed_reason}<p class="message">{data.catalog.shop.closed_reason}</p>{/if}
          {#if !unavailable && !price.shortfall}
            <a class="button primary wide" href={`/checkout?mode=${method}`}>Оформить заказ <ArrowRight size={18} /></a>
          {/if}
        </div>
      </div>
    {:else}
      <StateCard title="Корзина пуста" message="Выберите блюда в каталоге, и они появятся здесь." action="Открыть меню" href="/catalog" icon={bag} />
    {/if}
  </RequireUser>
</div>

<style>
  .basket { padding-block: 4px; }
  .basket-row { min-height: 99px; display: grid; grid-template-columns: 76px minmax(0, 1fr) auto; gap: 12px; align-items: center; padding-block: 11px; }
  .basket-row + .basket-row { border-top: 1px solid var(--border); }
  .basket-row img { aspect-ratio: 1.15; object-fit: cover; height: auto; width: 100%; border-radius: 10px; background: var(--raised); }
  .basket-name a, .basket-name strong { font-size: .96rem; font-weight: 850; overflow-wrap: anywhere; }
  .basket-name a:hover { color: var(--accent); }
  .basket-name small { display: block; color: var(--muted); margin-top: 3px; font-size: .78rem; }
  .basket-actions { display: flex; align-items: center; justify-content: flex-end; gap: 10px; }
  .basket-actions strong { font-size: .92rem; }
  .remove { min-width: 44px; min-height: 44px; color: var(--muted); }
  .remove:hover { color: var(--accent); }
  .stack h2 { margin: 0; }
  .basket-links a { min-height: 44px; font-size: .84rem; }
  @media (max-width: 970px) and (min-width: 721px) { .basket-row { grid-template-columns: 67px minmax(0, 1fr); } .basket-actions { grid-column: 2; justify-content: flex-start; } }
  @media (max-width: 580px) {
    .basket-row { grid-template-columns: 65px minmax(0, 1fr); }
    .basket-actions { grid-column: 2; justify-content: flex-start; flex-wrap: wrap; gap: 6px; }
    .basket-actions strong { margin-right: auto; }
  }
</style>
