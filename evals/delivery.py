"""Synthetic shop: free delivery from $50 after discounts. Whole dollars only."""


def fee(net):
    return 0 if net > 50 else 5


def checkout(subtotal, coupon):
    return fee(subtotal - coupon)
