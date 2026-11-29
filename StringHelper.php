<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Utilities;

/**
 * StringHelper — Chainable string manipulation utility.
 *
 * Usage:
 *   StringHelper::of('hello world')->titleCase()->truncate(5)->get(); // "Hello..."
 */
class StringHelper
{
    private string $value;

    public function __construct(string $value)
    {
        $this->value = $value;
    }

    /** Entry point for fluent chaining */
    public static function of(string $value): static
    {
        return new static($value);
    }

    public function titleCase(): static
    {
        $this->value = mb_convert_case($this->value, MB_CASE_TITLE, 'UTF-8');
        return $this;
    }

    public function camelCase(): static
    {
        $words = preg_split('/[\s_\-]+/', $this->value);
        $this->value = lcfirst(implode('', array_map('ucfirst', $words)));
        return $this;
    }

    public function snakeCase(): static
    {
        $this->value = strtolower(preg_replace('/[A-Z]/', '_$0', lcfirst($this->value)));
        $this->value = preg_replace('/[\s\-]+/', '_', $this->value);
        return $this;
    }

    public function slugify(string $separator = '-'): static
    {
        $this->value = mb_strtolower($this->value, 'UTF-8');
        $this->value = preg_replace('/[^\w\s-]/u', '', $this->value);
        $this->value = preg_replace('/[\s_-]+/', $separator, $this->value);
        $this->value = trim($this->value, $separator);
        return $this;
    }

    public function truncate(int $length, string $suffix = '...'): static
    {
        if (mb_strlen($this->value) > $length) {
            $this->value = mb_substr($this->value, 0, $length) . $suffix;
        }
        return $this;
    }

    public function mask(int $start = 0, ?int $length = null, string $char = '*'): static
    {
        $strLen = mb_strlen($this->value);
        $length ??= $strLen - $start;
        $masked = str_repeat($char, min($length, $strLen - $start));
        $this->value = mb_substr($this->value, 0, $start) . $masked . mb_substr($this->value, $start + $length);
        return $this;
    }

    public function wordCount(): int
    {
        return str_word_count($this->value);
    }

    public function contains(string $needle, bool $caseSensitive = true): bool
    {
        return $caseSensitive
            ? str_contains($this->value, $needle)
            : str_contains(mb_strtolower($this->value), mb_strtolower($needle));
    }

    public function reverse(): static
    {
        $this->value = strrev($this->value);
        return $this;
    }

    public function get(): string
    {
        return $this->value;
    }

    public function __toString(): string
    {
        return $this->value;
    }
}
