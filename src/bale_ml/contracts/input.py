"""Canonical input table headers; row cleaning is a separate Phase 3 operation."""

TABLE_COLUMNS = {
    "transactions.csv": ("transaction_datetime", "known_at", "transaction_id", "transaction_item_id", "transaction_status", "store_id", "city", "barangay", "product_id", "variant_id", "category_id", "quantity", "unit_label", "sales_channel", "unit_price", "currency", "promotion_id"),
    "stores.csv": ("store_id", "store_name", "store_area_id", "active_from", "known_at", "store_type", "scale", "closed_weekday"),
    "categories.csv": ("category_id", "category_name"),
    "products.csv": ("product_id", "variant_id", "category_id", "product_name", "variant_name", "unit_label", "unit_price", "currency", "active_from", "known_at"),
    "areas.csv": ("area_id", "city", "barangay", "psgc_code", "registry_source", "registry_checked_on", "coordinate_source"),
    "coverage.csv": ("store_id", "category_id", "date", "participation_status", "reporting_status", "operating_status", "availability_status", "known_at", "coverage_source"),
    "seasonal_events.csv": ("event_id", "event_name", "event_type", "date_start", "date_end", "recurrence_rule", "geographic_scope", "scope_id", "known_at", "is_active"),
    "product_offerings.csv": ("store_id", "product_id", "variant_id", "effective_from", "effective_until", "status", "known_at"),
    "inventory_daily.csv": ("store_id", "product_id", "variant_id", "date", "stock_units", "availability_status", "known_at"),
    "promotions.csv": ("promotion_id", "store_id", "category_id", "date_start", "date_end", "discount_pct", "known_at"),
    "user_events.csv": ("event_id", "event_datetime", "known_at", "customer_id_hash", "store_id", "product_id", "variant_id", "event_type", "transaction_item_id"),
    "order_buyer_areas.csv": ("transaction_id", "store_id", "buyer_area_id", "known_at"),
    "customers_demo.csv": ("customer_id", "display_name", "area_id", "preferred_category_id", "preference_weight"),
}
REQUIRED_TABLES = frozenset(list(TABLE_COLUMNS)[:7])
OPTIONAL_TABLES = frozenset(TABLE_COLUMNS) - REQUIRED_TABLES
GENERATION_PROFILES = ("ordinary_commerce", "reporting_challenges", "geographic_patterns", "seasonal_behavior")

# External canonical sources need the documented core fields, not generator-only
# descriptors such as store scale or a curated registry's optional extra columns.
REQUIRED_COLUMNS = {
    "transactions.csv": TABLE_COLUMNS["transactions.csv"][:14],
    "stores.csv": ("store_id", "store_name", "store_area_id", "active_from"),
    "categories.csv": TABLE_COLUMNS["categories.csv"],
    "products.csv": ("product_id", "variant_id", "category_id", "product_name", "variant_name", "unit_label", "active_from"),
    "areas.csv": ("area_id", "city", "barangay", "coordinate_source"),
    "coverage.csv": TABLE_COLUMNS["coverage.csv"],
    "seasonal_events.csv": tuple(c for c in TABLE_COLUMNS["seasonal_events.csv"] if c != "scope_id"),
    "product_offerings.csv": TABLE_COLUMNS["product_offerings.csv"],
    **{name: TABLE_COLUMNS[name] for name in OPTIONAL_TABLES},
}
