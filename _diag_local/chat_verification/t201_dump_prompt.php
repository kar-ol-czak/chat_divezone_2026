<?php
// CHAT-T-201: zrzut instrukcji systemowej i definicji narzędzi z kodu bazowego (bez połączeń z bazą).
declare(strict_types=1);
$base = $argv[1];
$repo = $argv[2];
require $repo . '/standalone/vendor/autoload.php';
spl_autoload_register(function (string $c) use ($base) {
    if (str_starts_with($c, 'DiveChat\\')) {
        $f = $base . '/standalone/src/' . str_replace('\\', '/', substr($c, 9)) . '.php';
        if (is_file($f)) { require_once $f; }
    }
}, true, true);
$src = file_get_contents($base . '/standalone/config/tools.php');
preg_match_all('/new (\w+)\(/', $src, $m);
$out = ['static' => DiveChat\Chat\SystemPrompt::buildStatic(true), 'volatile' => DiveChat\Chat\SystemPrompt::buildVolatile(), 'tools' => []];
foreach ($m[1] as $cls) {
    $fq = 'DiveChat\\Tools\\' . $cls;
    if (!class_exists($fq)) { continue; }
    $r = new ReflectionClass($fq);
    if (!$r->implementsInterface('DiveChat\\Tools\\ToolInterface')) { continue; }
    if ($cls === 'CuratedRecommendations') {
        DiveChat\Config::load($repo . '/standalone');
        $o = new $fq(DiveChat\Database\PostgresConnection::getInstance(), $r->newInstanceWithoutConstructor() ? (new ReflectionClass('DiveChat\\Shop\\MysqlProductEnrichmentService'))->newInstanceWithoutConstructor() : null);
    } else {
        $o = $r->newInstanceWithoutConstructor();
    }
    $out['tools'][] = ['name' => $o->getName(), 'description' => $o->getDescription(), 'input_schema' => $o->getParametersSchema()];
}
echo json_encode($out, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT);
