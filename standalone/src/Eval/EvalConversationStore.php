<?php

declare(strict_types=1);

namespace DiveChat\Eval;

use DiveChat\Chat\ConversationStoreInterface;

/**
 * Magazyn rozmów ewaluacji (CHAT-T-197): ZERO zapisu do bazy.
 *
 * startOrResume podaje historię wskazaną przez skrypt (archiwalną albo z poprzedniej
 * tury tego samego modelu), appendMessage/save tylko zapamiętują, co produkcja by zapisała.
 */
final class EvalConversationStore implements ConversationStoreInterface
{
    /** @var list<array{role: string, content: string, tool_calls: ?array}> */
    public array $appended = [];

    /** @var ?array{messages: array, tools_used: array, model_used: string, response_times: array, search_diagnostics: array, knowledge_gap: bool} */
    public ?array $saved = null;

    /** @param list<array<string, mixed>> $history */
    public function __construct(
        private readonly string $sessionId,
        private readonly array $history,
    ) {}

    public function startOrResume(string $sessionId, ?int $customerId, ?string $nudgeSid = null, ?array $chipPath = null): array
    {
        return ['id' => 0, 'history' => $this->history, 'session_id' => $this->sessionId];
    }

    public function appendMessage(int $conversationId, string $role, string $content, ?array $toolCalls = null): int
    {
        $this->appended[] = ['role' => $role, 'content' => $content, 'tool_calls' => $toolCalls];
        return 0;
    }

    public function save(
        string $sessionId,
        array $messages,
        array $toolsUsed,
        string $modelUsed = '',
        array $responseTimes = [],
        array $searchDiagnostics = [],
        bool $knowledgeGap = false,
    ): void {
        $this->saved = [
            'messages' => $messages,
            'tools_used' => array_values($toolsUsed),
            'model_used' => $modelUsed,
            'response_times' => $responseTimes,
            'search_diagnostics' => $searchDiagnostics,
            'knowledge_gap' => $knowledgeGap,
        ];
    }
}
