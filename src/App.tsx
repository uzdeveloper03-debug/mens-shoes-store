import { cloneElement, isValidElement, useEffect, useMemo, useRef, useState } from "react";
import { api, formatPrice, openPaymentLink } from "./api";
import type {
  AdminAccount,
  AdminStats,
  CartItem,
  Category,
  Product,
  SessionInfo,
  StoreOrder,
  ReferralProfile,
} from "./types";

const categories = ["Все", "Классика", "Спортивная", "Повседневная"] as const;

type Language = "ru" | "uz";
const uzText: Record<string, string> = {
  "МУЖСКАЯ ОБУВЬ · ТАШКЕНТ":"ERKAKLAR OYOQ KIYIMI · TOSHKENT",
  "КОЛЛЕКЦИЯ ДЛЯ КАЖДОГО ДНЯ":"HAR KUN UCHUN TO‘PLAM",
  "Найди свою":"O‘ZINGGA MOS",
  "пару.":"JUFTLIKNI TOP.",
  "Современная мужская обувь.":"Zamonaviy erkaklar oyoq kiyimi.",
  "Выбирай свой ритм.":"O‘z uslubingni tanla.",
  "Поиск по названию":"Nomi bo‘yicha qidirish",
  "Очистить поиск":"Qidiruvni tozalash",
  "Категории товаров":"Mahsulot toifalari",
  "Все":"Barchasi","Классика":"Klassik","Спортивная":"Sport","Повседневная":"Kundalik",
  "Каталог":"Katalog","МОДЕЛЕЙ":"MODEL",
  "Загружаем каталог...":"Katalog yuklanmoqda...",
  "Подробнее: ":"Batafsil: ","Выбрать размер":"O‘lchamni tanlash",
  "По вашему запросу ничего не найдено.":"So‘rovingiz bo‘yicha hech narsa topilmadi.",
  "В этой категории пока нет моделей.":"Bu toifada hozircha mahsulot yo‘q.",
  "ВАШ ВЫБОР":"SIZNING TANLOVINGIZ","Заказ принят.":"Buyurtma qabul qilindi.",
  "Оформление.":"Rasmiylashtirish.","Корзина.":"Savatcha.",
  "Оплата подтверждена TolovGo.":"TolovGo to‘lovi tasdiqlandi.",
  "К оплате":"To‘lov uchun","Оплата подтверждена":"To‘lov tasdiqlandi",
  "Готовим оплату…":"To‘lov tayyorlanmoqda…","Перейти к оплате TolovGo":"TolovGo orqali to‘lash",
  "Проверить статус оплаты":"To‘lov holatini tekshirish","Посмотреть заказ в профиле":"Buyurtmani profilda ko‘rish",
  "Укажите адрес заново для этого заказа. Ранее введённый адрес не сохраняется.":"Bu buyurtma uchun manzilni qayta kiriting. Manzil saqlanmaydi.",
  "Имя":"Ism","Ваше имя":"Ismingiz","Телефон":"Telefon","Город":"Shahar",
  "Выберите город":"Shaharni tanlang","Ташкент":"Toshkent","Коканд":"Qo‘qon",
  "Улица":"Ko‘cha","Название улицы":"Ko‘cha nomi","Дом":"Uy","№ дома":"Uy raqami",
  "Товаров: ":"Mahsulotlar: ","Сумма заказа":"Buyurtma summasi",
  "Скидка за приглашение · 5%":"Taklif chegirmasi · 5%","К оплате до бонусов":"Bonuslardan oldingi to‘lov",
  "Использовать бонусы (доступно ":"Bonuslardan foydalanish (mavjud: ",
  "Остаток к оплате":"Qolgan to‘lov","После создания заказа откроется защищённая страница TolovGo.":"Buyurtma yaratilgach, TolovGo xavfsiz to‘lov sahifasi ochiladi.",
  "Создаём заказ…":"Buyurtma yaratilmoqda…","Создать заказ":"Buyurtma berish","Назад в корзину":"Savatchaga qaytish",
  "Уменьшить количество":"Miqdorni kamaytirish","Увеличить количество":"Miqdorni oshirish","Удалить из корзины":"Savatchadan o‘chirish",
  "Итого":"Jami","Оформить заказ":"Buyurtmani rasmiylashtirish",
  "Оплата будет доступна после создания заказа. Статус изменится только после подтверждения TolovGo.":"To‘lov buyurtma yaratilgach ochiladi. Holat faqat TolovGo tasdiqlagandan so‘ng o‘zgaradi.",
  "Корзина пока пуста":"Savatcha hozircha bo‘sh","Самое время найти свою пару.":"O‘zingizga mos juftlikni topish vaqti keldi.",
  "Перейти в магазин":"Do‘konga o‘tish","Бонусная программа":"Bonus dasturi","Бонусы.":"Bonuslar.",
  "ВАШ БАЛАНС":"SIZNING BALANSINGIZ","1 бонус = 1 сум":"1 bonus = 1 so‘m",
  "Пригласи друга":"Do‘stingizni taklif qiling","Друг получит −5%, ты — +5% бонусами после оплаты.":"Do‘stingiz 5% chegirma oladi, sizga esa to‘lovdan so‘ng 5% bonus beriladi.",
  "Скопировать ссылку":"Havolani nusxalash","Друзей":"Do‘stlar","Покупок":"Xaridlar","Начислено":"Hisoblangan",
  "История операций":"Amaliyotlar tarixi","Пока нет операций":"Hozircha amaliyotlar yo‘q",
  "Загружаем бонусный счёт…":"Bonus hisobi yuklanmoqda…",
  "Открой магазин через Telegram, чтобы увидеть бонусный счёт.":"Bonus hisobini ko‘rish uchun do‘konni Telegram orqali oching.",
  "ЛИЧНЫЙ КАБИНЕТ":"SHAXSIY KABINET","Профиль.":"Profil.","Покупатель":"Xaridor",
  "История заказов":"Buyurtmalar tarixi","Загружаем заказы...":"Buyurtmalar yuklanmoqda...",
  "Пока заказов нет.":"Hozircha buyurtmalar yo‘q.",
  "Профиль и история заказов доступны при открытии магазина через Telegram.":"Profil va buyurtmalar tarixi do‘kon Telegram orqali ochilganda mavjud.",
  "Основная навигация":"Asosiy navigatsiya","Магазин":"Do‘kon","Корзина":"Savatcha","Бонусы":"Bonuslar","Профиль":"Profil","Админ":"Admin",
  "Закрыть":"Yopish","ЦВЕТ · ":"RANG · ","РАЗМЕР · EU":"O‘LCHAM · EU","Добавить в корзину":"Savatchaga qo‘shish",
  "Заказы":"Buyurtmalar","Товары":"Mahsulotlar","Статистика":"Statistika","Рассылка":"Xabarnoma","Администраторы":"Administratorlar",
  "Не удалось загрузить данные":"Ma’lumotlarni yuklab bo‘lmadi","Товар сохранён":"Mahsulot saqlandi",
  "Не удалось сохранить товар":"Mahsulotni saqlab bo‘lmadi","QADAM · УПРАВЛЕНИЕ":"QADAM · BOSHQARUV",
  "Владелец":"Egasi","Администратор":"Administrator","Назад":"Orqaga","Новый":"Yangi",
  "Подтверждён":"Tasdiqlangan","Отправлен":"Yuborilgan","Отменён":"Bekor qilingan",
  "Заказов пока нет.":"Hozircha buyurtmalar yo‘q.","Добавить товар":"Mahsulot qo‘shish",
  "Новый товар":"Yangi mahsulot","Редактировать товар":"Mahsulotni tahrirlash","Название":"Nomi","Описание":"Tavsif",
  "Цена (сум)":"Narxi (so‘m)","Категория":"Toifa","Фото товара":"Mahsulot rasmi","Или URL изображения":"Yoki rasm URL manzili",
  "Цвета, через запятую":"Ranglar (vergul bilan)","Размеры, через запятую":"O‘lchamlar (vergul bilan)",
  "Есть в наличии и показывать в магазине":"Mavjud va do‘konda ko‘rsatish","Демонстрационный товар":"Namoyish mahsuloti",
  "Отмена":"Bekor qilish","Сохраняем…":"Saqlanmoqda…","Сохранить":"Saqlash","В наличии":"Mavjud","Скрыт":"Yashirilgan",
  "Изменить":"O‘zgartirish","Убрать из каталога":"Katalogdan olib tashlash","Управление бонусами":"Bonuslarni boshqarish",
  "Зачисляйте или списывайте бонусы вручную по Telegram ID. Возврат заказа сам по себе бонусный баланс не меняет. Каждая операция сохраняется в истории пользователя.":"Telegram ID orqali bonuslarni qo‘lda qo‘shing yoki yeching. Buyurtma qaytarilishi bonus balansini avtomatik o‘zgartirmaydi. Har bir amal tarixda saqlanadi.",
  "Проверьте Telegram ID, сумму и причину операции":"Telegram ID, summa va sababni tekshiring",
  "зачислить":"qo‘shish","списать":"yechish","Telegram ID пользователя":"Foydalanuvchi Telegram ID raqami",
  "Действие":"Amal","Зачислить бонусы":"Bonus qo‘shish","Списать бонусы":"Bonus yechish",
  "Сумма (сум)":"Summa (so‘m)","Причина операции":"Amal sababi","Применить изменение":"O‘zgarishni qo‘llash",
  "Все заказы":"Barcha buyurtmalar","Новые заказы":"Yangi buyurtmalar","Оплаченная выручка":"To‘langan tushum",
  "Только подтверждённые оплаты":"Faqat tasdiqlangan to‘lovlar","Товары в каталоге":"Katalogdagi mahsulotlar",
  "Всего пользователей бота":"Bot foydalanuvchilari","Уникальные Telegram-аккаунты":"Noyob Telegram akkauntlari",
  "Рассылка пользователям":"Foydalanuvchilarga xabar yuborish",
  "Сообщение получат пользователи, которые запускали бота или открывали Mini App. Telegram может не доставить сообщение тем, кто заблокировал бота.":"Xabar botni ishga tushirgan yoki Mini App’ni ochgan foydalanuvchilarga yuboriladi. Botni bloklaganlarga Telegram xabar yetkazmasligi mumkin.",
  "Введите текст рассылки":"Xabar matnini kiriting","Текст сообщения":"Xabar matni","Фото (необязательно)":"Rasm (ixtiyoriy)",
  "Отправляем…":"Yuborilmoqda…","Отправить всем":"Barchaga yuborish",
  "Владелец и не более двух дополнительных администраторов. Только владелец может менять этот список.":"Egasi va ko‘pi bilan ikkita qo‘shimcha administrator. Ro‘yxatni faqat egasi o‘zgartirishi mumkin.",
  "Добавить":"Qo‘shish","Удалить":"O‘chirish","Место ":"O‘rin ","Оплата: ":"To‘lov: ",
  "подтверждена":"tasdiqlangan","ожидает оплаты · не оплачено":"to‘lov kutilmoqda · to‘lanmagan",
  "возвращена":"qaytarilgan","не подтверждена":"tasdiqlanmagan",
  "Копировать":"Nusxalash","Ссылка скопирована":"Havola nusxalandi",
};
function translateValue(value: string, language: Language): string {
  if (language === "ru") return value;
  if (uzText[value]) return uzText[value];
  for (const [ru, uz] of Object.entries(uzText)) {
    if (value.startsWith(ru)) return uz + value.slice(ru.length);
  }
  return value;
}
function Localized({ language, children }: { language: Language; children: React.ReactNode }) {
  function walk(node: React.ReactNode): React.ReactNode {
    if (typeof node === "string") return translateValue(node, language);
    if (Array.isArray(node)) return node.map((child, index) => <React.Fragment key={index}>{walk(child)}</React.Fragment>);
    if (isValidElement<{ children?: React.ReactNode }>(node)) {
      const props = { ...node.props } as Record<string, unknown>;
      for (const key of ["placeholder", "aria-label", "title"]) {
        if (typeof props[key] === "string") props[key] = translateValue(props[key] as string, language);
      }
      if ("children" in props) props.children = walk(props.children as React.ReactNode);
      return cloneElement(node, props);
    }
    return node;
  }
  return <>{walk(children)}</>;
}

