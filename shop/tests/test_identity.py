"""IT-6: C-5 stand-in identity, the DR-3 cases (BR-7 gate, A-1)."""

import unittest

from shop.identity import current_customer, signin_cookie, signout_cookie, valid_customer_id


def customer_from(header):
    environ = {} if header is None else {"HTTP_COOKIE": header}
    return current_customer(environ)


class IdentityTest(unittest.TestCase):
    def test_dr3_invalid_cookies_are_signed_out(self):
        """DR-3, BR-7: each of these counts as signed out."""
        cases = {
            "no cookie header": None,
            "empty header": "",
            "no shop_customer": "other=cust-a; b=2",
            "empty value": "shop_customer=",
            "65 characters": "shop_customer=" + "a" * 65,
            "semicolon": "shop_customer=a;b",  # splits to 'a' then 'b': see next case
            "space inside": "shop_customer=cust a",
            "non-ASCII": "shop_customer=cüst",
            "quoted": 'shop_customer="cust-a"',
            "no equals": "shop_customer",
        }
        for name, header in cases.items():
            with self.subTest(name):
                if name == "semicolon":
                    # A ';' ends the cookie value, so the value read is 'a', a valid ID;
                    # a value containing ';' can never reach the app. Check the validator.
                    self.assertFalse(valid_customer_id("a;b"))
                    continue
                self.assertIsNone(customer_from(header))

    def test_dr3_valid_ids_accepted(self):
        """DR-3, A-1: 64 characters and the allowed punctuation."""
        self.assertEqual(customer_from("shop_customer=" + "a" * 64), "a" * 64)
        self.assertEqual(customer_from("shop_customer=cust-a_1"), "cust-a_1")
        self.assertEqual(customer_from(" shop_customer = cust-a "), "cust-a")

    def test_dr3_several_cookies_in_one_header(self):
        """DR-3: the shop_customer pair is found among others."""
        self.assertEqual(customer_from("a=1; shop_customer=cust-a; b=2"), "cust-a")
        self.assertEqual(customer_from('bad"; shop_customer=cust-a'), "cust-a")

    def test_dr3_first_shop_customer_pair_wins(self):
        """DR-3: the first pair decides, even when it is invalid."""
        self.assertEqual(customer_from("shop_customer=cust-a; shop_customer=cust-b"), "cust-a")
        self.assertIsNone(customer_from("shop_customer=bad id; shop_customer=cust-b"))

    def test_validator(self):
        """A-1."""
        for value in ("", "a" * 65, "a;b", "a b", "cüst", '"a"', None, "a\n"):
            with self.subTest(value=value):
                self.assertFalse(valid_customer_id(value))
        for value in ("a", "a" * 64, "Cust-A_9"):
            with self.subTest(value=value):
                self.assertTrue(valid_customer_id(value))

    def test_cookie_flags_exact(self):
        """DD-3: HttpOnly, SameSite=Lax, Path=/."""
        self.assertEqual(signin_cookie("cust-a"),
                         "shop_customer=cust-a; Path=/; HttpOnly; SameSite=Lax")
        self.assertEqual(signout_cookie(),
                         "shop_customer=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0")
        with self.assertRaises(ValueError):
            signin_cookie("a;b")


if __name__ == "__main__":
    unittest.main()
