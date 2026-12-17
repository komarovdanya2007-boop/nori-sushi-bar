<script lang="ts">
  import { invalidate } from '$app/navigation';
  import { ArrowRight, ArrowUpRight, Bike, Clock3, Store } from '@lucide/svelte';
  import ProductCard from '$lib/components/ProductCard.svelte';
  import StateCard from '$lib/components/StateCard.svelte';
  import { money } from '$lib/format';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  let shop = $derived(data.catalog?.shop);
  let categories = $derived((data.catalog?.categories ?? []).map((category) => ({
    ...category,
    image: data.catalog?.products.find((item) => item.category_id === category.id)?.image
  })));
  let featured = $derived.by(() => {
    const products = data.catalog?.products ?? [];
    const first = categories.map((category) => products.find((item) => item.category_id === category.id));
    return [...new Set([...first.filter((item) => item !== undefined), ...products])].slice(0, 4);
  });
</script>

<div class="container home">
  <section class="hero" aria-labelledby="home-title">
    <img class="hero-photo" src="/api/photos/system/welcome.jpg" alt="" width="1536" height="1024" fetchpriority="high" />
    <div class="hero-shade"></div>
    <div class="hero-body">
      <p class="hero-kicker">Японская кухня</p>
      <h1 id="home-title">Япония<br /><em>на вкус.</em></h1>
      <p class="hero-description">Суши, роллы и сеты с доставкой<br class="desktop-break" /> и на самовывоз.</p>
      <a class="button primary hero-button" href="/catalog">Открыть меню <ArrowRight size={19} /></a>
    </div>
  </section>

  {#if shop}
    <div class="facts" aria-label="Условия заказа">
      <a class="fact" href="/about">
        <span class="fact-icon"><Bike size={21} /></span>
        <span><strong>Доставка</strong><small>{shop.delivery_price === 0 ? 'Бесплатно' : `Бесплатно от ${money(shop.free_from)}`}</small></span>
      </a>
      <a class="fact" href="/about">
        <span class="fact-icon"><Store size={20} /></span>
        <span><strong>Самовывоз</strong><small>{shop.pickup_discount ? `Скидка ${shop.pickup_discount}%` : 'Из суши-бара'}</small></span>
      </a>
      <a class="fact" href="/about" title={shop.closed_reason ?? 'Приём заказов открыт'}>
        <span class="fact-icon"><Clock3 size={20} /></span>
        <span><strong>{shop.accepting ? 'Часы работы' : 'Заказы на паузе'}</strong><small>{shop.hours}</small></span>
      </a>
    </div>
  {/if}

  {#if categories.length}
    <section class="home-section">
      <div class="section-head">
        <h2>Категории</h2>
        <a class="text-link" href="/catalog">Весь каталог <ArrowRight size={17} /></a>
      </div>
      <div class="category-grid">
        {#each categories as category (category.id)}
          <a class="category" href={`/catalog?category=${category.id}`}>
            {#if category.image}
              <img src={category.image} alt="" width="320" height="170" loading="lazy" decoding="async" />
            {/if}
            <span class="category-title">{category.title}</span>
            <span class="category-arrow" aria-hidden="true"><ArrowUpRight size={16} /></span>
          </a>
        {/each}
      </div>
    </section>
  {/if}

  {#if featured.length}
    <section class="home-section">
      <div class="section-head"><h2>Стоит попробовать</h2></div>
      <div class="product-grid">
        {#each featured as item (item.id)}<ProductCard product={item} />{/each}
      </div>
    </section>
  {:else}
    <section class="home-section">
      {#if data.catalog}
        <StateCard title="Меню обновляется" message="Загляните сюда позже." />
      {:else}
        <StateCard title="Меню временно недоступно" action="Повторить" onAction={() => { void invalidate('nori:catalog'); }} />
      {/if}
    </section>
  {/if}
</div>

<style>
  .home { padding-block: 29px 64px; }
  .hero { position: relative; isolation: isolate; overflow: hidden; min-height: 438px; display: flex; align-items: center; background: #211315; border: 1px solid #432b31; border-radius: 24px; }
  .hero-photo { position: absolute; inset: 0 0 0 auto; width: 78%; height: 100%; max-width: none; object-fit: cover; object-position: 64% 57%; z-index: -2; }
  .hero-shade { position: absolute; inset: 0; z-index: -1; background: linear-gradient(90deg, #211315 0%, #211315 21%, #211315f3 29%, #211315a8 42%, #21131529 61%, transparent 79%), linear-gradient(0deg,#10090b5c,transparent 55%); }
  .hero-body { padding: 41px 0 46px clamp(36px, 5.4vw, 72px); }
  .hero-kicker { display: flex; align-items: center; gap: 10px; margin-bottom: 16px; color: #ff9a9c; text-transform: uppercase; font-weight: 850; font-size: .73rem; letter-spacing: .19em; }
  .hero-kicker::before { content: ''; width: 23px; height: 1px; background: #ff707c; }
  h1 { font-size: clamp(4.5rem, 8.1vw, 6.7rem); font-weight: 875; letter-spacing: -.089em; line-height: .87; }
  h1 em { font-family: 'Cormorant Garamond', Georgia, serif; color: #ff777f; font-size: 1.1em; font-weight: 600; line-height: .74; letter-spacing: -.054em; }
  .hero-description { margin-top: 21px; color: #e3cfd0; font-size: clamp(.9rem, 1.5vw, 1.1rem); line-height: 1.54; font-weight: 610; }
  .hero-button { min-height: 52px; padding-inline: 20px; margin-top: 23px; gap: 16px; }
  .facts { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); margin-top: 16px; background: var(--surface); border-radius: 17px; border: 1px solid var(--border); }
  .fact { min-width: 0; min-height: 79px; padding: 12px 19px; display: flex; align-items: center; gap: 13px; }
  .fact + .fact { border-left: 1px solid var(--border); }
  .fact:hover .fact-icon { background: #4a222b; }
  .fact-icon { width: 40px; height: 40px; flex: 0 0 40px; display: grid; place-items: center; border-radius: 11px; background: var(--red-tint); color: var(--accent); }
  .fact strong, .fact small { display: block; }
  .fact strong { font-size: .89rem; font-weight: 840; }
  .fact small { margin-top: 4px; font-size: .8rem; color: var(--muted); line-height: 1.32; }
  .home-section { margin-top: 35px; }
  .section-head { margin-bottom: 12px; min-height: 45px; display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .section-head h2 { font-size: clamp(1.6rem, 3.6vw, 2.25rem); letter-spacing: -.06em; line-height: 1.1; }
  .section-head a { min-height: 44px; font-size: .83rem; white-space: nowrap; }
  .category-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
  .category { position: relative; display: flex; align-items: end; isolation: isolate; min-height: 120px; overflow: hidden; border-radius: 15px; border: 1px solid #473235; background: #301c21; padding: 13px 15px; transition: border-color .2s; }
  .category::before { content: ''; position: absolute; inset: 0; z-index: -1; background: linear-gradient(0deg, #10090be8, #130a0b32 82%), linear-gradient(90deg, #1d0b10a8, transparent 75%); }
  .category:hover { border-color: #b05966; }
  .category img { position: absolute; z-index: -2; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: center 54%; transition: transform .35s; }
  .category:hover img { transform: scale(1.06); }
  .category-title { font-size: 1.02rem; font-weight: 865; padding-right: 20px; line-height: 1.22; overflow-wrap: anywhere; }
  .category-arrow { display: grid; place-items: center; position: absolute; right: 11px; bottom: 11px; width: 27px; height: 27px; border-radius: 8px; background: #231619a8; border: 1px solid #f4dae75a; }
  @media (max-width: 850px) {
    .category-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  }
  @media (max-width: 720px) {
    .home { padding-block: 16px 38px; }
    .hero { min-height: 391px; border-radius: 19px; align-items: end; }
    .hero-photo { height: 83%; width: 100%; object-position: 51% 49%; inset: 0 0 auto; }
    .hero-shade { background: linear-gradient(0deg, #201113 1%, #201113 16%, #201113ee 29%, #201113ba 51%, #120a0c28 90%), linear-gradient(90deg, #140d11b5, transparent 80%); }
    .hero-body { padding: 105px 22px 24px; }
    .hero-kicker { font-size: .65rem; margin-bottom: 13px; }
    h1 { font-size: clamp(3.55rem, 13vw, 5.3rem); }
    .hero-description { margin-top: 13px; font-size: .88rem; max-width: 24ch; line-height: 1.5; }
    .desktop-break { display: none; }
    .hero-button { min-height: 48px; margin-top: 16px; padding-inline: 14px; }
    .facts { margin-top: 11px; }
    .fact { min-height: 100px; padding: 9px 6px; justify-content: start; flex-direction: column; gap: 6px; text-align: center; }
    .fact-icon { width: 32px; height: 32px; flex-basis: 32px; border-radius: 9px; }
    .fact-icon :global(svg) { width: 17px; height: 17px; }
    .fact strong { font-size: .72rem; }
    .fact small { margin-top: 2px; font-size: .64rem; }
    .home-section { margin-top: 23px; }
    .section-head { margin-bottom: 7px; }
    .section-head a { font-size: .77rem; }
    .category-grid { gap: 10px; }
    .category { min-height: 101px; padding: 11px 9px; }
    .category-title { font-size: .89rem; }
    .category-arrow { width: 24px; height: 24px; right: 8px; bottom: 8px; }
  }
</style>
