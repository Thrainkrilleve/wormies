<?php

declare(strict_types=1);

use App\Enums\Permission;
use App\Models\Character;
use App\Models\DiscordAccount;
use App\Models\Map;
use App\Models\MapAccess;
use App\Models\MapDiscordGrant;
use App\Models\MapDiscordServer;
use App\Models\User;

use function Pest\Laravel\artisan;

function exportBetaBundle(array $options = []): array
{
    $path = tempnam(sys_get_temp_dir(), 'bundle');
    artisan('wormies:export-beta', ['path' => $path, ...$options])->assertSuccessful();
    $bundle = json_decode((string) file_get_contents($path), true, flags: JSON_THROW_ON_ERROR);
    unlink($path);

    return $bundle;
}

it('writes users, characters and Discord links', function (): void {
    $user = User::factory()->create();
    $main = Character::factory()->for($user)->create(['character_owner_hash' => 'hash-main']);
    Character::factory()->for($user)->create();
    $user->update(['preferred_character_id' => $main->id]);
    DiscordAccount::factory()->for($user)->create([
        'discord_user_id' => '410000000000000001',
        'username' => 'example',
    ]);

    $bundle = exportBetaBundle();

    expect($bundle['format'])->toBe('wormies-live-bundle')
        ->and($bundle['version'])->toBe(1);
    $exported = collect($bundle['users'])->firstWhere('live_id', $user->id);
    expect($exported['characters'])->toHaveCount(2)
        ->and(collect($exported['characters'])->firstWhere('id', $main->id))
        ->toMatchArray(['owner_hash' => 'hash-main', 'is_preferred' => true])
        ->and($exported['characters'][0]['corporation'])->toHaveKeys(['id', 'name', 'ticker'])
        ->and($exported['discord'])->toMatchArray([
            'discord_user_id' => '410000000000000001',
            'username' => 'example',
        ]);
});

it('writes each map as a full map export with its owner and Discord access', function (): void {
    $map = Map::factory()->create(['eve_scout_max_jumps' => 7]);
    $owner = User::factory()->create();
    $ownerCharacter = Character::factory()->for($owner)->create();
    MapAccess::factory()->create([
        'map_id' => $map->id,
        'accessible_id' => $ownerCharacter->id,
        'accessible_type' => Character::class,
        'permission' => Permission::Manager,
        'is_owner' => true,
    ]);
    $member = User::factory()->has(Character::factory())->create();
    MapDiscordServer::query()->create([
        'map_id' => $map->id,
        'guild_id' => '510000000000000001',
        'guild_name' => 'Example Server',
        'status' => MapDiscordServer::Active,
        'permission' => Permission::Viewer->value,
    ]);
    MapDiscordGrant::query()->create([
        'map_id' => $map->id,
        'guild_id' => '510000000000000001',
        'user_id' => $member->id,
        'discord_user_id' => '410000000000000002',
    ]);

    $bundle = exportBetaBundle();

    $exported = collect($bundle['maps'])->firstWhere('live_id', $map->id);
    expect($exported['owner_character_id'])->toBe((int) $ownerCharacter->id)
        ->and($exported['eve_scout_max_jumps'])->toBe(7)
        ->and($exported['export']['format'])->toBe('wormholesystems-map-export')
        ->and(array_keys($exported['export']['sections']))
        ->toEqualCanonicalizing(['settings', 'access', 'solarsystems', 'connections', 'signatures', 'routes'])
        ->and($exported['discord'])->toMatchArray([
            'guild_id' => '510000000000000001',
            'status' => 'active',
            'permission' => 'viewer',
            'grants' => [['live_user_id' => $member->id]],
        ]);
});

it('limits the maps to the ones asked for', function (): void {
    $wanted = Map::factory()->create();
    Map::factory()->create();

    $bundle = exportBetaBundle(['--map' => [$wanted->id]]);

    expect(collect($bundle['maps'])->pluck('live_id')->all())->toBe([$wanted->id]);
});