type Page = "shop" | "cart" | "bonuses" | "profile" | "admin";
type AdminTab = "orders" | "products" | "stats" | "admins" | "broadcast" | "bonuses";

function Icon({
  name,
  size = 20,
}: {
  name: "bag" | "arrow" | "close" | "plus" | "minus" | "admin" | "back" | "shop" | "profile" | "search" | "trash" | "gift";
  size?: number;
}) {
  const common = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.7,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true as const,
  };
  const paths = {
    bag: <><path d="M5 8h14l1 13H4L5 8Z" /><path d="M9 9V6a3 3 0 0 1 6 0v3" /></>,
    arrow: <><path d="M5 12h14" /><path d="m13 6 6 6-6 6" /></>,
    close: <><path d="m6 6 12 12M18 6 6 18" /></>,
    plus: <><path d="M12 5v14M5 12h14" /></>,
    minus: <><path d="M5 12h14" /></>,
    admin: <><path d="M12 3 20 7v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7l8-4Z" /><path d="m9 12 2 2 4-4" /></>,
    back: <><path d="M19 12H5" /><path d="m11 18-6-6 6-6" /></>,
    shop: <><path d="m3 10 2-6h14l2 6" /><path d="M5 10v10h14V10" /><path d="M3 10h18" /></>,
    profile: <><circle cx="12" cy="8" r="4" /><path d="M5 21a7 7 0 0 1 14 0" /></>,
    search: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 4.5 4.5" /></>,
    trash: <><path d="M4 7h16M10 11v6M14 11v6" /><path d="m5 7 1 14h12l1-14M9 7V4h6v3" /></>,
    gift: <><rect x="3" y="9" width="18" height="12" rx="2" /><path d="M12 9v12M2 9h20V5H2z" /><path d="M12 5c-2.8 0-4.5-1-4.5-2.5S9 1 10.5 2.5L12 5Zm0 0c2.8 0 4.5-1 4.5-2.5S15 1 13.5 2.5L12 5Z" /></>,
  };
  return <svg {...common}>{paths[name]}</svg>;
}

