<?php

declare(strict_types=1);

/**
 * CHAT-T-197 (ADR-142): stawki Anthropic dla ewaluacji modeli, USD za milion tokenów.
 *
 * Źródło: https://platform.claude.com/docs/en/about-claude/pricing (tabela „Model pricing"),
 * odczyt 2026-12-01. Kolumna cache_write = zapis cache 5-minutowego (ClaudeProvider używa
 * `cache_control: ephemeral` bez ttl, czyli 5 min).
 *
 * Haiku 5.5 ma DWA progi: żądanie, którego prompt (input + odczyt cache + zapis cache)
 * przekracza 100 000 tokenów, płaci w CAŁOŚCI wyższe stawki (sekcja „Long context pricing").
 * PricingService produkcji progów nie zna — dlatego ewaluacja liczy koszt sama.
 *
 * Plik czyta wyłącznie DiveChat\Eval\EvalPricing. Produkcja liczy koszt z divechat_model_pricing.
 */
return [
    'claude-sonnet-5' => [
        'tiers' => [
            ['max_prompt_tokens' => null, 'input' => 2.00, 'output' => 10.00, 'cache_read' => 0.20, 'cache_write' => 2.50],
        ],
    ],
    'claude-sonnet-5-5' => [
        'tiers' => [
            ['max_prompt_tokens' => null, 'input' => 2.00, 'output' => 10.00, 'cache_read' => 0.10, 'cache_write' => 2.50],
        ],
    ],
    'claude-haiku-5-5' => [
        'tiers' => [
            ['max_prompt_tokens' => 100000, 'input' => 0.10, 'output' => 0.50, 'cache_read' => 0.01, 'cache_write' => 0.125],
            ['max_prompt_tokens' => null, 'input' => 0.50, 'output' => 2.50, 'cache_read' => 0.05, 'cache_write' => 0.625],
        ],
    ],
];
