import asyncio
import hashlib
import hmac
import json
import time
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app import main
from app.models import AdminAccount, BonusTransaction, Product, ReferralProfile, ReferralReward, RegisteredUser, StoreOrder
from app.routers import admin, store

BOT_TOKEN = "test-api-token"
OWNER_ID = 1001
ADMIN_ID = 1002


def signed_init_data(telegram_id: int) -> str:
    fields = {
        "auth_date": str(int(time.time())),
        "query_id": f"test-{telegram_id}",
        "user": json.dumps({"id": telegram_id}, separators=(",", ":")),
    }
    data_check_string = "\n".join(
        f"{key}={value}" for key, value in sorted(fields.items())
    )
    secret_key = hmac.new(
        b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256
    ).digest()
    fields["hash"] = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()
    return urlencode(fields)


class StoreApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.sessions = sessionmaker(bind=self.engine, expire_on_commit=False)

        def override_get_db():
            with self.sessions() as session:
                yield session

        app = FastAPI()
        app.include_router(store.router, prefix="/api")
        app.include_router(admin.router, prefix="/api")
        app.dependency_overrides[get_db] = override_get_db
        self.app = app
        self.client = TestClient(app)
        self.token_patch = patch.object(settings, "bot_token", BOT_TOKEN)
        self.owner_patch = patch.object(settings, "owner_telegram_id", OWNER_ID)
        self.token_patch.start()
        self.owner_patch.start()
        self.addCleanup(self.token_patch.stop)
        self.addCleanup(self.owner_patch.stop)
        self.addCleanup(self.client.close)
        self.addCleanup(self.engine.dispose)

        with self.sessions() as session:
            session.add(
                Product(
                    name="Court Low",
                    description="Кожаные кеды",
                    price=550000,
                    image_url="https://example.com/shoe.jpg",
                    category="Повседневная",
                    colors=["Белый", "Песочный"],
                    sizes=[40, 41, 42],
                )
            )
            session.add(AdminAccount(slot=1, telegram_id=ADMIN_ID))
            session.commit()

    def headers(self, telegram_id: int) -> dict[str, str]:
        return {"X-Telegram-Init-Data": signed_init_data(telegram_id)}

    def test_api_startup_seeds_demo_products_once(self):
        with self.sessions() as session:
            session.query(Product).delete()
            session.commit()

        async def run_lifespan():
            with patch.object(main, "SessionLocal", self.sessions), patch.object(settings, "bot_token", ""):
                async with main.lifespan(main.app):
                    pass

        asyncio.run(run_lifespan())
        asyncio.run(run_lifespan())
        with self.sessions() as session:
            products = session.query(Product).order_by(Product.id).all()
            self.assertEqual(len(products), 4)
            self.assertTrue(all(product.is_demo for product in products))
            self.assertTrue(all(product.name.startswith("ДЕМО · ") for product in products))

    def test_order_uses_server_price_and_payment_stays_unpaid(self):
        with self.sessions() as session:
            session.get(Product, 1).is_demo = True
            session.commit()
        response = self.client.post(
            "/api/orders",
            headers=self.headers(2001),
            json={
                "customer_name": "  Alex  ",
                "phone": " +998 90 123 45 67 ",
                "city": "Ташкент",
                "address": "  Amir Temur 10 ",
                "items": [
                    {"product_id": 1, "size": 41, "color": "Белый", "quantity": 2}
                ],
            },
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["total_amount"], 1_100_000)
        self.assertEqual(response.json()["payment_status"], "pending")
        self.assertEqual(response.json()["customer_name"], "Alex")
        self.assertTrue(response.json()["items"][0]["is_demo"])

        payment = self.client.post(
            f"/api/orders/{response.json()['id']}/payment",
            headers=self.headers(2001),
        )
        self.assertEqual(payment.status_code, 503)
        self.assertIn("TolovGo ещё не настроен", payment.json()["detail"])
        with self.sessions() as session:
            order = session.get(StoreOrder, response.json()["id"])
            self.assertEqual(order.payment_status, "pending")

    def test_order_rejects_unavailable_variants_and_missing_auth(self):
        payload = {
            "customer_name": "Alex",
            "phone": "+998901234567",
            "city": "Коканд",
            "address": "Улица, дом 1",
            "items": [
                {"product_id": 1, "size": 45, "color": "Белый", "quantity": 1}
            ],
        }
        unavailable = self.client.post(
            "/api/orders", headers=self.headers(2001), json=payload
        )
        unauthorized = self.client.post("/api/orders", json=payload)
        self.assertEqual(unavailable.status_code, 400)
        self.assertEqual(unauthorized.status_code, 401)

    def test_order_history_is_scoped_to_the_authenticated_user(self):
        payload = {
            "customer_name": "Alex",
            "phone": "+998 90 123 45 67",
            "city": "Ташкент",
            "address": "Улица, дом 1",
            "items": [
                {"product_id": 1, "size": 41, "color": "Белый", "quantity": 1}
            ],
        }
        first = self.client.post("/api/orders", headers=self.headers(2001), json=payload)
        second = self.client.post("/api/orders", headers=self.headers(2002), json=payload)
        first_history = self.client.get("/api/orders", headers=self.headers(2001))
        second_history = self.client.get("/api/orders", headers=self.headers(2002))

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual([order["id"] for order in first_history.json()], [first.json()["id"]])
        self.assertEqual([order["id"] for order in second_history.json()], [second.json()["id"]])

    def test_admin_can_upload_image_and_soft_delete_product(self):
        with tempfile.TemporaryDirectory() as upload_dir:
            with patch.object(settings, "upload_dir", Path(upload_dir)):
                uploaded = self.client.post(
                    "/api/admin/uploads",
                    headers=self.headers(ADMIN_ID),
                    files={"image": ("shoe.png", b"\x89PNG\r\n\x1a\nimage", "image/png")},
                )
                self.assertEqual(uploaded.status_code, 503)
                self.assertIn("TELEGRAM_MEDIA_CHAT_ID", uploaded.json()["detail"])

        deleted = self.client.delete(
            "/api/admin/products/1", headers=self.headers(ADMIN_ID)
        )
        with self.sessions() as session:
            product = session.get(Product, 1)
            self.assertIsNotNone(product)
            self.assertFalse(product.is_visible)
        self.assertEqual(deleted.status_code, 200)
        self.assertFalse(deleted.json()["is_visible"])

    def test_only_owner_can_manage_administrator_list(self):
        owner_response = self.client.get(
            "/api/admin/administrators", headers=self.headers(OWNER_ID)
        )
        additional_admin_response = self.client.get(
            "/api/admin/administrators", headers=self.headers(ADMIN_ID)
        )
        self.assertEqual(owner_response.status_code, 200)
        self.assertEqual(len(owner_response.json()), 1)
        self.assertEqual(additional_admin_response.status_code, 403)

    def test_owner_can_manage_only_two_additional_admins(self):
        with self.sessions() as session:
            session.delete(session.get(AdminAccount, 1))
            session.commit()
        first = self.client.post(
            "/api/admin/administrators",
            headers=self.headers(OWNER_ID),
            json={"telegram_id": 2001},
        )
        second = self.client.post(
            "/api/admin/administrators",
            headers=self.headers(OWNER_ID),
            json={"telegram_id": 2002},
        )
        over_limit = self.client.post(
            "/api/admin/administrators",
            headers=self.headers(OWNER_ID),
            json={"telegram_id": 2003},
        )
        forbidden = self.client.delete(
            "/api/admin/administrators/2001",
            headers=self.headers(ADMIN_ID),
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertEqual(over_limit.status_code, 409)
        self.assertEqual(forbidden.status_code, 403)

    def test_referral_discount_bonus_checkout_and_reward_are_server_calculated(self):
        now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        with self.sessions() as session:
            session.add_all([
                RegisteredUser(telegram_id=3101, created_at=now, last_seen_at=now),
                RegisteredUser(telegram_id=3102, created_at=now, last_seen_at=now),
            ])
            session.flush()
            session.add_all([
                ReferralProfile(telegram_id=3101, referral_code="buyer-3101", referred_by=3102, bonus_balance=100000),
                ReferralProfile(telegram_id=3102, referral_code="inviter-3102", bonus_balance=0),
            ])
            session.commit()

        response = self.client.post(
            "/api/orders", headers=self.headers(3101),
            json={
                "customer_name": "Buyer", "phone": "+998901234567",
                "city": "Ташкент", "address": "Test street 1",
                "items": [{"product_id": 1, "size": 41, "color": "Белый", "quantity": 1}],
                "bonus_to_use": 100000,
            },
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["discount_amount"], 27500)
        self.assertEqual(response.json()["bonus_used"], 100000)
        self.assertEqual(response.json()["total_amount"], 422500)
        self.assertEqual(response.json()["payment_status"], "pending")

        with self.sessions() as session:
            order = session.get(StoreOrder, response.json()["id"])
            order.payment_status = "paid"
            store._apply_paid_order(session, order)
            session.commit()
            self.assertEqual(session.get(ReferralProfile, 3101).bonus_balance, 0)
            self.assertEqual(session.get(ReferralProfile, 3102).bonus_balance, 26125)
            store._apply_paid_order(session, order)
            session.commit()
            self.assertEqual(session.get(ReferralProfile, 3102).bonus_balance, 26125)
            self.assertEqual(session.query(ReferralReward).filter_by(order_id=order.id).count(), 1)

    def test_refunded_order_cannot_be_resurrected_by_stale_paid_status(self):
        order = StoreOrder(
            id=77, telegram_id=3001, customer_name="Buyer", phone="+998901234567",
            city="Ташкент", address="Test street 1", items=[], total_amount=95000,
            bonus_used=5000, payment_status="refunded", status="new",
        )
        store._sync_payment_status(order, "paid", 95000)
        self.assertEqual(order.payment_status, "refunded")

    def test_partial_and_full_refunds_do_not_change_bonus_balances(self):
        now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        with self.sessions() as session:
            session.add_all([
                RegisteredUser(telegram_id=3001, created_at=now, last_seen_at=now),
                RegisteredUser(telegram_id=3002, created_at=now, last_seen_at=now),
            ])
            session.flush()
            buyer = ReferralProfile(telegram_id=3001, referral_code="buyer-code", referred_by=3002, bonus_balance=0)
            inviter = ReferralProfile(telegram_id=3002, referral_code="inviter-code", bonus_balance=5000)
            session.add_all([buyer, inviter])
            session.flush()
            order = StoreOrder(
                telegram_id=3001, customer_name="Buyer", phone="+998901234567",
                city="Ташкент", address="Test street 1", items=[],
                total_amount=95000, discount_amount=5000, bonus_used=5000,
                payment_status="paid", status="new",
            )
            session.add(order)
            session.flush()
            session.add(ReferralReward(
                order_id=order.id, referrer_telegram_id=3002,
                referred_telegram_id=3001, reward_amount=5000,
            ))
            session.commit()
            order_id = order.id

        first = self.client.post(
            f"/api/admin/orders/{order_id}/refund",
            headers=self.headers(ADMIN_ID),
            json={"amount": 25000},
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["refunded_amount"], 25000)
        with self.sessions() as session:
            self.assertEqual(session.get(ReferralProfile, 3001).bonus_balance, 0)
            self.assertEqual(session.get(ReferralProfile, 3002).bonus_balance, 5000)
            reward = session.query(ReferralReward).filter_by(order_id=order_id).one()
            self.assertEqual(reward.reversed_amount, 0)

        second = self.client.post(
            f"/api/admin/orders/{order_id}/refund",
            headers=self.headers(ADMIN_ID),
            json={"amount": 75000},
        )
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["payment_status"], "refunded")
        with self.sessions() as session:
            self.assertEqual(session.get(ReferralProfile, 3001).bonus_balance, 0)
            self.assertEqual(session.get(ReferralProfile, 3002).bonus_balance, 5000)
            self.assertEqual(session.get(StoreOrder, order_id).refunded_amount, 100000)
            reward = session.query(ReferralReward).filter_by(order_id=order_id).one()
            self.assertEqual(reward.reversed_amount, 0)

        excessive = self.client.post(
            f"/api/admin/orders/{order_id}/refund",
            headers=self.headers(ADMIN_ID),
            json={"amount": 1},
        )
        self.assertEqual(excessive.status_code, 409)

    def test_admin_can_manually_credit_and_debit_bonus_by_telegram_id(self):
        now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
        with self.sessions() as session:
            session.add(RegisteredUser(telegram_id=3301, created_at=now, last_seen_at=now))
            session.flush()
            session.add(ReferralProfile(telegram_id=3301, referral_code="manual-3301", bonus_balance=2000))
            session.commit()

        credit = self.client.post("/api/admin/bonuses/adjust", headers=self.headers(ADMIN_ID), json={
            "telegram_id": 3301, "amount": 5000, "action": "credit", "note": "Ручное начисление",
        })
        self.assertEqual(credit.status_code, 200)
        self.assertEqual(credit.json()["bonus_balance"], 7000)

        debit = self.client.post("/api/admin/bonuses/adjust", headers=self.headers(ADMIN_ID), json={
            "telegram_id": 3301, "amount": 3000, "action": "debit", "note": "Корректировка после возврата",
        })
        self.assertEqual(debit.status_code, 200)
        self.assertEqual(debit.json()["bonus_balance"], 4000)

        insufficient = self.client.post("/api/admin/bonuses/adjust", headers=self.headers(ADMIN_ID), json={
            "telegram_id": 3301, "amount": 5000, "action": "debit", "note": "Проверка остатка",
        })
        self.assertEqual(insufficient.status_code, 409)

        with self.sessions() as session:
            profile = session.get(ReferralProfile, 3301)
            self.assertEqual(profile.bonus_balance, 4000)
            transactions = session.query(BonusTransaction).filter_by(telegram_id=3301).order_by(BonusTransaction.id).all()
            self.assertEqual([item.amount for item in transactions], [5000, -3000])
            self.assertEqual([item.kind for item in transactions], ["admin_credit", "admin_debit"])

    def test_admin_can_manage_products_orders_and_view_stats(self):
        created = self.client.post(
            "/api/orders",
            headers=self.headers(2001),
            json={
                "customer_name": "Alex",
                "phone": "+998 90 123 45 67",
                "city": "Ташкент",
                "address": "Amir Temur 10",
                "items": [
                    {"product_id": 1, "size": 41, "color": "Белый", "quantity": 1}
                ],
            },
        )
        order_id = created.json()["id"]
        hidden = self.client.patch(
            "/api/admin/products/1",
            headers=self.headers(ADMIN_ID),
            json={"is_visible": False},
        )
        unpaid_shipment = self.client.patch(
            f"/api/admin/orders/{order_id}",
            headers=self.headers(ADMIN_ID),
            json={"status": "shipped"},
        )
        status_update = self.client.patch(
            f"/api/admin/orders/{order_id}",
            headers=self.headers(ADMIN_ID),
            json={"status": "confirmed"},
        )
        stats = self.client.get(
            "/api/admin/stats", headers=self.headers(ADMIN_ID)
        )

        self.assertEqual(hidden.status_code, 200)
        self.assertFalse(hidden.json()["is_visible"])
        self.assertEqual(unpaid_shipment.status_code, 409)
        self.assertEqual(status_update.json()["status"], "confirmed")
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.json()["total_orders"], 1)
        self.assertEqual(stats.json()["total_revenue"], 0)


if __name__ == "__main__":
    unittest.main()
