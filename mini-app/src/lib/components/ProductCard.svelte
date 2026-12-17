<script lang="ts">
  import { Plus } from '@lucide/svelte';
  import { useApp } from '$lib/app.svelte';
  import { money, portion } from '$lib/format';
  import type { Product } from '$lib/types';

  let { product }: { product: Product } = $props();
  const app = useApp();
  let metadata = $derived(portion(product));
</script>

<article class="product">
  <a href={`/catalog/${product.id}`} class="product-link">
    <div class="photo">
      <img src={product.image} alt="" width="360" height="280" loading="lazy" decoding="async" />
    </div>
    <div class="product-info">
      <h3>{product.title}</h3>
      {#if metadata}<p>{metadata}</p>{/if}
    </div>
  </a>
  <div class="product-footer">
    <strong class="money">{money(product.price)}</strong>
    <button
      type="button"
      aria-label={`В корзину: ${product.title}`}
      disabled={app.cartBusy}
      onclick={() => app.mutate('add', product.id, 1, `Добавлено: ${product.title}`)}
    ><Plus size={21} strokeWidth={2} /></button>
  </div>
</article>

<style>
  .product { display: flex; flex-direction: column; min-width: 0; min-height: 100%; background: var(--surface); border: 1px solid var(--border); border-radius: 17px; overflow: hidden; transition: border-color .2s; }
  .product:hover { border-color: #563a42; }
  .product-link { display: block; flex: 1; }
  .product-link:focus-visible { outline-offset: -3px; }
  .photo { aspect-ratio: 1.4; background: linear-gradient(140deg, #332024, #161213); overflow: hidden; position: relative; }
  .photo img { width: 100%; height: 100%; object-fit: cover; transition: transform .35s; }
  .product:hover img { transform: scale(1.035); }
  .product-info { padding: 13px 15px 3px; }
  h3 { font-weight: 830; font-size: .99rem; line-height: 1.34; letter-spacing: -.02em; overflow-wrap: anywhere; }
  p { font-size: .79rem; margin-top: 5px; color: var(--muted); }
  .product-footer { padding: 3px 12px 10px 15px; display: flex; align-items: center; justify-content: space-between; gap: 5px; }
  strong { font-size: 1.08rem; font-weight: 880; }
  button { display: grid; place-items: center; min-width: 44px; min-height: 44px; padding: 0; background: var(--red-tint); color: var(--accent); border: 1px solid #582830; border-radius: 11px; }
  button:hover:not(:disabled) { background: var(--red); border-color: var(--red); color: white; }
  @media (max-width: 520px) {
    .photo { aspect-ratio: 1.22; }
    .product-info { padding-inline: 10px; }
    .product-footer { padding-inline: 10px; }
    h3 { font-size: .88rem; }
    strong { font-size: .99rem; }
  }
</style>
