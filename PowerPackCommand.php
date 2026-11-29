<?php

declare(strict_types=1);

namespace YourVendor\PowerPack\Console;

use Symfony\Component\Console\Attribute\AsCommand;
use Symfony\Component\Console\Command\Command;
use Symfony\Component\Console\Input\InputArgument;
use Symfony\Component\Console\Input\InputInterface;
use Symfony\Component\Console\Input\InputOption;
use Symfony\Component\Console\Output\OutputInterface;
use Symfony\Component\Console\Style\SymfonyStyle;
use YourVendor\PowerPack\Utilities\StringHelper;

/**
 * PowerPackCommand — Symfony-based CLI tool.
 *
 * Usage (standalone):  php bin/powerpack powerpack:run hello-world --format=slug
 * Usage (Laravel):     php artisan powerpack:run hello-world --format=slug
 */
#[AsCommand(
    name: 'powerpack:run',
    description: 'Run PowerPack string transformations from the CLI'
)]
class PowerPackCommand extends Command
{
    protected function configure(): void
    {
        $this
            ->addArgument('input', InputArgument::REQUIRED, 'The string to transform')
            ->addOption(
                'format',
                'f',
                InputOption::VALUE_REQUIRED,
                'Transformation: title|camel|snake|slug|truncate|reverse',
                'title'
            )
            ->addOption(
                'length',
                'l',
                InputOption::VALUE_OPTIONAL,
                'Max length for truncate format',
                50
            );
    }

    protected function execute(InputInterface $input, OutputInterface $output): int
    {
        $io = new SymfonyStyle($input, $output);
        $value  = $input->getArgument('input');
        $format = $input->getOption('format');
        $length = (int) $input->getOption('length');

        $io->title('⚡ PowerPack CLI');

        $helper = StringHelper::of($value);

        $result = match ($format) {
            'title'    => $helper->titleCase()->get(),
            'camel'    => $helper->camelCase()->get(),
            'snake'    => $helper->snakeCase()->get(),
            'slug'     => $helper->slugify()->get(),
            'truncate' => $helper->truncate($length)->get(),
            'reverse'  => $helper->reverse()->get(),
            default    => throw new \InvalidArgumentException("Unknown format: {$format}")
        };

        $io->table(
            ['Input', 'Format', 'Output'],
            [[$value, $format, $result]]
        );

        $io->success("Transformation complete!");
        return Command::SUCCESS;
    }
}
