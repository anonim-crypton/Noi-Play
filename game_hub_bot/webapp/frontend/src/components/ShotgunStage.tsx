import { motion, AnimatePresence } from "framer-motion";

export interface LastShotInfo {
  seq: number;
  shooter_id: number;
  target_id: number;
  shell: "live" | "blank";
  damage: number;
  is_self: boolean;
}

export function ShotgunStage({
  lastShot,
  sawActive,
  liteMode,
}: {
  lastShot: LastShotInfo | null;
  sawActive: boolean;
  liteMode: boolean;
}) {
  const isLive = lastShot?.shell === "live";
  const seq = lastShot?.seq ?? 0;

  return (
    <div className="relative mb-3 flex h-40 w-full items-center justify-center overflow-hidden rounded-xl border border-zinc-800 bg-[radial-gradient(circle_at_50%_45%,#18181b_0%,#09090b_85%)]">
      {/* Subtle tactical grid backdrop */}
      <div
        className="pointer-events-none absolute inset-0 opacity-15"
        style={{
          backgroundImage:
            "radial-gradient(#3f3f46 1px, transparent 1px)",
          backgroundSize: "16px 16px",
        }}
      />

      <motion.div
        key={`gun_${seq}`}
        initial={{ x: 0, rotate: 0 }}
        animate={
          liteMode || seq === 0
            ? { x: 0, rotate: 0 }
            : isLive
            ? { x: [0, -26, -12, 0], rotate: [0, -7, -2.5, 0] }
            : { x: [0, -4, 0], rotate: [0, -1, 0] }
        }
        transition={{ duration: isLive ? 0.8 : 0.35, ease: [0.22, 1, 0.36, 1] }}
        className="relative flex items-center justify-center"
      >
        <svg
          className="h-24 w-72 drop-shadow-[0_10px_18px_rgba(0,0,0,0.75)]"
          viewBox="0 0 340 110"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <defs>
            <linearGradient id="receiverMetal" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#71717a" />
              <stop offset="45%" stopColor="#3f3f46" />
              <stop offset="100%" stopColor="#18181b" />
            </linearGradient>
            <linearGradient id="barrelSteel" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#a1a1aa" />
              <stop offset="35%" stopColor="#52525b" />
              <stop offset="100%" stopColor="#27272a" />
            </linearGradient>
            <linearGradient id="walnutWood" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#9a3412" />
              <stop offset="50%" stopColor="#7c2d12" />
              <stop offset="100%" stopColor="#431407" />
            </linearGradient>
          </defs>

          {/* Buttstock & recoil pad */}
          <path
            d="M14 68 L80 46 L90 60 L50 88 L14 84 Z"
            fill="url(#walnutWood)"
            stroke="#290f05"
            strokeWidth="1.5"
          />
          <rect x="9" y="66" width="6" height="19" rx="2" fill="#18181b" />

          {/* Receiver */}
          <rect
            x="78"
            y="34"
            width="78"
            height="26"
            rx="3"
            fill="url(#receiverMetal)"
            stroke="#09090b"
            strokeWidth="1.5"
          />
          {/* Ejection Port & Chrome Bolt */}
          <rect x="110" y="37" width="28" height="9" rx="1.5" fill="#09090b" />
          <rect x="112" y="39" width="18" height="5" rx="1" fill="#d4d4d8" />

          {/* Trigger Guard & Trigger */}
          <path
            d="M88 60 L114 60 C116 73 110 78 99 78 C88 78 86 70 88 60 Z"
            fill="none"
            stroke="#71717a"
            strokeWidth="3"
          />
          <path
            d="M102 60 C100 66 98 70 95 72"
            stroke="#e4e4e7"
            strokeWidth="2.5"
            strokeLinecap="round"
          />

          {/* Main Barrel (shortened visually if Sawed) */}
          <rect
            x="154"
            y="32"
            width={sawActive ? 122 : 164}
            height="11"
            rx="2"
            fill="url(#barrelSteel)"
            stroke="#18181b"
            strokeWidth="1"
          />
          {/* Front Sight Bead */}
          <rect
            x={sawActive ? 270 : 312}
            y="28"
            width="4"
            height="4"
            rx="1"
            fill="#facc15"
          />

          {/* Underbarrel Magazine Tube */}
          <rect
            x="154"
            y="45"
            width={sawActive ? 105 : 138}
            height="9"
            rx="2"
            fill="url(#receiverMetal)"
          />

          {/* Ribbed Pump Forend */}
          <rect
            x="176"
            y="43"
            width="64"
            height="15"
            rx="3"
            fill="url(#walnutWood)"
            stroke="#290f05"
            strokeWidth="1.2"
          />
          {[186, 196, 206, 216, 226].map((x) => (
            <line
              key={x}
              x1={x}
              y1="45"
              x2={x}
              y2="56"
              stroke="#431407"
              strokeWidth="2"
            />
          ))}
        </svg>

        {/* Muzzle Flash + Smoke + Ejecting Shell */}
        <AnimatePresence>
          {!liteMode && seq > 0 && isLive && (
            <>
              <motion.div
                key={`flash_${seq}`}
                initial={{ opacity: 0, scale: 0.3 }}
                animate={{ opacity: [0, 1, 0.7, 0], scale: [0.4, 1.25, 1.45, 1.7] }}
                transition={{ duration: 0.58, ease: "easeOut" }}
                className="pointer-events-none absolute -right-8 top-2 h-14 w-20 rounded-full"
                style={{
                  background:
                    "radial-gradient(ellipse at left center, #fffbeb 0%, #fde047 28%, #f97316 58%, transparent 80%)",
                }}
              />
              <motion.div
                key={`smoke_${seq}`}
                initial={{ opacity: 0, x: 0, y: 0, scale: 0.5 }}
                animate={{
                  opacity: [0, 0.65, 0],
                  x: [0, 14, 34],
                  y: [0, -14, -38],
                  scale: [0.5, 1.1, 1.9],
                }}
                transition={{ duration: 1.0, ease: "easeOut" }}
                className="pointer-events-none absolute -right-4 top-2 h-12 w-12 rounded-full"
                style={{
                  background:
                    "radial-gradient(circle, rgba(212,212,216,0.45) 0%, transparent 72%)",
                }}
              />
              <motion.div
                key={`shell_${seq}`}
                initial={{ opacity: 0, x: 0, y: 0, rotate: 0 }}
                animate={{
                  opacity: [0, 1, 1, 0],
                  x: [0, -12, -38, -62],
                  y: [0, -24, -36, 26],
                  rotate: [0, -45, -155, -280],
                }}
                transition={{ duration: 0.88, ease: [0.2, 0.8, 0.3, 1] }}
                className="pointer-events-none absolute left-[106px] top-[26px] h-2 w-5 rounded-sm"
                style={{
                  background:
                    "linear-gradient(90deg, #eab308 0%, #eab308 32%, #dc2626 32%, #991b1b 100%)",
                }}
              />
            </>
          )}
        </AnimatePresence>
      </motion.div>
    </div>
  );
}
