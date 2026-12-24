import React from "react";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function Card({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-zinc-800/90 bg-zinc-900/90 p-4 shadow-lg shadow-black/40 backdrop-blur-sm",
        className
      )}
    >
      {children}
    </div>
  );
}

type ButtonVariant = "default" | "destructive" | "outline" | "secondary" | "success" | "warning";

export function Button({
  variant = "default",
  className,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
}) {
  const variants: Record<ButtonVariant, string> = {
    default:
      "bg-zinc-50 text-zinc-950 hover:bg-zinc-200 shadow-sm shadow-white/10",
    destructive:
      "bg-red-600 text-white hover:bg-red-500 shadow-sm shadow-red-900/40",
    success:
      "bg-emerald-600 text-white hover:bg-emerald-500 shadow-sm shadow-emerald-900/40",
    warning:
      "bg-amber-600 text-white hover:bg-amber-500 shadow-sm shadow-amber-900/40",
    secondary:
      "bg-zinc-800 text-zinc-100 border border-zinc-700/70 hover:bg-zinc-700",
    outline:
      "bg-transparent text-zinc-100 border border-zinc-800 hover:bg-zinc-800/60",
  };

  return (
    <button
      className={cn(
        "inline-flex h-10 items-center justify-center gap-2 rounded-xl px-3.5 text-sm font-medium transition-all duration-150 active:scale-[0.97] disabled:pointer-events-none disabled:opacity-45",
        variants[variant],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

type BadgeVariant = "default" | "success" | "warning" | "destructive";

export function Badge({
  variant = "default",
  className,
  children,
}: {
  variant?: BadgeVariant;
  className?: string;
  children: React.ReactNode;
}) {
  const variants: Record<BadgeVariant, string> = {
    default: "bg-zinc-800 text-zinc-300 border-zinc-700/80",
    success: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    warning: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    destructive: "bg-red-500/15 text-red-400 border-red-500/30",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium",
        variants[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

export function Progress({ value, className }: { value: number; className?: string }) {
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div className={cn("h-2.5 w-full overflow-hidden rounded-full bg-zinc-800", className)}>
      <div
        className="h-full rounded-full bg-gradient-to-r from-emerald-500 via-amber-500 to-red-500 transition-all duration-500"
        style={{ width: `${clamped}%` }}
      />
    </div>
  );
}
