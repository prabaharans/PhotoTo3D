<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Utilities;

use DateTimeImmutable;
use DateTimeZone;
use DateInterval;
use InvalidArgumentException;

/**
 * DateHelper — Chainable, immutable date manipulation utility.
 *
 * Usage:
 *   DateHelper::of('2024-01-15')
 *       ->addDays(10)
 *       ->startOfMonth()
 *       ->format('d M Y'); // "01 Jan 2024"
 */
final class DateHelper
{
    private DateTimeImmutable $date;

    private function __construct(DateTimeImmutable $date)
    {
        $this->date = $date;
    }

    public static function of(string|DateTimeImmutable $value = 'now', string $timezone = 'UTC'): static
    {
        $tz = new DateTimeZone($timezone);

        $date = $value instanceof DateTimeImmutable
            ? $value->setTimezone($tz)
            : new DateTimeImmutable($value, $tz);

        return new static($date);
    }

    public static function now(string $timezone = 'UTC'): static
    {
        return static::of('now', $timezone);
    }

    public static function fromTimestamp(int $timestamp, string $timezone = 'UTC'): static
    {
        return static::of('@' . $timestamp)->inTimezone($timezone);
    }

    // ── Mutations (each returns a new immutable instance) ──────────────────

    public function addDays(int $days): static
    {
        return new static($this->date->modify("+{$days} days"));
    }

    public function subDays(int $days): static
    {
        return new static($this->date->modify("-{$days} days"));
    }

    public function addMonths(int $months): static
    {
        return new static($this->date->modify("+{$months} months"));
    }

    public function subMonths(int $months): static
    {
        return new static($this->date->modify("-{$months} months"));
    }

    public function addYears(int $years): static
    {
        return new static($this->date->modify("+{$years} years"));
    }

    public function startOfDay(): static
    {
        return new static($this->date->setTime(0, 0, 0));
    }

    public function endOfDay(): static
    {
        return new static($this->date->setTime(23, 59, 59));
    }

    public function startOfMonth(): static
    {
        return new static($this->date->modify('first day of this month')->setTime(0, 0, 0));
    }

    public function endOfMonth(): static
    {
        return new static($this->date->modify('last day of this month')->setTime(23, 59, 59));
    }

    public function startOfYear(): static
    {
        return new static($this->date->modify('first day of January')->setTime(0, 0, 0));
    }

    public function inTimezone(string $timezone): static
    {
        return new static($this->date->setTimezone(new DateTimeZone($timezone)));
    }

    // ── Comparison ─────────────────────────────────────────────────────────

    public function isBefore(DateHelper|string $other): bool
    {
        $otherDate = $other instanceof static ? $other->get() : new DateTimeImmutable($other);
        return $this->date < $otherDate;
    }

    public function isAfter(DateHelper|string $other): bool
    {
        $otherDate = $other instanceof static ? $other->get() : new DateTimeImmutable($other);
        return $this->date > $otherDate;
    }

    public function isSameDay(DateHelper|string $other): bool
    {
        $otherDate = $other instanceof static ? $other->get() : new DateTimeImmutable($other);
        return $this->date->format('Y-m-d') === $otherDate->format('Y-m-d');
    }

    public function isPast(): bool
    {
        return $this->date < new DateTimeImmutable('now', $this->date->getTimezone());
    }

    public function isFuture(): bool
    {
        return $this->date > new DateTimeImmutable('now', $this->date->getTimezone());
    }

    public function isWeekend(): bool
    {
        return in_array((int) $this->date->format('N'), [6, 7]);
    }

    // ── Difference ─────────────────────────────────────────────────────────

    public function diffInDays(DateHelper|string $other): int
    {
        $otherDate = $other instanceof static ? $other->get() : new DateTimeImmutable($other);
        return (int) $this->date->diff($otherDate)->days;
    }

    public function diffInMonths(DateHelper|string $other): int
    {
        $otherDate = $other instanceof static ? $other->get() : new DateTimeImmutable($other);
        $diff = $this->date->diff($otherDate);
        return ($diff->y * 12) + $diff->m;
    }

    /** Human-readable relative time: "3 days ago", "in 2 months" */
    public function diffForHumans(): string
    {
        $now  = new DateTimeImmutable('now', $this->date->getTimezone());
        $diff = $now->diff($this->date);
        $past = $this->date < $now;

        $units = [
            'year'   => $diff->y,
            'month'  => $diff->m,
            'day'    => $diff->d,
            'hour'   => $diff->h,
            'minute' => $diff->i,
            'second' => $diff->s,
        ];

        foreach ($units as $unit => $value) {
            if ($value > 0) {
                $label = $value === 1 ? $unit : $unit . 's';
                return $past ? "{$value} {$label} ago" : "in {$value} {$label}";
            }
        }

        return 'just now';
    }

    // ── Output ─────────────────────────────────────────────────────────────

    public function format(string $format = 'Y-m-d H:i:s'): string
    {
        return $this->date->format($format);
    }

    public function toIso8601(): string
    {
        return $this->date->format(DateTimeImmutable::ATOM);
    }

    public function timestamp(): int
    {
        return $this->date->getTimestamp();
    }

    public function get(): DateTimeImmutable
    {
        return $this->date;
    }

    public function __toString(): string
    {
        return $this->format();
    }
}
