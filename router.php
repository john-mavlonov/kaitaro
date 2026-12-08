<?php
$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
if ($path === '/admin/' || $path === '/admin/index.php') {
    require '/app/admin/index.php';
    return;
}
if ($path === '/gateway.php') {
    require '/app/gateway.php';
    return;
}
require '/app/index.php';
