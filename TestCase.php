<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Tests;

use Orchestra\Testbench\TestCase as OrchestraTestCase;
use YourVendor\PowerPack\Providers\PowerPackServiceProvider;
use YourVendor\PowerPack\Facades\PowerPack;

/**
 * Base test case for all Laravel-integrated tests.
 * Boots the package service provider and registers the facade.
 */
abstract class TestCase extends OrchestraTestCase
{
    protected function setUp(): void
    {
        parent::setUp();
    }

    protected function getPackageProviders($app): array
    {
        return [
            PowerPackServiceProvider::class,
        ];
    }

    protected function getPackageAliases($app): array
    {
        return [
            'PowerPack' => PowerPack::class,
        ];
    }

    protected function defineEnvironment($app): void
    {
        $app['config']->set('powerpack.api.base_uri', 'https://api.test.local');
        $app['config']->set('powerpack.api.token', 'test-token-12345');
        $app['config']->set('powerpack.cache.enabled', false);
    }
}
