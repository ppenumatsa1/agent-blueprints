from uuid import NAMESPACE_URL, uuid5

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from mini_ecommerce.models import Product

CATALOG = [
    ("Wireless Headphones", 7999),
    ("Mechanical Keyboard", 10999),
    ("USB-C Hub", 4499),
    ("Portable Monitor", 18999),
    ("Webcam", 5999),
    ("Wireless Mouse", 2999),
    ("Laptop Stand", 3999),
    ("Bluetooth Speaker", 6499),
    ("Power Bank", 3499),
    ("Desk Lamp", 2499),
    ("USB-C Cable", 1299),
    ("External SSD", 11999),
    ("Tablet Sleeve", 1999),
    ("Phone Stand", 1499),
    ("Microphone", 8999),
    ("Smart Plug", 1799),
    ("Charging Pad", 2799),
    ("Ethernet Adapter", 2299),
    ("Screen Cleaning Kit", 999),
    ("Cable Organizer", 799),
]


def seed_products(db: Session) -> None:
    for index, (name, price) in enumerate(CATALOG, start=1):
        sku = f"DEMO-{index:03d}"
        db.execute(
            insert(Product)
            .values(
                id=uuid5(NAMESPACE_URL, f"mini-ecommerce/{sku}"),
                sku=sku,
                name=name,
                description=f"Synthetic demonstration {name.lower()}. No real product offering.",
                price_minor=price,
                currency="USD",
                stock_qty=10 + index,
                image_filename=f"{sku.lower()}.svg",
                active=True,
            )
            .on_conflict_do_nothing(index_elements=["sku"])
        )
