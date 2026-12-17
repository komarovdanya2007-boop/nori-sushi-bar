<script lang="ts">
  import { invalidate } from '$app/navigation';
  import { onMount } from 'svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import type { Shop } from '$lib/types';
  import StateCard from '../StateCard.svelte';

  const app = useApp();
  let settings = $state<Shop>();
  let problem = $state('');
  let saving = $state(false);

  async function load() {
    problem = '';
    try { settings = await api<Shop>('admin/settings'); }
    catch (error) { problem = errorMessage(error); }
  }

  onMount(() => { void load(); });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    if (!settings || saving) return;
    saving = true;
    problem = '';
    try {
      settings = await api<Shop>('admin/settings', 'PUT', {
        ...settings, free_delivery_from: settings.free_from
      });
      await invalidate('nori:catalog');
      app.notice('Настройки сохранены');
    } catch (error) { problem = errorMessage(error); }
    finally { saving = false; }
  }
</script>

{#if settings}
  <form class="stack" onsubmit={save}>
    <div class="panel stack">
      <h2>Приём заказов</h2>
      <label class="check"><input type="checkbox" bind:checked={settings.accepting} />Принимать заказы</label>
      <div class="fields">
        <label class="field">Открытие<input type="time" required bind:value={settings.work_from} /></label>
        <label class="field">Закрытие<input type="time" required bind:value={settings.work_to} /></label>
      </div>
      <p class="muted note">Одинаковое время открытия и закрытия означает круглосуточную работу.</p>
    </div>
    <div class="panel stack">
      <h2>Доставка и самовывоз</h2>
      <div class="fields">
        <label class="field">Минимальный заказ, ₽<input type="number" min="0" max="1000000" required bind:value={settings.min_order} /></label>
        <label class="field">Стоимость доставки, ₽<input type="number" min="0" max="1000000" required bind:value={settings.delivery_price} /></label>
        <label class="field">Бесплатная доставка от, ₽<input type="number" min="0" max="1000000" required bind:value={settings.free_from} /></label>
        <label class="field">Скидка за самовывоз, %<input type="number" min="0" max="90" required bind:value={settings.pickup_discount} /></label>
        <label class="field full">Зона доставки<input maxlength="300" required bind:value={settings.zone} /></label>
      </div>
    </div>
    <div class="panel stack">
      <h2>Контакты заведения</h2>
      <div class="fields">
        <label class="field">Адрес<input maxlength="300" required bind:value={settings.address} /></label>
        <label class="field">Телефон<input type="tel" maxlength="300" required bind:value={settings.phone} /></label>
      </div>
    </div>
    {#if problem}<p class="message error" role="alert">{problem}</p>{/if}
    <div><button type="submit" class="button primary" disabled={saving}>{saving ? 'Сохраняем…' : 'Сохранить настройки'}</button></div>
  </form>
{:else if problem}
  <StateCard title="Не удалось загрузить настройки" message={problem} action="Повторить" onAction={load} />
{:else}
  <p class="message" role="status">Загружаем настройки…</p>
{/if}

<style>
  h2 { margin: 0; }
  .note { font-size: .83rem; }
</style>