function readCart(): CartItem[] {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem("sol-cart") ?? "[]");
    return Array.isArray(stored) ? stored.filter(isCartItem) : [];
  } catch {
    return [];
  }
}

function isCartItem(value: unknown): value is CartItem {
  if (typeof value !== "object" || value === null) return false;
  const item = value as Record<string, unknown>;
  if (typeof item.product !== "object" || item.product === null) return false;
  const product = item.product as Record<string, unknown>;
  return (
    Number.isInteger(product.id) &&
    Number(product.id) > 0 &&
    typeof product.name === "string" &&
    typeof product.description === "string" &&
    typeof product.image_url === "string" &&
    Number.isFinite(product.price) &&
    Number(product.price) > 0 &&
    typeof product.category === "string" &&
    Array.isArray(product.colors) &&
    product.colors.every((color) => typeof color === "string") &&
    Array.isArray(product.sizes) &&
    product.sizes.every((size) => Number.isInteger(size)) &&
    typeof product.is_visible === "boolean" &&
    typeof product.is_demo === "boolean" &&
    Number.isInteger(item.size) &&
    typeof item.color === "string" &&
    Number.isInteger(item.quantity) &&
    Number(item.quantity) >= 1 &&
    Number(item.quantity) <= 20
  );
}

function colorValue(color: string): string {
  const normalized = color.toLocaleLowerCase("ru");
  if (normalized.includes("бел") || normalized.includes("молоч")) return "#f8f8f4";
  if (normalized.includes("корич") || normalized.includes("шокол")) return "#80563c";
  if (normalized.includes("сер") || normalized.includes("граф")) return "#777a7b";
  if (normalized.includes("пес") || normalized.includes("беж")) return "#c3a77f";
  if (normalized.includes("олив")) return "#687057";
  return "#171918";
}

function ColorDots({ colors }: { colors: string[] }) {
  return (
    <span className="color-dots" aria-label={`Цвета: ${colors.join(", ")}`}>
      {colors.slice(0, 5).map((color) => (
        <i
          key={color}
          title={color}
          style={{ backgroundColor: colorValue(color) }}
          className={colorValue(color) === "#f8f8f4" ? "color-dot light" : "color-dot"}
        />
      ))}
    </span>
  );
}

