<?php

declare(strict_types=1);

/**
 * CHAT-T-197 (ADR-142 nota 1), KROK 2 i część jednostkowa KROK 3.
 *
 * Bez sieci, bez .env, bez bazy. Sprawdza:
 *  A. ścieżka produkcyjna: ChatService woła magazyn/ujście w tej samej kolejności co przed
 *     zmianą (sekwencja wyprowadzona z ChatService::handle z commita e4fe6d2),
 *  B. ścieżka ewaluacyjna: zero połączeń z bazą (singletony PG i MySQL nietknięte),
 *  C. bloki thinking: druga iteracja pętli dostaje surowe bloki pierwszej odpowiedzi 1:1,
 *     ClaudeProvider odsyła je bez zmian, zapis historii ich nie zawiera,
 *  D. polityka narzędzi: fail-closed, atrapa zamiast narzędzia ze skutkiem zewnętrznym,
 *     klasyfikacja obejmuje każde narzędzie z src/Tools,
 *  E. koszt z progiem Haiku 5.5 i twardy budżet.
 *
 * Uruchomienie: php standalone/tests/Chat/ChatServiceEvalPathTest.php
 */

require_once __DIR__ . '/../bootstrap.php';

use DiveChat\AI\AIProviderFactory;
use DiveChat\AI\AIProviderFactoryInterface;
use DiveChat\AI\AIProviderInterface;
use DiveChat\AI\AIResponse;
use DiveChat\AI\ClaudeProvider;
use DiveChat\AI\ConversationCost;
use DiveChat\AI\CostBreakdown;
use DiveChat\AI\ToolCall;
use DiveChat\AI\UsageLogger;
use DiveChat\AI\UsageSinkInterface;
use DiveChat\Chat\ChatService;
use DiveChat\Chat\ConversationStore;
use DiveChat\Chat\ConversationStoreInterface;
use DiveChat\Chat\SettingsSourceInterface;
use DiveChat\Chat\SettingsStore;
use DiveChat\Database\MysqlConnection;
use DiveChat\Database\PostgresConnection;
use DiveChat\Eval\EvalBlockedTool;
use DiveChat\Eval\EvalBudget;
use DiveChat\Eval\EvalBudgetExceeded;
use DiveChat\Eval\EvalConversationStore;
use DiveChat\Eval\EvalDbFailureAlerter;
use DiveChat\Eval\EvalLoopCollector;
use DiveChat\Eval\EvalPricing;
use DiveChat\Eval\EvalSettingsSource;
use DiveChat\Eval\EvalStripThinkingProvider;
use DiveChat\Eval\EvalToolPolicy;
use DiveChat\Eval\EvalUsageSink;
use DiveChat\Tools\ToolInterface;
use DiveChat\Tools\ToolRegistry;
use DiveChat\Usage\DbFailureAlerterInterface;
use DiveChat\Usage\DbHealthAlert;

$passed = 0;
$failed = 0;

function check(string $name, bool $condition, string $detail = ''): void
{
    global $passed, $failed;
    if ($condition) {
        $passed++;
        echo "[OK] {$name}\n";
        return;
    }
    $failed++;
    echo "[FAIL] {$name}" . ($detail !== '' ? " — {$detail}" : '') . "\n";
}

// ---------------------------------------------------------------- dublery

/** Provider odgrywający scenariusz: iteracja 0 = tool_use z blokiem thinking, iteracja 1 = tekst. */
final class ScriptedProvider implements AIProviderInterface
{
    /** @var list<array> */
    public array $receivedMessages = [];

    /** @param list<AIResponse> $script */
    public function __construct(private array $script) {}

    public function chat(array $messages, array $tools = [], array $options = []): AIResponse
    {
        $this->receivedMessages[] = $messages;
        return array_shift($this->script) ?? throw new RuntimeException('scenariusz wyczerpany');
    }
}

final class FixedFactory implements AIProviderFactoryInterface
{
    public function __construct(private readonly AIProviderInterface $provider) {}

    public function createForModel(?string $modelId): AIProviderInterface
    {
        return $this->provider;
    }
}

/** Rejestrator wywołań zapisujących — wzorzec „produkcja zapisuje jak dotąd". */
final class CallLog
{
    /** @var list<string> */
    public array $calls = [];
    public ?array $savedHistory = null;
}

final class RecordingStore implements ConversationStoreInterface
{
    public function __construct(private readonly CallLog $log) {}

    public function startOrResume(string $sessionId, ?int $customerId, ?string $nudgeSid = null, ?array $chipPath = null): array
    {
        $this->log->calls[] = 'startOrResume';
        return ['id' => 77, 'history' => [], 'session_id' => $sessionId];
    }

