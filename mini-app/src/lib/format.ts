import type { Delivery, Payment, Product } from './types';

const rubles = new Intl.NumberFormat('ru-RU', {
  style: 'currency', currency: 'RUB', maximumFractionDigits: 0
});

export const money = (value: number) => rubles.format(value);

export function dateLabel(iso: string, timeZone = 'Europe/Moscow') {
  return new Intl.DateTimeFormat('ru-RU', {
    day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', timeZone
  }).format(new Date(iso));
}

export function portion(product: Product) {
  const { weight_g, pieces } = product;
  return [weight_g && `${weight_g} г`, pieces && `${pieces} шт.`].filter(Boolean).join(' · ');
}

export const deliveryNames: Record<Delivery, string> = { delivery: 'Доставка', pickup: 'Самовывоз' };
export const paymentNames: Record<Payment, string> = {
  cash: 'Наличными', card: 'Картой при получении', transfer: 'Переводом'
};