function App() {
  const [products, setProducts] = useState<Product[]>([]);
  const [cart, setCart] = useState<CartItem[]>(readCart);
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [orders, setOrders] = useState<StoreOrder[]>([]);
  const [referral, setReferral] = useState<ReferralProfile | null>(null);
  const [bonusToUse, setBonusToUse] = useState(0);
  const [page, setPage] = useState<Page>("shop");
  const [language, setLanguage] = useState<Language>(() => localStorage.getItem("qadam-language") === "uz" ? "uz" : "ru");
  const [heroIndex, setHeroIndex] = useState(0);
  const [activeCategory, setActiveCategory] = useState<string>("Все");
  const [search, setSearch] = useState("");
  const [selectedProduct, setSelectedProduct] = useState<Product | null>(null);
  const [selectedSize, setSelectedSize] = useState<number | null>(null);
  const [selectedColor, setSelectedColor] = useState("");
  const [checkout, setCheckout] = useState(false);
  const [placedOrder, setPlacedOrder] = useState<StoreOrder | null>(null);
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [ordersLoading, setOrdersLoading] = useState(false);
  const [orderSubmitting, setOrderSubmitting] = useState(false);
  const [paymentBusy, setPaymentBusy] = useState(false);
  const orderSubmittingRef = useRef(false);

  useEffect(() => {
    api.products()
      .then(setProducts)
      .catch((error: Error) => setNotice(error.message))
      .finally(() => setLoading(false));
    if (window.Telegram?.WebApp?.initData) {
      api.session().then((value) => { setSession(value); return api.referral().then(setReferral).catch((error: Error) => setNotice(error.message)); }).catch(() => setSession(null));
    }
  }, []);

  useEffect(() => {
    localStorage.setItem("sol-cart", JSON.stringify(cart));
  }, [cart]);

  useEffect(() => { localStorage.setItem("qadam-language", language); }, [language]);
  const heroProducts = products.filter((product) => product.is_visible && product.image_url).slice(0, 4);
  useEffect(() => {
    if (heroProducts.length < 2) return;
    const timer = window.setInterval(() => setHeroIndex((index) => (index + 1) % heroProducts.length), 4200);
    return () => window.clearInterval(timer);
  }, [heroProducts.length]);

  useEffect(() => {
    if (!notice) return;
    const timeout = window.setTimeout(() => setNotice(""), 3800);
    return () => window.clearTimeout(timeout);
  }, [notice]);

  useEffect(() => {
    if (page !== "profile" || !session) return;
    setOrdersLoading(true);
    api.myOrders()
      .then(setOrders)
      .catch((error: Error) => setNotice(error.message))
      .finally(() => setOrdersLoading(false));
  }, [page, session]);

  useEffect(() => {
    if (page !== "bonuses" || !session) return;
    api.referral().then(setReferral).catch((error: Error) => setNotice(error.message));
  }, [page, session]);

  const visibleProducts = useMemo(() => {
    const query = search.trim().toLocaleLowerCase("ru");
    return products.filter((product) =>
      product.is_visible &&
      (activeCategory === "Все" || product.category === activeCategory) &&
      (!query || product.name.toLocaleLowerCase("ru").includes(query)),
    );
  }, [products, activeCategory, search]);
  const itemCount = cart.reduce((sum, item) => sum + item.quantity, 0);
  const total = cart.reduce((sum, item) => sum + item.product.price * item.quantity, 0);
  const firstPurchaseDiscount = referral?.first_purchase_discount_eligible ? Math.floor(total * 0.05) : 0;
  const checkoutTotal = total - firstPurchaseDiscount;
  const maxBonusToUse = Math.min(referral?.bonus_balance ?? 0, checkoutTotal);

  function addToCart() {
    if (!selectedProduct || selectedSize === null) return;
    const color = selectedColor || selectedProduct.colors[0] || "Основной";
    const existing = cart.find((item) =>
      item.product.id === selectedProduct.id && item.size === selectedSize && item.color === color,
    );
    if (existing && existing.quantity >= 20) {
      setNotice("Для одной модели можно заказать не более 20 пар");
      return;
    }
    setCart((items) => {
      const current = items.find((item) =>
        item.product.id === selectedProduct.id && item.size === selectedSize && item.color === color,
      );
      if (current) {
        return items.map((item) =>
          item === current ? { ...item, quantity: item.quantity + 1 } : item,
        );
      }
      return [...items, { product: selectedProduct, size: selectedSize, color, quantity: 1 }];
    });
    window.Telegram?.WebApp?.HapticFeedback?.impactOccurred("light");
    setSelectedProduct(null);
    setSelectedSize(null);
    setNotice("Добавлено в корзину");
  }

  function changeQuantity(index: number, amount: number) {
    if (amount > 0 && cart[index]?.quantity >= 20) {
      setNotice("Для одной модели можно заказать не более 20 пар");
      return;
    }
    setCart((items) =>
      items
        .map((item, current) => current === index ? { ...item, quantity: item.quantity + amount } : item)
        .filter((item) => item.quantity > 0),
    );
  }

  async function startPayment(orderId: number) {
    if (paymentBusy) return;
    setPaymentBusy(true);
    try {
      const payment = await api.createPayment(orderId);
      if (payment.payment_status === "paid") {
        setPlacedOrder((current) => current ? { ...current, payment_status: "paid" } : current);
        setOrders((current) => current.map((order) => order.id === orderId ? { ...order, payment_status: "paid" } : order));
        setNotice("Оплата подтверждена TolovGo");
      } else if (payment.pay_url) {
        openPaymentLink(payment.pay_url);
        setNotice("Откройте TolovGo и завершите оплату");
      } else {
        setNotice("TolovGo не вернул ссылку на оплату");
      }
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Не удалось создать платёж");
    } finally {
      setPaymentBusy(false);
    }
  }

  async function checkPayment(orderId: number) {
    try {
      const result = await api.paymentStatus(orderId);
      setPlacedOrder((current) => current ? { ...current, payment_status: result.payment_status } : current);
      setOrders((current) => current.map((order) => order.id === orderId ? { ...order, payment_status: result.payment_status } : order));
      setNotice(result.payment_status === "paid" ? "Оплата подтверждена" : "Пока не оплачено");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Не удалось проверить оплату");
    }
  }

  async function placeOrder(form: HTMLFormElement) {
    if (orderSubmittingRef.current) return;
    orderSubmittingRef.current = true;
    setOrderSubmitting(true);
    const data = new FormData(form);
    try {
      const order = await api.createOrder({
        customer_name: String(data.get("name")),
        phone: String(data.get("phone")),
        city: String(data.get("city")),
        address: `${String(data.get("street")).trim()}, дом ${String(data.get("house")).trim()}`,
        bonus_to_use: bonusToUse,
        items: cart.map(({ product, size, color, quantity }) => ({
          product_id: product.id,
          size,
          color,
          quantity,
        })),
      });
      setPlacedOrder(order);
      setBonusToUse(0);
      setCart([]);
      setOrders((current) => [order, ...current]);
      setNotice(`Заказ №${order.id} создан. Создаём ссылку оплаты…`);
      await startPayment(order.id);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Не удалось создать заказ");
    } finally {
      orderSubmittingRef.current = false;
      setOrderSubmitting(false);
    }
  }

  function openProduct(product: Product) {
    setSelectedProduct(product);
    setSelectedSize(null);
    setSelectedColor(product.colors[0] ?? "");
  }

  const nav = [
    { key: "shop" as const, label: "Магазин", icon: "shop" as const },
    { key: "cart" as const, label: "Корзина", icon: "bag" as const },
    { key: "bonuses" as const, label: "Бонусы", icon: "gift" as const },
    { key: "profile" as const, label: "Профиль", icon: "profile" as const },
    ...(session?.is_admin ? [{ key: "admin" as const, label: "Админ", icon: "admin" as const }] : []),
  ];

  return (
    <Localized language={language}><main className="app-shell">
      <header className="topbar">
        <button className="brand" onClick={() => setPage("shop")} aria-label="QADAM — магазин">
          QADAM<span>.</span>
        </button>
        <span className="topbar-caption">МУЖСКАЯ ОБУВЬ · ТАШКЕНТ</span>
        <button className="language-toggle" onClick={() => setLanguage((current) => current === "ru" ? "uz" : "ru")} aria-label="Русский / O‘zbekcha">{language === "ru" ? "UZ" : "RU"}</button>
        <button className="header-cart" onClick={() => setPage("cart")} aria-label={`Корзина, ${itemCount} товаров`}>
          <Icon name="bag" size={19} /><b>{itemCount}</b>
        </button>
      </header>

      {page === "shop" && (
        <section className="shop-page page-content">
          <div className="hero-card">
            <div className="hero-copy">
              <p className="eyebrow"><span /> КОЛЛЕКЦИЯ ДЛЯ КАЖДОГО ДНЯ</p>
              <h1>Найди свою<br /><em>пару.</em></h1>
              <p className="shop-subtitle">Современная мужская обувь.<br />Выбирай свой ритм.</p>
              <span className="hero-progress"><i style={{ width: `${heroProducts.length ? ((heroIndex + 1) / heroProducts.length) * 100 : 0}%` }} /></span>
            </div>
            <div className="hero-visual" aria-hidden="true">
              {heroProducts.map((product, index) => <img key={product.id} src={product.image_url} alt="" className={index === heroIndex ? "hero-product active" : "hero-product"} />)}
              <div className="hero-glow" />
              <span className="hero-product-count">{heroProducts.length ? String(heroIndex + 1).padStart(2,"0") : "Q"} / {String(heroProducts.length).padStart(2,"0")}</span>
            </div>
          </div>
          <label className="search-box">
            <Icon name="search" size={19} />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              type="search"
              placeholder="Поиск по названию"
              aria-label="Поиск товаров по названию"
            />
            {search && <button onClick={() => setSearch("")} aria-label="Очистить поиск"><Icon name="close" size={17} /></button>}
          </label>
          <div className="filters" role="tablist" aria-label="Категории товаров">
            {categories.map((category) => (
              <button
                key={category}
                className={activeCategory === category ? "filter active" : "filter"}
                onClick={() => setActiveCategory(category)}
                role="tab"
                aria-selected={activeCategory === category}
              >
                {category}
              </button>
            ))}
          </div>
          <div className="catalog-heading">
            <h2>Каталог</h2>
            <span>{visibleProducts.length.toString().padStart(2, "0")} МОДЕЛЕЙ</span>
          </div>
          {loading ? (
            <div className="empty-state">Загружаем каталог...</div>
          ) : visibleProducts.length ? (
            <div className="product-grid">
              {visibleProducts.map((product) => (
                <article className="product-card" key={product.id}>
                  <button className="product-image" onClick={() => openProduct(product)} aria-label={`Подробнее: ${product.name}`}>
                    {product.image_url ? <img src={product.image_url} alt={product.name} loading="lazy" /> : <div className="image-placeholder">QADAM</div>}
                    <span className="product-tag">{translateValue(product.category, language)}</span>
                    <span className="image-arrow"><Icon name="arrow" size={16} /></span>
                  </button>
                  <div className="product-meta">
                    <h3>{product.name}</h3>
                    <strong>{formatPrice(product.price)}</strong>
                  </div>
                  <div className="product-variants">
                    <ColorDots colors={product.colors} />
                    <span>EU {product.sizes.join(" · ")}</span>
                  </div>
                  <button className="quick-add" onClick={() => openProduct(product)}>
                    Выбрать размер <Icon name="arrow" size={16} />
                  </button>
                </article>
              ))}
            </div>
          ) : (
            <div className="empty-state">{search ? "По вашему запросу ничего не найдено." : "В этой категории пока нет моделей."}</div>
          )}
        </section>
      )}

      {page === "cart" && (
        <section className="page-content inner-page">
          <p className="eyebrow"><span /> ВАШ ВЫБОР</p>
          <h1>{placedOrder ? "Заказ принят." : checkout ? "Оформление." : "Корзина."}</h1>
          {placedOrder ? (
            <div className="order-success">
              <div className="success-mark">✓</div>
              <h2>Заказ №{placedOrder.id}</h2>
              <p>{placedOrder.payment_status === "paid" ? "Оплата подтверждена TolovGo." : "Заказ создан. Для завершения оформления перейдите к защищённой странице TolovGo. Заказ не считается оплаченным до подтверждения сервера."}</p>
              <div className="checkout-total"><span>К оплате</span><strong>{formatPrice(placedOrder.total_amount)}</strong></div>
              {placedOrder.payment_status === "paid" ? (
                <div className="payment-status">Оплата подтверждена</div>
              ) : (
                <>
                  <button className="primary-button full-button" onClick={() => void startPayment(placedOrder.id)} disabled={paymentBusy}>
                    {paymentBusy ? "Готовим оплату…" : "Перейти к оплате TolovGo"} <Icon name="arrow" />
                  </button>
                  <button className="secondary-button full-button" onClick={() => void checkPayment(placedOrder.id)}>
                    Проверить статус оплаты
                  </button>
                </>
              )}
              <button className="secondary-button full-button" onClick={() => { setPlacedOrder(null); setCheckout(false); setPage("profile"); }}>
                Посмотреть заказ в профиле
              </button>
            </div>
          ) : checkout ? (
            <form className="checkout-form" autoComplete="off" onSubmit={(event) => { event.preventDefault(); void placeOrder(event.currentTarget); }}>
              <p className="checkout-note">Укажите адрес заново для этого заказа. Ранее введённый адрес не сохраняется.</p>
              <label>Имя<input name="name" required maxLength={120} defaultValue={session?.telegram_name ?? ""} placeholder="Ваше имя" autoComplete="name" /></label>
              <label>Телефон<input name="phone" type="tel" required minLength={7} maxLength={32} placeholder="+998 90 123 45 67" autoComplete="tel" /></label>
              <label>Город<select name="city" required defaultValue=""><option value="" disabled>Выберите город</option><option>Ташкент</option><option>Коканд</option></select></label>
              <div className="form-row">
                <label>Улица<input name="street" required maxLength={240} placeholder="Название улицы" autoComplete="address-line1" /></label>
                <label>Дом<input name="house" required maxLength={50} placeholder="№ дома" /></label>
              </div>
              <div className="checkout-summary">
                <span>Товаров: {itemCount}</span>
                <span>Сумма заказа</span>
                <strong>{formatPrice(total)}</strong>
                {firstPurchaseDiscount > 0 && <><span>Скидка за приглашение · 5%</span><strong>−{formatPrice(firstPurchaseDiscount)}</strong></>}
                <span>К оплате до бонусов</span>
                <strong>{formatPrice(checkoutTotal)}</strong>
                {referral && referral.bonus_balance > 0 && <label className="bonus-checkout">Использовать бонусы (доступно {formatPrice(referral.bonus_balance)})<input type="number" min="0" max={maxBonusToUse} step="1" value={bonusToUse} onChange={(event) => setBonusToUse(Math.max(0, Math.min(Number(event.target.value) || 0, maxBonusToUse)))} /></label>}
                {bonusToUse > 0 && <><span>Остаток к оплате</span><strong>{formatPrice(checkoutTotal - bonusToUse)}</strong></>}
              </div>
              <p className="payment-unavailable">После создания заказа откроется защищённая страница TolovGo.</p>
              <button className="primary-button full-button" type="submit" disabled={orderSubmitting}>
                {orderSubmitting ? "Создаём заказ…" : "Создать заказ"} {!orderSubmitting && <Icon name="arrow" />}
              </button>

              <button className="text-button" type="button" onClick={() => setCheckout(false)}>Назад в корзину</button>
            </form>
          ) : (
            <>
              {cart.length ? (
                <div className="cart-list">
                  {cart.map((item, index) => (
                    <article className="cart-item" key={`${item.product.id}-${item.size}-${item.color}`}>
                      <div className="cart-thumb">{item.product.image_url && <img src={item.product.image_url} alt="" />}</div>
                      <div className="cart-item-info">
                        <strong>{item.product.name}</strong>
                        <span>{item.color} · EU {item.size}</span>
                        <b>{formatPrice(item.product.price * item.quantity)}</b>
                      </div>
                      <div className="quantity">
                        <button onClick={() => changeQuantity(index, -1)} aria-label="Уменьшить количество"><Icon name="minus" size={14} /></button>
                        <span>{item.quantity}</span>
                        <button onClick={() => changeQuantity(index, 1)} aria-label="Увеличить количество" disabled={item.quantity >= 20}><Icon name="plus" size={14} /></button>
                      </div>
                      <button className="remove-item" onClick={() => changeQuantity(index, -item.quantity)} aria-label="Удалить из корзины"><Icon name="trash" size={16} /></button>
                    </article>
                  ))}
                  <div className="cart-total"><span>Итого</span><strong>{formatPrice(total)}</strong></div>
                  <button className="primary-button full-button" onClick={() => { setCheckout(true); setPlacedOrder(null); }}>
                    Оформить заказ <Icon name="arrow" />
                  </button>

                  <p className="payment-unavailable">Оплата будет доступна после создания заказа. Статус изменится только после подтверждения TolovGo.</p>
                </div>
              ) : (
                <div className="empty-state cart-empty">
                  <Icon name="bag" size={32} />
                  <strong>Корзина пока пуста</strong>
                  <span>Самое время найти свою пару.</span>
                  <button className="primary-button" onClick={() => setPage("shop")}>Перейти в магазин</button>
                </div>
              )}
            </>
          )}
        </section>
      )}

      {page === "bonuses" && (
        <section className="page-content inner-page bonuses-page">
          <p className="eyebrow"><span /> QADAM · БОНУСНАЯ ПРОГРАММА</p>
          <h1>Бонусы.</h1>
          {session && referral ? (
            <>
              <div className="bonus-wallet">
                <span>ВАШ БАЛАНС</span>
                <strong>{formatPrice(referral.bonus_balance)}</strong>
                <small>1 бонус = 1 сум</small>
              </div>
              <div className="bonus-invite">
                <div className="bonus-invite-icon"><Icon name="gift" size={23} /></div>
                <div><strong>Пригласи друга</strong><p>Друг получит −5%, ты — +5% бонусами после оплаты.</p></div>
                <button className="primary-button full-button" onClick={() => { void navigator.clipboard.writeText(referral.referral_link).then(() => setNotice("Ссылка скопирована")).catch(() => setNotice(referral.referral_link)); }}>Скопировать ссылку <Icon name="arrow" size={16} /></button>
              </div>
              <div className="bonus-stats">
                <div><strong>{referral.invited_count}</strong><span>Друзей</span></div>
                <div><strong>{referral.successful_orders}</strong><span>Покупок</span></div>
                <div><strong>{formatPrice(referral.total_earned)}</strong><span>Начислено</span></div>
              </div>
              <div className="catalog-heading bonus-history-title"><h2>История операций</h2></div>
              {referral.transactions.length ? <div className="bonus-transactions">{referral.transactions.map((item) => <div key={item.id}><span>{item.note}</span><strong className={item.amount >= 0 ? "positive" : "negative"}>{item.amount > 0 ? "+" : ""}{formatPrice(item.amount)}</strong></div>)}</div> : <div className="empty-state">Пока нет операций</div>}
            </>
          ) : session ? <div className="empty-state">Загружаем бонусный счёт…</div> : <div className="empty-state profile-prompt">Открой магазин через Telegram, чтобы увидеть бонусный счёт.</div>}
        </section>
      )}

      {page === "profile" && (
        <section className="page-content inner-page profile-page">
          <p className="eyebrow"><span /> ЛИЧНЫЙ КАБИНЕТ</p>
          <h1>Профиль.</h1>
          {session ? (
            <>
              <div className="profile-card">
                <div className="profile-avatar"><Icon name="profile" size={24} /></div>
                <div><strong>{session.telegram_name || (session.username ? `@${session.username}` : "Покупатель")}</strong><span>{session.username ? `@${session.username}` : `Telegram ID · ${session.telegram_id}`}</span></div>
              </div>
              

              <div className="catalog-heading"><h2>История заказов</h2></div>
              {ordersLoading ? <div className="empty-state">Загружаем заказы...</div> : orders.length ? (
                <div className="order-history">
                  {orders.map((order) => <OrderCard key={order.id} order={order} language={language} />)}
                </div>
              ) : <div className="empty-state">Пока заказов нет.</div>}
            </>
          ) : (
            <div className="empty-state profile-prompt">Профиль и история заказов доступны при открытии магазина через Telegram.</div>
          )}
        </section>
      )}

      {page === "admin" && session?.is_admin && (
        <AdminPanel
          session={session}
          language={language}
          onBack={() => setPage("shop")}
          onNotice={setNotice}
          onProductsChanged={() => api.products().then(setProducts).catch((error: Error) => setNotice(error.message))}
        />
      )}

      <nav className="bottom-nav" aria-label="Основная навигация">
        {nav.map(({ key, label, icon }) => (
          <button key={key} className={page === key ? "nav-item active" : "nav-item"} onClick={() => setPage(key)}>
            <span className="nav-icon-wrap">
              <Icon name={icon} size={20} />
              {key === "cart" && itemCount > 0 && <i className="nav-count">{itemCount > 99 ? "99+" : itemCount}</i>}
            </span>
            <span>{label}</span>
          </button>
        ))}
      </nav>

      {selectedProduct && (
        <div className="overlay" onMouseDown={(event) => event.target === event.currentTarget && setSelectedProduct(null)}>
          <section className="sheet product-sheet">
            <button className="close-button" onClick={() => setSelectedProduct(null)} aria-label="Закрыть"><Icon name="close" /></button>
            <div className="sheet-image">{selectedProduct.image_url && <img src={selectedProduct.image_url} alt={selectedProduct.name} />}</div>
            <div className="sheet-content">
              <div className="eyebrow muted">{translateValue(selectedProduct.category, language)}</div>
              <h2>{selectedProduct.name}</h2>
              <p>{selectedProduct.description}</p>
              <strong className="sheet-price">{formatPrice(selectedProduct.price)}</strong>
              <label className="option-label">ЦВЕТ · {selectedColor}</label>
              <div className="color-options">
                {selectedProduct.colors.map((color) => (
                  <button
                    className={selectedColor === color ? "color-choice selected" : "color-choice"}
                    key={color}
                    onClick={() => setSelectedColor(color)}
                    aria-label={color}
                    aria-pressed={selectedColor === color}
                    title={color}
                  >
                    <i style={{ backgroundColor: colorValue(color) }} className={colorValue(color) === "#f8f8f4" ? "light" : ""} />
                  </button>
                ))}
              </div>
              <label className="option-label">РАЗМЕР · EU</label>
              <div className="size-options">
                {selectedProduct.sizes.map((size) => (
                  <button className={selectedSize === size ? "size-chip selected" : "size-chip"} key={size} onClick={() => setSelectedSize(size)} aria-pressed={selectedSize === size}>{size}</button>
                ))}
              </div>
              <button className="primary-button full-button" disabled={selectedSize === null} onClick={addToCart}>Добавить в корзину <Icon name="arrow" /></button>
            </div>
          </section>
        </div>
      )}
      {notice && <div className="toast" role="status">{translateValue(notice, language)}</div>}
    </main></Localized>
  );
}

