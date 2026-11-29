<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Tests\Unit;

use PHPUnit\Framework\TestCase;
use PHPUnit\Framework\Attributes\{Test, CoversClass};
use YourVendor\PowerPack\Utilities\DateHelper;

#[CoversClass(DateHelper::class)]
final class DateHelperTest extends TestCase
{
    #[Test]
    public function it_creates_from_a_date_string(): void
    {
        $date = DateHelper::of('2024-06-15');
        $this->assertSame('2024-06-15', $date->format('Y-m-d'));
    }

    #[Test]
    public function it_adds_days_immutably(): void
    {
        $original = DateHelper::of('2024-01-01');
        $modified = $original->addDays(10);

        $this->assertSame('2024-01-01', $original->format('Y-m-d'));
        $this->assertSame('2024-01-11', $modified->format('Y-m-d'));
    }

    #[Test]
    public function it_subtracts_days(): void
    {
        $date = DateHelper::of('2024-01-15')->subDays(5);
        $this->assertSame('2024-01-10', $date->format('Y-m-d'));
    }

    #[Test]
    public function it_navigates_to_start_of_month(): void
    {
        $date = DateHelper::of('2024-06-18')->startOfMonth();
        $this->assertSame('2024-06-01', $date->format('Y-m-d'));
    }

    #[Test]
    public function it_navigates_to_end_of_month(): void
    {
        $date = DateHelper::of('2024-02-10')->endOfMonth();
        $this->assertSame('2024-02-29', $date->format('Y-m-d')); // leap year
    }

    #[Test]
    public function it_detects_weekends(): void
    {
        $saturday = DateHelper::of('2024-06-15'); // Saturday
        $monday   = DateHelper::of('2024-06-17'); // Monday

        $this->assertTrue($saturday->isWeekend());
        $this->assertFalse($monday->isWeekend());
    }

    #[Test]
    public function it_detects_past_dates(): void
    {
        $this->assertTrue(DateHelper::of('2000-01-01')->isPast());
        $this->assertFalse(DateHelper::of('2099-01-01')->isFuture() === false);
    }

    #[Test]
    public function it_calculates_diff_in_days(): void
    {
        $from = DateHelper::of('2024-01-01');
        $days = $from->diffInDays('2024-01-31');
        $this->assertSame(30, $days);
    }

    #[Test]
    public function it_formats_diff_for_humans(): void
    {
        $past = DateHelper::of('-3 days');
        $this->assertStringContainsString('days ago', $past->diffForHumans());

        $future = DateHelper::of('+2 months');
        $this->assertStringContainsString('in', $future->diffForHumans());
    }

    #[Test]
    public function it_converts_to_iso8601(): void
    {
        $date = DateHelper::of('2024-01-15 12:00:00');
        $this->assertStringContainsString('2024-01-15', $date->toIso8601());
    }

    #[Test]
    public function it_casts_to_string(): void
    {
        $date = DateHelper::of('2024-06-01 09:30:00');
        $this->assertSame('2024-06-01 09:30:00', (string) $date);
    }

    #[Test]
    public function it_changes_timezone(): void
    {
        $utc = DateHelper::of('2024-01-01 00:00:00', 'UTC');
        $ist = $utc->inTimezone('Asia/Kolkata');

        $this->assertSame('2024-01-01 05:30:00', $ist->format('Y-m-d H:i:s'));
    }
}
