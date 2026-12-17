<script lang="ts">
  import '@fontsource-variable/manrope';
  import '@fontsource/cormorant-garamond/600-italic.css';
  import '../app.css';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { House, Grid2X2, ShoppingBag, ReceiptText, ChevronRight, CircleCheck, CircleAlert, UserRound } from '@lucide/svelte';
  import { onMount } from 'svelte';
  import { provideApp } from '$lib/app.svelte';
  import { authLink } from '$lib/auth-links';
  import type { LayoutProps } from './$types';

  let { children, data }: LayoutProps = $props();
  const app = provideApp();
  const tabs = [
    { href: '/', label: 'Главная', icon: House },
    { href: '/catalog', label: 'Каталог', icon: Grid2X2 },
    { href: '/cart', label: 'Корзина', icon: ShoppingBag },
    { href: '/orders', label: 'Заказы', icon: ReceiptText }
  ];
  let path = $derived(page.url.pathname);
  let count = $derived(app.cart?.items.length ?? 0);
  let activeTab = $derived(tabs.findIndex((tab) => isActive(tab.href)));
  let dragPosition = $state<number | null>(null);
  let settlingTab = $state<number | null>(null);
  let indicatorPosition = $derived(dragPosition ?? settlingTab ?? activeTab);
  let gesture: { pointerId: number; startX: number; tab: number; step: number } | null = null;
  let suppressClick = false;
  let accountHref = $derived(app.profile ? '/account' : authLink('/login', path + page.url.search));
  let accountLabel = $derived(app.profile ? 'Аккаунт' : 'Войти');

  function isActive(href: string) {
    return href === '/' ? path === href :
      path === href || path.startsWith(href + '/') || (href === '/cart' && path === '/checkout');
  }

  function startDrag(event: PointerEvent, index: number, link: HTMLAnchorElement) {
    if (!event.isPrimary || event.button !== 0) return;
    suppressClick = false;
    if (index !== activeTab || settlingTab !== null || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
    const gap = parseFloat(getComputedStyle(link.parentElement!).columnGap);
    gesture = {
      pointerId: event.pointerId,
      startX: event.clientX,
      tab: index,
      step: link.getBoundingClientRect().width + gap
    };
    link.setPointerCapture(event.pointerId);
  }

  function moveDrag(event: PointerEvent) {
    if (gesture?.pointerId !== event.pointerId) return;
    const distance = event.clientX - gesture.startX;
    if (dragPosition === null && Math.abs(distance) < 6) return;
    dragPosition = Math.max(0, Math.min(tabs.length - 1, gesture.tab + distance / gesture.step));
  }

  async function finishDrag(event: PointerEvent) {
    if (gesture?.pointerId !== event.pointerId) return;
    gesture = null;
    if (dragPosition === null) return;

    suppressClick = true;
    const target = Math.round(dragPosition);
    dragPosition = null;
    if (target === activeTab) return;

    settlingTab = target;
    try {
      await goto(tabs[target].href);
    } catch {
      app.notice('Не удалось открыть раздел. Попробуйте ещё раз.', true);
    } finally {
      settlingTab = null;
    }
  }

  function cancelDrag(event: PointerEvent) {
    if (gesture?.pointerId !== event.pointerId) return;
    gesture = null;
    dragPosition = null;
  }

  function handleTabClick(event: MouseEvent) {
    if (!suppressClick || event.detail === 0) return;
    suppressClick = false;
    event.preventDefault();
  }

  onMount(() => { void app.loadSession(); });
</script>

<svelte:head>
  <title>Nori — суши-бар</title>
  <meta name="description" content="Суши, роллы и сеты Nori. Закажите доставку или заберите заказ сами." />
</svelte:head>

<a href="#main" class="skip-link">К содержанию</a>
<header class="topbar">
  <div class="container header-inner">
    <a class="brand" href="/" aria-label="Nori, главная">
      <img src="/nori.svg" alt="" width="42" height="42" />
      <span class="brand-type">NORI<span>.</span><small>СУШИ-БАР</small></span>
    </a>
    <nav class="desktop-nav" aria-label="Основная навигация">
      {#each tabs.slice(0, 2).concat(tabs.slice(3)) as tab}
        <a href={tab.href} class:active={isActive(tab.href)} aria-current={isActive(tab.href) ? 'page' : undefined}>
          <tab.icon size={17} />{tab.label}
        </a>
      {/each}
      <a href="/about" class:active={path === '/about'} aria-current={path === '/about' ? 'page' : undefined}>О нас</a>
      {#if app.profile?.is_admin}<a href="/admin" class:active={path.startsWith('/admin')}>Админка</a>{/if}
    </nav>
    <div class="header-actions">
      <a class="header-account" href={accountHref} aria-label={accountLabel} aria-current={(path === '/account' || path === '/login') ? 'page' : undefined}>
        <UserRound size={17} /><span>{accountLabel}</span>
      </a>
      <a class="header-cart" class:active={isActive('/cart')} href="/cart" aria-label={`Корзина, позиций ${count}`}>
        <ShoppingBag size={18} /><span>Корзина</span><strong>{count}</strong>
      </a>
    </div>
  </div>
</header>

<main id="main">
  {@render children()}
</main>

<footer class="footer">
  <div class="container footer-inner">
    <span>NORI. <small>Суши-бар</small></span>
    <div>
      {#if app.profile?.is_admin}<a href="/admin">Админка <ChevronRight size={14} /></a>{/if}
      <a href="/about">О заведении <ChevronRight size={14} /></a>
      {#if data.catalog?.shop.phone}
        <a href={`tel:${data.catalog.shop.phone.replace(/[^+\d]/g, '')}`}>{data.catalog.shop.phone}</a>
      {/if}
    </div>
  </div>
</footer>

<nav
  class="mobile-nav"
  class:dragging={dragPosition !== null}
  style:--tab-count={tabs.length}
  style:--tab-position={Math.max(indicatorPosition, 0)}
  aria-label="Основная навигация"
>
  <span class="tab-indicator" class:visible={indicatorPosition >= 0} aria-hidden="true"></span>
  {#each tabs as tab, index (tab.href)}
    <a
      href={tab.href}
      class:active={index === Math.round(indicatorPosition)}
      aria-current={index === activeTab ? 'page' : undefined}
      draggable="false"
      onpointerdown={(event) => startDrag(event, index, event.currentTarget)}
      onpointermove={moveDrag}
      onpointerup={finishDrag}
      onpointercancel={cancelDrag}
      onlostpointercapture={cancelDrag}
      onclick={handleTabClick}
    >
      <span class="tab-icon">
        <tab.icon size={20} />
        {#if tab.href === '/cart' && count}<small aria-label={`Позиций ${count}`}>{count}</small>{/if}
      </span>
      <span>{tab.label}</span>
    </a>
  {/each}
</nav>

<div class="notices" aria-live="polite" aria-atomic="true">
  {#if app.alert}
    <div class="toast" class:problem={app.alert.error}>
      {#if app.alert.error}<CircleAlert size={20} />{:else}<CircleCheck size={20} />{/if}
      {app.alert.text}
    </div>
  {/if}
</div>

<style>
  .skip-link { position: fixed; top: 8px; left: 8px; z-index: 20; padding: 10px; background: var(--surface); transform: translateY(-150%); }
  .skip-link:focus { transform: none; }
  .topbar { padding-top: var(--safe-top); background: #130f11; border-bottom: 1px solid #2a2225; }
  .header-inner { min-height: 75px; display: flex; align-items: center; justify-content: space-between; gap: 18px; }
  .brand { display: inline-flex; align-items: center; gap: 11px; flex-shrink: 0; }
  .brand-type { color: var(--text); font-size: 1.48rem; font-weight: 900; line-height: .96; letter-spacing: -.065em; }
  .brand-type > span { color: var(--accent); }
  .brand-type small { margin-top: 6px; display: block; color: var(--muted); font-size: .57rem; font-weight: 780; letter-spacing: .14em; }
  .desktop-nav { display: flex; gap: 6px; align-items: center; }
  .desktop-nav a { min-height: 44px; display: inline-flex; align-items: center; gap: 7px; padding: 0 12px; color: var(--muted); border-radius: 10px; font-size: .84rem; font-weight: 790; white-space: nowrap; }
  .desktop-nav a.active, .desktop-nav a:hover { background: #241a1e; color: #ffeef0; }
  .desktop-nav a.active :global(svg) { color: var(--accent); }
  .header-actions { display: flex; flex-shrink: 0; align-items: center; gap: 8px; }
  .header-account {
    display: inline-flex; align-items: center; justify-content: center; gap: 7px;
    min-width: 44px; min-height: 44px; padding-inline: 10px; border: 1px solid var(--border);
    border-radius: 11px; color: var(--text); font-size: .84rem; font-weight: 780; white-space: nowrap;
  }
  .header-account:hover, .header-account[aria-current] { border-color: #70404b; background: var(--red-tint); }
  .header-account :global(svg) { color: var(--accent); }
  .header-cart { display: inline-flex; align-items: center; justify-content: center; gap: 9px; min-height: 44px; padding: 0 10px 0 12px; border: 1px solid #453036; background: #23181c; border-radius: 11px; font-size: .84rem; font-weight: 800; }
  .header-cart :global(svg) { color: var(--accent); }
  .header-cart:hover, .header-cart.active { border-color: var(--accent); }
  .header-cart strong { padding: 3px 6px; border-radius: 6px; background: var(--red); min-width: 23px; text-align: center; font-size: .72rem; color: white; }
  main { min-height: calc(100dvh - 160px); }
  .footer { margin-top: 10px; border-top: 1px solid var(--border); color: var(--muted); }
  .footer-inner { min-height: 82px; padding-block: 12px; display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .footer-inner > span { font-weight: 900; color: var(--text); }
  .footer-inner small { margin-left: 6px; color: var(--muted); font-weight: 650; }
  .footer-inner > div { display: flex; flex-wrap: wrap; column-gap: 18px; }
  .footer a { display: inline-flex; align-items: center; gap: 4px; min-height: 44px; font-size: .83rem; }
  .footer a:hover { color: var(--accent); }
  .mobile-nav { display: none; }
  .notices { position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%); z-index: 10; width: min(500px, calc(100% - 32px)); pointer-events: none; }
  .toast { display: flex; align-items: center; gap: 10px; margin-inline: auto; width: fit-content; padding: 12px 16px; border-radius: 12px; background: #2a2226; border: 1px solid #514046; box-shadow: 0 10px 36px #0007; font-size: .88rem; font-weight: 760; }
  .toast :global(svg) { color: var(--green); }
  .toast.problem :global(svg) { color: var(--accent); }
  @media (max-width: 850px) { .desktop-nav { gap: 2px; } .desktop-nav a { padding-inline: 8px; } }
  @media (min-width: 721px) and (max-width: 850px) { .header-account span { display: none; } }
  @media (max-width: 720px) {
    :global(:root) {
      --mobile-nav-bottom: calc(12px + var(--safe-bottom));
      --mobile-nav-height: 64px;
      --mobile-nav-space: calc(var(--mobile-nav-bottom) + var(--mobile-nav-height) + 10px);
    }

    .header-inner { min-height: 66px; }
    .brand img { width: 36px; height: 36px; }
    .brand-type { font-size: 1.29rem; }
    .brand-type small { font-size: .51rem; margin-top: 5px; }
    .header-cart { padding: 0 8px 0 10px; }
    .header-cart > span, .desktop-nav { display: none; }
    .footer { margin-bottom: var(--mobile-nav-space); }
    .footer-inner { flex-wrap: wrap; }
    .footer-inner > div { column-gap: 12px; }
    .mobile-nav {
      --tab-gap: 4px;
      --tab-padding: 5px;
      z-index: 9;
      position: fixed;
      inset: auto 0 var(--mobile-nav-bottom);
      width: min(394px, calc(100% - 32px));
      min-height: var(--mobile-nav-height);
      margin-inline: auto;
      display: grid;
      grid-template-columns: repeat(var(--tab-count), minmax(0, 1fr));
      gap: var(--tab-gap);
      padding: var(--tab-padding);
      border: 1px solid #503c44;
      border-radius: 32px;
      background: rgb(27 21 24 / 90%);
      -webkit-backdrop-filter: blur(18px) saturate(135%);
      backdrop-filter: blur(18px) saturate(135%);
      box-shadow: 0 9px 28px #080305a6, inset 0 1px 0 #fff1;
    }

    .tab-indicator {
      position: absolute;
      inset-block: var(--tab-padding);
      left: var(--tab-padding);
      width: calc((100% - 2 * var(--tab-padding) - (var(--tab-count) - 1) * var(--tab-gap)) / var(--tab-count));
      border-radius: 26px;
      background: #43252e;
      pointer-events: none;
      opacity: 0;
      transform: translateX(calc(var(--tab-position) * (100% + var(--tab-gap))));
      transition: transform 300ms cubic-bezier(.22, .82, .3, 1), opacity 150ms ease;
    }

    .tab-indicator.visible { opacity: 1; }
    .dragging .tab-indicator { transition: none; }

    .mobile-nav a {
      position: relative;
      display: grid;
      justify-items: center;
      align-content: center;
      gap: 3px;
      min-height: 52px;
      border-radius: 26px;
      color: var(--muted);
      font-size: .66rem;
      font-weight: 760;
      transition: color 150ms ease;
      touch-action: pan-y pinch-zoom;
      user-select: none;
      -webkit-touch-callout: none;
    }

    .mobile-nav a.active { color: #ff9ca6; }
    .mobile-nav a[aria-current='page'] { cursor: grab; }
    .mobile-nav.dragging a { cursor: grabbing; }
    .tab-icon { position: relative; }
    .tab-icon :global(svg) { display: block; }
    .tab-icon small { position: absolute; top: -4px; left: 13px; padding: 1px 4px; border-radius: 7px; background: var(--red); color: white; font-size: .56rem; line-height: 1.3; }
    .notices { bottom: var(--mobile-nav-space); }
  }
</style>
