<?php

declare(strict_types=1);

namespace App\Console\Commands\Database;

use App\Actions\MapTransfer\ExportMapAction;
use App\Models\Character;
use App\Models\DiscordAccount;
use App\Models\Map;
use App\Models\MapAccess;
use App\Models\MapDiscordGrant;
use App\Models\MapDiscordServer;
use App\Models\User;
use Illuminate\Console\Attributes\Description;
use Illuminate\Console\Attributes\Signature;
use Illuminate\Console\Command;

/**
 * Everything the Rust beta needs to take over from this app without anyone signing in
 * again or running /link again: users and their characters, Discord links, and every
 * map with its owner and Discord member access. The beta reads it with
 * `wormholesystems import-live`.
 *
 * Each map is the same `wormholesystems-map-export` file a manager can download, with
 * every section, plus the few things that file leaves out on purpose (the owner, the
 * Discord server). The bundle names real Discord accounts and characters: it is written
 * readable by its owner only, and belongs in the secret store, not in git or a ticket.
 */
#[Signature('wormies:export-beta {path : Where to write the bundle} {--map=* : Only these map ids (default: every map)}')]
#[Description('Write the users, Discord links and maps the Rust beta imports with import-live.')]
final class ExportBetaBundleCommand extends Command
{
    public const string FORMAT = 'wormies-live-bundle';

    public const int VERSION = 1;

    private const array SECTIONS = ['settings', 'access', 'solarsystems', 'connections', 'signatures', 'routes'];

    public function handle(ExportMapAction $export): int
    {
        $path = (string) $this->argument('path');
        $only = array_map(intval(...), (array) $this->option('map'));

        $bundle = [
            'format' => self::FORMAT,
            'version' => self::VERSION,
            'exported_at' => now()->toIso8601String(),
            'users' => $this->users(),
            'maps' => $this->maps($export, $only),
        ];

        $json = json_encode($bundle, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR);
        if (file_put_contents($path, $json) === false) {
            $this->components->error("Could not write {$path}.");

            return self::FAILURE;
        }
        @chmod($path, 0600);

        $this->components->info(sprintf(
            'Wrote %d users and %d maps to %s. It names real accounts: keep it out of git.',
            count($bundle['users']),
            count($bundle['maps']),
            $path,
        ));

        return self::SUCCESS;
    }

    /**
     * @return list<array<string, mixed>>
     */
    private function users(): array
    {
        return User::query()
            ->with(['characters.corporation', 'characters.alliance', 'discordAccount'])
            ->orderBy('id')
            ->get()
            ->map(fn (User $user): array => [
                'live_id' => $user->id,
                'characters' => $user->characters
                    ->sortBy('id')
                    ->values()
                    ->map(fn (Character $character): array => [
                        'id' => $character->id,
                        'name' => $character->name,
                        'owner_hash' => $character->character_owner_hash,
                        'corporation' => $character->corporation !== null ? [
                            'id' => $character->corporation->id,
                            'name' => $character->corporation->name,
                            'ticker' => $character->corporation->ticker,
                        ] : null,
                        'alliance' => $character->alliance !== null ? [
                            'id' => $character->alliance->id,
                            'name' => $character->alliance->name,
                            'ticker' => $character->alliance->ticker,
                        ] : null,
                        'is_preferred' => $user->preferred_character_id === $character->id,
                    ])
                    ->all(),
                'discord' => $this->discordAccount($user->discordAccount),
            ])
            ->all();
    }

    /**
     * @return array<string, string|null>|null
     */
    private function discordAccount(?DiscordAccount $account): ?array
    {
        if ($account === null) {
            return null;
        }

        return [
            'discord_user_id' => (string) $account->discord_user_id,
            'username' => (string) $account->username,
            'display_name' => $account->display_name,
            'avatar' => $account->avatar,
        ];
    }

    /**
     * @param  list<int>  $only
     * @return list<array<string, mixed>>
     */
    private function maps(ExportMapAction $export, array $only): array
    {
        return Map::query()
            ->when($only !== [], fn ($query) => $query->whereIn('id', $only))
            ->orderBy('id')
            ->get()
            ->map(fn (Map $map): array => [
                'live_id' => $map->id,
                'owner_character_id' => $this->ownerCharacterId($map),
                'is_public' => (bool) $map->is_public,
                'ghost_unlinked_wormholes' => (bool) $map->ghost_unlinked_wormholes,
                'eve_scout_sync' => (bool) $map->eve_scout_sync_enabled,
                'eve_scout_max_jumps' => (int) $map->eve_scout_max_jumps,
                'discord' => $this->discord($map),
                'export' => $export->handle($map, self::SECTIONS),
            ])
            ->all();
    }

    private function ownerCharacterId(Map $map): ?int
    {
        $owner = $map->mapAccessors()
            ->where('is_owner', true)
            ->where('accessible_type', (new Character)->getMorphClass())
            ->orderBy('id')
            ->first();

        return $owner instanceof MapAccess ? (int) $owner->accessible_id : null;
    }

    /**
     * @return array<string, mixed>|null
     */
    private function discord(Map $map): ?array
    {
        $server = MapDiscordServer::query()->where('map_id', $map->id)->first();
        if ($server === null) {
            return null;
        }

        return [
            'guild_id' => $server->guild_id,
            'status' => $server->status,
            'permission' => $server->permission,
            'grants' => MapDiscordGrant::query()
                ->where('map_id', $map->id)
                ->orderBy('id')
                ->get()
                ->map(fn (MapDiscordGrant $grant): array => [
                    'live_user_id' => $grant->user_id,
                ])
                ->all(),
        ];
    }
}
