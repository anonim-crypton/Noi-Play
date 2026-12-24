import { useEffect, useRef, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import {
  AlertTriangle,
  ArrowRight,
  Coins,
  Crosshair,
  Crown,
  Gavel,
  Heart,
  Link2,
  Lock,
  LogOut,
  Pill,
  Plus,
  RefreshCw,
  Scissors,
  Search,
  ShieldAlert,
  ShieldCheck,
  SkipForward,
  Skull,
  Sparkles,
  Trash2,
  TrendingUp,
  Trophy,
  Users,
  Volume2,
  VolumeX,
  Zap,
} from "lucide-react";
import { Badge, Card, Progress, cn } from "./components/ui";
import { Button } from "./components/ui/button";
import { Diamond } from "./components/ui/diamond";
import { LastShotInfo, ShotgunStage } from "./components/ShotgunStage";

declare global {
  interface Window {
    Telegram?: {
      WebApp?: {
        ready: () => void;
        expand: () => void;
        initDataUnsafe?: {
          start_param?: string;
          user?: { id: number; first_name?: string };
        };
      };
    };
  }
}

interface GamePlayer {
  user_id: number;
  name: string;
  is_alive: boolean;
  hp?: number;
  max_hp?: number;
  cuffed?: boolean;
  items?: string[];
  balance?: number;
  passed?: boolean;
  secured_gold?: number;
}

interface WebAppState {
  status?: "idle" | "lobby" | "active";
  game_code?: string;
  game_name?: string;
  chat_id?: number;
  host_id?: number;
  min_players?: number;
  max_players?: number;
  phase?: string;
  is_finished?: boolean;
  round_num?: number;
  max_rounds?: number;
  shells_left?: number;
  live_initial?: number;
  blank_initial?: number;
  saw_active?: boolean;
  current_player_id?: number;
  last_event?: string;
  last_shot?: LastShotInfo | null;
  my_inventory?: string[];
  lot_num?: number;
  lot_total?: number;
  clue?: string;
  current_bid?: number;
  highest_bidder_name?: string | null;
  revealing?: boolean;
  vault_gold?: number;
  alarm_pct?: number;
  players?: GamePlayer[];
}

const tg = window.Telegram?.WebApp;
if (tg) {
  tg.ready();
  tg.expand();
}

const params = new URLSearchParams(window.location.search);
const isAdminMode = params.get("admin") === "1" || tg?.initDataUnsafe?.start_param === "admin";
const initialChatId = Number(params.get("chat_id") || tg?.initDataUnsafe?.start_param || 0);
const initialUserId = Number(params.get("user_id") || tg?.initDataUnsafe?.user?.id || 0);

const cores = navigator.hardwareConcurrency || 4;
const mem = (navigator as unknown as { deviceMemory?: number }).deviceMemory || 4;
const defaultLite = cores <= 4 || mem <= 2;

let audioCtx: AudioContext | null = null;
function playSound(kind: "live" | "blank" | "click", enabled: boolean) {
  if (!enabled) return;
  try {
    const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    audioCtx = audioCtx || new Ctx();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    const now = audioCtx.currentTime;
    if (kind === "live") {
      osc.type = "sawtooth";
      osc.frequency.setValueAtTime(150, now);
      osc.frequency.exponentialRampToValueAtTime(32, now + 0.35);
      gain.gain.setValueAtTime(0.26, now);
      gain.gain.exponentialRampToValueAtTime(0.008, now + 0.38);
      osc.start(now);
      osc.stop(now + 0.38);
    } else if (kind === "blank") {
      osc.type = "triangle";
      osc.frequency.setValueAtTime(520, now);
      gain.gain.setValueAtTime(0.08, now);
      gain.gain.exponentialRampToValueAtTime(0.008, now + 0.08);
      osc.start(now);
      osc.stop(now + 0.08);
    } else {
      osc.type = "sine";
      osc.frequency.setValueAtTime(660, now);
      gain.gain.setValueAtTime(0.06, now);
      gain.gain.exponentialRampToValueAtTime(0.008, now + 0.08);
      osc.start(now);
      osc.stop(now + 0.08);
    }
  } catch {
    // ignore audio restrictions
  }
}

function stripHtml(str?: string): string {
  return String(str || "").replace(/<[^>]*>/g, "");
}

export default function App() {
  const [userId, setUserId] = useState(initialUserId);
  const [state, setState] = useState<WebAppState | null>(null);
  const [connected, setConnected] = useState(false);
  const [liteMode, setLiteMode] = useState(defaultLite);
  const [soundOn, setSoundOn] = useState(true);
  const [toast, setToast] = useState("");
  const wsRef = useRef<WebSocket | null>(null);
  const lastSeqRef = useRef(0);
  const soundRef = useRef(soundOn);
  const toastTimerRef = useRef<number | undefined>(undefined);
  soundRef.current = soundOn;

  function showToast(msg: string) {
    setToast(msg);
    window.clearTimeout(toastTimerRef.current);
    toastTimerRef.current = window.setTimeout(() => setToast(""), 2600);
  }

  useEffect(() => {
    if (isAdminMode || !initialChatId) return;
    let stopped = false;

    function connect() {
      if (stopped) return;
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${proto}://${window.location.host}/ws/${initialChatId}/${userId || 0}`);
      wsRef.current = ws;
      ws.onopen = () => setConnected(true);
      ws.onclose = () => {
        setConnected(false);
        if (!stopped) window.setTimeout(connect, 2000);
      };
      ws.onmessage = (ev) => {
        const data = JSON.parse(ev.data);
        if (data.type === "toast") {
          showToast(data.alert || data.message || "");
          return;
        }
        if (data.type === "pong") return;

        if (data.game_code === "buckshot" && data.last_shot && data.last_shot.seq !== lastSeqRef.current) {
          lastSeqRef.current = data.last_shot.seq;
          playSound(data.last_shot.shell === "live" ? "live" : "blank", soundRef.current);
        }
        setState(data);
      };
    }

    connect();
    return () => {
      stopped = true;
      wsRef.current?.close();
    };
  }, [userId]);

  function sendAction(act: string, val: string | number = "") {
    playSound("click", soundOn);
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ act, val: String(val) }));
    }
  }

  return (
    <MotionConfig reducedMotion={liteMode ? "always" : "user"}>
      <div className="mx-auto min-h-screen max-w-md px-3.5 py-3">
        {/* Topbar */}
        <header className="mb-3.5 flex items-center justify-between border-b border-zinc-800 pb-3">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold tracking-tight text-zinc-50">
              {state?.game_name || "Noi Play"}
            </span>
            <Badge variant={connected ? "success" : "default"}>
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  connected ? "bg-emerald-400" : "bg-zinc-500"
                )}
              />
              {connected ? "Jonli" : "Ulanmoqda"}
            </Badge>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              onClick={() => setSoundOn((v) => !v)}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-zinc-800 bg-zinc-900 text-zinc-300 transition hover:bg-zinc-800"
              title="Ovoz"
            >
              {soundOn ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4 text-zinc-500" />}
            </button>
            <button
              onClick={() => {
                const next = !liteMode;
                setLiteMode(next);
                showToast(next ? "Yengil rejim yoqildi" : "Animatsiyalar yoqildi");
              }}
              className={cn(
                "inline-flex h-8 items-center gap-1 rounded-lg border px-2.5 text-xs font-medium transition",
                liteMode
                  ? "border-amber-500/40 bg-amber-500/10 text-amber-400"
                  : "border-zinc-800 bg-zinc-900 text-zinc-300 hover:bg-zinc-800"
              )}
              title="Yengil rejim"
            >
              <Zap className="h-3.5 w-3.5" />
              {liteMode ? "Yengil" : "To‘liq"}
            </button>
          </div>
        </header>

        {/* Main Stage */}
        {isAdminMode ? (
          <AdminView userId={userId} />
        ) : !initialChatId ? (
          <Card className="text-center">
            <p className="text-sm text-zinc-400">Guruh ID topilmadi. Botdagi tugma orqali oching.</p>
          </Card>
        ) : !state ? (
          <div className="flex min-h-64 w-full flex-col items-center justify-center gap-3 rounded-2xl border border-zinc-800/90 bg-zinc-900/90 p-6">
            <Diamond className="h-10 w-10 text-zinc-100" />
            <p className="text-xs text-zinc-400">Yuklanmoqda...</p>
          </div>
        ) : state.status === "idle" ? (
          <Card className="text-center">
            <p className="mb-1 text-sm font-semibold">Faol o‘yin yo‘q</p>
            <p className="text-xs text-zinc-400">
              Guruhda /play buyrug‘ini bering va «Qo‘shilish»ni bosing.
            </p>
          </Card>
        ) : !userId && state.players && state.players.length > 0 ? (
          <Card>
            <p className="mb-1 text-sm font-semibold">O‘zingizni tanlang</p>
            <p className="mb-3 text-xs text-zinc-400">Qaysi o‘yinchi sifatida o‘ynaysiz?</p>
            <div className="grid gap-2">
              {state.players.map((p) => (
                <Button key={p.user_id} variant="secondary" onClick={() => setUserId(p.user_id)}>
                  {p.name}
                </Button>
              ))}
            </div>
          </Card>
        ) : state.status === "lobby" ? (
          <LobbyView state={state} userId={userId} sendAction={sendAction} />
        ) : state.game_code === "buckshot" ? (
          <BuckshotView state={state} userId={userId} liteMode={liteMode} sendAction={sendAction} />
        ) : state.game_code === "auction" ? (
          <AuctionView state={state} sendAction={sendAction} />
        ) : state.game_code === "vault" ? (
          <VaultView state={state} sendAction={sendAction} />
        ) : (
          <Card className="text-center">
            <p className="text-sm font-medium">{state.game_name} guruh chatida davom etmoqda</p>
          </Card>
        )}

        {/* Toast */}
        <AnimatePresence>
          {toast && (
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 12 }}
              className="fixed bottom-4 left-1/2 z-50 -translate-x-1/2 rounded-xl bg-zinc-50 px-4 py-2.5 text-xs font-semibold text-zinc-950 shadow-xl"
            >
              {toast}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </MotionConfig>
  );
}

