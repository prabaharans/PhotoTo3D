# ⚡ PowerPack

[![CI](https://github.com/yourvendor/powerpack/actions/workflows/ci.yml/badge.svg)](https://github.com/yourvendor/powerpack/actions)
[![Latest Version](https://img.shields.io/packagist/v/yourvendor/powerpack.svg)](https://packagist.org/packages/yourvendor/powerpack)
[![Total Downloads](https://img.shields.io/packagist/dt/yourvendor/powerpack.svg)](https://packagist.org/packages/yourvendor/powerpack)
[![PHP Version](https://img.shields.io/packagist/php-v/yourvendor/powerpack.svg)](https://packagist.org/packages/yourvendor/powerpack)
[![License](https://img.shields.io/packagist/l/yourvendor/powerpack.svg)](LICENSE)
[![codecov](https://codecov.io/gh/yourvendor/powerpack/branch/main/graph/badge.svg)](https://codecov.io/gh/yourvendor/powerpack)

A production-ready PHP Composer package providing:

- 🔤 **StringHelper** — Fluent string transformations
- 📦 **ArrayHelper** — Fluent array manipulation
- 📅 **DateHelper** — Immutable date utility
- 🌐 **ApiClient** — Guzzle HTTP wrapper with retry & error handling
- 🎨 **Laravel Integration** — Auto-discovered Service Provider + Facade
- 🖥️ **CLI Tool** — Symfony Console command

---

## Requirements

| Dependency | Version |
|---|---|
| PHP | `^8.1` |
| Guzzle | `^7.0` |
| Symfony Console | `^6.0 \| ^7.0` |
| Laravel (optional) | `^10.0 \| ^11.0` |

---

## Installation

```bash
composer require yourvendor/powerpack
```

Laravel users — the service provider and facade are **auto-discovered**. No manual registration needed.

---

## Usage

### 🔤 StringHelper

```php
use YourVendor\PowerPack\Utilities\StringHelper;

// Fluent chaining
$result = StringHelper::of('hello world php')
    ->titleCase()   // "Hello World Php"
    ->slugify()     // "hello-world-php"
    ->get();

// Mask sensitive data
StringHelper::of('4111111111111111')->mask(4, 8)->get();
// "4111********1111"

// Global helper
pp_str('Hello World')->snakeCase()->get(); // "hello_world"
```

### 📦 ArrayHelper

```php
use YourVendor\PowerPack\Utilities\ArrayHelper;

$users = [
    ['name' => 'Charlie', 'role' => 'admin', 'age' => 30],
    ['name' => 'Alice',   'role' => 'user',  'age' => 25],
    ['name' => 'Bob',     'role' => 'admin', 'age' => 35],
];

$result = ArrayHelper::of($users)
    ->filter(fn($u) => $u['age'] > 24)
    ->sortBy('name')
    ->groupBy('role')
    ->get();

// Dot-notation access
ArrayHelper::of(['user' => ['city' => 'Chennai']])->dot('user.city'); // "Chennai"

// Global helper
pp_arr([1, 2, 2, 3])->unique()->get(); // [1, 2, 3]
```

### 📅 DateHelper

```php
use YourVendor\PowerPack\Utilities\DateHelper;

DateHelper::of('2024-06-15')
    ->addDays(10)
    ->startOfMonth()
    ->format('d M Y');
// "01 Jun 2024"

// Timezone-aware
DateHelper::of('2024-01-01 00:00:00', 'UTC')
    ->inTimezone('Asia/Kolkata')
    ->format('H:i'); // "05:30"

// Human-readable diff
DateHelper::of('-3 days')->diffForHumans(); // "3 days ago"
DateHelper::of('+2 months')->diffForHumans(); // "in 2 months"
```

### 🌐 ApiClient

```php
use YourVendor\PowerPack\Api\ApiClient;
use YourVendor\PowerPack\Exceptions\{AuthenticationException, RateLimitException};

$client = new ApiClient('https://api.example.com')
    ->withToken('your-api-token')
    ->withHeaders(['X-App-Version' => '2.0']);

// All HTTP verbs
$users = $client->get('/users', ['page' => 1, 'per_page' => 20]);
$user  = $client->post('/users', ['name' => 'Alice', 'email' => 'alice@example.com']);
$user  = $client->put('/users/1', ['name' => 'Alice Updated']);
$client->delete('/users/1');

// Exception handling
try {
    $client->get('/secret');
} catch (AuthenticationException $e) {
    // 401
} catch (RateLimitException $e) {
    sleep($e->getRetryAfter());
}
```

### 🎨 Laravel Facade

```php
use YourVendor\PowerPack\Facades\PowerPack;

PowerPack::string('hello world')->titleCase()->get(); // "Hello World"
PowerPack::array([3, 1, 2])->sortBy(0)->get();        // [1, 2, 3]
```

### 🖥️ CLI Tool

```bash
# Standalone
php bin/powerpack powerpack:run "hello world" --format=slug
# Output: hello-world

# Via Laravel Artisan
php artisan powerpack:run "My Blog Post Title" --format=slug
# Output: my-blog-post-title

# Available formats: title | camel | snake | slug | truncate | reverse
php artisan powerpack:run "helloWorld" --format=snake
# Output: hello_world
```

---

## Laravel Configuration

Publish the config file:

```bash
php artisan vendor:publish --tag=powerpack-config
```

`config/powerpack.php`:

```php
return [
    'api' => [
        'base_uri' => env('POWERPACK_API_BASE_URI', 'https://api.example.com'),
        'token'    => env('POWERPACK_API_TOKEN', ''),
    ],
    'cache' => [
        'enabled' => env('POWERPACK_CACHE_ENABLED', true),
        'ttl'     => 3600,
    ],
];
```

---

## Testing

```bash
make test             # full suite
make test-unit        # unit tests only
make test-coverage    # HTML coverage report
make check            # format + analyse + test
```

---

## Publishing to Packagist

1. Push your package to a **public GitHub repository**
2. Log in to [packagist.org](https://packagist.org) and click **Submit**
3. Paste your repository URL
4. Add a **GitHub Webhook** for auto-updates:
   - Go to your repo → Settings → Webhooks → Add webhook
   - Payload URL: `https://packagist.org/api/github?username=YOUR_USERNAME`
   - Content type: `application/json`
   - Secret: your Packagist API token
5. Tag a release to trigger the CI/CD pipeline:
   ```bash
   make release VERSION=1.0.0
   ```
6. Add secrets to GitHub Actions:
   - `PACKAGIST_USERNAME` — your Packagist username
   - `PACKAGIST_API_TOKEN` — from packagist.org → Profile → API Token
   - `CODECOV_TOKEN` — from codecov.io (optional)

---

## Changelog

See [CHANGELOG.md](CHANGELOG.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT — see [LICENSE](LICENSE).
