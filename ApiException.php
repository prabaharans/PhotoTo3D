<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Exceptions;

use RuntimeException;

class ApiException extends RuntimeException
{
    public function __construct(
        string $message,
        private readonly int $statusCode = 0,
        private readonly array $responseBody = [],
        ?\Throwable $previous = null
    ) {
        parent::__construct($message, $statusCode, $previous);
    }

    public function getStatusCode(): int
    {
        return $this->statusCode;
    }

    public function getResponseBody(): array
    {
        return $this->responseBody;
    }
}

class AuthenticationException extends ApiException {}
class RateLimitException extends ApiException
{
    public function __construct(private readonly int $retryAfter = 60, ?\Throwable $previous = null)
    {
        parent::__construct(
            "Rate limit exceeded. Retry after {$retryAfter} seconds.",
            429,
            [],
            $previous
        );
    }

    public function getRetryAfter(): int
    {
        return $this->retryAfter;
    }
}
class NotFoundException extends ApiException {}
class ValidationException extends ApiException
{
    public function __construct(private readonly array $errors = [], ?\Throwable $previous = null)
    {
        parent::__construct('Validation failed.', 422, $errors, $previous);
    }

    public function getErrors(): array
    {
        return $this->errors;
    }
}
