<script lang="ts">
  import { ChevronLeft, ChevronRight, X } from '@lucide/svelte';
  import { deliveryNames, money, paymentNames } from '$lib/format';
  import type { Order } from '$lib/types';
  import Totals from './Totals.svelte';

  let { order, pickupAddress, email }: { order: Order; pickupAddress?: string; email?: string | null } = $props();
  let gallery: HTMLDialogElement;
  let photo = $state(0);
  let item = $derived(order.items[photo]);

  function show(index: number) {
    photo = index;
    gallery.showModal();
  }
</script>

<div class="columns">
  <div class="panel">
    <h2>Состав заказа</h2>
    <ul class="items">
      {#each order.items as dish, index}
        <li>
          <button type="button" class="dish-photo" aria-label={`Посмотреть фото: ${dish.title}`} onclick={() => show(index)}>
            <img src={dish.image} alt="" width="58" height="48" loading="lazy" />
          </button>
          <span>{dish.title}<small>{dish.qty} × {money(dish.price)}</small></span>
          <strong class="money">{money(dish.qty * dish.price)}</strong>
        </li>
      {/each}
    </ul>
    <Totals totals={order} method={order.delivery_type} />
  </div>
  <div class="panel">
    <h2>{deliveryNames[order.delivery_type]}</h2>
    <dl class="detail-list">
      {#if order.name}<div><dt>Имя</dt><dd>{order.name}</dd></div>{/if}
      {#if email}<div><dt>Почта</dt><dd><a href={`mailto:${email}`}>{email}</a></dd></div>{/if}
      {#if order.phone}<div><dt>Телефон</dt><dd><a href={`tel:${order.phone.replace(/[^+\d]/g, '')}`}>{order.phone}</a></dd></div>{/if}
      {#if order.address || (order.delivery_type === 'pickup' && pickupAddress)}
        <div><dt>Адрес</dt><dd>{order.address || pickupAddress}</dd></div>
      {/if}
      {#if order.delivery_time}<div><dt>Время</dt><dd>{order.delivery_time}</dd></div>{/if}
      {#if order.payment}<div><dt>Оплата</dt><dd>{paymentNames[order.payment] || order.payment}</dd></div>{/if}
      {#if order.change_from}<div><dt>Сдача с</dt><dd>{money(order.change_from)}</dd></div>{/if}
      {#if order.comment}<div><dt>Комментарий</dt><dd>{order.comment}</dd></div>{/if}
      {#if order.cancel_reason && order.cancel_reason !== order.status_title}
        <div><dt>Причина отмены</dt><dd>{order.cancel_reason}</dd></div>
      {/if}
    </dl>
  </div>
</div>

<dialog bind:this={gallery} aria-label="Фотографии блюд">
  {#if item}
    <div class="gallery">
      <button class="icon-button close" type="button" aria-label="Закрыть фото" onclick={() => gallery.close()}><X size={20} /></button>
      <img src={item.image} alt={item.title} loading="lazy" />
      <div class="gallery-controls">
        <button class="icon-button" type="button" aria-label="Предыдущее фото" disabled={photo === 0} onclick={() => photo -= 1}><ChevronLeft size={20} /></button>
        <strong>{item.title}</strong>
        <button class="icon-button" type="button" aria-label="Следующее фото" disabled={photo >= order.items.length - 1} onclick={() => photo += 1}><ChevronRight size={20} /></button>
      </div>
    </div>
  {/if}
</dialog>

<style>
  .items { list-style: none; padding: 0 0 13px; margin: 0 0 13px; border-bottom: 1px solid var(--border); display: grid; gap: 9px; }
  .items li { display: grid; grid-template-columns: 56px minmax(0, 1fr) auto; align-items: center; gap: 9px; font-size: .88rem; font-weight: 750; }
  .items small { display: block; margin-top: 3px; color: var(--muted); font-size: .77rem; }
  .dish-photo { width: 56px; height: 48px; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; padding: 0; background: var(--raised); }
  .dish-photo img { width: 100%; height: 100%; object-fit: cover; }
  .detail-list a:hover { color: var(--accent); }
  dialog { width: min(94%, 700px); max-height: 88vh; margin: auto; padding: 0; background: var(--surface); border: 1px solid var(--border); border-radius: 17px; color: var(--text); overflow: auto; }
  dialog::backdrop { background: #060405e0; }
  .gallery { position: relative; }
  .gallery > img { background: #120e0f; width: 100%; height: min(65vh, 550px); object-fit: contain; }
  .gallery-controls { padding: 8px 11px; display: flex; align-items: center; justify-content: space-between; gap: 8px; text-align: center; }
  .close { position: absolute; top: 9px; right: 9px; }
</style>