function LobbyView({
  state,
  userId,
  sendAction,
}: {
  state: WebAppState;
  userId: number;
  sendAction: (act: string, val?: string | number) => void;
}) {
  const players = state.players || [];
  const isHost = state.host_id === userId;
  const inLobby = players.some((p) => p.user_id === userId);

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
      <Card>
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold">{state.game_name}</h2>
            <p className="text-xs text-zinc-400">
              Chatda «Qo‘shilish» tugmasini bosing
            </p>
          </div>
          <Badge>
            <Users className="h-3 w-3" />
            {players.length}/{state.max_players} (min {state.min_players})
          </Badge>
        </div>

        <div className="space-y-1.5">
          {players.map((p, idx) => (
            <div
              key={p.user_id}
              className="flex items-center justify-between rounded-xl border border-zinc-800 bg-zinc-950/60 px-3 py-2 text-xs"
            >
              <span className="font-medium text-zinc-100">
                {idx + 1}. {p.name}
              </span>
              {p.user_id === state.host_id && (
                <Badge variant="success">
                  <Crown className="h-3 w-3" />
                  Egasi
                </Badge>
              )}
            </div>
          ))}
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2">
          {isHost && (
            <Button
              variant="default"
              size="lg"
              className="col-span-2"
              rightIcon={<ArrowRight />}
              rightIconMotion="arrow"
              onClick={() => sendAction("lobby_start")}
            >
              Boshlash
            </Button>
          )}
          {inLobby && (
            <Button
              variant="outline"
              className="border-amber-500/40 text-amber-300 hover:bg-amber-500/10"
              leftIcon={<LogOut />}
              onClick={() => sendAction("lobby_leave")}
            >
              Chiqish
            </Button>
          )}
          {isHost && (
            <Button
              variant="destructive"
              leftIcon={<Trash2 />}
              leftIconMotion="trash"
              onClick={() => sendAction("lobby_cancel")}
            >
              Bekor qilish
            </Button>
          )}
        </div>
      </Card>
    </motion.div>
  );
}

