import unittest
from formatter import (
    format_new_order,
    format_cooking_completed,
    format_sended,
    format_cancelled,
    format_closed,
    format_status_list,
)

SAMPLE_ORDER = {
    "id": 732663,
    "user_id": 71105,
    "total_price": "455.00",
    "order_status": "CookingStarted",
    "payment_status": "Online",
    "order_client_number": 1044131,
    "cancel_comment": None,
    "organization_id": 2,
    "created_at": "2026-04-10T10:40:39.000000Z",
    "timestamps": {
        "complete_before": "2026-04-10 13:50:14",
        "when_created": "2026-04-10 13:40:36",
        "when_confirmed": "2026-04-10 13:40:36",
        "when_cooking_started": "2026-04-10 13:40:36",
        "when_cooking_completed": None,
        "when_sended": None,
        "when_delivered": None,
        "when_cancelled": None,
    },
    "products": [
        {
            "quantity": 1,
            "price": "170.00",
            "product": {
                "name": "Бургер меню з куркою",
                "image_url": "https://storage.cdneu.syrve.com/image.JPEG",
                "description": "Бургер з куркою, Coca-cola 0.5л, Картопля Air",
                "weight": 910,
                "measure_unit": "г",
                "category_id": 11,
            },
        },
        {
            "quantity": 1,
            "price": "95.00",
            "product": {
                "name": "Чізбургер з яловичиною",
                "image_url": "https://storage.cdneu.syrve.com/image2.JPEG",
                "description": "",
                "weight": 350,
                "measure_unit": "г",
                "category_id": 11,
            },
        },
    ],
    "organization": {
        "id": 2,
        "address": "вул. Культури, 23",
        "phone": "+380507727357",
        "hint": '1 хвилина від станції метро "Наукова"',
        "google_link": "https://maps.app.goo.gl/test",
    },
}


class TestFormatter(unittest.TestCase):
    def test_new_order_text(self):
        text, image_url, buttons = format_new_order(SAMPLE_ORDER)
        self.assertIn("№131", text)
        self.assertIn("вул. Культури, 23", text)
        self.assertIn("455₴", text)
        self.assertIn("Оплачено онлайн", text)
        self.assertIn("Бургер меню з куркою", text)
        self.assertIn("170₴", text)
        self.assertIn("13:50", text)
        self.assertIn("Готується...", text)

    def test_new_order_image_most_expensive(self):
        _, image_url, _ = format_new_order(SAMPLE_ORDER)
        self.assertEqual(image_url, "https://storage.cdneu.syrve.com/image.JPEG")

    def test_new_order_buttons(self):
        _, _, buttons = format_new_order(SAMPLE_ORDER)
        self.assertIsNotNone(buttons)
        self.assertEqual(len(buttons), 2)
        self.assertIn("tel:", buttons[0]["url"])
        self.assertIn("maps", buttons[1]["url"])

    def test_short_number(self):
        text, _, _ = format_new_order(SAMPLE_ORDER)
        self.assertIn("№131", text)
        self.assertNotIn("1044131", text)

    def test_cooking_completed(self):
        text = format_cooking_completed(SAMPLE_ORDER)
        self.assertIn("№131", text)
        self.assertIn("готове!", text)
        self.assertIn("Можна забирати", text)

    def test_sended(self):
        text = format_sended(SAMPLE_ORDER)
        self.assertIn("№131", text)
        self.assertIn("видано", text)

    def test_cancelled_with_comment(self):
        order = {**SAMPLE_ORDER, "cancel_comment": "Немає інгредієнтів"}
        text = format_cancelled(order)
        self.assertIn("скасовано", text)
        self.assertIn("Немає інгредієнтів", text)

    def test_cancelled_no_comment(self):
        text = format_cancelled(SAMPLE_ORDER)
        self.assertIn("не вказано", text)

    def test_closed(self):
        text = format_closed(SAMPLE_ORDER)
        self.assertIn("№131", text)
        self.assertIn("закрито", text)

    def test_cash_payment(self):
        order = {**SAMPLE_ORDER, "payment_status": "Cash"}
        text, _, _ = format_new_order(order)
        self.assertIn("Готівкою на місці", text)

    def test_status_list_empty(self):
        text = format_status_list([])
        self.assertIn("немає активних", text)

    def test_status_list_with_orders(self):
        tracked = [
            {"bufet_order_id": 123, "last_status": "CookingStarted"},
            {"bufet_order_id": 456, "last_status": "Closed"},
        ]
        text = format_status_list(tracked)
        self.assertIn("123", text)
        self.assertIn("CookingStarted", text)


if __name__ == "__main__":
    unittest.main()
