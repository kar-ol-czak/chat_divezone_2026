-- CHAT-T-197 (ADR-142 pkt 3, decyzja Karola Q237a): korekta cennika claude-sonnet-5
-- i wpisy claude-sonnet-5-5, claude-haiku-5-5.
--
-- ŹRÓDŁO STAWEK: https://platform.claude.com/docs/en/about-claude/pricing, tabela
-- „Model pricing", odczyt 2026-12-01. USD za milion tokenów. Kolumna cache_creation =
-- zapis cache 5-minutowego (ClaudeProvider: cache_control ephemeral bez ttl).
--
-- STAN PRZED (odczyt 2026-12-01, sql.py): claude-sonnet-5 = 3.00 / 15.00 / 0.30 / 3.75.
-- Przypis 3 cennika: stawka 2/10 dla Sonnet 5 jest standardowa od 1.09.2026, zapowiadany
-- powrót do 3/15 nie nastąpił. Panel liczył więc koszty Sonnet 5 o połowę za wysoko
-- (3/2 = 1,5x). Historycznego estimated_cost NIE przeliczamy (ADR-142, Konsekwencje).
--
-- ⚠️ HAIKU 5.5 MA DWA PROGI. Prompt żądania (input + odczyt + zapis cache) powyżej
-- 100 000 tokenów płaci w całości 0.50 / 2.50 / 0.05 / 0.625. Tabela ma jedną stawkę
-- na model, a PricingService nie zna progów (KROK 4: bez zmiany kodu), więc wpisujemy
-- próg NISKI. Skutek: koszt żądań >100k tokenów raportowany 5x za nisko, cicho.
-- Udział takich żądań u Sonnet 5: 26 z 4571 (0,57%), okno 2026-07-27..2026-12-01
-- (divechat_message_usage, raport CHAT-T-197 KROK 1d). Ewaluacja liczy progi sama.
--
-- KOLEJNOŚĆ PRZY DEPLOYU: PO rsync kodu (enum zna nowe modele) i smoke /api/health.
-- Nie zmienia divechat_settings — model produkcyjny zostaje claude-sonnet-5.
--
-- Flagi supports_* zgodne z DiveChat\Enum\AIModel (panel czyta je z cennika, kod z enuma):
--   supports_temperature = false, supports_reasoning_effort = true, is_escalation = false.

-- Transakcję otwiera i zatwierdza sql.py (--write = COMMIT, bez flagi = ROLLBACK).
-- Celowo BEZ BEGIN/COMMIT w pliku: jawny COMMIT obszedłby strażnik --write.

UPDATE divechat_model_pricing
SET input_price_per_million = 2.00,
    output_price_per_million = 10.00,
    cache_read_price_per_million = 0.20,
    cache_creation_price_per_million = 2.50,
    updated_at = NOW()
WHERE model_id = 'claude-sonnet-5';

INSERT INTO divechat_model_pricing (
    model_id, provider, label,
    input_price_per_million, output_price_per_million,
    cache_read_price_per_million, cache_creation_price_per_million,
    currency, is_active, is_escalation, supports_temperature, supports_reasoning_effort
) VALUES
    ('claude-sonnet-5-5', 'claude', 'Claude Sonnet 5.5', 2.00, 10.00, 0.10, 2.50, 'USD', true, false, false, true),
    ('claude-haiku-5-5', 'claude', 'Claude Haiku 5.5', 0.10, 0.50, 0.01, 0.125, 'USD', true, false, false, true);


-- Weryfikacja po wykonaniu (oczekiwane 3 wiersze, sonnet-5 = 2/10/0.20/2.50):
-- SELECT model_id, input_price_per_million, output_price_per_million,
--        cache_read_price_per_million, cache_creation_price_per_million,
--        is_active, is_escalation, supports_temperature, supports_reasoning_effort
-- FROM divechat_model_pricing
-- WHERE model_id IN ('claude-sonnet-5', 'claude-sonnet-5-5', 'claude-haiku-5-5')
-- ORDER BY model_id;
