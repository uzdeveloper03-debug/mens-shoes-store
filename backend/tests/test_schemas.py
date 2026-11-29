import unittest

from pydantic import ValidationError

from app.schemas import OrderCreate, ProductCreate


class StoreSchemaTests(unittest.TestCase):
    def test_product_variants_are_trimmed_and_empty_values_rejected(self):
        product = ProductCreate(
            name="Кеды",
            description="Кожаные кеды",
            price=500000,
            image_url="https://example.com/shoe.jpg",
            category="Повседневная",
            colors=[" Белый ", "Белый"],
            sizes=[42, 41, 42],
        )
        self.assertEqual(product.colors, ["Белый"])
        self.assertEqual(product.sizes, [41, 42])

        with self.assertRaises(ValidationError):
            ProductCreate(
                name="Кеды",
                description="Кожаные кеды",
                price=500000,
                image_url="https://example.com/shoe.jpg",
                category="Повседневная",
                colors=[" "],
                sizes=[42],
            )

    def test_uploaded_image_paths_are_valid_product_images(self):
        for image_url in (
            "/uploads/4fbc2b1f.png",
            "/api/media/AgACAgIAAxkBA-example-file-id",
        ):
            product = ProductCreate(
                name="Кеды",
                description="Кожаные кеды",
                price=500000,
                image_url=image_url,
                category="Спортивная",
                colors=["Белый"],
                sizes=[42],
            )
            self.assertEqual(product.image_url, image_url)

        with self.assertRaises(ValidationError):
            ProductCreate(
                name="Кеды",
                description="Кожаные кеды",
                price=500000,
                image_url="javascript:alert(1)",
                category="Спортивная",
                colors=["Белый"],
                sizes=[42],
            )

    def test_order_text_fields_are_trimmed_and_blank_values_rejected(self):
        order = OrderCreate(
            customer_name="  Alex ",
            phone=" +998 90 123 45 67 ",
            city="Коканд",
            address=" Улица, дом 1 ",
            items=[{"product_id": 1, "size": 42, "color": "Белый", "quantity": 1}],
        )
        self.assertEqual(order.customer_name, "Alex")
        self.assertEqual(order.phone, "+998 90 123 45 67")
        self.assertEqual(order.address, "Улица, дом 1")

        with self.assertRaises(ValidationError):
            OrderCreate(
                customer_name="   ",
                phone="1234567",
                city="Ташкент",
                address="Улица, дом 1",
                items=[
                    {"product_id": 1, "size": 42, "color": "Белый", "quantity": 1}
                ],
            )

        with self.assertRaises(ValidationError):
            OrderCreate(
                customer_name="Alex",
                phone=" 123456 ",
                city="Ташкент",
                address="Улица, дом 1",
                items=[
                    {"product_id": 1, "size": 42, "color": "Белый", "quantity": 1}
                ],
            )


if __name__ == "__main__":
    unittest.main()
