<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Api;

use GuzzleHttp\Client;
use GuzzleHttp\Exception\ClientException;
use GuzzleHttp\Exception\ServerException;
use GuzzleHttp\HandlerStack;
use GuzzleHttp\Middleware;
use GuzzleHttp\Psr7\Request;
use GuzzleHttp\Psr7\Response;
use YourVendor\PowerPack\Contracts\ApiClientInterface;
use YourVendor\PowerPack\Exceptions\{
    ApiException,
    AuthenticationException,
    NotFoundException,
    RateLimitException,
    ValidationException
};

/**
 * ApiClient — Production-ready HTTP API wrapper.
 *
 * Features: retry logic, rate-limit handling, Bearer auth,
 * custom headers, response parsing, and error mapping.
 *
 * Usage:
 *   $client = new ApiClient('https://api.example.com', ['timeout' => 10]);
 *   $client->withToken('secret')->get('/users', ['page' => 1]);
 */
class ApiClient implements ApiClientInterface
{
    private Client $http;
    private array $defaultHeaders = [
        'Accept'       => 'application/json',
        'Content-Type' => 'application/json',
    ];
    private int $maxRetries = 3;
    private int $retryDelay = 500; // milliseconds

    public function __construct(
        private readonly string $baseUri,
        private readonly array $options = []
    ) {
        $this->http = $this->buildClient();
    }

    private function buildClient(): Client
    {
        $stack = HandlerStack::create();
        $stack->push($this->retryMiddleware());

        return new Client(array_merge([
            'base_uri' => $this->baseUri,
            'handler'  => $stack,
            'timeout'  => $this->options['timeout'] ?? 30,
            'connect_timeout' => $this->options['connect_timeout'] ?? 10,
        ], $this->options));
    }

    private function retryMiddleware(): callable
    {
        return Middleware::retry(
            function (int $retries, Request $request, ?Response $response): bool {
                if ($retries >= $this->maxRetries) return false;
                if ($response && in_array($response->getStatusCode(), [429, 500, 502, 503, 504])) return true;
                return false;
            },
            fn (int $retries): int => $this->retryDelay * (2 ** $retries)
        );
    }

    public function withToken(string $token): static
    {
        $clone = clone $this;
        $clone->defaultHeaders['Authorization'] = "Bearer {$token}";
        return $clone;
    }

    public function withHeaders(array $headers): static
    {
        $clone = clone $this;
        $clone->defaultHeaders = array_merge($clone->defaultHeaders, $headers);
        return $clone;
    }

    public function withRetries(int $max, int $delayMs = 500): static
    {
        $clone = clone $this;
        $clone->maxRetries = $max;
        $clone->retryDelay = $delayMs;
        return $clone;
    }

    public function get(string $endpoint, array $params = []): array
    {
        return $this->request('GET', $endpoint, ['query' => $params]);
    }

    public function post(string $endpoint, array $data = []): array
    {
        return $this->request('POST', $endpoint, ['json' => $data]);
    }

    public function put(string $endpoint, array $data = []): array
    {
        return $this->request('PUT', $endpoint, ['json' => $data]);
    }

    public function patch(string $endpoint, array $data = []): array
    {
        return $this->request('PATCH', $endpoint, ['json' => $data]);
    }

    public function delete(string $endpoint): array
    {
        return $this->request('DELETE', $endpoint);
    }

    private function request(string $method, string $endpoint, array $options = []): array
    {
        try {
            $response = $this->http->request($method, $endpoint, array_merge(
                ['headers' => $this->defaultHeaders],
                $options
            ));

            $body = (string) $response->getBody();
            return json_decode($body, true, 512, JSON_THROW_ON_ERROR) ?? [];
        } catch (ClientException $e) {
            $this->handleClientException($e);
        } catch (ServerException $e) {
            throw new ApiException(
                "Server error: " . $e->getMessage(),
                $e->getResponse()->getStatusCode(),
                [],
                $e
            );
        }
    }

    private function handleClientException(ClientException $e): never
    {
        $statusCode = $e->getResponse()->getStatusCode();
        $body = json_decode((string) $e->getResponse()->getBody(), true) ?? [];

        match ($statusCode) {
            401 => throw new AuthenticationException('Unauthorized: Invalid or missing token.', 401, $body, $e),
            404 => throw new NotFoundException('Resource not found.', 404, $body, $e),
            422 => throw new ValidationException($body['errors'] ?? $body, $e),
            429 => throw new RateLimitException(
                (int) ($e->getResponse()->getHeaderLine('Retry-After') ?: 60), $e
            ),
            default => throw new ApiException($body['message'] ?? $e->getMessage(), $statusCode, $body, $e),
        };
    }
}
