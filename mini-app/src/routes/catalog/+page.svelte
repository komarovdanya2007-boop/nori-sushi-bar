<script lang="ts">
  import { invalidate } from '$app/navigation';
  import { page } from '$app/state';
  import { Search, X } from '@lucide/svelte';
  import ProductCard from '$lib/components/ProductCard.svelte';
  import StateCard from '$lib/components/StateCard.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  let query = $state('');
  let active = $derived(Number(page.url.searchParams.get('category')) || 0);
  let shown = $derived.by(() => {
    const term = query.trim().toLocaleLowerCase('ru');
    return (data.catalog?.products ?? []).filter((item) =>
      (!active || active === item.category_id) &&
      (!term || `${item.title} ${item.description}`.toLocaleLowerCase('ru').includes(term))
    );
  });
</script>

<svelte:head><title>Каталог — Nori</title></svelte:head>

<div class="container page">
  <div class="page-heading"><h1>Каталог</h1></div>
  {#if data.catalog}
    <div class="filters">
      <nav class="chips" aria-label="Категории меню">
        <a href="/catalog" class="chip" aria-current={!active ? 'page' : undefined} data-sveltekit-noscroll>Всё меню</a>
        {#each data.catalog.categories as category (category.id)}
          <a href={`/catalog?category=${category.id}`} class="chip" aria-current={active === category.id ? 'page' : undefined} data-sveltekit-noscroll>{category.title}</a>
        {/each}
      </nav>
      <div class="search" role="search">
        <Search size={18} />
        <input aria-label="Поиск по меню" type="search" placeholder="Поиск по меню" bind:value={query} />
        {#if query}<button type="button" class="icon-button" aria-label="Очистить поиск" onclick={() => query = ''}><X size={17} /></button>{/if}
      </div>
    </div>
    {#if shown.length}
      <div class="product-grid">
        {#each shown as item (item.id)}<ProductCard product={item} />{/each}
      </div>
    {:else}
      <StateCard
        title={query ? 'Ничего не нашли' : 'Здесь пока нет блюд'}
        message={query ? 'Попробуйте другой запрос или выберите другую категорию.' : 'В других категориях могут быть доступные блюда.'}
        action={query ? 'Сбросить поиск' : 'Всё меню'}
        href={query ? undefined : '/catalog'}
        onAction={() => query = ''}
      />
    {/if}
  {:else}
    <StateCard title="Каталог временно недоступен" action="Повторить" onAction={() => { void invalidate('nori:catalog'); }} />
  {/if}
</div>

<style>
  .filters { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 13px; margin-bottom: 21px; }
  .search { display: flex; align-items: center; position: relative; flex: 1 1 210px; max-width: 280px; color: var(--muted); }
  .search > :global(svg) { position: absolute; left: 13px; pointer-events: none; }
  .search input { min-height: 44px; padding-inline: 39px 45px; }
  .search input::-webkit-search-cancel-button { display: none; }
  .search button { position: absolute; right: 1px; border: none; background: transparent; color: var(--muted); min-width: 44px; min-height: 42px; }
  @media (max-width: 720px) {
    .filters { flex-direction: column-reverse; align-items: stretch; }
    .search { flex: auto; max-width: none; }
    .chips { gap: 6px; }
    .chip { font-size: .78rem; padding-inline: 10px; }
  }
</style>