    public function appendMessage(int $conversationId, string $role, string $content, ?array $toolCalls = null): int
    {
        $this->log->calls[] = "appendMessage:{$role}";
        return count($this->log->calls);
    }

    public function save(string $sessionId, array $messages, array $toolsUsed, string $modelUsed = '', array $responseTimes = [], array $searchDiagnostics = [], bool $knowledgeGap = false): void
    {
        $this->log->calls[] = 'save';
        $this->log->savedHistory = $messages;
    }
}

final class RecordingSink implements UsageSinkInterface
{
    public function __construct(private readonly CallLog $log) {}

    public function logMessage(int $conversationId, ?int $messageId, string $modelId, int $inputTokens, int $outputTokens, int $cacheReadTokens = 0, int $cacheCreationTokens = 0, ?int $latencyMs = null, ?array $toolCalls = null): CostBreakdown
    {
        $this->log->calls[] = 'logMessage';
        return new CostBreakdown(0.0, 0.0, 0.0, 0.0);
    }

    public function getConversationCost(int $conversationId): ConversationCost
    {
        $this->log->calls[] = 'getConversationCost';
        return new ConversationCost($conversationId, 0.0, 0.0, 0, 0, 0, 0, 0);
    }
}

final class NullAlerter implements DbFailureAlerterInterface
{
    public function maybeAlert(Throwable $e, string $toolName): void {}
}

final class StaticSettings implements SettingsSourceInterface
{
    public function getAll(): array
    {
        return ['model_primary' => 'claude-sonnet-5', 'reasoning_effort' => 'minimal', 'max_tokens' => 1536, 'emoji_enabled' => true];
    }
}

final class FakeReadTool implements ToolInterface
{
    public int $executions = 0;

    public function __construct(private readonly string $name = 'fake_read') {}

    public function getName(): string { return $this->name; }
    public function getDescription(): string { return 'opis ' . $this->name; }
    public function getParametersSchema(): array { return ['type' => 'object', 'properties' => []]; }

    public function execute(array $params): array
    {
        $this->executions++;
        return ['products' => [['id' => 1, 'name' => 'Maska', 'price' => 199.0]], 'search_debug' => ['x' => 1]];
    }
}

/** Surowe bloki jak z json_decode bez assoc: thinking (pusty, z podpisem) + text + tool_use z pustym input. */
function rawBlocks(): array
{
    return json_decode('[{"type":"thinking","thinking":"","signature":"SIG-abc=="},{"type":"text","text":"Szukam."},{"type":"tool_use","id":"tu_1","name":"fake_read","input":{}}]');
}

function scriptedProvider(): ScriptedProvider
{
    $usage = ['input_tokens' => 10, 'output_tokens' => 5, 'cache_read_tokens' => 0, 'cache_creation_tokens' => 0];
    return new ScriptedProvider([
        new AIResponse('Szukam.', [new ToolCall('tu_1', 'fake_read', [])], $usage, rawBlocks(), 'tool_use'),
        new AIResponse('Polecam maskę za 199 zł.', [], $usage, json_decode('[{"type":"text","text":"Polecam maskę za 199 zł."}]'), 'end_turn'),
    ]);
}

function registryWith(ToolInterface ...$tools): ToolRegistry
{
    $r = new ToolRegistry();
    foreach ($tools as $t) {
        $r->register($t);
    }
    return $r;
}

function singletonIsNull(string $class): bool
{
    $p = new ReflectionProperty($class, 'instance');
    return $p->getValue() === null;
}

// ---------------------------------------------------------------- A. ścieżka produkcyjna

$log = new CallLog();
$provider = scriptedProvider();
$service = new ChatService(
    new FixedFactory($provider),
    registryWith(new FakeReadTool()),
    new RecordingStore($log),
    new StaticSettings(),
    new RecordingSink($log),
    new NullAlerter(),
);
$result = $service->handle('sess-a', 'Jaka maska?', null);

// Sekwencja z ChatService::handle przed zmianą (e4fe6d2): startOrResume, append(user),
// [iteracja 0] append(assistant), logMessage, append(tool), [iteracja 1] append(assistant),
// logMessage, save, getConversationCost.
$expected = ['startOrResume', 'appendMessage:user', 'appendMessage:assistant', 'logMessage', 'appendMessage:tool', 'appendMessage:assistant', 'logMessage', 'save', 'getConversationCost'];
check('A1 produkcja: sekwencja zapisów bez zmian', $log->calls === $expected, json_encode($log->calls));
check('A2 produkcja: odpowiedź końcowa', $result['response'] === 'Polecam maskę za 199 zł.');

