<?php

declare(strict_types=1);

/**
 * CHAT-T-197 (ADR-142 nota 1): klasyfikacja narzędzi dla ewaluacji modeli.
 *
 * read            = tylko odczyt (SELECT na Railway PG / MySQL PS, embedding OpenAI bez zmiany stanu).
 *                   W rejestrze ewaluacyjnym zostaje ta sama instancja co w produkcji.
 * external_effect = skutek poza odczytem (mail, zapis, wywołanie API zmieniające stan).
 *                   W rejestrze ewaluacyjnym zastąpione atrapą zwracającą jawny błąd.
 *
 * FAIL-CLOSED: narzędzie z produkcyjnego config/tools.php, którego tu nie ma, przerywa
 * start ewaluacji (EvalToolPolicy::buildRegistry). Nowe narzędzie = najpierw wpis tutaj.
 * Uzasadnienie każdej pozycji (plik i metoda) w raporcie CHAT-T-197, KROK 1a.
 */
return [
    'search_products'               => ['class' => 'read', 'why' => 'ProductSearch: pgvector SELECT + embedding OpenAI + MysqlProductEnrichmentService SELECT; EditorialPicksService tylko getActiveBoosts'],
    'get_product_details'           => ['class' => 'read', 'why' => 'ProductDetails: MySQL SELECT przez enrichment'],
    'get_expert_knowledge'          => ['class' => 'read', 'why' => 'ExpertKnowledge: embedding OpenAI + SELECT encyclopedia_chunks'],
    'check_order_status'            => ['class' => 'read', 'why' => 'OrderStatus: trzy SELECT MySQL (zamówienie, historia statusu, przewoźnik)'],
    'resend_order_info'             => ['class' => 'external_effect', 'why' => 'ResendOrderInfo::execute: POST do modułu PS, który wysyła mail do klienta'],
    'get_shipping_info'             => ['class' => 'read', 'why' => 'ShippingInfo: SELECT Railway PG + SELECT MySQL'],
    'get_international_shipping'    => ['class' => 'read', 'why' => 'InternationalShipping: SELECT MySQL (strefy, przewoźnicy)'],
    'get_shop_links'                => ['class' => 'read', 'why' => 'GetShopLinks: SELECT Railway PG'],
    'get_shop_schedule'             => ['class' => 'read', 'why' => 'GetShopSchedule: ShopCalendar + DbOverrideProvider SELECT'],
    'get_curated_recommendations'   => ['class' => 'read', 'why' => 'CuratedRecommendations: SELECT Railway PG + enrichment'],
    'get_popular_products'          => ['class' => 'read', 'why' => 'PopularProducts: SELECT MySQL pr_orders + enrichment'],
    'recommend_wetsuit_size'        => ['class' => 'read', 'why' => 'SizeRecommender: SELECT MySQL divezone_attr_*'],
    'get_product_combinations'      => ['class' => 'read', 'why' => 'GetProductCombinations: SELECT MySQL (READ-ONLY w komentarzu rejestracji)'],
    'find_wetsuits_by_measurements' => ['class' => 'read', 'why' => 'FindWetsuitsByMeasurements: SELECT MySQL + enrichment'],
];