function BuckshotView({
  state,
  userId,
  liteMode,
  sendAction,
}: {
  state: WebAppState;
  userId: number;
  liteMode: boolean;
  sendAction: (act: string, val?: string | number) => void;
}) {
  const players = state.players || [];
  const isMyTurn = !state.is_finished && state.current_player_id === userId;
  const opponents = players.filter((p) => p.is_alive && p.user_id !== userId);
  const inv = [...new Set(state.my_inventory || [])];
  const isLiveShake = !liteMode && state.last_shot?.shell === "live";

  return (
    <motion.div
      key={`shake_${state.last_shot?.seq ?? 0}`}
      animate={isLiveShake ? { x: [0, -5, 5, -3, 0], y: [0, 3, -3, 1, 0] } : { x: 0, y: 0 }}
      transition={{ duration: 0.4 }}
      className="space-y-3"
    >
      <Card>
        <ShotgunStage
          lastShot={state.last_shot ?? null}
          sawActive={Boolean(state.saw_active)}
          liteMode={liteMode}
        />
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-400">
          <span>
            Raund #{state.round_num} · Qolgan o‘q:{" "}
            <strong className="text-zinc-100">{state.shells_left}</strong> ({state.live_initial} haqiqiy /{" "}
            {state.blank_initial} bo‘sh)
          </span>
          {state.saw_active && (
            <Badge variant="warning">
              <Scissors className="h-3 w-3" />
              Arra 2x
            </Badge>
          )}
        </div>
        <p className="mt-2 text-xs leading-relaxed text-zinc-200">{stripHtml(state.last_event)}</p>
      </Card>

      <Card className="space-y-1.5">
        {players.map((p) => {
          const active = p.is_alive && p.user_id === state.current_player_id;
          return (
            <div
              key={p.user_id}
              className={cn(
                "flex items-center justify-between rounded-xl border px-3 py-2 text-xs transition",
                !p.is_alive
                  ? "border-zinc-800/50 bg-zinc-950/30 opacity-45 line-through"
                  : active
                  ? "border-zinc-100 bg-zinc-800/60"
                  : "border-zinc-800 bg-zinc-950/50"
              )}
            >
              <div className="flex items-center gap-1.5 font-medium">
                {!p.is_alive ? (
                  <Skull className="h-3.5 w-3.5 text-zinc-500" />
                ) : active ? (
                  <Crosshair className="h-3.5 w-3.5 text-zinc-100" />
                ) : null}
                <span>{p.name}</span>
                {p.cuffed && <Badge variant="warning">Kishan</Badge>}
              </div>
              <div className="flex items-center gap-2 text-zinc-300">
                <span className="inline-flex items-center gap-1 font-semibold">
                  <Heart className="h-3.5 w-3.5 text-red-500" />
                  {p.hp}/{p.max_hp}
                </span>
                <span className="text-zinc-500">·</span>
                <span className="max-w-[120px] truncate text-zinc-400">
                  {(p.items || []).join(", ") || "yo‘q"}
                </span>
              </div>
            </div>
          );
        })}
      </Card>

      <Card>
        {state.is_finished ? (
          <p className="text-center text-sm font-semibold">O‘yin yakunlandi</p>
        ) : isMyTurn ? (
          <div>
            <p className="mb-2.5 text-xs font-semibold text-zinc-300">Sizning navbatingiz</p>
            <div className="grid grid-cols-2 gap-2">
              <Button
                variant="default"
                leftIcon={<Crosshair />}
                onClick={() => sendAction("ss")}
              >
                O‘zimga otish
              </Button>
              {opponents.map((o) => (
                <Button
                  key={o.user_id}
                  variant="destructive"
                  leftIcon={<Crosshair />}
                  onClick={() => sendAction("st", o.user_id)}
                >
                  {o.name} ga otish
                </Button>
              ))}
              {inv.includes("magnifier") && (
                <Button
                  variant="outline"
                  className="border-sky-500/40 text-sky-300 hover:bg-sky-500/10"
                  leftIcon={<Search />}
                  onClick={() => sendAction("it", "magnifier")}
                >
                  Lupa (ko‘rish)
                </Button>
              )}
              {inv.includes("medkit") && (
                <Button
                  variant="success"
                  leftIcon={<Pill />}
                  onClick={() => sendAction("it", "medkit")}
                >
                  Dori (+1 jon)
                </Button>
              )}
              {inv.includes("saw") && (
                <Button
                  variant="warning"
                  leftIcon={<Scissors />}
                  onClick={() => sendAction("it", "saw")}
                >
                  Arra (2x zarar)
                </Button>
              )}
              {inv.includes("handcuffs") &&
                opponents
                  .filter((o) => !o.cuffed)
                  .map((o) => (
                    <Button
                      key={`cf_${o.user_id}`}
                      variant="secondary"
                      className="border-violet-500/40 text-violet-300 hover:bg-violet-500/10"
                      leftIcon={<Link2 />}
                      onClick={() => sendAction("cf", o.user_id)}
                    >
                      Kishan: {o.name}
                    </Button>
                  ))}
            </div>
          </div>
        ) : (
          <p className="text-center text-xs text-zinc-400">Raqib navbati kutilmoqda...</p>
        )}
      </Card>
    </motion.div>
  );
}