// Klasy produkcyjne realizują interfejsy, a 7. parametr (obserwator) jest opcjonalny z null.
check('A3 ConversationStore implements', is_subclass_of(ConversationStore::class, ConversationStoreInterface::class));
check('A4 UsageLogger implements', is_subclass_of(UsageLogger::class, UsageSinkInterface::class));
check('A5 DbHealthAlert implements', is_subclass_of(DbHealthAlert::class, DbFailureAlerterInterface::class));
check('A6 SettingsStore implements', is_subclass_of(SettingsStore::class, SettingsSourceInterface::class));
check('A7 AIProviderFactory implements', is_subclass_of(AIProviderFactory::class, AIProviderFactoryInterface::class));
$ctorParams = (new ReflectionMethod(ChatService::class, '__construct'))->getParameters();
check('A8 obserwator opcjonalny, domyślnie null', count($ctorParams) === 7 && $ctorParams[6]->isDefaultValueAvailable() && $ctorParams[6]->getDefaultValue() === null);
$index = (string) file_get_contents(dirname(__DIR__, 2) . '/public/index.php');
check('A9 public/index.php podaje te same klasy co dotąd', (bool) preg_match('/new ChatService\(\s*\$providerFactory,\s*\$toolRegistry,\s*new ConversationStore\(\),\s*new SettingsStore\(\),\s*\$usageLogger,\s*\$dbHealthAlert,\s*\);/s', $index));

// ---------------------------------------------------------------- C. bloki thinking

$second = $provider->receivedMessages[1] ?? [];
$assistantInLoop = null;
foreach ($second as $m) {
    if (($m['role'] ?? '') === 'assistant' && !empty($m['tool_calls'])) {
        $assistantInLoop = $m;
    }
}
check('C1 druga iteracja dostaje provider_content', $assistantInLoop !== null && isset($assistantInLoop['provider_content']));
check('C2 provider_content identyczny z odpowiedzią (JSON 1:1)', $assistantInLoop !== null && json_encode($assistantInLoop['provider_content']) === json_encode(rawBlocks()));

$fmt = new ReflectionMethod(ClaudeProvider::class, 'formatAssistantMessage');
$claude = (new ReflectionClass(ClaudeProvider::class))->newInstanceWithoutConstructor();
$formatted = $fmt->invoke($claude, $assistantInLoop);
check('C3 ClaudeProvider odsyła bloki 1:1, z thinking na początku', json_encode($formatted['content']) === json_encode(rawBlocks()) && $formatted['content'][0]->type === 'thinking');
check('C4 pusty input narzędzia zostaje obiektem {}', str_contains(json_encode($formatted['content']), '"input":{}'));
$legacy = $fmt->invoke($claude, ['role' => 'assistant', 'content' => 'x', 'tool_calls' => [new ToolCall('t', 'n', [])]]);
check('C5 historia bez provider_content: format jak dotąd (text + tool_use)', $legacy['content'][0]['type'] === 'text' && $legacy['content'][1]['type'] === 'tool_use');
check('C6 zapis historii bez provider_content', $log->savedHistory !== null && !str_contains(json_encode($log->savedHistory), 'provider_content') && !str_contains(json_encode($log->savedHistory), 'SIG-abc'));

$parse = new ReflectionMethod(ClaudeProvider::class, 'parseResponse');
$decode = new ReflectionMethod(ClaudeProvider::class, 'decodeContentBlocks');
$raw = '{"content":[{"type":"thinking","thinking":"","signature":"S1"},{"type":"tool_use","id":"a","name":"b","input":{}}],"stop_reason":"tool_use","usage":{"input_tokens":3,"output_tokens":4}}';
$parsed = $parse->invoke($claude, json_decode($raw, true), $decode->invoke(null, $raw));
check('C7 parseResponse niesie surowe bloki i stop_reason', count($parsed->providerContent) === 2 && $parsed->stopReason === 'tool_use' && json_encode($parsed->providerContent) === json_encode(json_decode($raw)->content));

// Mutant: dekorator usuwa provider_content → ClaudeProvider składa wiadomość bez thinking.
$capture = new ScriptedProvider([new AIResponse('ok', [], ['input_tokens' => 0, 'output_tokens' => 0])]);
(new EvalStripThinkingProvider($capture))->chat([$assistantInLoop]);
check('C8 mutant strip-thinking usuwa provider_content', !isset($capture->receivedMessages[0][0]['provider_content']));

// ---------------------------------------------------------------- B. ścieżka ewaluacyjna

