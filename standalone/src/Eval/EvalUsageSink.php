<?php

declare(strict_types=1);

namespace DiveChat\Eval;

use DiveChat\AI\ConversationCost;
use DiveChat\AI\CostBreakdown;
use DiveChat\AI\UsageSinkInterface;

/**
 * Kolektor zużycia ewaluacji (CHAT-T-197): ZERO zapisu do bazy.
 * Koszt liczy EvalPricing z progiem Haiku 5.5, nie PricingService.
 */
final class EvalUsageSink implements UsageSinkInterface
{
    /** @var list<array<string, mixed>> */
    public array $calls = [];

    public function __construct(private readonly EvalPricing $pricing) {}

    public function logMessage(
        int $conversationId,
        ?int $messageId,
        string $modelId,
        int $inputTokens,
        int $outputTokens,
        int $cacheReadTokens = 0,
        int $cacheCreationTokens = 0,
        ?int $latencyMs = null,
        ?array $toolCalls = null,
    ): CostBreakdown {
        $cost = $this->pricing->cost($modelId, $inputTokens, $outputTokens, $cacheReadTokens, $cacheCreationTokens);
        $this->calls[] = [
            'model' => $modelId,
            'input_tokens' => $inputTokens,
            'output_tokens' => $outputTokens,
            'cache_read_tokens' => $cacheReadTokens,
            'cache_creation_tokens' => $cacheCreationTokens,
            'prompt_tokens' => $inputTokens + $cacheReadTokens + $cacheCreationTokens,
            'over_100k' => $cost['over_threshold'],
            'latency_ms' => $latencyMs,
            'cost_usd' => $cost,
            'tool_calls' => $toolCalls,
        ];

        return new CostBreakdown($cost['input'], $cost['output'], $cost['cache_read'] + $cost['cache_write'], $cost['total']);
    }

    public function getConversationCost(int $conversationId): ConversationCost
    {
        $sum = fn(string $k): int => array_sum(array_column($this->calls, $k));

        return new ConversationCost(
            conversationId: $conversationId,
            totalCostUsd: array_sum(array_map(static fn(array $c): float => $c['cost_usd']['total'], $this->calls)),
            totalCostPln: 0.0,
            totalInputTokens: $sum('input_tokens'),
            totalOutputTokens: $sum('output_tokens'),
            totalCacheReadTokens: $sum('cache_read_tokens'),
            totalCacheCreationTokens: $sum('cache_creation_tokens'),
            messageCount: count($this->calls),
        );
    }
}
