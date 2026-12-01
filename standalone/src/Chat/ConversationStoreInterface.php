<?php

declare(strict_types=1);

namespace DiveChat\Chat;

/**
 * Magazyn rozmów widziany przez ChatService (CHAT-T-197, ADR-142 nota 1).
 *
 * Produkcja: ConversationStore (Railway PG, divechat_conversations + divechat_messages).
 * Ewaluacja modeli: implementacja bez zapisu (DiveChat\Eval\EvalConversationStore),
 * która podaje archiwalną historię i zbiera to, co produkcja by zapisała.
 * Sygnatury 1:1 z ConversationStore — kontrakt opisany tam.
 */
interface ConversationStoreInterface
{
    /**
     * @param ?list<array{node_key: string, label: string, level: int}> $chipPath
     * @return array{id: int, history: array, session_id: string}
     */
    public function startOrResume(string $sessionId, ?int $customerId, ?string $nudgeSid = null, ?array $chipPath = null): array;

    /**
     * @param array<int, array<string, mixed>>|null $toolCalls
     */
    public function appendMessage(int $conversationId, string $role, string $content, ?array $toolCalls = null): int;

    public function save(
        string $sessionId,
        array $messages,
        array $toolsUsed,
        string $modelUsed = '',
        array $responseTimes = [],
        array $searchDiagnostics = [],
        bool $knowledgeGap = false,
    ): void;
}
