from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

# Ensure game_hub_bot root is on sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import games  # noqa: E402, F401
from bot.callbacks import GameCB, LobbyCB  # noqa: E402
from config import Settings  # noqa: E402
from core.manager import GameManager  # noqa: E402
from core.models import Player  # noqa: E402
from core.registry import GameRegistry  # noqa: E402
from core.timer import TimerManager  # noqa: E402
from db.base import Base, create_engine_from_url  # noqa: E402
from db.repositories import GameRepository  # noqa: E402
from games.auction.engine import AuctionGame  # noqa: E402
from games.auction.lots import MysteryLot  # noqa: E402
from games.buckshot.engine import BuckshotGame  # noqa: E402
from games.minority.engine import MinorityGame  # noqa: E402
from games.quest.engine import QuestGame  # noqa: E402
from games.spy.engine import SpyGame  # noqa: E402
from games.vault.engine import VaultGame  # noqa: E402
from services.reward_service import RewardService  # noqa: E402


def make_mock_bot() -> MagicMock:
    bot = MagicMock()
    msg_counter = 100

    async def fake_send_message(**kwargs):
        nonlocal msg_counter
        msg_counter += 1
        return SimpleNamespace(message_id=msg_counter)

    bot.send_message = AsyncMock(side_effect=fake_send_message)
    bot.edit_message_text = AsyncMock(return_value=True)
    bot.get_me = AsyncMock(return_value=SimpleNamespace(username="test_game_hub_bot"))
    return bot


def make_callback(user_id: int, full_name: str = "Player") -> MagicMock:
    cb = MagicMock()
    cb.from_user = SimpleNamespace(id=user_id, full_name=full_name, username=f"u{user_id}")
    cb.answer = AsyncMock(return_value=True)
    cb.message = SimpleNamespace(chat=SimpleNamespace(id=-1001234567890, title="Test Group"), message_id=1)
    return cb


def make_players(count: int) -> list[Player]:
    return [
        Player(user_id=1000 + i, full_name=f"O‘yinchi {i}", username=f"user{i}")
        for i in range(1, count + 1)
    ]


