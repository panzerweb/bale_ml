"""Reviewed place identities and fictional commerce labels (no household locations)."""

REGISTRY_SOURCE = "https://psa.gov.ph/classification/psgc/barangays/1102315000"
REGISTRY_CHECKED_ON = "2026-12-13"
# Name/code pairs checked against PSA's city page, which labels its list 31 July 2025.
# Local area IDs are deliberately separate from the official ten-digit PSGC codes.
AREAS = (
    ("Gredu", "1102315009"), ("New Pandan", "1102315025"),
    ("San Francisco", "1102315029"), ("Cagangohan", "1102315005"),
    ("New Visayas", "1102315026"), ("Southern Davao", "1102315036"),
    ("San Vicente", "1102315032"), ("J.P. Laurel", "1102315010"),
    ("Dapco", "1102315007"), ("Tibungol", "1102315038"),
    ("Salvacion", "1102315028"), ("Manay", "1102315021"),
    ("Nanyo", "1102315022"), ("San Pedro", "1102315041"),
    ("Santo Niño", "1102315034"), ("Datu Abdul Dadia", "1102315002"),
)

# category, unit, pack variants, base PHP price, expected daily units, ten products
PRODUCT_LIBRARY = (
    ("Rice & Grains", "bag", ("1 kg bag", "5 kg bag"), 65, 2.6,
     ("Jasmine Rice", "Well-Milled Rice", "Brown Rice", "Glutinous Rice", "Corn Grits", "Rolled Oats", "Black Rice", "Red Rice", "White Corn Rice", "Milled Sorghum")),
    ("Packaged Food", "pack", ("100 g pack", "250 g pack"), 25, 1.5,
     ("Dried Mung Beans", "Pasta Shells", "Egg Noodles", "Dried Vermicelli", "Dried Coconut", "Bread Crumbs", "Pancake Mix", "Soup Mix", "Dried Seaweed", "Dried Mushrooms")),
    ("Beverages", "bottle", ("250 mL bottle", "500 mL bottle"), 22, 3.1,
     ("Drinking Water", "Calamansi Juice", "Iced Tea", "Coconut Water", "Mango Juice", "Pineapple Juice", "Cold Brew Coffee", "Soy Drink", "Ginger Drink", "Chocolate Drink")),
    ("Household Essentials", "pouch", ("250 g pouch", "500 g pouch"), 42, 1.1,
     ("Laundry Detergent", "Dishwashing Powder", "Laundry Soap Flakes", "Oxygen Laundry Cleaner", "Baking Soda Cleaner", "Scouring Powder", "Starch Powder", "Powdered Bleach", "Floor Cleaning Powder", "Deodorizing Powder")),
    ("Personal Care", "bottle", ("100 mL bottle", "200 mL bottle"), 60, .8,
     ("Shampoo", "Hair Conditioner", "Body Wash", "Liquid Hand Soap", "Baby Wash", "Body Lotion", "Hand Sanitizer", "Facial Cleanser", "Hair Oil", "Mouthwash")),
    ("School Supplies", "piece", ("single piece", "two-piece set"), 28, .9,
     ("Ruled Notebook", "Drawing Pad", "Ballpoint Pen", "Graph Notebook", "Pencil Case", "Ruler", "Eraser", "Glue Stick", "School Folder", "Index Card Box")),
    ("Electronics & Accessories", "piece", ("single piece", "two-piece set"), 120, .25,
     ("USB-C Charging Cable", "USB Wall Charger", "Wired Earphones", "Phone Stand", "Cable Organizer", "Computer Mouse", "USB Adapter", "Screen Cleaning Cloth", "Audio Adapter", "Memory Card Reader")),
    ("Hardware", "piece", ("single piece", "two-piece set"), 95, .35,
     ("LED Light Bulb 9 W", "Paint Brush", "Screwdriver", "Utility Knife", "Measuring Tape", "Door Hinge", "Padlock", "Garden Trowel", "Pliers", "Safety Goggles")),
    ("Bakery & Snacks", "pouch", ("100 g pouch", "200 g pouch"), 35, 2.0,
     ("Banana Chips", "Peanut Cookies", "Butter Cookies", "Rice Crackers", "Roasted Peanuts", "Coconut Biscuits", "Bread Sticks", "Cassava Chips", "Sweet Potato Chips", "Sesame Cookies")),
    ("Gifts & Decorations", "piece", ("single piece", "two-piece set"), 75, .3,
     ("Gift Wrap Roll 2 m", "Christmas String Lights 10 m", "Greeting Card", "Gift Bag", "Ribbon Spool", "Decorative Candle", "Paper Lantern", "Party Banner", "Gift Box", "Table Ornament")),
    ("Clothing", "piece", ("Medium", "Large"), 180, .35,
     ("Plain Cotton T-shirt", "Cotton Shorts", "Sleeveless Shirt", "Drawstring Trousers", "Cotton Polo Shirt", "Crew Neck Shirt", "Lightweight Jacket", "Sleepwear Set", "Cotton Skirt", "Apron")),
    ("Fresh Produce", "bag", ("500 g bag", "1 kg bag"), 45, 2.2,
     ("Tomatoes", "Eggplant", "Okra", "Calamansi", "Green Beans", "Carrots", "Potatoes", "Red Onions", "Cabbage", "Sweet Potatoes")),
)

# Curated fictional names; no claim that these are participating real businesses.
# Store types choose coherent category pairs, rather than offering every product.
STORE_ROSTER = (
    ("Tindahan ni Aling Nena", 0, (0, 1)),
    ("Pandan Family Grocery", 1, (1, 2)),
    ("Mang Kiko's Hardware", 2, (7, 6)),
    ("Luna's Bakehouse", 3, (8, 2)),
    ("Gredu Home Essentials", 0, (3, 4)),
    ("Aling Tess Rice and Grocery", 4, (0, 1)),
    ("Davao North School Supplies", 5, (5, 9)),
    ("San Vicente Fresh Goods", 6, (11, 0)),
    ("Kapehan ni Tito Jun", 7, (2, 8)),
    ("Tibungol General Merchandise", 9, (3, 7)),
    ("Dapco Everyday Mart", 8, (1, 4)),
    ("Barangay Basket Grocery", 2, (11, 1)),
)
NAME_PARTS = ("Amihan", "Hiraya", "Malipayon", "Mabuhay", "Kalipay", "Silangan", "Mirasol", "Rosario", "Sampaguita", "Maharlika", "Kasadya", "Masagana")
SHOP_TYPES = (
    ("Family Grocery", (0, 1)), ("Home Essentials", (3, 4)),
    ("School and Gift Shop", (5, 9)), ("Clothing and Accessories", (10, 6)),
    ("Fresh Market", (11, 0)), ("Bread and Beverage Shop", (8, 2)),
)
CUSTOMER_NAMES = ("Mika", "Carlo", "Aileen", "Jessa", "Paolo", "Liza", "Rico", "Mara", "Nico", "Ella", "Arnel", "Rina")
