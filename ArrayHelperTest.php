<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Tests\Unit;

use PHPUnit\Framework\TestCase;
use PHPUnit\Framework\Attributes\{Test, CoversClass};
use YourVendor\PowerPack\Utilities\ArrayHelper;

#[CoversClass(ArrayHelper::class)]
final class ArrayHelperTest extends TestCase
{
    #[Test]
    public function it_filters_an_array(): void
    {
        $result = ArrayHelper::of([1, 2, 3, 4, 5])
            ->filter(fn($v) => $v > 3)
            ->get();

        $this->assertSame([4, 5], $result);
    }

    #[Test]
    public function it_maps_over_an_array(): void
    {
        $result = ArrayHelper::of([1, 2, 3])
            ->map(fn($v) => $v * 2)
            ->get();

        $this->assertSame([2, 4, 6], $result);
    }

    #[Test]
    public function it_chunks_an_array(): void
    {
        $result = ArrayHelper::of([1, 2, 3, 4])
            ->chunk(2)
            ->get();

        $this->assertSame([[1, 2], [3, 4]], $result);
    }

    #[Test]
    public function it_returns_unique_values(): void
    {
        $result = ArrayHelper::of([1, 2, 2, 3, 3, 3])
            ->unique()
            ->get();

        $this->assertSame([1, 2, 3], $result);
    }

    #[Test]
    public function it_flattens_a_nested_array(): void
    {
        $result = ArrayHelper::of([[1, 2], [3, [4, 5]]])
            ->flatten()
            ->get();

        $this->assertSame([1, 2, 3, 4, 5], $result);
    }

    #[Test]
    public function it_flattens_to_a_specific_depth(): void
    {
        $result = ArrayHelper::of([[1, [2, [3]]], [4]])
            ->flatten(1)
            ->get();

        $this->assertSame([1, [2, [3]], 4], $result);
    }

    #[Test]
    public function it_sorts_by_key(): void
    {
        $items = [
            ['name' => 'Charlie', 'age' => 30],
            ['name' => 'Alice', 'age' => 25],
            ['name' => 'Bob', 'age' => 35],
        ];

        $result = ArrayHelper::of($items)->sortBy('name')->get();
        $this->assertSame('Alice', $result[0]['name']);
        $this->assertSame('Bob', $result[1]['name']);
        $this->assertSame('Charlie', $result[2]['name']);
    }

    #[Test]
    public function it_groups_by_key(): void
    {
        $items = [
            ['role' => 'admin', 'name' => 'Alice'],
            ['role' => 'user', 'name' => 'Bob'],
            ['role' => 'admin', 'name' => 'Charlie'],
        ];

        $result = ArrayHelper::of($items)->groupBy('role')->get();

        $this->assertArrayHasKey('admin', $result);
        $this->assertCount(2, $result['admin']);
        $this->assertCount(1, $result['user']);
    }

    #[Test]
    public function it_accesses_nested_values_with_dot_notation(): void
    {
        $items = ['user' => ['address' => ['city' => 'Chennai']]];
        $value = ArrayHelper::of($items)->dot('user.address.city');

        $this->assertSame('Chennai', $value);
    }

    #[Test]
    public function it_returns_default_for_missing_dot_path(): void
    {
        $value = ArrayHelper::of([])->dot('user.name', 'N/A');
        $this->assertSame('N/A', $value);
    }

    #[Test]
    public function it_checks_if_empty(): void
    {
        $this->assertTrue(ArrayHelper::of([])->isEmpty());
        $this->assertFalse(ArrayHelper::of([1])->isEmpty());
    }

    #[Test]
    public function it_counts_items(): void
    {
        $this->assertSame(3, ArrayHelper::of([1, 2, 3])->count());
    }
}
