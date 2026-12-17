<script lang="ts">
  import { invalidate } from '$app/navigation';
  import { onMount } from 'svelte';
  import { ImagePlus, Plus } from '@lucide/svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import { money } from '$lib/format';
  import type { AdminMenu, AdminProduct } from '$lib/types';
  import StateCard from '../StateCard.svelte';

  const app = useApp();
  let menu = $state<AdminMenu>();
  let filter = $state(0);
  let editor = $state<AdminProduct>();
  let categoryId = $state(0);
  let problem = $state('');
  let formProblem = $state('');
  let busy = $state(false);
  let confirmDelete = $state(false);
  let shown = $derived((menu?.products ?? [])
    .filter((product) => !filter || product.category_id === filter)
    .sort((a, b) => a.sort_order - b.sort_order || a.id - b.id));

  async function load() {
    problem = '';
    try { menu = await api<AdminMenu>('admin/menu'); }
    catch (error) { problem = errorMessage(error); }
  }

  onMount(() => { void load(); });

  function edit(product?: AdminProduct) {
    if (!menu?.categories.length) {
      app.notice('Сначала добавьте категорию.', true);
      return;
    }
    editor = product ? { ...product } : {
      id: 0, category_id: filter || menu.categories[0].id, title: '', description: '', price: 0,
      weight_g: null, pieces: null, image: '', is_active: true, in_stop_list: false, sort_order: 0
    };
    categoryId = editor.category_id;
    confirmDelete = false;
    formProblem = '';
    window.scrollTo(0, 0);
  }

  async function save(event: SubmitEvent) {
    event.preventDefault();
    if (!editor || busy) return;
    const form = new FormData(event.currentTarget as HTMLFormElement);
    const id = editor.id;
    const photo = form.get('photo');
    if (photo instanceof File && !photo.size) form.delete('photo');
    busy = true;
    formProblem = '';
    try {
      await api(id ? `admin/products/${id}` : 'admin/products', id ? 'PUT' : 'POST', form);
      editor = undefined;
      app.notice(id ? 'Блюдо обновлено' : 'Блюдо добавлено');
      await Promise.all([load(), invalidate('nori:catalog')]);
    } catch (error) {
      formProblem = errorMessage(error);
    } finally { busy = false; }
  }

  async function remove() {
    if (!editor || busy) return;
    busy = true;
    formProblem = '';
    try {
      await api(`admin/products/${editor.id}`, 'DELETE');
      editor = undefined;
      app.notice('Блюдо удалено из каталога');
      await Promise.all([load(), invalidate('nori:catalog')]);
    } catch (error) { formProblem = errorMessage(error); }
    finally { busy = false; }
  }

  async function sync() {
    if (busy) return;
    busy = true;
    try {
      const result = await api<{ updated: number; missing: number }>('admin/photos/sync', 'POST');
      app.notice(`Фото привязано: ${result.updated}. Файлов не найдено: ${result.missing}.`);
      await Promise.all([load(), invalidate('nori:catalog')]);
    } catch (error) { app.notice(errorMessage(error), true); }
    finally { busy = false; }
  }
</script>

