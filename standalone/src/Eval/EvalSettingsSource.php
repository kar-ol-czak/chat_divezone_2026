<?php

declare(strict_types=1);

namespace DiveChat\Eval;

use DiveChat\Chat\SettingsSourceInterface;

/**
 * Ustawienia panelu dla ewaluacji (CHAT-T-197): kopia divechat_settings zamrożona na
 * starcie biegu, z podmienionym WYŁĄCZNIE `model_primary`. Zmiana panelu w trakcie
 * biegu nie wpływa na wynik, a migawka trafia do nagłówka pliku wyników.
 */
final class EvalSettingsSource implements SettingsSourceInterface
{
    /**
     * @param array<string, mixed> $frozenPanelSettings
     * @param ?string $effortOverride tylko test KROK 3 (wymuszenie bloków thinking); bieg
     *   ewaluacyjny zostawia null = reasoning_effort z panelu
     */
    public function __construct(
        private readonly array $frozenPanelSettings,
        private readonly string $modelPrimary,
        private readonly ?string $effortOverride = null,
    ) {}

    public function getAll(): array
    {
        $settings = $this->frozenPanelSettings;
        unset($settings['primary_model']); // legacy klucz nie może przebić podmiany
        $settings['model_primary'] = $this->modelPrimary;
        if ($this->effortOverride !== null) {
            $settings['reasoning_effort'] = $this->effortOverride;
        }

        return $settings;
    }
}
