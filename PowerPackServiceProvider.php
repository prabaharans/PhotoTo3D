<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Providers;

use Illuminate\Support\ServiceProvider;
use YourVendor\PowerPack\Api\ApiClient;
use YourVendor\PowerPack\Contracts\ApiClientInterface;
use YourVendor\PowerPack\PowerPack;

/**
 * PowerPackServiceProvider — Auto-discovered Laravel Service Provider.
 *
 * Registers: singleton bindings, config publishing, command registration,
 * view publishing, and migration publishing.
 */
class PowerPackServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        // Merge package config with app config
        $this->mergeConfigFrom(
            __DIR__ . '/../../config/powerpack.php',
            'powerpack'
        );

        // Bind the main PowerPack class as a singleton
        $this->app->singleton('powerpack', function ($app) {
            return new PowerPack($app['config']['powerpack']);
        });

        // Bind ApiClient via interface (swappable for testing)
        $this->app->bind(ApiClientInterface::class, function ($app) {
            $config = $app['config']['powerpack.api'];
            return (new ApiClient($config['base_uri'], $config['options'] ?? []))
                ->withToken($config['token'] ?? '');
        });
    }

    public function boot(): void
    {
        if ($this->app->runningInConsole()) {
            $this->registerCommands();
            $this->registerPublishing();
        }

        $this->registerRoutes();
        $this->registerViews();
        $this->registerTranslations();
    }

    private function registerCommands(): void
    {
        $this->commands([
            \YourVendor\PowerPack\Console\PowerPackCommand::class,
        ]);
    }

    private function registerPublishing(): void
    {
        // php artisan vendor:publish --tag=powerpack-config
        $this->publishes([
            __DIR__ . '/../../config/powerpack.php' => config_path('powerpack.php'),
        ], 'powerpack-config');

        // php artisan vendor:publish --tag=powerpack-migrations
        $this->publishes([
            __DIR__ . '/../../database/migrations' => database_path('migrations'),
        ], 'powerpack-migrations');

        // php artisan vendor:publish --tag=powerpack-views
        $this->publishes([
            __DIR__ . '/../../resources/views' => resource_path('views/vendor/powerpack'),
        ], 'powerpack-views');
    }

    private function registerRoutes(): void
    {
        // Optional: load package routes
        // $this->loadRoutesFrom(__DIR__ . '/../../routes/powerpack.php');
    }

    private function registerViews(): void
    {
        $this->loadViewsFrom(
            __DIR__ . '/../../resources/views',
            'powerpack'
        );
    }

    private function registerTranslations(): void
    {
        $this->loadTranslationsFrom(
            __DIR__ . '/../../resources/lang',
            'powerpack'
        );
    }

    /** Deferred providers can declare what they provide */
    public function provides(): array
    {
        return ['powerpack', ApiClientInterface::class];
    }
}