$pricing = EvalPricing::fromConfig(dirname(__DIR__, 2) . '/config/eval_model_prices.php');
$evalStore = new EvalConversationStore('eval-1', [['role' => 'user', 'content' => 'Wcześniejsze pytanie'], ['role' => 'assistant', 'content' => 'Wcześniejsza odpowiedź']]);
$evalSink = new EvalUsageSink($pricing);
$alerter = new EvalDbFailureAlerter();
$collector = new EvalLoopCollector();
$tool = new FakeReadTool();
$evalProvider = scriptedProvider();
$evalService = new ChatService(
    new FixedFactory($evalProvider),
    registryWith($tool),
    $evalStore,
    new EvalSettingsSource(['model_primary' => 'claude-sonnet-5', 'reasoning_effort' => 'minimal', 'max_tokens' => 1536, 'primary_model' => 'gpt-4.1'], 'claude-sonnet-5-5'),
    $evalSink,
    $alerter,
    $collector,
);
$evalResult = $evalService->handle('eval-1', 'Jaka maska?', null);

check('B1 ewaluacja: singleton PostgresConnection nietknięty', singletonIsNull(PostgresConnection::class));
check('B2 ewaluacja: singleton MysqlConnection nietknięty', singletonIsNull(MysqlConnection::class));
check('B3 ewaluacja: historia archiwalna trafiła do modelu', str_contains(json_encode($evalProvider->receivedMessages[0], JSON_UNESCAPED_UNICODE), 'Wcześniejsza odpowiedź'));
check('B4 ewaluacja: model podmieniony w diagnostyce', $evalResult['diagnostics']['model_used'] === 'claude-sonnet-5-5');
check('B5 ewaluacja: kolektor ma 2 odpowiedzi i 1 narzędzie z pełnym wynikiem', count($collector->responses) === 2 && count($collector->tools) === 1 && isset($collector->tools[0]['result']['search_debug']));
check('B6 ewaluacja: kolektor widzi blok thinking', $collector->responses[0]['thinking_blocks'] === 1);
check('B7 ewaluacja: sink policzył koszt 2 wywołań', count($evalSink->calls) === 2 && $evalSink->calls[0]['cost_usd']['total'] > 0);
check('B8 ewaluacja: save przechwycony w pamięci', $evalStore->saved !== null && count($evalStore->appended) === 4);
check('B9 ewaluacja: koszt rozmowy z kolektora (nie null)', is_array($evalResult['conversation_cost']) && $evalResult['conversation_cost']['message_count'] === 2);

// ---------------------------------------------------------------- D. polityka narzędzi

$policy = EvalToolPolicy::fromConfig(dirname(__DIR__, 2) . '/config/eval_tool_policy.php');
$attempts = [];
$onBlocked = static function (string $name, array $params) use (&$attempts): void { $attempts[] = $name; };

$read = new FakeReadTool('search_products');
$resend = new FakeReadTool('resend_order_info');
$evalRegistry = $policy->buildRegistry(registryWith($read, $resend), $onBlocked);
check('D1 narzędzie read: ta sama instancja', $evalRegistry->get('search_products') === $read);
check('D2 resend_order_info: atrapa', $evalRegistry->get('resend_order_info') instanceof EvalBlockedTool);
$blockedResult = $evalRegistry->get('resend_order_info')->execute(['order_reference' => 'X', 'customer_email' => 'a@b.pl']);
check('D3 atrapa: jawny błąd, próba zalogowana, oryginał nietknięty', ($blockedResult['eval_blocked'] ?? false) === true && $attempts === ['resend_order_info'] && $resend->executions === 0);
check('D4 atrapa: ta sama definicja co produkcja', $evalRegistry->getToolDefinitions()[1] === registryWith($resend)->getToolDefinitions()[0]);
check('D5 brak naruszeń w rejestrze ewaluacyjnym', $policy->violations($evalRegistry) === []);

$thrown = false;
try {
    $policy->buildRegistry(registryWith(new FakeReadTool('nowe_narzedzie')), $onBlocked);
} catch (RuntimeException $e) {
    $thrown = str_contains($e->getMessage(), 'nowe_narzedzie');
}
check('D6 fail-closed: nieklasyfikowane narzędzie przerywa start', $thrown);
check('D7 no-tools: pusty rejestr', $policy->buildRegistry(registryWith($read), $onBlocked, true)->getToolDefinitions() === []);

