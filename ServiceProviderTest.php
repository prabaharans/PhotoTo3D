<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Tests\Integration;

use YourVendor\PowerPack\Tests\TestCase;
use YourVendor\PowerPack\PowerPack;
use YourVendor\PowerPack\Facades\PowerPack as PowerPackFacade;
use YourVendor\PowerPack\Contracts\ApiClientInterface;
use YourVendor\PowerPack\Utilities\StringHelper;
use YourVendor\PowerPack\Utilities\ArrayHelper;
use PHPUnit\Framework\Attributes\Test;

final class ServiceProviderTest extends TestCase
{
    #[Test]
    public function it_binds_powerpack_into_the_container(): void
    {
        $instance = $this->app->make('powerpack');
        $this->assertInstanceOf(PowerPack::class, $instance);
    }

    #[Test]
    public function it_resolves_api_client_interface(): void
    {
        $client = $this->app->make(ApiClientInterface::class);
        $this->assertInstanceOf(ApiClientInterface::class, $client);
    }

    #[Test]
    public function it_resolves_as_singleton(): void
    {
        $a = $this->app->make('powerpack');
        $b = $this->app->make('powerpack');
        $this->assertSame($a, $b);
    }

    #[Test]
    public function the_facade_returns_a_string_helper(): void
    {
        $result = PowerPackFacade::string('hello world')->titleCase()->get();
        $this->assertSame('Hello World', $result);
    }

    #[Test]
    public function the_facade_returns_an_array_helper(): void
    {
        $result = PowerPackFacade::array([3, 1, 2])->sortBy(0)->get();
        $this->assertIsArray($result);
    }

    #[Test]
    public function it_publishes_config_to_the_correct_path(): void
    {
        $this->artisan('vendor:publish', [
            '--tag'   => 'powerpack-config',
            '--force' => true,
        ])->assertSuccessful();

        $this->assertFileExists(config_path('powerpack.php'));
    }

    #[Test]
    public function it_reads_config_values_correctly(): void
    {
        $this->assertSame('https://api.test.local', config('powerpack.api.base_uri'));
        $this->assertSame('test-token-12345', config('powerpack.api.token'));
    }

    #[Test]
    public function the_powerpack_artisan_command_is_registered(): void
    {
        $this->artisan('powerpack:run', [
            'input'    => 'hello world',
            '--format' => 'slug',
        ])->assertSuccessful();
    }
}
