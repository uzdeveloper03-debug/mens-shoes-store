export type City = "Ташкент" | "Коканд";
export type OrderStatus = "new" | "confirmed" | "shipped" | "cancelled";
export type Category = "Классика" | "Спортивная" | "Повседневная";

export interface Product {
  id: number;
  name: string;
  description: string;
  price: number;
  image_url: string;
  category: string;
  colors: string[];
  sizes: number[];
  is_visible: boolean;
  is_demo: boolean;
}

export interface CartItem {
  product: Product;
  size: number;
  color: string;
  quantity: number;
}

export interface StoreOrder {
  id: number;
  customer_name: string;
  phone: string;
  city: City;
  address: string;
  items: OrderLine[];
  total_amount: number;
  discount_amount: number;
  bonus_used: number;
  refunded_amount: number;
  payment_status: string;
  status: OrderStatus;
  created_at: string;
}

export interface OrderLine {
  product_id: number;
  name: string;
  price: number;
  size: number;
  color: string;
  quantity: number;
  is_demo: boolean;
}

export interface AdminStats {
  total_orders: number;
  new_orders: number;
  total_revenue: number;
  total_products: number;
  total_users: number;
}

export interface AdminAccount {
  telegram_id: number;
  slot: number;
}

export interface SessionInfo {
  telegram_id: number;
  is_admin: boolean;
  is_owner: boolean;
  telegram_name: string | null;
  username: string | null;
}

export interface ReferralTransaction {
  id: number;
  amount: number;
  kind: string;
  note: string;
  created_at: string;
}

export interface ReferralProfile {
  referral_code: string;
  referral_link: string;
  bonus_balance: number;
  invited_count: number;
  successful_orders: number;
  total_earned: number;
  first_purchase_discount_eligible: boolean;
  transactions: ReferralTransaction[];
}
