<?php

return [
    /*
    |--------------------------------------------------------------------------
    | API Configuration
    |--------------------------------------------------------------------------
    */
    'api' => [
        'base_uri' => env('POWERPACK_API_BASE_URI', 'https://api.example.com'),
        'token'    => env('POWERPACK_API_TOKEN', ''),
        'options'  => [
            'timeout'         => env('POWERPACK_API_TIMEOUT', 30),
            'connect_timeout' => 10,
        ],
    ],

    /*
    |--------------------------------------------------------------------------
    | Cache Configuration
    |--------------------------------------------------------------------------
    */
    'cache' => [
        'enabled' => env('POWERPACK_CACHE_ENABLED', true),
        'ttl'     => env('POWERPACK_CACHE_TTL', 3600),
        'prefix'  => 'powerpack_',
    ],

    /*
    |--------------------------------------------------------------------------
    | Logging
    |--------------------------------------------------------------------------
    */
    'logging' => [
        'enabled' => env('POWERPACK_LOGGING_ENABLED', false),
        'channel' => env('POWERPACK_LOG_CHANNEL', 'stack'),
    ],
];
