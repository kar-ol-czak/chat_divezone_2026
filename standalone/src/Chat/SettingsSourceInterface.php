<?php

declare(strict_types=1);

namespace DiveChat\Chat;

/**
 * Źródło ustawień panelu czytane przez ChatService (CHAT-T-197).
 *
 * Produkcja: SettingsStore (divechat_settings). Ewaluacja modeli: zamrożona kopia
 * ustawień panelu z podmienionym `model_primary` (DiveChat\Eval\EvalSettingsSource).
 */
interface SettingsSourceInterface
{
    /**
     * @return array<string, mixed> key => zdekodowana wartość
     */
    public function getAll(): array;
}
