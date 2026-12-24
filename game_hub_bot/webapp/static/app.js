(() => {
  const { useState, useEffect, useRef } = React;
  const html = htm.bind(React.createElement);

  const tg = window.Telegram && window.Telegram.WebApp;
  if (tg) {
    tg.ready();
    tg.expand();
  }

  const params = new URLSearchParams(window.location.search);
  const initialChatId = Number(params.get("chat_id") || (tg?.initDataUnsafe?.start_param || 0));
  const initialUserId = Number(params.get("user_id") || (tg?.initDataUnsafe?.user?.id || 0));

  const cores = navigator.hardwareConcurrency || 4;
  const mem = navigator.deviceMemory || 4;
  const defaultLite = cores <= 4 || mem <= 2;

  // Zero-KB Web Audio API sound synthesizer
  let audioCtx = null;
  function playSound(kind, enabled) {
    if (!enabled) return;
    try {
      audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      const now = audioCtx.currentTime;
      if (kind === "live") {
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(150, now);
        osc.frequency.exponentialRampToValueAtTime(32, now + 0.35);
        gain.gain.setValueAtTime(0.28, now);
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
    } catch (_) {}
  }

  function stripHtml(str) {
    return String(str || "").replace(/<[^>]*>/g, "");
  }

  // Realistic 2D Pump-Action Shotgun SVG Component
  function ShotgunSvg({ animClass }) {
    return html`
      <div className=${`gun-stage ${animClass}`}>
        <div className="gun-wrap">
          <svg className="gun-svg" viewBox="0 0 320 105" fill="none" xmlns="http://www.w3.org/2000/svg">
            <defs>
              <linearGradient id="metalDark" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#64748b"/>
                <stop offset="45%" stopColor="#334155"/>
                <stop offset="100%" stopColor="#0f172a"/>
              </linearGradient>
              <linearGradient id="barrelGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#94a3b8"/>
                <stop offset="35%" stopColor="#475569"/>
                <stop offset="100%" stopColor="#1e293b"/>
              </linearGradient>
              <linearGradient id="woodGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#9a3412"/>
                <stop offset="50%" stopColor="#7c2d12"/>
                <stop offset="100%" stopColor="#431407"/>
              </linearGradient>
            </defs>
            <!-- Wooden Stock -->
            <path d="M12 66 L76 46 L86 58 L46 84 L12 80 Z" fill="url(#woodGrad)" stroke="#290f05" strokeWidth="1.5"/>
            <rect x="8" y="64" width="6" height="17" rx="2" fill="#18181b"/>
            <!-- Receiver -->
            <rect x="74" y="34" width="74" height="24" rx="3" fill="url(#metalDark)" stroke="#0f172a" strokeWidth="1.5"/>
            <!-- Ejection Port & Bolt -->
            <rect x="104" y="37" width="26" height="8" rx="1.5" fill="#09090b"/>
            <rect x="106" y="38.5" width="16" height="5" rx="1" fill="#94a3b8"/>
            <!-- Trigger Guard & Trigger -->
            <path d="M84 58 L108 58 C110 70 104 75 94 75 C84 75 82 68 84 58 Z" fill="none" stroke="#64748b" strokeWidth="3"/>
            <path d="M97 58 C95 64 93 67 90 69" stroke="#cbd5e1" strokeWidth="2.5" strokeLinecap="round"/>
            <!-- Main Barrel & Front Sight -->
            <rect x="146" y="32" width="156" height="11" rx="2" fill="url(#barrelGrad)" stroke="#1e293b" strokeWidth="1"/>
            <rect x="294" y="28" width="4" height="4" rx="1" fill="#facc15"/>
            <!-- Magazine Tube -->
            <rect x="146" y="45" width="132" height="9" rx="2" fill="url(#metalDark)"/>
            <!-- Ribbed Pump Forend -->
            <rect x="168" y="43" width="62" height="15" rx="3" fill="url(#woodGrad)" stroke="#290f05" strokeWidth="1.2"/>
            <line x1="178" y1="45" x2="178" y2="56" stroke="#431407" strokeWidth="2"/>
            <line x1="188" y1="45" x2="188" y2="56" stroke="#431407" strokeWidth="2"/>
            <line x1="198" y1="45" x2="198" y2="56" stroke="#431407" strokeWidth="2"/>
            <line x1="208" y1="45" x2="208" y2="56" stroke="#431407" strokeWidth="2"/>
            <line x1="218" y1="45" x2="218" y2="56" stroke="#431407" strokeWidth="2"/>
          </svg>
          <div className="muzzle-flash"></div>
          <div className="smoke-puff"></div>
          <div className="shell-casing"></div>
        </div>
      </div>
    `;
  }

  function App() {
    const [userId, setUserId] = useState(initialUserId);
    const [state, setState] = useState(null);
    const [connected, setConnected] = useState(false);
    const [liteMode, setLiteMode] = useState(defaultLite);
    const [soundOn, setSoundOn] = useState(true);
    const [toast, setToast] = useState("");
    const [animKey, setAnimKey] = useState({ seq: 0, cls: "" });
    const wsRef = useRef(null);
    const lastSeqRef = useRef(0);
    const soundRef = useRef(soundOn);
    soundRef.current = soundOn;

    useEffect(() => {
      document.body.classList.toggle("lite", liteMode);
    }, [liteMode]);

    function showToast(msg) {
      setToast(msg);
      clearTimeout(showToast._t);
      showToast._t = setTimeout(() => setToast(""), 2600);
    }

    useEffect(() => {
      if (!initialChatId) return;
      let stopped = false;
      function connect() {
        if (stopped) return;
        const proto = window.location.protocol === "https:" ? "wss" : "ws";
        const ws = new WebSocket(`${proto}://${window.location.host}/ws/${initialChatId}/${userId || 0}`);
        wsRef.current = ws;
        ws.onopen = () => setConnected(true);
        ws.onclose = () => {
          setConnected(false);
          if (!stopped) setTimeout(connect, 2000);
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
            const kind = data.last_shot.shell === "live" ? "live" : "blank";
            playSound(kind, soundRef.current);
            setAnimKey({ seq: data.last_shot.seq, cls: kind === "live" ? "animate-live" : "animate-blank" });
          }
          setState(data);
        };
      }
      connect();
      return () => {
        stopped = true;
        if (wsRef.current) wsRef.current.close();
      };
    }, [userId]);

    function sendAction(act, val = "") {
      playSound("click", soundOn);
      if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ act, val: String(val) }));
      }
    }

    let content = null;
    if (!initialChatId) {
      content = html`<div className="card center"><p className="card-desc">Guruh ID topilmadi. Botdagi tugma orqali oching.</p></div>`;
    } else if (!state) {
      content = html`<div className="card center"><p className="card-desc">Ulanmoqda...</p></div>`;
    } else if (state.status === "idle") {
      content = html`
        <div className="card center">
          <p className="card-title">Faol o‘yin yo‘q</p>
          <p className="card-desc">Guruhda /play buyrug‘ini bering va «Qo‘shilish»ni bosing.</p>
        </div>
      `;
    } else if (!userId && Array.isArray(state.players) && state.players.length > 0) {
      content = html`
        <div className="card">
          <p className="card-title">O‘zingizni tanlang</p>
          <p className="card-desc">Qaysi o‘yinchi sifatida o‘ynaysiz?</p>
          <div className="btn-grid">
            ${state.players.map((p) => html`
              <button key=${p.user_id} className="btn secondary full" onClick=${() => setUserId(p.user_id)}>${p.name}</button>
            `)}
          </div>
        </div>
      `;
    } else if (state.status === "lobby") {
      const isHost = state.host_id === userId;
      const inLobby = (state.players || []).some((p) => p.user_id === userId);
      content = html`
        <div className="card">
          <p className="card-title">${state.game_name} — Lobbi</p>
          <p className="card-desc">O‘yinchilar (${state.players.length}/${state.max_players}, kamida ${state.min_players} ta). Chatda «Qo‘shilish» tugmasi orqali qo‘shilish mumkin.</p>
          ${state.players.map((p, idx) => html`
            <div key=${p.user_id} className="player-row">
              <span>${idx + 1}. ${p.name}</span>
              ${p.user_id === state.host_id ? html`<span className="badge ok">Egasi</span>` : null}
            </div>
          `)}
          <div className="btn-grid" style=${{ marginTop: "14px" }}>
            ${isHost ? html`<button className="btn primary full" onClick=${() => sendAction("lobby_start")}>O‘yinni boshlash</button>` : null}
            ${inLobby ? html`<button className="btn secondary" onClick=${() => sendAction("lobby_leave")}>Chiqish</button>` : null}
            ${isHost ? html`<button className="btn destructive" onClick=${() => sendAction("lobby_cancel")}>Bekor qilish</button>` : null}
          </div>
        </div>
      `;
    } else if (state.game_code === "buckshot") {
      const isMyTurn = !state.is_finished && state.current_player_id === userId;
      const opponents = (state.players || []).filter((p) => p.is_alive && p.user_id !== userId);
      const inv = [...new Set(state.my_inventory || [])];
      const itemLabels = {
        magnifier: "Lupa (o‘qni ko‘rish)",
        medkit: "Dori (+1 jon)",
        saw: "Arra (2x zarar)",
      };
      const shakeCls = !liteMode && animKey.cls === "animate-live" ? "screen-shake" : "";

      content = html`
        <div className=${shakeCls} key=${animKey.seq}>
          <div className="card">
            <${ShotgunSvg} animClass=${animKey.cls} />
            <div className="muted">
              Raund #${state.round_num} · Qolgan o‘q: <b>${state.shells_left}</b> (${state.live_initial} haqiqiy / ${state.blank_initial} bo‘sh)
              ${state.saw_active ? html` · <span className="badge warn">Arra 2x</span>` : null}
            </div>
            <p className="card-desc" style=${{ marginTop: "8px", marginBottom: 0, color: "#e4e4e7" }}>
              ${stripHtml(state.last_event)}
            </p>
          </div>

          <div className="card">
            ${(state.players || []).map((p) => html`
              <div key=${p.user_id} className=${`player-row ${!p.is_alive ? "dead" : p.user_id === state.current_player_id ? "turn" : ""}`}>
                <span>${p.name} ${p.cuffed ? "(Kishan)" : ""}</span>
                <span><b>${p.hp}/${p.max_hp} jon</b> · ${(p.items || []).join(", ") || "yo‘q"}</span>
              </div>
            `)}
          </div>

          <div className="card">
            ${state.is_finished ? html`
              <div className="center"><b>O‘yin yakunlandi!</b></div>
            ` : isMyTurn ? html`
              <p className="card-title">Sizning navbatingiz</p>
              <div className="btn-grid">
                <button className="btn primary" onClick=${() => sendAction("ss")}>O‘zimga otish</button>
                ${opponents.map((o) => html`
                  <button key=${o.user_id} className="btn destructive" onClick=${() => sendAction("st", o.user_id)}>${o.name} ga otish</button>
                `)}
                ${inv.filter((c) => c !== "handcuffs").map((c) => html`
                  <button key=${c} className="btn secondary" onClick=${() => sendAction("it", c)}>${itemLabels[c] || c}</button>
                `)}
                ${inv.includes("handcuffs") ? opponents.filter((o) => !o.cuffed).map((o) => html`
                  <button key=${`cf_${o.user_id}`} className="btn warn" onClick=${() => sendAction("cf", o.user_id)}>Kishan: ${o.name}</button>
                `) : null}
              </div>
            ` : html`
              <div className="center muted">Navbat kutilmoqda...</div>
            `}
          </div>
        </div>
      `;
    } else if (state.game_code === "auction") {
      content = html`
        <div>
          <div className="card">
            <p className="card-title">Lot ${state.lot_num}/${state.lot_total}</p>
            <p className="card-desc">«${state.clue}»</p>
            <div>Hozirgi stavka: <b>${state.current_bid} tanga</b> (${state.highest_bidder_name || "Yo‘q"})</div>
          </div>
          <div className="card">
            ${(state.players || []).map((p) => html`
              <div key=${p.user_id} className="player-row">
                <span>${p.name} ${p.passed ? "(O‘tkazdi)" : ""}</span>
                <b>${p.balance} tanga</b>
              </div>
            `)}
          </div>
          <div className="card">
            ${state.revealing || state.is_finished ? html`
              <div className="center"><b>${state.is_finished ? "Auksion yakunlandi!" : "Qutilar ochilmoqda..."}</b></div>
            ` : html`
              <div className="btn-grid">
                <button className="btn primary" onClick=${() => sendAction("b", "50")}>+50</button>
                <button className="btn primary" onClick=${() => sendAction("b", "100")}>+100</button>
                <button className="btn warn" onClick=${() => sendAction("b", "250")}>+250</button>
                <button className="btn secondary" onClick=${() => sendAction("p")}>O‘tkazish</button>
              </div>
            `}
          </div>
        </div>
      `;
    } else if (state.game_code === "vault") {
      content = html`
        <div>
          <div className="card">
            <p className="card-title">Raund ${state.round_num}/${state.max_rounds} · Seyf: ${state.vault_gold} tanga</p>
            <div className="muted">Signalizatsiya xavfi: ${state.alarm_pct}%</div>
            <div className="risk-bar"><div className="risk-fill" style=${{ width: `${state.alarm_pct}%` }}></div></div>
            <p className="card-desc" style=${{ marginBottom: 0 }}>${stripHtml(state.last_event)}</p>
          </div>
          <div className="card">
            ${(state.players || []).map((p) => html`
              <div key=${p.user_id} className="player-row">
                <span>${p.name}</span>
                <span>${p.is_alive ? "Seyfda" : `Qochdi (${p.secured_gold} tanga)`}</span>
              </div>
            `)}
          </div>
          <div className="card">
            ${state.is_finished ? html`
              <div className="center"><b>O‘yin yakunlandi!</b></div>
            ` : state.phase === "betrayal" ? html`
              <div className="btn-grid">
                <button className="btn success" onClick=${() => sendAction("sp")}>Bo‘lishish</button>
                <button className="btn destructive" onClick=${() => sendAction("st")}>O‘g‘irlash</button>
              </div>
            ` : html`
              <div className="btn-grid">
                <button className="btn success" onClick=${() => sendAction("esc")}>Qochish (xavfsiz)</button>
                <button className="btn warn" onClick=${() => sendAction("stay")}>Qolish (tavakkal)</button>
              </div>
            `}
          </div>
        </div>
      `;
    }

    return html`
      <div className="app">
        <header className="topbar">
          <div className="brand">
            <span>${state?.game_name || "Noi Play"}</span>
            <span className=${`badge ${connected ? "ok" : ""}`}>${connected ? "Jonli" : "Ulanmoqda"}</span>
          </div>
          <div className="toggles">
            <button className="icon-btn" onClick=${() => setSoundOn((v) => !v)} title="Ovoz">${soundOn ? "🔊" : "🔇"}</button>
            <button className=${`icon-btn ${liteMode ? "active" : ""}`} onClick=${() => {
              setLiteMode((v) => !v);
              showToast(!liteMode ? "Yengil rejim yoqildi" : "Animatsiyalar yoqildi");
            }} title="Yengil rejim">⚡</button>
          </div>
        </header>
        ${toast ? html`<div className="toast">${toast}</div>` : null}
        ${content}
      </div>
    `;
  }

  ReactDOM.createRoot(document.getElementById("root")).render(html`<${App} />`);
})();
