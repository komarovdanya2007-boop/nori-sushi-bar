<script lang="ts">
  import { page } from '$app/state';
  import { BarChart3, Grid2X2, Megaphone, ReceiptText, Settings, Utensils } from '@lucide/svelte';
  import RequireUser from '$lib/components/RequireUser.svelte';
  import AdminOrders from '$lib/components/admin/AdminOrders.svelte';
  import AdminProducts from '$lib/components/admin/AdminProducts.svelte';
  import AdminCategories from '$lib/components/admin/AdminCategories.svelte';
  import AdminSettings from '$lib/components/admin/AdminSettings.svelte';
  import AdminStats from '$lib/components/admin/AdminStats.svelte';
  import AdminMailing from '$lib/components/admin/AdminMailing.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const sections = [
    { key: 'orders', title: 'Заказы', icon: ReceiptText },
    { key: 'products', title: 'Блюда', icon: Utensils },
    { key: 'categories', title: 'Категории', icon: Grid2X2 },
    { key: 'stats', title: 'Статистика', icon: BarChart3 },
    { key: 'settings', title: 'Настройки', icon: Settings },
    { key: 'mailing', title: 'Рассылка', icon: Megaphone }
  ];
  let section = $derived(sections.find((item) => item.key === page.url.searchParams.get('view')) ?? sections[0]);
</script>

<svelte:head><title>Админка — Nori</title></svelte:head>

<div class="container page">
  <div class="page-heading"><h1>Админка</h1></div>
  <RequireUser admin>
    <nav class="chips admin-nav" aria-label="Разделы админки">
      {#each sections as item}
        <a class="chip" href={`/admin?view=${item.key}`} aria-current={section.key === item.key ? 'page' : undefined}>
          <item.icon size={16} />{item.title}
        </a>
      {/each}
    </nav>
    {#if section.key === 'orders'}<AdminOrders timeZone={data.catalog?.shop.timezone} />
    {:else if section.key === 'products'}<AdminProducts />
    {:else if section.key === 'categories'}<AdminCategories />
    {:else if section.key === 'stats'}<AdminStats />
    {:else if section.key === 'settings'}<AdminSettings />
    {:else}<AdminMailing />{/if}
  </RequireUser>
</div>

<style>
  .admin-nav { margin-bottom: 19px; }
  @media (max-width: 720px) { .chips { gap: 6px; } .chip { font-size: .79rem; padding-inline: 10px; } }
</style>