function AuctionView({
  state,
  sendAction,
}: {
  state: WebAppState;
  sendAction: (act: string, val?: string | number) => void;
}) {
  return (
    <div className="space-y-3">
      <Card>
        <div className="mb-2 flex items-center justify-between">
          <span className="inline-flex items-center gap-1.5 text-sm font-semibold">
            <Gavel className="h-4 w-4 text-amber-400" />
            Lot {state.lot_num}/{state.lot_total}
          </span>
          <Badge variant="warning">
            <Coins className="h-3 w-3" />
            {state.current_bid} tanga
          </Badge>
        </div>
        <p className="text-xs italic text-zinc-300">«{state.clue}»</p>
        <p className="mt-2 text-xs text-zinc-400">
          Yetakchi: <strong className="text-zinc-100">{state.highest_bidder_name || "Yo‘q"}</strong>
        </p>
      </Card>

      <Card className="space-y-1.5">
        {(state.players || []).map((p) => (
          <div
            key={p.user_id}
            className="flex items-center justify-between rounded-xl border border-zinc-800 bg-zinc-950/50 px-3 py-2 text-xs"
          >
            <span>
              {p.name} {p.passed && <span className="text-zinc-500">(O‘tkazdi)</span>}
            </span>
            <span className="font-semibold text-zinc-200">{p.balance} tanga</span>
          </div>
        ))}
      </Card>

      <Card>
        {state.revealing || state.is_finished ? (
          <p className="text-center text-sm font-semibold">
            {state.is_finished ? "Auksion yakunlandi" : "Qutilar ochilmoqda..."}
          </p>
        ) : (
          <div className="grid grid-cols-2 gap-2">
            <Button
              variant="outline"
              className="border-emerald-500/40 text-emerald-300 hover:bg-emerald-500/10"
              leftIcon={<Plus />}
              onClick={() => sendAction("b", "50")}
            >
              +50
            </Button>
            <Button
              variant="default"
              leftIcon={<TrendingUp />}
              onClick={() => sendAction("b", "100")}
            >
              +100
            </Button>
            <Button
              variant="warning"
              leftIcon={<Coins />}
              onClick={() => sendAction("b", "250")}
            >
              +250
            </Button>
            <Button
              variant="secondary"
              leftIcon={<SkipForward />}
              onClick={() => sendAction("p")}
            >
              O‘tkazish
            </Button>
          </div>
        )}
      </Card>
    </div>
  );
}

