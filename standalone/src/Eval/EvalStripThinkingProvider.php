<?php

declare(strict_types=1);

namespace DiveChat\Eval;

use DiveChat\AI\AIProviderInterface;
use DiveChat\AI\AIResponse;

/**
 * MUTANT KROK 3 (CHAT-T-197): odtwarza zachowanie sprzed poprawki — usuwa surowe bloki
 * odpowiedzi (`provider_content`) z wiadomości asystenta, więc ClaudeProvider składa je
 * z tekstu i tool_calls BEZ bloków thinking. Używany wyłącznie przez `--variant strip-thinking`.
 */
final class EvalStripThinkingProvider implements AIProviderInterface
{
    public function __construct(private readonly AIProviderInterface $inner) {}

    public function chat(array $messages, array $tools = [], array $options = []): AIResponse
    {
        foreach ($messages as &$m) {
            unset($m['provider_content']);
        }
        unset($m);

        return $this->inner->chat($messages, $tools, $options);
    }
}
