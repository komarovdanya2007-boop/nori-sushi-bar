<script lang="ts">
  import { page } from '$app/state';
  import { ArrowLeft, ChevronLeft, ChevronRight, ShoppingBag } from '@lucide/svelte';
  import StateCard from '$lib/components/StateCard.svelte';
  import Quantity from '$lib/components/Quantity.svelte';
  import { useApp } from '$lib/app.svelte';
  import { money } from '$lib/format';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const app = useApp();
  let qty = $state(1);
  let id = $derived(Number(page.params.id));
  let product = $derived(data.catalog?.products.find((item) => item.id === id));
  let category = $derived(data.catalog?.categories.find((item) => item.id === product?.category_id));
  let neighbours = $derived((data.catalog?.products ?? []).filter((item) => item.category_id === category?.id));
  let position = $derived(neighbours.findIndex((item) => item.id === id));
  let previous = $derived(neighbours[position - 1]);
  let next = $derived(neighbours[position + 1]);
  let catalogHref = $derived(category ? `/catalog?category=${category.id}` : '/catalog');

  $effect(() => {
    if (id) qty = 1;
  });
</script>

<svelte:head><title>{product?.title ?? 'Блюдо'} — Nori</title></svelte:head>

<div class="container page">
  <a class="text-link back-link" href={catalogHref}><ArrowLeft size={17} />{category?.title ?? 'Каталог'}</a>
  {#if product}
    {#key id}
      <div class="product-detail">
        <figure><img src={product.image} alt={product.title} width="640" height="540" fetchpriority="high" /></figure>
        <div class="detail-body">
          <div class="detail-heading">
            {#if category}<p class="eyebrow">{category.title}</p>{/if}
            <h1>{product.title}</h1>
          </div>
          {#if product.weight_g || product.pieces}
            <div class="specs">
              {#if product.weight_g}<span>{product.weight_g} г</span>{/if}
              {#if product.pieces}<span>{product.pieces} шт.</span>{/if}
            </div>
          {/if}
          {#if product.description}<p class="description">{product.description}</p>{/if}
          <div class="buy">
            <Quantity count={qty} min={1} max={20} increment={() => qty += 1} decrement={() => qty -= 1} />
            <button type="button" class="button primary" disabled={app.cartBusy}
              onclick={() => { if (product) void app.mutate('add', product.id, qty, `Добавлено: ${product.title} × ${qty}`); }}>
              <ShoppingBag size={18} /> В корзину · {money(product.price * qty)}
            </button>
          </div>
          {#if previous || next}
            <nav class="neighbours" aria-label="Соседние блюда">
              {#if previous}<a class="text-link" href={`/catalog/${previous.id}`}><ChevronLeft size={17} />{previous.title}</a>{:else}<span></span>{/if}
              {#if next}<a class="text-link" href={`/catalog/${next.id}`}>{next.title}<ChevronRight size={17} /></a>{/if}
            </nav>
          {/if}
        </div>
      </div>
    {/key}
  {:else}
    <StateCard title="Блюдо сейчас недоступно" action="Открыть каталог" href="/catalog" />
  {/if}
</div>

<style>
  .product-detail { display: grid; grid-template-columns: 1.13fr 1fr; min-width: 0; align-items: center; gap: clamp(24px, 5.5vw, 72px); }
  figure { margin: 0; background: var(--surface); border-radius: 22px; border: 1px solid var(--border); overflow: hidden; }
  figure img { width: 100%; height: auto; aspect-ratio: 1.24; object-fit: cover; }
  .detail-body { display: grid; gap: 16px; min-width: 0; }
  h1 { font-size: clamp(2.15rem, 5.2vw, 3.9rem); line-height: 1.05; letter-spacing: -.064em; margin-top: 6px; overflow-wrap: anywhere; }
  .description { color: var(--muted); line-height: 1.65; }
  .specs { display: flex; flex-wrap: wrap; gap: 8px; }
  .specs span { padding: 5px 10px; border: 1px solid var(--border); background: var(--surface); border-radius: 8px; font-size: .8rem; color: var(--muted); }
  .buy { display: flex; flex-wrap: wrap; gap: 10px; margin-block: 5px; }
  .buy button { flex: 1 1 185px; }
  .neighbours { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; border-top: 1px solid var(--border); padding-top: 5px; }
  .neighbours a { min-height: 44px; font-size: .82rem; }
  .neighbours a:last-child { justify-self: end; text-align: right; }
  @media (max-width: 720px) { .product-detail { grid-template-columns: minmax(0, 1fr); gap: 19px; } }
</style>
