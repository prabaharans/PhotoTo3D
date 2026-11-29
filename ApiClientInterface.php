<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Contracts;

interface ApiClientInterface
{
    public function get(string $endpoint, array $params = []): array;
    public function post(string $endpoint, array $data = []): array;
    public function put(string $endpoint, array $data = []): array;
    public function delete(string $endpoint): array;
    public function withToken(string $token): static;
    public function withHeaders(array $headers): static;
}