{#if problem}
  <StateCard title="Не удалось загрузить меню" message={problem} action="Повторить" onAction={load} />
{:else if menu}
  <section class="stack">
    {#if editor}
      {#key editor.id}
        <form class="panel stack" onsubmit={save}>
          <h2>{editor.id ? 'Редактировать блюдо' : 'Добавить блюдо'}</h2>
          <div class="fields">
            <label class="field">Название<input name="title" value={editor.title} required maxlength="60" /></label>
            <label class="field">Категория<select name="category_id" aria-label="Категория блюда" bind:value={categoryId}>
              {#each menu.categories as category (category.id)}<option value={category.id}>{category.title}</option>{/each}
            </select></label>
            <label class="field full">Описание<textarea name="description" rows="3" maxlength="500" value={editor.description}></textarea></label>
            <label class="field">Цена, ₽<input name="price" type="number" min="1" max="1000000" required value={editor.price || ''} /></label>
            <label class="field">Вес, г<input name="weight_g" type="number" min="1" max="100000" value={editor.weight_g ?? ''} /></label>
            <label class="field">Штук в порции<input name="pieces" type="number" min="1" max="100000" value={editor.pieces ?? ''} /></label>
            <label class="field">Фото блюда<input name="photo" type="file" accept="image/jpeg,image/png,image/webp" /><small>JPEG, PNG или WebP до 5 МБ.</small></label>
          </div>
          <div class="inline-actions">
            <label class="check"><input name="is_active" type="checkbox" value="1" checked={editor.is_active} />Показывать в каталоге</label>
            <label class="check"><input name="in_stop_list" type="checkbox" value="1" checked={editor.in_stop_list} />Стоп-лист</label>
          </div>
          {#if formProblem}<p class="message error" role="alert">{formProblem}</p>{/if}
          <div class="inline-actions">
            <button type="submit" class="button primary" disabled={busy}>{busy ? 'Сохраняем…' : 'Сохранить блюдо'}</button>
            <button type="button" class="button secondary" disabled={busy} onclick={() => editor = undefined}>Закрыть</button>
            {#if editor.id && !confirmDelete}<button type="button" class="button danger" disabled={busy} onclick={() => confirmDelete = true}>Удалить</button>{/if}
          </div>
          {#if confirmDelete}
            <div class="message">
              <p>Удалить «{editor.title}» из каталога и корзин?</p>
              <div class="inline-actions confirm">
                <button type="button" class="button danger" disabled={busy} onclick={remove}>Да, удалить</button>
                <button type="button" class="button secondary" disabled={busy} onclick={() => confirmDelete = false}>Оставить</button>
              </div>
            </div>
          {/if}
        </form>
      {/key}
    {:else}
      <div class="inline-actions">
        <button type="button" class="button primary" disabled={busy} onclick={() => edit()}><Plus size={18} />Добавить блюдо</button>
        <button type="button" class="button secondary" disabled={busy} onclick={sync}><ImagePlus size={17} />Привязать фото из папки</button>
      </div>
    {/if}

    <label class="field category-filter">Категория<select aria-label="Фильтр по категории" bind:value={filter}>
      <option value={0}>Все категории</option>
      {#each menu.categories as category (category.id)}<option value={category.id}>{category.title}</option>{/each}
    </select></label>

    {#if shown.length}
      <div class="panel rows">
        {#each shown as product (product.id)}
          <div class="row">
            <img src={product.image} alt="" width="58" height="48" loading="lazy" />
            <div class="product-title">
              <strong>{product.title}</strong>
              <small>{money(product.price)}{!product.is_active ? ' · Скрыто' : ''}{product.in_stop_list ? ' · Стоп-лист' : ''}</small>
            </div>
            <button type="button" class="button secondary" disabled={busy} aria-label={`Изменить: ${product.title}`} onclick={() => edit(product)}>Изменить</button>
          </div>
        {/each}
      </div>
    {:else}
      <StateCard title="Здесь пока нет блюд" />
    {/if}
  </section>
{:else}
  <p class="message" role="status">Загружаем меню…</p>
{/if}

<style>
  .stack h2 { margin: 0; }
  .category-filter { max-width: 400px; }
  .rows { padding-block: 4px; }
  .row { display: grid; align-items: center; grid-template-columns: 58px minmax(0, 1fr) auto; gap: 10px; padding-block: 9px; }
  .row + .row { border-top: 1px solid var(--border); }
  .row img { object-fit: cover; height: 48px; border-radius: 8px; background: var(--raised); }
  .product-title { overflow-wrap: anywhere; font-size: .91rem; }
  small { display: block; color: var(--muted); font-size: .77rem; margin-top: 3px; }
  .confirm { margin-top: 10px; }
  @media (max-width: 390px) { .row .button { padding-inline: 8px; font-size: .76rem; } .row { gap: 6px; grid-template-columns: 45px minmax(0, 1fr) auto; } }
</style>
