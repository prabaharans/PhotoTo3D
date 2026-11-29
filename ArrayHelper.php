<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Utilities;

/**
 * ArrayHelper — Fluent array manipulation utility.
 *
 * Usage:
 *   ArrayHelper::of([1,2,3,4])->filter(fn($v) => $v > 2)->chunk(2)->get();
 */
class ArrayHelper
{
    private array $items;

    public function __construct(array $items)
    {
        $this->items = $items;
    }

    public static function of(array $items): static
    {
        return new static($items);
    }

    public function filter(callable $callback): static
    {
        $this->items = array_values(array_filter($this->items, $callback));
        return $this;
    }

    public function map(callable $callback): static
    {
        $this->items = array_map($callback, $this->items);
        return $this;
    }

    public function chunk(int $size): static
    {
        $this->items = array_chunk($this->items, $size);
        return $this;
    }

    public function unique(): static
    {
        $this->items = array_values(array_unique($this->items));
        return $this;
    }

    public function flatten(int $depth = INF): static
    {
        $this->items = $this->flattenArray($this->items, $depth);
        return $this;
    }

    private function flattenArray(array $arr, float|int $depth): array
    {
        $result = [];
        foreach ($arr as $item) {
            if (is_array($item) && $depth > 0) {
                array_push($result, ...$this->flattenArray($item, $depth - 1));
            } else {
                $result[] = $item;
            }
        }
        return $result;
    }

    public function sortBy(string $key, string $direction = 'asc'): static
    {
        usort($this->items, function ($a, $b) use ($key, $direction) {
            $result = $a[$key] <=> $b[$key];
            return $direction === 'desc' ? -$result : $result;
        });
        return $this;
    }

    public function groupBy(string|callable $key): static
    {
        $grouped = [];
        foreach ($this->items as $item) {
            $groupKey = is_callable($key) ? $key($item) : $item[$key];
            $grouped[$groupKey][] = $item;
        }
        $this->items = $grouped;
        return $this;
    }

    /** Dot-notation access: get('user.address.city') */
    public function dot(string $key, mixed $default = null): mixed
    {
        $keys = explode('.', $key);
        $value = $this->items;
        foreach ($keys as $segment) {
            if (!is_array($value) || !array_key_exists($segment, $value)) {
                return $default;
            }
            $value = $value[$segment];
        }
        return $value;
    }

    public function count(): int
    {
        return count($this->items);
    }

    public function isEmpty(): bool
    {
        return empty($this->items);
    }

    public function get(): array
    {
        return $this->items;
    }
}
