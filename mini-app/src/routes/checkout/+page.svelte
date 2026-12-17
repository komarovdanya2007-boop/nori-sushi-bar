<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { ArrowLeft, ArrowRight, Bike, Check, Store } from '@lucide/svelte';
  import { api, errorMessage, useApp } from '$lib/app.svelte';
  import { deliveryNames, money, paymentNames } from '$lib/format';
  import RequireUser from '$lib/components/RequireUser.svelte';
  import StateCard from '$lib/components/StateCard.svelte';
  import Totals from '$lib/components/Totals.svelte';
  import type { Checkout, Quote } from '$lib/types';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const app = useApp();
  let draft = $state<Checkout>({
    delivery_type: 'delivery', name: '', phone: '', address: '', time_mode: 'asap', time: '',
    payment: 'card', change_from: null, comment: ''
  });
  let initialized = $state(false);
  let change = $state<number | undefined>();
  let quote = $state<Quote | null>(null);
  let waiting = $state(false);
  let problem = $state('');
  let key = '';
  let total = $derived(app.cart?.totals[draft.delivery_type]);
  let unavailable = $derived(app.cart?.items.some((item) => !item.available));
  let shop = $derived(data.catalog?.shop);

  $effect(() => {
    const profile = app.profile;
    if (initialized || !profile) return;
    draft.delivery_type = page.url.searchParams.get('mode') === 'pickup' ? 'pickup' : 'delivery';
    draft.name = profile.name;
    draft.phone = profile.phone;
    draft.address = profile.last_address;
    initialized = true;
    void app.refreshCart();
  });

  function formData() {
    return { ...draft, change_from: draft.payment === 'cash' ? change ?? null : null };
  }

  function edit() {
    quote = null;
    problem = '';
    window.scrollTo(0, 0);
  }

  async function review(event: SubmitEvent) {
    event.preventDefault();
    if (waiting) return;
    waiting = true;
    problem = '';
    try {
      quote = await api<Quote>('checkout/quote', 'POST', formData());
      key = crypto.randomUUID();
      window.scrollTo(0, 0);
    } catch (error) {
      problem = errorMessage(error);
    } finally {
      waiting = false;
    }
  }

  async function submit() {
    if (!quote || waiting) return;
    waiting = true;
    problem = '';
    try {
      const { order_id } = await api<{ order_id: number }>('checkout', 'POST', {
        ...formData(), revision: quote.revision, request_id: key
      });
      void app.refreshCart();
      await goto(`/orders/${order_id}?placed=1`, { replaceState: true });
    } catch (error) {
      problem = errorMessage(error);
    } finally {
      waiting = false;
    }
  }

</script>

<svelte:head><title>Оформление — Nori</title></svelte:head>

