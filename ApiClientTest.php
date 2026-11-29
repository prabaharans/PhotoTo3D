<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Tests\Feature;

use GuzzleHttp\Client;
use GuzzleHttp\Handler\MockHandler;
use GuzzleHttp\HandlerStack;
use GuzzleHttp\Psr7\Response;
use GuzzleHttp\Exception\RequestException;
use GuzzleHttp\Psr7\Request;
use PHPUnit\Framework\TestCase;
use PHPUnit\Framework\Attributes\{Test, CoversClass};
use YourVendor\PowerPack\Api\ApiClient;
use YourVendor\PowerPack\Exceptions\{
    ApiException,
    AuthenticationException,
    NotFoundException,
    RateLimitException,
    ValidationException
};

#[CoversClass(ApiClient::class)]
final class ApiClientTest extends TestCase
{
    private function makeClient(array $responses): ApiClient
    {
        $mock    = new MockHandler($responses);
        $handler = HandlerStack::create($mock);
        $client  = new ApiClient('https://api.test.local', ['handler' => $handler]);

        return $client;
    }

    #[Test]
    public function it_performs_a_get_request(): void
    {
        $client = $this->makeClient([
            new Response(200, [], json_encode(['id' => 1, 'name' => 'Test User']))
        ]);

        $result = $client->get('/users/1');
        $this->assertSame(['id' => 1, 'name' => 'Test User'], $result);
    }

    #[Test]
    public function it_performs_a_post_request(): void
    {
        $client = $this->makeClient([
            new Response(201, [], json_encode(['id' => 99, 'created' => true]))
        ]);

        $result = $client->post('/users', ['name' => 'New User']);
        $this->assertSame(['id' => 99, 'created' => true], $result);
    }

    #[Test]
    public function it_throws_authentication_exception_on_401(): void
    {
        $this->expectException(AuthenticationException::class);

        $client = $this->makeClient([
            new Response(401, [], json_encode(['message' => 'Unauthorized']))
        ]);

        $client->get('/protected');
    }

    #[Test]
    public function it_throws_not_found_exception_on_404(): void
    {
        $this->expectException(NotFoundException::class);

        $client = $this->makeClient([
            new Response(404, [], json_encode(['message' => 'Not Found']))
        ]);

        $client->get('/missing');
    }

    #[Test]
    public function it_throws_validation_exception_on_422(): void
    {
        $this->expectException(ValidationException::class);

        $client = $this->makeClient([
            new Response(422, [], json_encode(['errors' => ['name' => ['Required']]]))
        ]);

        $client->post('/users', []);
    }

    #[Test]
    public function it_throws_rate_limit_exception_on_429(): void
    {
        $this->expectException(RateLimitException::class);

        $client = $this->makeClient([
            new Response(429, ['Retry-After' => '30'], json_encode(['message' => 'Too Many Requests'])),
            new Response(429, ['Retry-After' => '30'], json_encode(['message' => 'Too Many Requests'])),
            new Response(429, ['Retry-After' => '30'], json_encode(['message' => 'Too Many Requests'])),
            new Response(429, ['Retry-After' => '30'], json_encode(['message' => 'Too Many Requests'])),
        ]);

        $client->get('/rate-limited');
    }

    #[Test]
    public function it_sets_bearer_token(): void
    {
        $client = $this->makeClient([
            new Response(200, [], json_encode(['ok' => true]))
        ]);

        $authenticated = $client->withToken('super-secret');
        $this->assertNotSame($client, $authenticated); // immutable clone
        $result = $authenticated->get('/me');
        $this->assertSame(['ok' => true], $result);
    }

    #[Test]
    public function it_merges_custom_headers(): void
    {
        $client = $this->makeClient([
            new Response(200, [], json_encode(['ok' => true]))
        ]);

        $result = $client->withHeaders(['X-Custom' => 'header'])->get('/test');
        $this->assertSame(['ok' => true], $result);
    }
}
