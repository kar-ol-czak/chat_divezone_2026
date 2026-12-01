<?php

declare(strict_types=1);

namespace DiveChat\AI;

/**
 * Fabryka providerów widziana przez ChatService (CHAT-T-197).
 *
 * Produkcja: AIProviderFactory. Ewaluacja modeli: fabryka z klientem HTTP
 * liczącym próby i rezerwującym budżet przed każdym żądaniem.
 */
interface AIProviderFactoryInterface
{
    public function createForModel(?string $modelId): AIProviderInterface;
}