// Każde narzędzie z src/Tools ma klasyfikację, a jedyne external_effect to resend_order_info.
$names = [];
foreach (glob(dirname(__DIR__, 2) . '/src/Tools/*.php') as $file) {
    $class = 'DiveChat\\Tools\\' . basename($file, '.php');
    if (!class_exists($class) || !is_subclass_of($class, ToolInterface::class)) {
        continue;
    }
    $names[] = (new ReflectionClass($class))->newInstanceWithoutConstructor()->getName();
}
$missing = array_values(array_filter($names, static fn(string $n): bool => $policy->classOf($n) === null));
check('D8 klasyfikacja obejmuje wszystkie ' . count($names) . ' narzędzia z src/Tools', $missing === [] && count($names) >= 14, implode(',', $missing));
$external = array_values(array_filter($names, static fn(string $n): bool => $policy->classOf($n) === EvalToolPolicy::EXTERNAL));
check('D9 external_effect = tylko resend_order_info', $external === ['resend_order_info'], implode(',', $external));
$toolsPhp = (string) file_get_contents(dirname(__DIR__, 2) . '/config/tools.php');
preg_match_all('/register\(new (\w+)\(/', $toolsPhp, $mm);
$registeredNames = array_map(static fn(string $c): string => (new ReflectionClass('DiveChat\\Tools\\' . $c))->newInstanceWithoutConstructor()->getName(), $mm[1]);
check('D10 każde narzędzie z config/tools.php sklasyfikowane (' . count($registeredNames) . ')', array_filter($registeredNames, static fn(string $n): bool => $policy->classOf($n) === null) === []);

// ---------------------------------------------------------------- E. koszt i budżet

$h = $pricing->cost('claude-haiku-5-5', 1000, 1000, 98000, 1000); // prompt 100 000 = próg włącznie
check('E1 Haiku 5.5: prompt 100 000 = stawka niska', $h['over_threshold'] === false && abs($h['total'] - (1000 * 0.10 + 1000 * 0.50 + 98000 * 0.01 + 1000 * 0.125) / 1e6) < 1e-12);
$h2 = $pricing->cost('claude-haiku-5-5', 1001, 1000, 98000, 1000); // 100 001
check('E2 Haiku 5.5: prompt 100 001 = całe żądanie po stawce wysokiej', $h2['over_threshold'] === true && abs($h2['total'] - (1001 * 0.50 + 1000 * 2.50 + 98000 * 0.05 + 1000 * 0.625) / 1e6) < 1e-12);
$s55 = $pricing->cost('claude-sonnet-5-5', 0, 0, 1_000_000, 0);
check('E3 Sonnet 5.5: odczyt cache 0,10 USD/MTok', abs($s55['total'] - 0.10) < 1e-12);
$unknown = false;
try {
    $pricing->cost('claude-opus-9', 1, 1, 0, 0);
} catch (RuntimeException) {
    $unknown = true;
}
check('E4 model bez stawek = wyjątek, nie zero', $unknown);

$budget = new EvalBudget(1.00);
$r1 = $budget->reserve(0.60);
$over = false;
try {
    $budget->reserve(0.50);
} catch (EvalBudgetExceeded) {
    $over = true;
}
check('E5 budżet: rezerwacja ponad limit blokuje żądanie', $over);
$budget->settle($r1, 0.10);
$r2 = $budget->reserve(0.50);
$budget->settle($r2, 0.0, true);
check('E6 budżet: rozliczenie rzeczywiste, próba nieudana liczona', abs($budget->spent() - 0.10) < 1e-12 && $budget->attempts() === 2 && $budget->failedAttempts() === 1);

// ---------------------------------------------------------------- F. kształt żądania nowych modeli

$build = new ReflectionMethod(ClaudeProvider::class, 'buildRequestBody');
foreach (['claude-sonnet-5-5', 'claude-haiku-5-5'] as $modelId) {
    $m = \DiveChat\Enum\AIModel::from($modelId);
    $body = $build->invoke($claude, $modelId, $m, 1536, [['role' => 'user', 'content' => 'x']], [['text' => 'P', 'cacheable' => true]], [], ['effort' => 'minimal', 'temperature' => 0.6, 'model_override' => $modelId]);
    check("F1 {$modelId}: thinking adaptive + display omitted", ($body['thinking'] ?? null) === ['type' => 'adaptive', 'display' => 'omitted']);
    check("F2 {$modelId}: minimal → effort low", ($body['output_config']['effort'] ?? null) === 'low');
    check("F3 {$modelId}: brak temperature/top_p/top_k i budget_tokens", !isset($body['temperature']) && !isset($body['top_p']) && !isset($body['top_k']) && !str_contains(json_encode($body), 'budget_tokens'));
    check("F4 {$modelId}: provider claude, tier primary", $m->provider() === 'claude' && $m->tier() === 'primary');
}

echo "\n==== WYNIK: {$passed} OK, {$failed} FAIL ====\n";
exit($failed === 0 ? 0 : 1);
