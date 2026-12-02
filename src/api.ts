import type {
  AdminAccount,
  AdminStats,
  Product,
  SessionInfo,
  StoreOrder,
  ReferralProfile,
} from "./types";

declare global {
  interface Window {
    Telegram?: {
      WebApp?: {
        initData: string;
        ready: () => void;
        expand: () => void;
        openLink?: (url: string) => void;
        openTelegramLink?: (url: string) => void;
        HapticFeedback?: {
          impactOccurred: (style: "light" | "medium" | "heavy") => void;
        };
      };
    };
  }
}

const initData = window.Telegram?.WebApp?.initData ?? "";
const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

function resolveProductImage(product: Product): Product {
  const imageUrl = product.image_url;
  if (!imageUrl || /^(https?:|data:|blob:)/i.test(imageUrl)) return product;
  return {
    ...product,
    image_url: apiBaseUrl
      ? `${apiBaseUrl}${imageUrl.startsWith("/") ? "" : "/"}${imageUrl}`
      : imageUrl,
  };
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (initData) headers.set("X-Telegram-Init-Data", initData);
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${apiBaseUrl}${path}`, { ...options, headers });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const rawDetail =
      typeof body === "object" && body !== null && "detail" in body
        ? body.detail
        : null;
    const detail = Array.isArray(rawDetail)
      ? rawDetail
          .map((item) => {
            if (typeof item !== "object" || item === null) return String(item);
            const error = item as { loc?: unknown[]; msg?: unknown };
            const field = Array.isArray(error.loc)
              ? error.loc.filter((part) => part !== "body").join(" → ")
              : "";
            const message = typeof error.msg === "string" ? error.msg : "Некорректное значение";
            return field ? `${field}: ${message}` : message;
          })
          .join("; ")
      : typeof rawDetail === "string"
        ? rawDetail
        : `Ошибка запроса (${response.status})`;
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export interface PaymentLink {
  payment_status: string;
  pay_url: string | null;
  tolovgo_order_id?: number;
}

export const api = {
  products: async () => (await request<Product[]>("/api/products")).map(resolveProductImage),
  session: () => request<SessionInfo>("/api/me"),
  myOrders: () => request<StoreOrder[]>("/api/orders"),
  referral: () => request<ReferralProfile>("/api/referral"),
  createOrder: (payload: {
    customer_name: string;
    phone: string;
    city: string;
    address: string;
    items: { product_id: number; size: number; color: string; quantity: number }[];
    bonus_to_use?: number;
  }) => request<StoreOrder>("/api/orders", { method: "POST", body: JSON.stringify(payload) }),
  createPayment: (orderId: number) =>
    request<PaymentLink>(`/api/orders/${orderId}/payment`, { method: "POST" }),
  paymentStatus: (orderId: number) =>
    request<{ payment_status: string }>(`/api/orders/${orderId}/payment-status`),
  adminProducts: async () => (await request<Product[]>("/api/admin/products")).map(resolveProductImage),
  saveProduct: async (product: Partial<Product>) =>
    resolveProductImage(await request<Product>("/api/admin/products", { method: "POST", body: JSON.stringify(product) })),
  updateProduct: async (id: number, product: Partial<Product>) =>
    resolveProductImage(await request<Product>(`/api/admin/products/${id}`, { method: "PATCH", body: JSON.stringify(product) })),
  broadcast: (text: string, image?: File) => {
    const form = new FormData();
    form.append("text", text);
    if (image) form.append("image", image);
    return request<{ total: number; delivered: number; failed: number }>("/api/admin/broadcast", { method: "POST", body: form });
  },
  uploadProductImage: (image: File) => {
    const form = new FormData();
    form.append("image", image);
    return request<{ image_url: string }>("/api/admin/uploads", { method: "POST", body: form });
  },
  deleteProduct: async (id: number) =>
    resolveProductImage(await request<Product>(`/api/admin/products/${id}`, { method: "DELETE" })),
  adminOrders: () => request<StoreOrder[]>("/api/admin/orders"),
  updateOrder: (id: number, status: string) =>
    request<StoreOrder>(`/api/admin/orders/${id}`, { method: "PATCH", body: JSON.stringify({ status }) }),
  recordRefund: (id: number, amount: number) =>
    request<{ refunded_amount: number; remaining_refundable: number; payment_status: string }>(`/api/admin/orders/${id}/refund`, { method: "POST", body: JSON.stringify({ amount }) }),
  adjustBonus: (telegram_id: number, amount: number, action: "credit" | "debit", note: string) =>
    request<{ telegram_id: number; bonus_balance: number; adjusted_amount: number }>("/api/admin/bonuses/adjust", { method: "POST", body: JSON.stringify({ telegram_id, amount, action, note }) }),
  stats: () => request<AdminStats>("/api/admin/stats"),
  administrators: () => request<AdminAccount[]>("/api/admin/administrators"),
  addAdministrator: (telegram_id: number) =>
    request<AdminAccount>("/api/admin/administrators", { method: "POST", body: JSON.stringify({ telegram_id }) }),
  removeAdministrator: (telegram_id: number) =>
    request<{ removed: boolean }>(`/api/admin/administrators/${telegram_id}`, { method: "DELETE" }),
};

export function openPaymentLink(url: string): void {
  const webApp = window.Telegram?.WebApp;
  if (webApp?.openLink) {
    webApp.openLink(url);
    return;
  }
  window.open(url, "_blank", "noopener,noreferrer");
}

export function formatPrice(price: number): string {
  return `${new Intl.NumberFormat("ru-RU").format(price)} сум`;
}
