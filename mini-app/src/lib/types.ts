export type Category = { id: number; title: string };

export type Product = {
  id: number;
  category_id: number;
  title: string;
  description: string;
  price: number;
  weight_g: number | null;
  pieces: number | null;
  image: string;
};

export type Shop = {
  accepting: boolean;
  closed_reason: string | null;
  hours: string;
  work_from: string;
  work_to: string;
  timezone: string;
  min_order: number;
  delivery_price: number;
  free_from: number;
  pickup_discount: number;
  address: string;
  phone: string;
  zone: string;
};

export type Catalog = {
  categories: Category[];
  products: Product[];
  shop: Shop;
};

export type Delivery = 'delivery' | 'pickup';
export type Payment = 'cash' | 'card' | 'transfer';
export type CartAction = 'add' | 'decrease' | 'remove' | 'clear';

export type Totals = {
  items_total: number;
  delivery_price: number;
  discount: number;
  total: number;
  shortfall: number;
};

export type CartItem = {
  product_id: number;
  title: string;
  price: number;
  qty: number;
  available: boolean;
  image: string;
};

export type Cart = { items: CartItem[]; totals: Record<Delivery, Totals> };

export type Profile = {
  name: string;
  email: string;
  phone: string;
  last_address: string;
  is_admin: boolean;
  mailing_opt_in: boolean;
  demo: boolean;
};

export type Session = { profile: Profile; cart: Cart };

export type Checkout = {
  delivery_type: Delivery;
  time_mode: 'asap' | 'scheduled';
  time: string;
  name: string;
  phone: string;
  address: string;
  payment: Payment;
  change_from: number | null;
  comment: string;
};

export type OrderFields = {
  name: string | null;
  phone: string | null;
  address: string | null;
  delivery_time: string | null;
  payment: Payment | null;
  change_from: number | null;
  comment: string | null;
  items_total: number;
  delivery_price: number;
  discount: number;
};

export type OrderItem = Pick<CartItem, 'title' | 'price' | 'qty'> & { product_id: number | null; image: string };
export type Quote = {
  order: OrderFields & Totals & { delivery_type: Delivery };
  revision: string;
  items: Omit<OrderItem, 'image'>[];
};

export type OrderSummary = {
  id: number;
  status: string;
  status_title: string;
  total: number;
  delivery_type: Delivery;
  created_at: string;
  updated_at: string;
  name?: string | null;
};

export type Order = OrderSummary & OrderFields & { cancel_reason: string | null; items: OrderItem[] };
export type AdminOrder = Order & { email: string | null; targets: string[]; reasons: string[] };
export type AdminCategory = Category & { is_active: number; products_count: number; sort_order: number };
export type AdminProduct = Product & { is_active: boolean; in_stop_list: boolean; sort_order: number };
export type AdminMenu = { categories: AdminCategory[]; products: AdminProduct[] };
