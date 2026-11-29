<?php

declare(strict_types=1);

use YourVendor\PowerPack\Utilities\StringHelper;
use YourVendor\PowerPack\Utilities\ArrayHelper;

if (! function_exists('pp_str')) {
    /**
     * Create a fluent StringHelper instance.
     *
     * @example pp_str('hello world')->titleCase()->get() // "Hello World"
     */
    function pp_str(string $value): StringHelper
    {
        return StringHelper::of($value);
    }
}

if (! function_exists('pp_arr')) {
    /**
     * Create a fluent ArrayHelper instance.
     *
     * @example pp_arr([3,1,2])->unique()->get()
     */
    function pp_arr(array $items): ArrayHelper
    {
        return ArrayHelper::of($items);
    }
}