@pytest_asyncio.fixture
async def test_manager():
    engine = create_engine_from_url("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )
    reward_service = RewardService(session_factory)
    settings = Settings(BOT_TOKEN="TEST", DATABASE_URL="sqlite+aiosqlite:///:memory:")
    manager = GameManager(reward_service=reward_service, settings=settings)
    bot = make_mock_bot()
    manager.set_bot(bot)

    yield manager, bot, session_factory

    await manager.shutdown()
    await engine.dispose()


# ----------------------------------------------------------------------
# 1. Core Infrastructure Tests
# ----------------------------------------------------------------------
def test_callback_data_under_64_bytes() -> None:
    lb1 = LobbyCB(act="pick", val="buckshot").pack()
    lb2 = LobbyCB(act="opt", val="Sarguzasht").pack()
    g1 = GameCB(cid=-1001234567890, act="st", val="9999999999").pack()
    g2 = GameCB(cid=-1001234567890, act="stay", val="").pack()
    for packed in (lb1, lb2, g1, g2):
        assert len(packed.encode("utf-8")) < 64


def test_all_6_games_registered() -> None:
    codes = {g.meta.code for g in GameRegistry.all_games()}
    assert codes == {"quest", "buckshot", "auction", "minority", "spy", "vault"}


@pytest.mark.asyncio
async def test_timer_manager_stale_token_ignored() -> None:
    tm = TimerManager()
    fired: list[tuple[str, int]] = []

    async def on_timeout(phase: str, token: int) -> None:
        fired.append((phase, token))

    t1 = tm.schedule("chat1", 0.03, "p1", on_timeout)
    t2 = tm.schedule("chat1", 0.05, "p2", on_timeout)
    assert t1 != t2
    await asyncio.sleep(0.08)
    assert fired == [("p2", t2)]
    tm.cancel_all()


@pytest.mark.asyncio
async def test_lobby_and_db_rewards_flow(test_manager) -> None:
    manager, bot, session_factory = test_manager
    players = make_players(3)
    lobby = manager.create_lobby(
        chat_id=-100555,
        chat_title="Test Guruh",
        host=players[0],
        game_code="vault",
        bot=bot,
        bot_username="test_bot",
    )
    lobby.players[players[1].user_id] = players[1]
    lobby.players[players[2].user_id] = players[2]

    game, err = await manager.start_game_from_lobby(-100555, bot)
    assert err is None
    assert isinstance(game, VaultGame)
    assert manager.get_active_game(-100555) is game

    stopped = await manager.stop_session(-100555)
    assert stopped is True
    assert manager.get_active_game(-100555) is None

    # Verify DB leaderboard query works cleanly
    async with session_factory() as session:
        rows = await GameRepository.get_group_leaderboard(session, -100555)
        assert rows == []


# ----------------------------------------------------------------------
# 2. Game 1: Interaktiv Kvest
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_quest_full_offline_flow(test_manager) -> None:
    manager, bot, session_factory = test_manager
    players = make_players(3)
    game = QuestGame(
        chat_id=-100101,
        chat_title="Quest Guruh",
        host_id=players[0].user_id,
        players=players,
        bot=bot,
        manager=manager,
        options={"genre": "Detektiv"},
    )
    game.use_ai = False
    manager._active_games[-100101] = game

    await game.start()
    assert game.chapter_num == 1
    assert game.current_node is not None

    # Advance through story choices until ending
    steps = 0
    while not game.is_finished and steps < 10:
        steps += 1
        # Player 1 votes option 0, Player 2 votes option 0
        await game.handle_callback(make_callback(players[0].user_id), "v", "0")
        await game.handle_callback(make_callback(players[1].user_id), "v", "0")
        await game.handle_timeout(game.phase, game.phase_token)

    assert game.is_finished is True
    assert manager.get_active_game(-100101) is None

    async with session_factory() as session:
        rows = await GameRepository.get_group_leaderboard(session, -100101)
        assert len(rows) == 3


# ----------------------------------------------------------------------
# 3. Game 2: Qaltis O'q (Buckshot)
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_buckshot_items_self_blank_and_win(test_manager) -> None:
    manager, bot, _ = test_manager
    players = make_players(2)
    p1, p2 = players[0], players[1]
    game = BuckshotGame(
        chat_id=-100102,
        chat_title="Buckshot",
        host_id=p1.user_id,
        players=players,
        bot=bot,
        manager=manager,
    )
    manager._active_games[-100102] = game
    await game.start()

    # Deterministic chamber and items for testing
    game.turn_idx = 0
    game.chamber = ["blank", "live", "live"]
    game.hp[p1.user_id] = 2
    game.hp[p2.user_id] = 2
    game.inventory[p1.user_id] = ["magnifier", "medkit", "saw", "handcuffs"]

    # Wrong turn player rejected
    cb_p2 = make_callback(p2.user_id, p2.full_name)
    await game.handle_callback(cb_p2, "ss", "")
    assert cb_p2.answer.called

    # P1 uses magnifier (sees blank)
    cb_p1 = make_callback(p1.user_id, p1.full_name)
    await game.handle_callback(cb_p1, "it", "magnifier")
    assert "BO‘SH" in cb_p1.answer.call_args.kwargs["text"]

    # P1 uses medkit (+1 HP -> 3)
    await game.handle_callback(cb_p1, "it", "medkit")
    assert game.hp[p1.user_id] == 3

    # P1 shoots self with blank -> keeps turn!
    await game.handle_callback(cb_p1, "ss", "")
    assert game.current_player_id == p1.user_id
    assert game.hp[p1.user_id] == 3

    # P1 uses saw + handcuffs, then shoots P2 with live (2 damage -> P2 eliminated -> P1 wins!)
    await game.handle_callback(cb_p1, "it", "saw")
    assert game.saw_active is True
    await game.handle_callback(cb_p1, "it", "handcuffs")
    assert p2.user_id in game.cuffed

    await game.handle_callback(cb_p1, "so", "")
    assert game.is_finished is True
    assert p2.is_alive is False


@pytest.mark.asyncio
async def test_buckshot_timeout_autofire(test_manager) -> None:
    manager, bot, _ = test_manager
    players = make_players(2)
    game = BuckshotGame(
        chat_id=-100103,
        chat_title="Buckshot Timeout",
        host_id=players[0].user_id,
        players=players,
        bot=bot,
        manager=manager,
    )
    manager._active_games[-100103] = game
    await game.start()
    initial_shells = len(game.chamber)
    await game.handle_timeout(game.phase, game.phase_token)
    assert len(game.chamber) == initial_shells - 1 or game.round_num >= 2


# ----------------------------------------------------------------------
# 4. Game 3: Qora Auksion (Auction)
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_auction_bidding_pass_and_grand_reveal(test_manager) -> None:
    manager, bot, _ = test_manager
    players = make_players(3)
    p1, p2, p3 = players
    game = AuctionGame(
        chat_id=-100104,
        chat_title="Auction",
        host_id=p1.user_id,
        players=players,
        bot=bot,
        manager=manager,
    )
    game.reveal_pause = 0.0
    # Seed 7 deterministic lots covering all effect types
    game.lots = [
        MysteryLot("1", "c1", "Gold 700", "gold", 700),
        MysteryLot("2", "c2", "Double", "double_next", 2),
        MysteryLot("3", "c3", "Bomb", "bomb", 350),
        MysteryLot("4", "c4", "Refund", "refund", 200),
        MysteryLot("5", "c5", "Steal", "steal_richest", 30),
        MysteryLot("6", "c6", "Empty", "empty", 0),
        MysteryLot("7", "c7", "Gold 400", "gold", 400),
    ]
    manager._active_games[-100104] = game
    await game.start()

    # Lot 0: P1 bids +100, P2 and P3 pass -> closes immediately!
    await game.handle_callback(make_callback(p1.user_id), "b", "100")
    await game.handle_callback(make_callback(p2.user_id), "p", "")
    await game.handle_callback(make_callback(p3.user_id), "p", "")
    assert game.lot_idx == 1
    assert game.balances[p1.user_id] == 900

    # Lot 1: P1 bids +50, others pass
    await game.handle_callback(make_callback(p1.user_id), "b", "50")
    await game.handle_callback(make_callback(p2.user_id), "p", "")
    await game.handle_callback(make_callback(p3.user_id), "p", "")

    # Lot 2 (Bomb): P2 bids +50, others pass
    await game.handle_callback(make_callback(p2.user_id), "b", "50")
    await game.handle_callback(make_callback(p1.user_id), "p", "")
    await game.handle_callback(make_callback(p3.user_id), "p", "")

    # Lot 3 (Refund): P3 bids +250, others pass
    await game.handle_callback(make_callback(p3.user_id), "b", "250")
    await game.handle_callback(make_callback(p1.user_id), "p", "")
    await game.handle_callback(make_callback(p2.user_id), "p", "")

    # Lot 4 (Steal): P2 bids +50, others pass
    await game.handle_callback(make_callback(p2.user_id), "b", "50")
    await game.handle_callback(make_callback(p1.user_id), "p", "")
    await game.handle_callback(make_callback(p3.user_id), "p", "")

    # Lot 5 & 6: nobody bids (timeout)
    await game.handle_timeout(game.phase, game.phase_token)
    await game.handle_timeout(game.phase, game.phase_token)

    assert game.is_finished is True
    # P1: 1000 - 100 - 50 + 700 + 700 (double) = 2250, then P2 steals 30% of 2250 = 675 -> P1 = 1575
    assert game.balances[p1.user_id] == 1575
    # P3: 1000 - 250 + 250 + 200 = 1200
    assert game.balances[p3.user_id] == 1200


# ----------------------------------------------------------------------
# 5. Game 4: Kamchilik Qoidasi (Minority)
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_minority_tie_and_elimination(test_manager) -> None:
    manager, bot, _ = test_manager
    players = make_players(5)
    game = MinorityGame(
        chat_id=-100105,
        chat_title="Minority",
        host_id=players[0].user_id,
        players=players,
        bot=bot,
        manager=manager,
    )
    manager._active_games[-100105] = game
    await game.start()

    # Round 1: Unanimous A -> tie reroll, nobody eliminated
    for p in players:
        await game.handle_callback(make_callback(p.user_id), "v", "A")
    assert len(game.alive_players()) == 5
    assert game.is_finished is False

    # Round 2: 2 vote A, 3 vote B -> early finish, B eliminated, 2 survivors (A) win!
    await game.handle_callback(make_callback(players[0].user_id), "v", "A")
    await game.handle_callback(make_callback(players[1].user_id), "v", "A")
    await game.handle_callback(make_callback(players[2].user_id), "v", "B")
    await game.handle_callback(make_callback(players[3].user_id), "v", "B")
    await game.handle_callback(make_callback(players[4].user_id), "v", "B")

    assert game.is_finished is True
    assert {p.user_id for p in game.alive_players()} == {players[0].user_id, players[1].user_id}


# ----------------------------------------------------------------------
# 6. Game 5: Chalkash Josus (Spy - 100% In-Group)
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_spy_ingroup_word_inspect_and_ghost_steal(test_manager) -> None:
    manager, bot, _ = test_manager
    players = make_players(6)
    chat_id = -100106
    game = SpyGame(
        chat_id=chat_id,
        chat_title="Spy",
        host_id=players[0].user_id,
        players=players,
        bot=bot,
        manager=manager,
    )
    manager._active_games[chat_id] = game

    await game.start()
    assert game.board_msg_id is not None

    # Find Civilian, Spy, and Ghost players
    civ_id = next(uid for uid, r in game.roles.items() if r == game.ROLE_CIV)
    spy_id = next(uid for uid, r in game.roles.items() if r == game.ROLE_SPY)
    ghost_id = next(uid for uid, r in game.roles.items() if r == game.ROLE_GHOST)

    # Test secret word inspection via show_alert=True (0 DM!)
    cb_civ = make_callback(civ_id)
    await game.handle_callback(cb_civ, "word", "")
    assert cb_civ.answer.call_args.kwargs["show_alert"] is True
    assert game.civ_word.upper() in cb_civ.answer.call_args.kwargs["text"]

    cb_spy = make_callback(spy_id)
    await game.handle_callback(cb_spy, "word", "")
    assert cb_spy.answer.call_args.kwargs["show_alert"] is True
    assert game.spy_word.upper() in cb_spy.answer.call_args.kwargs["text"]

    cb_ghost = make_callback(ghost_id)
    await game.handle_callback(cb_ghost, "word", "")
    assert cb_ghost.answer.call_args.kwargs["show_alert"] is True
    assert "SHARPASIZ" in cb_ghost.answer.call_args.kwargs["text"]

    # Host skips discussion
    await game.handle_callback(make_callback(players[0].user_id), "skip", "")
    assert game.phase.startswith("vote_")

    # All other alive players vote for Ghost, and Ghost votes for Civilian -> early finish
    for p in players:
        target = civ_id if p.user_id == ghost_id else ghost_id
        await game.handle_callback(make_callback(p.user_id), "v", str(target))

    assert game.phase == "ghost_guess"
    assert game.ghost_guessing_id == ghost_id

    # Ghost sends exact civilian word in the GROUP chat -> Ghost steals win!
    group_msg = MagicMock()
    group_msg.chat = SimpleNamespace(id=chat_id)
    group_msg.from_user = SimpleNamespace(id=ghost_id)
    group_msg.text = f"  {game.civ_word.lower()}  "
    handled = await manager.route_group_message(group_msg)
    assert handled is True
    assert game.is_finished is True


# ----------------------------------------------------------------------
# 7. Game 6: Oltin Seyf (Vault)
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_vault_heist_and_betrayal_steal(test_manager) -> None:
    manager, bot, _ = test_manager
    players = make_players(3)
    p1, p2, p3 = players
    game = VaultGame(
        chat_id=-100107,
        chat_title="Vault",
        host_id=p1.user_id,
        players=players,
        bot=bot,
        manager=manager,
    )
    manager._active_games[-100107] = game
    await game.start()

    # Force 0% alarm for deterministic 5-round progression into Betrayal
    game.alarm_chance = 0.0
    for _ in range(5):
        game.alarm_chance = 0.0
        await game.handle_callback(make_callback(p1.user_id), "stay", "")
        await game.handle_callback(make_callback(p2.user_id), "stay", "")
        await game.handle_callback(make_callback(p3.user_id), "stay", "")

    assert game.phase == "betrayal"
    pot = game.vault_gold
    assert pot > 300

    # P1 and P2 split, P3 steals -> P3 gets 100% of pot!
    await game.handle_callback(make_callback(p1.user_id), "sp", "")
    await game.handle_callback(make_callback(p2.user_id), "sp", "")
    await game.handle_callback(make_callback(p3.user_id), "st", "")

    assert game.is_finished is True
    assert game.secured_gold[p3.user_id] == pot
    assert game.secured_gold[p1.user_id] == 0
    assert game.secured_gold[p2.user_id] == 0


# ----------------------------------------------------------------------
# 8. Hybrid Mini App (FastAPI + WebSocket + Buckshot Sync)
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_hybrid_webapp_buckshot_sync(test_manager) -> None:
    from fastapi.testclient import TestClient
    from webapp import create_webapp

    manager, bot, _ = test_manager
    players = make_players(2)
    p1, p2 = players
    chat_id = -100108
    game = BuckshotGame(
        chat_id=chat_id,
        chat_title="Hybrid Buckshot",
        host_id=p1.user_id,
        players=players,
        bot=bot,
        manager=manager,
    )
    manager._active_games[chat_id] = game
    await game.start()
    game.turn_idx = 0
    game.chamber = ["blank", "live"]

    app = create_webapp(manager)
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

    # Verify state snapshot & WebApp action execution
    snap = manager.get_webapp_snapshot(chat_id, p1.user_id)
    assert snap["status"] == "active"
    assert snap["game_code"] == "buckshot"
    assert snap["shells_left"] == 2

    res = await manager.handle_webapp_action(chat_id, p1.user_id, "ss")
    assert res["ok"] is True
    assert game.last_shot is not None
    assert game.last_shot["shell"] == "blank"
    assert game.current_player_id == p1.user_id


@pytest.mark.asyncio
async def test_admin_panel_unique_users_and_auth(test_manager) -> None:
    from fastapi.testclient import TestClient
    from webapp import create_webapp

    manager, _, session_factory = test_manager
    manager.settings.admin_ids_raw = "9999"

    # Simulate same user pressing /start and /play multiple times
    async with session_factory() as session:
        await GameRepository.upsert_user(session, 111, "Ali", "ali_uz")
        await GameRepository.upsert_user(session, 111, "Ali", "ali_uz")
        await GameRepository.upsert_user(session, 111, "Ali Updated", "ali_uz")
        await GameRepository.upsert_user(session, 222, "Vali", "vali_uz")
        await session.commit()

    app = create_webapp(manager)
    client = TestClient(app)

    # Non-admin blocked
    r_forbidden = client.get("/api/admin/users?user_id=111")
    assert r_forbidden.status_code == 403

    # Admin gets deduplicated list (2 unique users, not 4)
    r_ok = client.get("/api/admin/users?user_id=9999")
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["total_users"] == 2
    assert len(body["users"]) == 2
    ids = {u["user_id"] for u in body["users"]}
    assert ids == {111, 222}