function VaultView({
  state,
  sendAction,
}: {
  state: WebAppState;
  sendAction: (act: string, val?: string | number) => void;
}) {
  return (
    <div className="space-y-3">
      <Card>
        <div className="mb-1 flex items-center justify-between">
          <span className="inline-flex items-center gap-1.5 text-sm font-semibold">
            <Lock className="h-4 w-4 text-emerald-400" />
            Raund {state.round_num}/{state.max_rounds}
          </span>
          <Badge variant="success">
            <Coins className="h-3 w-3" />
            {state.vault_gold} tanga
          </Badge>
        </div>
        <div className="mt-2 flex items-center justify-between text-xs text-zinc-400">
          <span className="inline-flex items-center gap-1">
            <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
            Signalizatsiya xavfi
          </span>
          <span className="font-semibold text-zinc-200">{state.alarm_pct}%</span>
        </div>
        <Progress value={state.alarm_pct || 0} />
        <p className="mt-2 text-xs text-zinc-300">{stripHtml(state.last_event)}</p>
      </Card>

      <Card className="space-y-1.5">
        {(state.players || []).map((p) => (
          <div
            key={p.user_id}
            className="flex items-center justify-between rounded-xl border border-zinc-800 bg-zinc-950/50 px-3 py-2 text-xs"
          >
            <span>{p.name}</span>
            <span className="text-zinc-300">
              {p.is_alive ? "Seyfda" : `Qochdi (${p.secured_gold} tanga)`}
            </span>
          </div>
        ))}
      </Card>

      <Card>
        {state.is_finished ? (
          <p className="text-center text-sm font-semibold">O‘yin yakunlandi</p>
        ) : state.phase === "betrayal" ? (
          <div className="grid grid-cols-2 gap-2">
            <Button variant="success" leftIcon={<Sparkles />} onClick={() => sendAction("sp")}>
              Bo‘lishish
            </Button>
            <Button variant="destructive" leftIcon={<ShieldAlert />} onClick={() => sendAction("st")}>
              O‘g‘irlash
            </Button>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-2">
            <Button variant="success" leftIcon={<LogOut />} onClick={() => sendAction("esc")}>
              Qochish
            </Button>
            <Button variant="warning" leftIcon={<Lock />} onClick={() => sendAction("stay")}>
              Qolish
            </Button>
          </div>
        )}
      </Card>
    </div>
  );
}

