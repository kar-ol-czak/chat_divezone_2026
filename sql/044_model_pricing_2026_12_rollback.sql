-- CHAT-T-197 — rollback migracji 044.
--
-- ⚠️ NAJPIERW sprawdź, że panel NIE wskazuje nowych modeli:
--   SELECT key, value FROM divechat_settings WHERE key IN ('model_primary', 'model_escalation');
-- Gdy wskazuje claude-sonnet-5-5 albo claude-haiku-5-5: przełącz panel na claude-sonnet-5
-- i dopiero potem usuwaj wiersze. Usunięcie cennika aktywnego modelu nie zatrzyma czatu
-- (PricingService liczy wtedy koszt 0.00), ale po cichu wyzeruje koszty i schowa model z panelu.
--
-- Przywraca stawki claude-sonnet-5 sprzed 044 (odczyt 2026-12-01: 3.00 / 15.00 / 0.30 / 3.75).
-- To dokładna odwrotność UPDATE (poprzednie wartości znane), z wyjątkiem updated_at.

-- Transakcję otwiera i zatwierdza sql.py (--write = COMMIT, bez flagi = ROLLBACK).
-- Celowo BEZ BEGIN/COMMIT w pliku: jawny COMMIT obszedłby strażnik --write.

UPDATE divechat_model_pricing
SET input_price_per_million = 3.00,
    output_price_per_million = 15.00,
    cache_read_price_per_million = 0.30,
    cache_creation_price_per_million = 3.75,
    updated_at = NOW()
WHERE model_id = 'claude-sonnet-5';

DELETE FROM divechat_model_pricing WHERE model_id IN ('claude-sonnet-5-5', 'claude-haiku-5-5');

