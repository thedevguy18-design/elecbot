import React, { useEffect, useState } from "react";
import { CheckCircle2, ExternalLink, RefreshCw, Send, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Button } from "./ui/button";
import {
  fetchTelegramStatus,
  refreshTelegramSubs,
  sendTelegramTest,
  unsubscribeTelegram,
} from "../lib/api";

/**
 * Telegram bot setup + subscriber management.
 * User clicks "Open Bot" → sends /start → we auto-detect chat_id.
 */
export default function TelegramCard() {
  const [status, setStatus] = useState(null);
  const [refreshing, setRefreshing] = useState(false);
  const [sending, setSending] = useState(false);

  const load = async () => {
    try { setStatus(await fetchTelegramStatus()); } catch (e) { /* ignore */ }
  };

  useEffect(() => {
    load();
    const id = setInterval(load, 10000);
    return () => clearInterval(id);
  }, []);

  const onRefresh = async () => {
    setRefreshing(true);
    try {
      const r = await refreshTelegramSubs();
      if (r.new_subscribers > 0) {
        toast.success(`Connected · ${r.new_subscribers} new subscriber(s)`);
      } else {
        toast("No new subscribers yet", { description: "Open the bot in Telegram and press Start." });
      }
      await load();
    } catch {
      toast.error("Refresh failed");
    } finally {
      setRefreshing(false);
    }
  };

  const onTest = async () => {
    setSending(true);
    try {
      const r = await sendTelegramTest();
      toast.success(`Test alert sent to ${r.sent} chat(s)`);
    } catch {
      toast.error("Test failed");
    } finally {
      setSending(false);
    }
  };

  const onRemove = async (chat_id) => {
    await unsubscribeTelegram(chat_id);
    toast("Subscriber removed");
    await load();
  };

  if (!status) {
    return <div className="surface rounded-sm p-4 text-slate-500 text-xs">Loading Telegram…</div>;
  }

  if (!status.bot_configured) {
    return (
      <div className="surface rounded-sm p-4">
        <div className="overline mb-2">Telegram alerts</div>
        <p className="text-xs text-slate-400">
          Bot not configured. Add <span className="font-mono-num text-white">TELEGRAM_BOT_TOKEN</span> to backend env.
        </p>
      </div>
    );
  }

  const botUrl = status.bot_username ? `https://t.me/${status.bot_username}` : null;

  return (
    <div className="surface rounded-sm p-4" data-testid="telegram-card">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Send size={13} strokeWidth={1.75} className="text-brand-blue" />
          <span className="overline">Telegram alerts</span>
        </div>
        {status.subscriber_count > 0 && (
          <span className="chip chip-green">
            <CheckCircle2 size={10} strokeWidth={2.5} /> {status.subscriber_count} live
          </span>
        )}
      </div>

      {status.subscriber_count === 0 && (
        <>
          <p className="text-xs text-slate-400 leading-relaxed mb-3">
            Open the bot, press <span className="text-white font-semibold">Start</span>, then click <span className="text-white">"I've started"</span> below — your chat ID is captured automatically.
          </p>
          <a
            href={botUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center justify-between gap-2 rounded-sm border border-brand-blue/30 bg-brand-blue/5 px-3 py-2 mb-2 hover:bg-brand-blue/10 transition-colors duration-200"
            data-testid="tg-bot-link"
          >
            <span className="font-mono-num text-sm text-white">@{status.bot_username}</span>
            <ExternalLink size={13} strokeWidth={1.75} className="text-brand-blue" />
          </a>
          <Button
            className="w-full rounded-sm h-9 bg-brand-green/10 hover:bg-brand-green/20 border border-brand-green/30 text-brand-green font-mono-num text-xs"
            onClick={onRefresh}
            disabled={refreshing}
            data-testid="tg-refresh-btn"
          >
            <RefreshCw size={12} strokeWidth={2} className={`mr-1.5 ${refreshing ? "animate-spin" : ""}`} />
            {refreshing ? "Checking…" : "I've started · Connect"}
          </Button>
        </>
      )}

      {status.subscriber_count > 0 && (
        <>
          <div className="flex flex-col gap-1.5 mb-3 max-h-[140px] overflow-y-auto">
            {status.subscribers.filter(s => s.enabled).map((s) => (
              <div key={s.chat_id} className="flex items-center justify-between px-2 py-1.5 surface-2 rounded-sm">
                <div className="min-w-0">
                  <div className="text-xs text-white truncate">{s.first_name || "(no name)"}</div>
                  <div className="text-[10px] text-slate-500 font-mono-num truncate">
                    {s.username ? `@${s.username}` : s.chat_id}
                  </div>
                </div>
                <button
                  onClick={() => onRemove(s.chat_id)}
                  className="text-slate-500 hover:text-brand-red transition-colors duration-200"
                  title="Remove"
                  data-testid={`tg-remove-${s.chat_id}`}
                >
                  <Trash2 size={12} strokeWidth={1.75} />
                </button>
              </div>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-2">
            <Button
              variant="ghost"
              size="sm"
              className="rounded-sm h-8 text-xs bg-transparent border border-border hover:bg-[#1a1d24] text-slate-300"
              onClick={onTest}
              disabled={sending}
              data-testid="tg-test-btn"
            >
              <Send size={11} strokeWidth={2} className="mr-1" /> {sending ? "Sending…" : "Test alert"}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              className="rounded-sm h-8 text-xs bg-transparent border border-border hover:bg-[#1a1d24] text-slate-300"
              onClick={onRefresh}
              disabled={refreshing}
              data-testid="tg-refresh-btn"
            >
              <RefreshCw size={11} strokeWidth={2} className={`mr-1 ${refreshing ? "animate-spin" : ""}`} /> Refresh
            </Button>
          </div>
        </>
      )}
    </div>
  );
}
