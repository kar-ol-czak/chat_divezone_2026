<?php

declare(strict_types=1);

namespace DiveChat\AI;

/**
 * Ujście zużycia tokenów widziane przez ChatService (CHAT-T-197, ADR-142 nota 1).
 *
 * Produkcja: UsageLogger (divechat_message_usage + agregat na divechat_conversations).
 * Ewaluacja modeli: kolektor w pamięci (DiveChat\Eval\EvalUsageSink), bez zapisu.
 */
interface UsageSinkInterface
{
    /**
     * @param array<int, array<string, mixed>>|null $toolCalls
     */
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
    ): CostBreakdown;

    public function getConversationCost(int $conversationId): ConversationCost;
}
