<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Api;

use JsonSerializable;

/**
 * ApiResponse — Typed, immutable value object wrapping any API response.
 *
 * Usage:
 *   $response = ApiResponse::from(['data' => [...], 'meta' => ['total' => 100]]);
 *   $response->data();           // array
 *   $response->meta('total');    // 100
 *   $response->get('data.0.id'); // dot-notation access
 *   $response->toJson();         // JSON string
 */
final class ApiResponse implements JsonSerializable
{
    private function __construct(
        private readonly array  $payload,
        private readonly int    $statusCode = 200,
        private readonly array  $headers = [],
    ) {}

    public static function from(array $payload, int $statusCode = 200, array $headers = []): self
    {
        return new self($payload, $statusCode, $headers);
    }

    /** Top-level `data` key, or the full payload if absent */
    public function data(): array
    {
        return $this->payload['data'] ?? $this->payload;
    }

    /** Access any top-level key */
    public function get(string $key, mixed $default = null): mixed
    {
        return $this->dotGet($this->payload, $key, $default);
    }

    /** Access a key inside `meta` */
    public function meta(string $key, mixed $default = null): mixed
    {
        return $this->payload['meta'][$key] ?? $default;
    }

    /** Access pagination helpers */
    public function currentPage(): int
    {
        return (int) ($this->payload['meta']['current_page']
            ?? $this->payload['current_page']
            ?? 1);
    }

    public function lastPage(): int
    {
        return (int) ($this->payload['meta']['last_page']
            ?? $this->payload['last_page']
            ?? 1);
    }

    public function total(): int
    {
        return (int) ($this->payload['meta']['total']
            ?? $this->payload['total']
            ?? count($this->data()));
    }

    public function hasMore(): bool
    {
        return $this->currentPage() < $this->lastPage();
    }

    public function statusCode(): int
    {
        return $this->statusCode;
    }

    public function header(string $name): ?string
    {
        return $this->headers[$name] ?? null;
    }

    public function isSuccess(): bool
    {
        return $this->statusCode >= 200 && $this->statusCode < 300;
    }

    public function toArray(): array
    {
        return $this->payload;
    }

    public function toJson(int $flags = JSON_PRETTY_PRINT): string
    {
        return json_encode($this->payload, $flags | JSON_THROW_ON_ERROR);
    }

    public function jsonSerialize(): array
    {
        return $this->payload;
    }

    private function dotGet(array $data, string $key, mixed $default): mixed
    {
        foreach (explode('.', $key) as $segment) {
            if (!is_array($data) || !array_key_exists($segment, $data)) {
                return $default;
            }
            $data = $data[$segment];
        }
        return $data;
    }
}
