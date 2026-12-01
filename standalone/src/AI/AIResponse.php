<?php

declare(strict_types=1);

namespace DiveChat\AI;

/**
 * Ujednolicona odpowiedź z AI (niezależna od providera).
 *
 * Pole `usage` zawiera klucze:
 * - input_tokens (int)
 * - output_tokens (int)
 * - cache_read_tokens (int, default 0) – tylko Claude (cache_read_input_tokens)
 * - cache_creation_tokens (int, default 0) – tylko Claude (cache_creation_input_tokens)
 *
 * OpenAI zawsze zwraca 0 dla cache (ich auto-cache nie eksponuje tokenów per-call).
 */
final readonly class AIResponse
{
    /**
     * @param ToolCall[] $toolCalls
     * @param array{input_tokens: int, output_tokens: int, cache_read_tokens?: int, cache_creation_tokens?: int} $usage
     * @param list<mixed> $providerContent CHAT-T-197: surowe bloki odpowiedzi providera
     *   w kolejności z API (Claude: thinking z podpisem, text, tool_use). ChatService
     *   odsyła je 1:1 w kolejnej iteracji pętli narzędzi — Anthropic wymaga zwrotu
     *   bloków thinking bez zmian. Pusta lista = provider ich nie dostarcza (OpenAI).
     * @param ?string $stopReason CHAT-T-197: stop_reason z API (np. end_turn, tool_use,
     *   max_tokens, refusal) — do diagnostyki ewaluacji, produkcja go nie czyta.
     */
    public function __construct(
        public ?string $content,
        public array $toolCalls,
        public array $usage,
        public array $providerContent = [],
        public ?string $stopReason = null,
    ) {}

    public function hasToolCalls(): bool
    {
        return count($this->toolCalls) > 0;
    }
}
