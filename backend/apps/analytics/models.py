# Analytics is read-only: it owns no mutable domain state and therefore no models.
# Aggregation/reporting logic will live in services.py + api/ and read from
# audit / inventory / bar / members.