<div class="container page">
  <a class="text-link back-link" href="/cart"><ArrowLeft size={17} />Корзина</a>
  <div class="page-heading"><h1>{quote ? 'Проверьте заказ' : 'Оформление заказа'}</h1></div>
  <RequireUser>
    {#if quote}
      <div class="columns">
        <div class="panel stack">
          <h2>{deliveryNames[quote.order.delivery_type]}</h2>
          <dl class="detail-list">
            <div><dt>Имя</dt><dd>{quote.order.name}</dd></div>
            <div><dt>Телефон</dt><dd>{quote.order.phone}</dd></div>
            <div><dt>Адрес</dt><dd>{quote.order.address || shop?.address || 'Уточните у заведения'}</dd></div>
            <div><dt>Время</dt><dd>{quote.order.delivery_time}</dd></div>
            {#if quote.order.payment}
              <div><dt>Оплата</dt><dd>{paymentNames[quote.order.payment]}</dd></div>
            {/if}
            {#if quote.order.change_from}<div><dt>Сдача с</dt><dd>{money(quote.order.change_from)}</dd></div>{/if}
            {#if quote.order.comment}<div><dt>Комментарий</dt><dd>{quote.order.comment}</dd></div>{/if}
          </dl>
          <div class="inline-actions"><button class="button secondary" onclick={edit} disabled={waiting}>Изменить данные</button></div>
        </div>
        <div class="panel stack">
          <h2>Состав заказа</h2>
          <ul class="quote-items">
            {#each quote.items as item}<li><span>{item.title} × {item.qty}</span><strong class="money">{money(item.price * item.qty)}</strong></li>{/each}
          </ul>
          <Totals totals={quote.order} method={quote.order.delivery_type} />
          {#if problem}<p class="message error" role="alert">{problem}</p>{/if}
          <button class="button primary wide" onclick={submit} disabled={waiting}>
            <Check size={18} />{waiting ? 'Отправляем заказ…' : 'Подтвердить заказ'}
          </button>
        </div>
      </div>
    {:else if total && app.cart?.items.length}
      <form class="columns" onsubmit={review}>
        <div class="stack">
          <div class="panel stack">
            <h2>Получение</h2>
            <div class="chips">
              <button type="button" class="chip" aria-pressed={draft.delivery_type === 'delivery'} onclick={() => draft.delivery_type = 'delivery'}><Bike size={17} />Доставка</button>
              <button type="button" class="chip" aria-pressed={draft.delivery_type === 'pickup'} onclick={() => draft.delivery_type = 'pickup'}><Store size={17} />Самовывоз</button>
            </div>
            {#if draft.delivery_type === 'delivery'}
              <label class="field">Адрес доставки<input type="text" autocomplete="street-address" bind:value={draft.address} placeholder="Улица, дом, квартира, подъезд" required minlength={5} maxlength={200} /></label>
            {:else if shop?.address}<p class="message">Место самовывоза · {shop.address}</p>{/if}
            <div class="fields">
              <label class="field">Время получения<select aria-label="Время получения" bind:value={draft.time_mode}><option value="asap">Как можно скорее</option><option value="scheduled">Ко времени</option></select></label>
              {#if draft.time_mode === 'scheduled'}
                <label class="field">Желаемое время<input type="time" bind:value={draft.time} required /><small>Не раньше чем через 60 минут. Часы работы {shop?.hours ?? 'указаны в разделе «О нас»'}.</small></label>
              {/if}
            </div>
          </div>
          <div class="panel stack">
            <h2>Контакты</h2>
            <div class="fields">
              <label class="field">Имя<input type="text" autocomplete="name" bind:value={draft.name} required maxlength={50} /></label>
              <label class="field">Телефон<input type="tel" autocomplete="tel" bind:value={draft.phone} placeholder="+7 900 000-00-00" required maxlength={32} /></label>
            </div>
          </div>
          <div class="panel stack">
            <h2>Оплата и комментарий</h2>
            <div class="fields">
              <label class="field">Оплата при получении<select aria-label="Оплата при получении" bind:value={draft.payment}>
                {#each Object.entries(paymentNames) as [value, label]}<option {value}>{label}</option>{/each}
              </select></label>
              {#if draft.payment === 'cash'}<label class="field">Сдача с суммы, ₽<input type="number" min="1" max="1000000" inputmode="numeric" bind:value={change} placeholder="При необходимости" /></label>{/if}
              <label class="field full">Комментарий<textarea rows="2" maxlength={500} bind:value={draft.comment} placeholder="Пожелания к заказу"></textarea></label>
            </div>
          </div>
        </div>
        <div class="panel stack order-summary">
          <h2>Ваш заказ</h2>
          <Totals totals={total} method={draft.delivery_type} />
          {#if total.shortfall}<p class="message">Для доставки не хватает {money(total.shortfall)}. Выберите самовывоз или добавьте блюда.</p>{/if}
          {#if unavailable}<p class="message error">Уберите недоступные блюда из корзины.</p>{/if}
          {#if shop?.closed_reason}<p class="message">{shop.closed_reason}</p>{/if}
          {#if problem}<p class="message error" role="alert">{problem}</p>{/if}
          <button class="button primary wide" type="submit" disabled={waiting || !!total.shortfall || unavailable}>
            {waiting ? 'Проверяем…' : 'Проверить заказ'} <ArrowRight size={18} />
          </button>
        </div>
      </form>
    {:else}
      <StateCard title="Корзина пуста" message="Добавьте блюда, чтобы оформить заказ." action="Открыть меню" href="/catalog" />
    {/if}
  </RequireUser>
</div>

<style>
  .stack h2 { margin: 0; }
  .quote-items { display: grid; gap: 8px; list-style: none; margin: 0; padding: 0 0 12px; border-bottom: 1px solid var(--border); }
  .quote-items li { display: flex; justify-content: space-between; gap: 12px; font-size: .88rem; color: var(--muted); }
  .quote-items strong { color: var(--text); }
  @media (min-width: 721px) { .order-summary { position: sticky; top: 16px; } }
</style>
