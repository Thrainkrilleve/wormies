<?php

declare(strict_types=1);

use App\Enums\EsiTokenSource;
use App\Models\Character;
use App\Models\EsiToken;
use App\Models\User;
use Illuminate\Support\Facades\Bus;
use Illuminate\Support\Facades\Http;
use NicolasKion\Esi\DTO\CharacterAffiliation;
use NicolasKion\Esi\DTO\EsiResult;
use NicolasKion\Esi\Esi;

beforeEach(function () {
    Bus::fake();

    config()->set('services.allianceauth.base_url', 'https://auth.example.com');
    config()->set('services.allianceauth.client_id', 'test-client-id');
    config()->set('services.allianceauth.client_secret', 'test-client-secret');
    config()->set('services.allianceauth.redirect', 'https://wormhole.example.com/auth/allianceauth/callback');
    config()->set('access.allowed_affiliation_ids', []);
});

function fakeAllianceAuthEsi(int $characterId = 8888, int $corporationId = 2000, ?int $allianceId = 3000): void
{
    $esi = Mockery::mock(Esi::class);
    $esi->shouldReceive('getAffiliations')->andReturn(new EsiResult(
        data: [new CharacterAffiliation($characterId, $corporationId, $allianceId, null)],
    ));
    app()->instance(Esi::class, $esi);
}

it('redirects to the Alliance Auth authorization URL with valid state', function () {
    $response = $this->get(route('allianceauth.redirect'));

    $response->assertRedirect();
    $targetUrl = $response->headers->get('Location');

    expect($targetUrl)->toContain('https://auth.example.com/o/authorize/?')
        ->and($targetUrl)->toContain('client_id=test-client-id')
        ->and($targetUrl)->toContain('response_type=code')
        ->and(session('allianceauth_state'))->not()->toBeEmpty();
});

it('rejects callback with invalid or mismatched state', function () {
    session(['allianceauth_state' => 'correct-state']);

    $response = $this->get(route('allianceauth.callback', [
        'code' => 'valid-code',
        'state' => 'wrong-state',
    ]));

    $response->assertRedirect(route('login'));
    $response->assertSessionHasErrors('auth');
    $this->assertGuest();
});

it('logs in user via Alliance Auth callback when authorized', function () {
    session(['allianceauth_state' => 'test-state']);

    Http::fake([
        'https://auth.example.com/o/token/' => Http::response([
            'access_token' => 'mocked-aa-access-token',
            'token_type' => 'Bearer',
            'expires_in' => 3600,
        ]),
        'https://auth.example.com/o/userinfo/' => Http::response([
            'sub' => '1001',
            'character_id' => 8888,
            'name' => 'Alliance Pilot',
            'email' => 'pilot@example.com',
            'groups' => ['Member', 'Wormhole Ops'],
        ]),
    ]);

    fakeAllianceAuthEsi(characterId: 8888, corporationId: 2000, allianceId: 3000);

    $response = $this->get(route('allianceauth.callback', [
        'code' => 'test-code',
        'state' => 'test-state',
    ]));

    $response->assertRedirect(route('home'));
    $this->assertAuthenticated();

    $user = auth()->user();
    expect($user)->toBeInstanceOf(User::class)
        ->and($user->name)->toBe('Alliance Pilot')
        ->and(Character::query()->find(8888))->not()->toBeNull();
});

it('stores copied alliance auth esi tokens with the alliance auth source', function () {
    session(['allianceauth_state' => 'test-state']);

    Http::fake([
        'https://auth.example.com/o/token/' => Http::response([
            'access_token' => 'mocked-aa-access-token',
            'token_type' => 'Bearer',
        ]),
        'https://auth.example.com/o/userinfo/' => Http::response([
            'sub' => '1001',
            'character_id' => 8888,
            'name' => 'Alliance Pilot',
            'characters' => [[
                'character_id' => 8888,
                'character_name' => 'Alliance Pilot',
                'character_owner_hash' => 'owner-hash',
                'access_token' => 'copied-access',
                'refresh_token' => 'copied-refresh',
                'expires_in' => 1200,
                'scopes' => ['esi-location.read_online.v1'],
            ]],
        ]),
    ]);

    fakeAllianceAuthEsi(characterId: 8888);

    $this->get(route('allianceauth.callback', [
        'code' => 'test-code',
        'state' => 'test-state',
    ]))->assertRedirect(route('home'));

    $token = EsiToken::query()->where('character_id', 8888)->first();

    expect($token)->not->toBeNull()
        ->and($token->source)->toBe(EsiTokenSource::AllianceAuth)
        ->and($token->token_type)->toBe('character')
        ->and($token->reauth_required)->toBeFalse()
        ->and($token->getAccessToken())->toBe('copied-access')
        ->and($token->getRefreshToken())->toBe('copied-refresh');
});