function OrderCard({ order, language }: { order: StoreOrder; language: Language }) {
  const statusLabels = { new: "Новый", confirmed: "Подтверждён", shipped: "Отправлен", cancelled: "Отменён" };
  return (
    <Localized language={language}><article className="history-card">
      <div className="history-heading"><strong>Заказ №{order.id}</strong><span>{new Date(order.created_at).toLocaleDateString("ru-RU")}</span></div>
      <ul className="order-items">
        {order.items.map((item, index) => (
          <li key={`${item.product_id}-${item.size}-${item.color}-${index}`}>
            <span>{item.name} · {item.color}, EU {item.size} × {item.quantity}</span>
            <b>{formatPrice(item.price * item.quantity)}</b>
          </li>
        ))}
      </ul>
      <div className="history-summary"><span>{statusLabels[order.status as keyof typeof statusLabels] ?? order.status}</span><b>{formatPrice(order.total_amount)}</b></div>
      <div className="payment-status">Оплата: {order.payment_status === "paid" ? "подтверждена" : "ожидает оплаты · не оплачено"}</div>
    </article></Localized>
  );
}

function AdminPanel({
  session,
  language,
  onBack,
  onNotice,
  onProductsChanged,
}: {
  session: SessionInfo;
  language: Language;
  onBack: () => void;
  onNotice: (message: string) => void;
  onProductsChanged: () => void;
}) {
  const [tab, setTab] = useState<AdminTab>("orders");
  const tabs: { key: AdminTab; label: string }[] = [
    { key: "orders", label: "Заказы" },
    { key: "bonuses", label: "Бонусы" },
    { key: "products", label: "Товары" },
    { key: "stats", label: "Статистика" },
    { key: "broadcast", label: "Рассылка" },
    ...(session.is_owner ? [{ key: "admins" as const, label: "Администраторы" }] : []),
  ];
  const [orders, setOrders] = useState<StoreOrder[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [admins, setAdmins] = useState<AdminAccount[]>([]);
  const [editing, setEditing] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    try {
      if (tab === "orders") setOrders(await api.adminOrders());
      if (tab === "products") setProducts(await api.adminProducts());
      if (tab === "stats") setStats(await api.stats());
      if (tab === "admins" && session.is_owner) setAdmins(await api.administrators());
    } catch (error) {
      onNotice(error instanceof Error ? error.message : "Не удалось загрузить данные");
    }
  }

  useEffect(() => { void refresh(); }, [tab]);

  async function saveProduct(form: HTMLFormElement) {
    const data = new FormData(form);
    const existing = products.find((item) => item.id === editing);
    try {
      setBusy(true);
      let imageUrl = String(data.get("image_url") ?? "").trim() || existing?.image_url || "";
      const selectedImage = data.get("image");
      if (selectedImage instanceof File && selectedImage.size > 0) {
        imageUrl = (await api.uploadProductImage(selectedImage)).image_url;
      }
      const payload = {
        name: String(data.get("name")).trim(),
        description: String(data.get("description")).trim(),
        price: Number(data.get("price")),
        image_url: imageUrl,
        category: String(data.get("category")) as Category,
        colors: String(data.get("colors")).split(",").map((item) => item.trim()).filter(Boolean),
        sizes: String(data.get("sizes")).split(",").map(Number).filter(Number.isFinite),
        is_visible: data.get("is_visible") === "on",
        is_demo: data.get("is_demo") === "on",
      };
      if (editing === null || editing === -1) await api.saveProduct(payload);
      else await api.updateProduct(editing, payload);
      setEditing(null);
      await refresh();
      onProductsChanged();
      onNotice("Товар сохранён");
    } catch (error) {
      onNotice(error instanceof Error ? error.message : "Не удалось сохранить товар");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Localized language={language}><section className="page-content inner-page admin-page">
      <div className="admin-title">
        <button className="icon-button" onClick={onBack} aria-label="Назад"><Icon name="back" /></button>
        <div><p className="eyebrow"><span /> QADAM · УПРАВЛЕНИЕ</p><h1>Админ.</h1></div>
        <span className="admin-role">{session.is_owner ? "Владелец" : "Администратор"}</span>
      </div>
      <nav className="admin-tabs">
        {tabs.map(({ key, label }) => <button key={key} className={tab === key ? "active" : ""} onClick={() => setTab(key)}>{label}</button>)}
      </nav>
      {tab === "orders" && (
        <div className="admin-list">
          {orders.length ? orders.map((order) => (
            <article className="admin-card" key={order.id}>
              <div className="history-heading"><strong>Заказ №{order.id}</strong><span>{new Date(order.created_at).toLocaleDateString("ru-RU")}</span></div>
              <p>{order.customer_name} · {order.phone}</p><p>{order.city}, {order.address}</p>
              <ul className="order-items">
                {order.items.map((item, index) => <li key={`${item.product_id}-${item.size}-${item.color}-${index}`}><span>{item.name} · {item.color}, EU {item.size} × {item.quantity}</span><b>{formatPrice(item.price * item.quantity)}</b></li>)}
              </ul>
              <div className="history-summary"><b>{formatPrice(order.total_amount)}</b><span className="payment-status">Оплата: {order.payment_status === "paid" ? "подтверждена" : order.payment_status === "refunded" ? "возвращена" : "не подтверждена"}</span></div>
              {order.payment_status === "paid" && <div className="refund-control"><span>Возвращено: {formatPrice(order.refunded_amount || 0)}</span><button type="button" className="text-button" onClick={async () => {
                const gross = order.total_amount + order.bonus_used;
                const remaining = gross - (order.refunded_amount || 0);
                const raw = window.prompt("Сумма уже выполненного возврата (сум):", String(remaining));
                if (raw === null) return;
                const amount = Number(raw);
                if (!Number.isSafeInteger(amount) || amount <= 0 || amount > remaining) { onNotice("Укажите сумму от 1 до " + remaining); return; }
                if (!window.confirm("Подтверждаете, что возврат этой суммы уже выполнен покупателю?")) return;
                try { await api.recordRefund(order.id, amount); await refresh(); onNotice("Возврат учтён. Бонусный баланс не менялся."); }
                catch (error) { onNotice(error instanceof Error ? error.message : "Не удалось учесть возврат"); }
              }}>Учесть возврат</button></div>}
              <label className="status-field">Статус заказа
                <select value={order.status} onChange={async (event) => {
                  try { await api.updateOrder(order.id, event.target.value); await refresh(); }
                  catch (error) { onNotice(error instanceof Error ? error.message : "Ошибка обновления"); }
                }}>
                  <option value="new">Новый</option><option value="confirmed">Подтверждён</option>
                  <option value="shipped" disabled={order.payment_status !== "paid"}>Отправлен</option><option value="cancelled">Отменён</option>
                </select>
              </label>
            </article>
          )) : <div className="empty-state">Заказов пока нет.</div>}
        </div>
      )}
      {tab === "products" && (
        <>
          <button className="primary-button admin-add" onClick={() => setEditing(-1)}><Icon name="plus" /> Добавить товар</button>
          {editing !== null && (
            <form className="product-editor" onSubmit={(event) => { event.preventDefault(); void saveProduct(event.currentTarget); }}>
              <h3>{editing === -1 ? "Новый товар" : "Редактировать товар"}</h3>
              <label>Название<input name="name" required defaultValue={products.find((item) => item.id === editing)?.name} /></label>
              <label>Описание<textarea name="description" rows={3} required defaultValue={products.find((item) => item.id === editing)?.description} /></label>
              <div className="editor-row">
                <label>Цена (сум)<input name="price" type="number" min="1" required defaultValue={products.find((item) => item.id === editing)?.price} /></label>
                <label>Категория<select name="category" defaultValue={products.find((item) => item.id === editing)?.category ?? "Классика"}>{categories.slice(1).map((category) => <option key={category}>{category}</option>)}</select></label>
              </div>
              <label>Фото товара<input name="image" type="file" accept="image/jpeg,image/png,image/webp" /></label>
              <label>Или URL изображения<input name="image_url" type="url" defaultValue={products.find((item) => item.id === editing)?.image_url.startsWith("/uploads/") ? "" : products.find((item) => item.id === editing)?.image_url} placeholder="https://…" /></label>
              <label>Цвета, через запятую<input name="colors" required defaultValue={products.find((item) => item.id === editing)?.colors.join(", ")} /></label>
              <label>Размеры, через запятую<input name="sizes" required defaultValue={products.find((item) => item.id === editing)?.sizes.join(", ")} /></label>
              <label className="check-label"><input type="checkbox" name="is_visible" defaultChecked={products.find((item) => item.id === editing)?.is_visible ?? true} /> Есть в наличии и показывать в магазине</label>
              <label className="check-label"><input type="checkbox" name="is_demo" defaultChecked={products.find((item) => item.id === editing)?.is_demo ?? false} /> Демонстрационный товар</label>
              <div className="editor-actions"><button type="button" className="text-button" onClick={() => setEditing(null)}>Отмена</button><button className="primary-button" disabled={busy}>{busy ? "Сохраняем…" : "Сохранить"}</button></div>
            </form>
          )}
          <div className="admin-list">
            {products.map((product) => (
              <article className={`product-admin-row ${!product.is_visible ? "is-hidden" : ""}`} key={product.id}>
                <div className="cart-thumb">{product.image_url && <img src={product.image_url} alt="" />}</div>
                <div className="product-admin-info"><strong>{product.name}</strong><span>{formatPrice(product.price)} · {translateValue(product.category, language)} · {product.is_visible ? "В наличии" : "Скрыт"}</span></div>
                <button className="text-button" onClick={() => setEditing(product.id)}>Изменить</button>
                {product.is_visible && <button className="icon-button danger-button" onClick={async () => {
                  try { await api.deleteProduct(product.id); await refresh(); onProductsChanged(); onNotice("Товар убран из каталога"); }
                  catch (error) { onNotice(error instanceof Error ? error.message : "Не удалось удалить товар"); }
                }} aria-label={`Удалить ${product.name}`} title="Убрать из каталога"><Icon name="trash" size={17} /></button>}
              </article>
            ))}
          </div>
        </>
      )}

      {tab === "bonuses" && (
        <section className="admin-managers">
          <h2>Управление бонусами</h2>
          <p>Зачисляйте или списывайте бонусы вручную по Telegram ID. Возврат заказа сам по себе бонусный баланс не меняет. Каждая операция сохраняется в истории пользователя.</p>
          <form onSubmit={async (event) => {
            event.preventDefault();
            const form = event.currentTarget;
            const data = new FormData(form);
            const telegramId = Number(data.get("telegram_id"));
            const amount = Number(data.get("amount"));
            const action = String(data.get("action")) as "credit" | "debit";
            const note = String(data.get("note") ?? "").trim();
            if (!Number.isSafeInteger(telegramId) || telegramId <= 0 || !Number.isSafeInteger(amount) || amount <= 0 || !note) {
              onNotice("Проверьте Telegram ID, сумму и причину операции"); return;
            }
            const verb = action === "credit" ? "зачислить" : "списать";
            if (!window.confirm(`Подтвердить: ${verb} ${formatPrice(amount)} пользователю с ID ${telegramId}?`)) return;
            try {
              setBusy(true);
              const result = await api.adjustBonus(telegramId, amount, action, note);
              form.reset();
              onNotice(`Операция выполнена. Новый баланс: ${formatPrice(result.bonus_balance)}`);
            } catch (error) {
              onNotice(error instanceof Error ? error.message : "Не удалось изменить бонусный баланс");
            } finally { setBusy(false); }
          }}>
            <label>Telegram ID пользователя<input name="telegram_id" type="number" min="1" step="1" required placeholder="Например, 123456789" /></label>
            <label>Действие<select name="action" defaultValue="credit"><option value="credit">Зачислить бонусы</option><option value="debit">Списать бонусы</option></select></label>
            <label>Сумма (сум)<input name="amount" type="number" min="1" max="1000000000" step="1" required placeholder="Например, 10000" /></label>
            <label>Причина операции<input name="note" minLength={3} maxLength={240} required placeholder="Например, корректировка после возврата" /></label>
            <button className="primary-button" disabled={busy}>{busy ? "Сохраняем…" : "Применить изменение"}</button>
          </form>
        </section>
      )}
      {tab === "stats" && stats && (
        <div className="stats-grid">
          <article><span>Все заказы</span><strong>{stats.total_orders}</strong></article><article><span>Новые заказы</span><strong>{stats.new_orders}</strong></article>
          <article><span>Оплаченная выручка</span><strong>{formatPrice(stats.total_revenue)}</strong><small>Только подтверждённые оплаты</small></article><article><span>Товары в каталоге</span><strong>{stats.total_products}</strong></article><article><span>Всего пользователей бота</span><strong>{stats.total_users}</strong><small>Уникальные Telegram-аккаунты</small></article>
        </div>
      )}

      {tab === "broadcast" && (
        <section className="admin-managers">
          <h2>Рассылка пользователям</h2>
          <p>Сообщение получат пользователи, которые запускали бота или открывали Mini App. Telegram может не доставить сообщение тем, кто заблокировал бота.</p>
          <form onSubmit={async (event) => {
            event.preventDefault();
            const form = event.currentTarget;
            const data = new FormData(form);
            const message = String(data.get("broadcast_text") ?? "").trim();
            const image = data.get("broadcast_image");
            if (!message) { onNotice("Введите текст рассылки"); return; }
            try {
              setBusy(true);
              const result = await api.broadcast(message, image instanceof File && image.size ? image : undefined);
              onNotice(`Рассылка завершена: доставлено ${result.delivered} из ${result.total}, ошибок ${result.failed}`);
              form.reset();
            } catch (error) {
              onNotice(error instanceof Error ? error.message : "Не удалось выполнить рассылку");
            } finally { setBusy(false); }
          }}>
            <label>Текст сообщения<textarea name="broadcast_text" rows={7} maxLength={1024} required placeholder="Текст для всех пользователей…" /></label>
            <label>Фото (необязательно)<input name="broadcast_image" type="file" accept="image/jpeg,image/png,image/webp" /></label>
            <button className="primary-button" disabled={busy}>{busy ? "Отправляем…" : "Отправить всем"}</button>
          </form>
        </section>
      )}
      {tab === "admins" && session.is_owner && (
        <section className="admin-managers">
          <p>Владелец и не более двух дополнительных администраторов. Только владелец может менять этот список.</p>
          <form onSubmit={async (event) => {
            event.preventDefault(); const form = event.currentTarget; const id = Number(new FormData(form).get("telegram_id"));
            try { await api.addAdministrator(id); form.reset(); await refresh(); onNotice("Администратор добавлен"); }
            catch (error) { onNotice(error instanceof Error ? error.message : "Не удалось добавить"); }
          }}>
            <label>Telegram ID<input name="telegram_id" type="number" min="1" required placeholder="Например, 123456789" /></label><button className="primary-button">Добавить</button>
          </form>
          {admins.map((admin) => <div className="manager-row" key={admin.telegram_id}><span>Место {admin.slot} · ID {admin.telegram_id}</span><button className="text-button danger" onClick={async () => {
            try { await api.removeAdministrator(admin.telegram_id); await refresh(); onNotice("Администратор удалён"); }
            catch (error) { onNotice(error instanceof Error ? error.message : "Не удалось удалить"); }
          }}>Удалить</button></div>)}
        </section>
      )}
    </section></Localized>
  );
}

export default App;
