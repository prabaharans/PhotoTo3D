<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Tests\Unit;

use PHPUnit\Framework\TestCase;
use PHPUnit\Framework\Attributes\{Test, DataProvider, CoversClass};
use YourVendor\PowerPack\Utilities\StringHelper;

#[CoversClass(StringHelper::class)]
final class StringHelperTest extends TestCase
{
    #[Test]
    public function it_can_be_instantiated_via_static_factory(): void
    {
        $helper = StringHelper::of('hello');
        $this->assertInstanceOf(StringHelper::class, $helper);
    }

    #[Test]
    public function it_converts_to_title_case(): void
    {
        $result = StringHelper::of('hello world')->titleCase()->get();
        $this->assertSame('Hello World', $result);
    }

    #[Test]
    public function it_converts_to_camel_case(): void
    {
        $result = StringHelper::of('hello world foo')->camelCase()->get();
        $this->assertSame('helloWorldFoo', $result);
    }

    #[Test]
    public function it_converts_to_snake_case(): void
    {
        $result = StringHelper::of('helloWorld')->snakeCase()->get();
        $this->assertSame('hello_world', $result);
    }

    #[Test]
    public function it_slugifies_a_string(): void
    {
        $result = StringHelper::of('Hello World & PHP!')->slugify()->get();
        $this->assertSame('hello-world-php', $result);
    }

    #[Test]
    #[DataProvider('truncateProvider')]
    public function it_truncates_correctly(string $input, int $length, string $expected): void
    {
        $result = StringHelper::of($input)->truncate($length)->get();
        $this->assertSame($expected, $result);
    }

    public static function truncateProvider(): array
    {
        return [
            'short string unchanged'  => ['Hi', 10, 'Hi'],
            'exact length unchanged'  => ['Hello', 5, 'Hello'],
            'over limit gets suffix'  => ['Hello World', 5, 'Hello...'],
        ];
    }

    #[Test]
    public function it_masks_characters(): void
    {
        $result = StringHelper::of('4111111111111111')->mask(4, 8)->get();
        $this->assertSame('4111********1111', $result);
    }

    #[Test]
    public function it_reverses_a_string(): void
    {
        $result = StringHelper::of('hello')->reverse()->get();
        $this->assertSame('olleh', $result);
    }

    #[Test]
    public function it_checks_contains_case_sensitive(): void
    {
        $helper = StringHelper::of('Hello World');
        $this->assertTrue($helper->contains('World'));
        $this->assertFalse($helper->contains('world'));
    }

    #[Test]
    public function it_checks_contains_case_insensitive(): void
    {
        $this->assertTrue(StringHelper::of('Hello World')->contains('world', false));
    }

    #[Test]
    public function it_counts_words(): void
    {
        $count = StringHelper::of('Hello beautiful world')->wordCount();
        $this->assertSame(3, $count);
    }

    #[Test]
    public function it_supports_method_chaining(): void
    {
        $result = StringHelper::of('  hello world  ')
            ->titleCase()
            ->truncate(100)
            ->get();

        $this->assertSame('  Hello World  ', $result);
    }

    #[Test]
    public function it_casts_to_string_via_magic_method(): void
    {
        $helper = StringHelper::of('hello');
        $this->assertSame('hello', (string) $helper);
    }
}