it('seeds an alliance auth esi token from the character token broker when the claim has no tokens', function () {
    session(['allianceauth_state' => 'test-state']);
    \App\Models\EsiScope::query()->create([
        'name' => 'esi-location.read_online.v1',
        'is_default' => false,
    ]);

    Http::fake([
        'https://auth.example.com/o/token/' => Http::response([
            'access_token' => 'mocked-aa-access-token',
            'token_type' => 'Bearer',
        ]),
        'https://auth.example.com/o/userinfo/' => Http::response([
            'sub' => '1001',
            'character_id' => 8888,
            'name' => 'Alliance Pilot',
            'characters' => [[
                'character_id' => 8888,
                'character_name' => 'Alliance Pilot',
                'character_owner_hash' => 'owner-hash',
                'scopes' => ['esi-location.read_online.v1'],
            ]],
        ]),
        'https://auth.example.com/wormholesystems/api/character-token/' => Http::response([
            'character_id' => 8888,
            'access_token' => 'broker-access',
            'expires_in' => 900,
            'scopes' => ['esi-location.read_online.v1'],
        ]),
    ]);

    fakeAllianceAuthEsi(characterId: 8888);

    $this->get(route('allianceauth.callback', [
        'code' => 'test-code',
        'state' => 'test-state',
    ]))->assertRedirect(route('home'));

    $token = EsiToken::query()->where('character_id', 8888)->first();

    expect($token)->not->toBeNull()
        ->and($token->source)->toBe(EsiTokenSource::AllianceAuth)
        ->and($token->getAccessToken())->toBe('broker-access')
        ->and($token->refresh_token)->toBeNull()
        ->and($token->esiScopes()->pluck('name')->all())->toBe(['esi-location.read_online.v1']);

    Http::assertSent(function ($request): bool {
        return $request->url() === 'https://auth.example.com/wormholesystems/api/character-token/'
            && $request['character_id'] === 8888;
    });
});

it('blocks login if user lacks the required Alliance Auth group', function () {
    config()->set('services.allianceauth.required_groups', 'Wormhole Ops, Vanguard');
    session(['allianceauth_state' => 'test-state']);

    Http::fake([
        'https://auth.example.com/o/token/' => Http::response([
            'access_token' => 'mocked-aa-access-token',
            'token_type' => 'Bearer',
        ]),
        'https://auth.example.com/o/userinfo/' => Http::response([
            'sub' => '1001',
            'character_id' => 8888,
            'name' => 'Unauthorized Pilot',
            'groups' => ['Member', 'Miner'], // Missing Wormhole Ops or Vanguard
        ]),
    ]);

    fakeAllianceAuthEsi(characterId: 8888);

    $response = $this->get(route('allianceauth.callback', [
        'code' => 'test-code',
        'state' => 'test-state',
    ]));

    $response->assertRedirect(route('login'));
    $response->assertSessionHasErrors('auth');
    $this->assertGuest();
});

it('permits login if user has one of the required Alliance Auth groups', function () {
    config()->set('services.allianceauth.required_groups', 'Wormhole Ops, Vanguard');
    session(['allianceauth_state' => 'test-state']);

    Http::fake([
        'https://auth.example.com/o/token/' => Http::response([
            'access_token' => 'mocked-aa-access-token',
            'token_type' => 'Bearer',
        ]),
        'https://auth.example.com/o/userinfo/' => Http::response([
            'sub' => '1001',
            'character_id' => 8888,
            'name' => 'Authorized Pilot',
            'groups' => ['Member', 'Vanguard'],
        ]),
    ]);

    fakeAllianceAuthEsi(characterId: 8888);

    $response = $this->get(route('allianceauth.callback', [
        'code' => 'test-code',
        'state' => 'test-state',
    ]));

    $response->assertRedirect(route('home'));
    $this->assertAuthenticated();
});
