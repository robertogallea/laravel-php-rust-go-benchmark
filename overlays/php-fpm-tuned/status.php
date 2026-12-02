<?php
// Reports what the running FPM workers actually use. Served only to 127.0.0.1 (see default.conf.template).
header('Content-Type: application/json');
$opcache = function_exists('opcache_get_status') ? opcache_get_status(false) : false;
$loader = require '/app/vendor/autoload.php';
$views = glob('/app/storage/framework/views/*.php') ?: [];
echo json_encode([
    'php' => PHP_VERSION,
    'sapi' => PHP_SAPI,
    'opcache_enabled' => $opcache['opcache_enabled'] ?? false,
    'validate_timestamps' => (bool) ini_get('opcache.validate_timestamps'),
    'cached_scripts' => $opcache['opcache_statistics']['num_cached_scripts'] ?? 0,
    'jit_enabled' => $opcache['jit']['enabled'] ?? false,
    'jit_on' => $opcache['jit']['on'] ?? false,
    'jit_buffer_size' => $opcache['jit']['buffer_size'] ?? 0,
    'jit_setting' => ini_get('opcache.jit'),
    'zend_assertions' => ini_get('zend.assertions'),
    'classmap_authoritative' => $loader ? $loader->isClassMapAuthoritative() : null,
    'cache_files' => [
        'config' => file_exists('/app/bootstrap/cache/config.php'),
        'routes' => count(glob('/app/bootstrap/cache/routes-*.php') ?: []) > 0,
        'events' => file_exists('/app/bootstrap/cache/events.php'),
        'views' => count($views),
    ],
    'session_driver' => getenv('SESSION_DRIVER'),
    'cache_store' => getenv('CACHE_STORE'),
]);
