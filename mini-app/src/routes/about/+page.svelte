<script lang="ts">
  import { invalidate } from '$app/navigation';
  import { ArrowRight, Bike, Clock3, MapPin, Phone, Store } from '@lucide/svelte';
  import StateCard from '$lib/components/StateCard.svelte';
  import { money } from '$lib/format';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  let shop = $derived(data.catalog?.shop);
</script>

<svelte:head><title>О заведении — Nori</title></svelte:head>

<div class="container page">
  <div class="page-heading"><h1>О заведении</h1></div>
  {#if shop}
    <div class="about">
      <img src="/api/photos/system/about.jpg" alt="Интерьер суши-бара" width="640" height="480" />
      <div class="panel stack">
        <div class="about-detail"><MapPin size={22} /><div><strong>Адрес</strong><p>{shop.address}</p></div></div>
        <div class="about-detail"><Phone size={22} /><div><strong>Телефон</strong><p><a href={`tel:${shop.phone.replace(/[^+\d]/g, '')}`}>{shop.phone}</a></p></div></div>
        <div class="about-detail"><Clock3 size={22} /><div><strong>Часы работы</strong><p>{shop.hours}</p></div></div>
        <div class="about-detail"><Bike size={22} /><div><strong>Доставка</strong><p>{shop.zone}. Минимальная сумма — {money(shop.min_order)}. {shop.delivery_price ? `Доставка ${money(shop.delivery_price)}, бесплатно от ${money(shop.free_from)}.` : 'Доставка бесплатная.'}</p></div></div>
        <div class="about-detail"><Store size={22} /><div><strong>Самовывоз</strong><p>{shop.pickup_discount ? `Скидка ${shop.pickup_discount}%. ` : ''}Оплата при получении наличными, картой или переводом.</p></div></div>
        <a class="button primary wide" href="/catalog">Открыть меню <ArrowRight size={17} /></a>
      </div>
    </div>
  {:else}
    <StateCard title="Данные временно недоступны" action="Повторить" onAction={() => { void invalidate('nori:catalog'); }} />
  {/if}
</div>

<style>
  .about { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
  .about > img { background: var(--surface); width: 100%; height: 100%; max-height: 490px; object-fit: cover; border: 1px solid var(--border); border-radius: var(--radius); }
  .about-detail { display: flex; gap: 12px; align-items: flex-start; }
  .about-detail :global(svg) { color: var(--accent); margin-top: 2px; }
  strong { font-size: .91rem; }
  p { color: var(--muted); line-height: 1.65; font-size: .88rem; margin-top: 2px; }
  @media (max-width: 720px) { .about { grid-template-columns: 1fr; gap: 14px; } .about > img { max-height: 250px; } }
</style>
