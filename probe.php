<?php
$path = $argv[1];
$agent = $argv[2];
$context = stream_context_create(['http' => [
    'follow_location' => 0,
    'ignore_errors' => true,
    'timeout' => 5,
    'user_agent' => $agent,
]]);
$stream = fopen('http://127.0.0.1:8080' . $path, 'rb', false, $context);
if (!$stream) {
    exit(1);
}
echo implode("\r\n", $http_response_header), "\r\n\r\n";
echo stream_get_contents($stream, 65536);