interface AdminUserRow {
  user_id: number;
  full_name: string;
  username: string | null;
  total_score: number;
  total_coins: number;
}

interface AdminSummary {
  total_users: number;
  total_groups: number;
  total_matches: number;
  users: AdminUserRow[];
}

function AdminView({ userId }: { userId: number }) {
  const [data, setData] = useState<AdminSummary | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");

  async function fetchUsers() {
    setLoading(true);
    setError("");
    try {
      const resp = await fetch(`/api/admin/users?user_id=${userId || 0}`);
      if (!resp.ok) {
        setError(resp.status === 403 ? "Sizda admin ruxsati yo‘q." : "Yuklashda xatolik.");
        setData(null);
      } else {
        setData(await resp.json());
      }
    } catch {
      setError("Server bilan aloqa uzildi.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchUsers();
  }, [userId]);

  if (loading && !data) {
    return (
      <div className="flex min-h-64 w-full flex-col items-center justify-center gap-3 rounded-2xl border border-zinc-800/90 bg-zinc-900/90 p-6">
        <Diamond className="h-10 w-10 text-zinc-100" />
        <p className="text-xs text-zinc-400">Admin ma’lumotlari yuklanmoqda...</p>
      </div>
    );
  }

  if (error) {
    return (
      <Card className="text-center">
        <ShieldAlert className="mx-auto mb-2 h-6 w-6 text-red-400" />
        <p className="text-sm font-medium text-red-300">{error}</p>
      </Card>
    );
  }

  const q = query.trim().toLowerCase();
  const filtered = (data?.users || []).filter(
    (u) =>
      !q ||
      u.full_name.toLowerCase().includes(q) ||
      (u.username && u.username.toLowerCase().includes(q)) ||
      String(u.user_id).includes(q)
  );

  return (
    <div className="space-y-3">
      <Card>
        <div className="mb-3 flex items-center justify-between">
          <span className="inline-flex items-center gap-1.5 text-sm font-semibold">
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
            Admin Panel
          </span>
          <Button
            variant="secondary"
            size="sm"
            loading={loading}
            leftIcon={<RefreshCw />}
            onClick={fetchUsers}
          >
            Yangilash
          </Button>
        </div>

        <div className="grid grid-cols-3 gap-2 text-center">
          <div className="rounded-xl border border-zinc-800 bg-zinc-950/60 p-2.5">
            <Users className="mx-auto mb-1 h-4 w-4 text-sky-400" />
            <div className="text-base font-bold">{data?.total_users ?? 0}</div>
            <div className="text-[11px] text-zinc-400">Foydalanuvchi</div>
          </div>
          <div className="rounded-xl border border-zinc-800 bg-zinc-950/60 p-2.5">
            <Lock className="mx-auto mb-1 h-4 w-4 text-emerald-400" />
            <div className="text-base font-bold">{data?.total_groups ?? 0}</div>
            <div className="text-[11px] text-zinc-400">Guruh</div>
          </div>
          <div className="rounded-xl border border-zinc-800 bg-zinc-950/60 p-2.5">
            <Trophy className="mx-auto mb-1 h-4 w-4 text-amber-400" />
            <div className="text-base font-bold">{data?.total_matches ?? 0}</div>
            <div className="text-[11px] text-zinc-400">O‘yinlar</div>
          </div>
        </div>
      </Card>

      <Card>
        <div className="mb-2.5 flex items-center gap-2 rounded-xl border border-zinc-800 bg-zinc-950 px-3 py-2">
          <Search className="h-3.5 w-3.5 text-zinc-500" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ism, @username yoki ID bo‘yicha qidirish..."
            className="w-full bg-transparent text-xs text-zinc-100 placeholder-zinc-500 outline-none"
          />
        </div>

        <p className="mb-2 text-[11px] text-zinc-400">
          Noyob foydalanuvchilar ro‘yxati ({filtered.length} ta):
        </p>
        <div className="max-h-96 space-y-1.5 overflow-y-auto pr-1">
          {filtered.map((u, idx) => (
            <div
              key={u.user_id}
              className="flex items-center justify-between rounded-xl border border-zinc-800 bg-zinc-950/50 px-3 py-2 text-xs"
            >
              <div className="min-w-0">
                <div className="truncate font-medium text-zinc-100">
                  {idx + 1}. {u.full_name}
                </div>
                <div className="text-[11px] text-zinc-500">
                  {u.username ? `@${u.username} · ` : ""}ID: {u.user_id}
                </div>
              </div>
              <div className="shrink-0 text-right text-[11px] text-zinc-300">
                <div>{u.total_score} ball</div>
                <div className="text-zinc-500">{u.total_coins} tanga</div>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
