<script lang="ts">
  import { invalidate } from '$app/navigation';
  import { onMount } from 'svelte';
  import { ArrowDown, ArrowUp, Plus } from '@lucide/svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import type { AdminCategory, AdminMenu } from '$lib/types';
  import StateCard from '../StateCard.svelte';

  const app = useApp();
  let categories = $state<AdminCategory[]>();
  let newName = $state('');
  let editing = $state<number | null>(null);
  let name = $state('');
  let problem = $state('');
  let busy = $state(false);

  async function load() {
    problem = '';
    try { categories = (await api<AdminMenu>('admin/menu')).categories; }
    catch (error) { problem = errorMessage(error); }
  }

  onMount(() => { void load(); });

  async function update(data: object, id?: number) {
    if (busy) return;
    busy = true;
    try {
      const result = await api<AdminMenu>(id ? `admin/categories/${id}` : 'admin/categories', id ? 'PATCH' : 'POST', data);
      categories = result.categories;
      if (!id) newName = '';
      editing = null;
      await invalidate('nori:catalog');
      app.notice('Категории обновлены');
    } catch (error) { app.notice(errorMessage(error), true); }
    finally { busy = false; }
  }
</script>

{#if categories}
  <section class="stack">
    <form class="panel form-row" onsubmit={(event) => { event.preventDefault(); void update({ title: newName }); }}>
      <label class="field">Название новой категории<input required maxlength="40" bind:value={newName} /></label>
      <button type="submit" class="button primary" disabled={busy}><Plus size={17} />Добавить</button>
    </form>
    <div class="panel rows">
      {#each categories as category, index (category.id)}
        {#if editing === category.id}
          <form class="row" onsubmit={(event) => { event.preventDefault(); void update({ title: name }, category.id); }}>
            <label class="field">Название<input type="text" maxlength="40" required bind:value={name} /></label>
            <div class="inline-actions">
              <button type="submit" class="button primary" disabled={busy}>Сохранить</button>
              <button type="button" class="button secondary" disabled={busy} onclick={() => editing = null}>Закрыть</button>
            </div>
          </form>
        {:else}
          <div class="row">
            <div><strong>{category.title}</strong><p class="muted">Блюд: {category.products_count}{category.is_active ? '' : ' · Скрыта'}</p></div>
            <div class="inline-actions">
              <button type="button" class="icon-button" disabled={busy || index === 0} aria-label={`Выше: ${category.title}`} onclick={() => update({ direction: -1 }, category.id)}><ArrowUp size={17} /></button>
              <button type="button" class="icon-button" disabled={busy || index === (categories?.length ?? 0) - 1} aria-label={`Ниже: ${category.title}`} onclick={() => update({ direction: 1 }, category.id)}><ArrowDown size={17} /></button>
              <button type="button" class="button secondary" disabled={busy} onclick={() => update({ is_active: !category.is_active }, category.id)}>{category.is_active ? 'Скрыть' : 'Показать'}</button>
              <button type="button" class="button secondary" disabled={busy} onclick={() => { editing = category.id; name = category.title; }}>Переименовать</button>
            </div>
          </div>
        {/if}
      {:else}
        <p class="message">Категорий пока нет.</p>
      {/each}
    </div>
  </section>
{:else if problem}
  <StateCard title="Не удалось загрузить категории" message={problem} action="Повторить" onAction={load} />
{:else}
  <p class="message" role="status">Загружаем категории…</p>
{/if}

<style>
  .form-row { display: flex; flex-wrap: wrap; align-items: end; gap: 10px; }
  .form-row label { flex: 1 1 180px; max-width: 430px; }
  .rows { padding-block: 6px; }
  .row { display: flex; align-items: end; flex-wrap: wrap; justify-content: space-between; gap: 10px; padding-block: 11px; }
  .row + .row { border-top: 1px solid var(--border); }
  .row p { margin-top: 3px; font-size: .8rem; }
  @media (max-width: 520px) { .row { flex-direction: column; align-items: stretch; } .inline-actions { gap: 5px; } .row .button { font-size: .78rem; padding-inline: 8px; } }
</style>
