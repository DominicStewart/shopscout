import { useCallback, useEffect, useRef, useState } from "react";
import { RTVIEvent } from "@pipecat-ai/client-js";
import type { BotLLMTextData, TranscriptData } from "@pipecat-ai/client-js";
import { useRTVIClientEvent } from "@pipecat-ai/client-react";

interface Entry {
  role: "user" | "bot";
  text: string;
  final: boolean;
}

export default function Transcript() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const scrollRef = useRef<HTMLDivElement>(null);
  const pinnedRef = useRef(true);

  useRTVIClientEvent(
    RTVIEvent.UserTranscript,
    useCallback((data: TranscriptData) => {
      setEntries((prev) => {
        const next = [...prev];
        const last = next[next.length - 1];
        if (last?.role === "user" && !last.final) {
          next[next.length - 1] = { role: "user", text: data.text, final: data.final };
        } else {
          next.push({ role: "user", text: data.text, final: data.final });
        }
        return next;
      });
    }, []),
  );

  useRTVIClientEvent(
    RTVIEvent.BotTranscript,
    useCallback((data: BotLLMTextData) => {
      setEntries((prev) => {
        const next = [...prev];
        const last = next[next.length - 1];
        if (last?.role === "bot" && !last.final) {
          next[next.length - 1] = {
            role: "bot",
            text: `${last.text} ${data.text}`.trim(),
            final: false,
          };
        } else {
          next.push({ role: "bot", text: data.text, final: false });
        }
        return next;
      });
    }, []),
  );

  // A user turn starting closes the bot's open entry.
  useRTVIClientEvent(
    RTVIEvent.UserStartedSpeaking,
    useCallback(() => {
      setEntries((prev) =>
        prev.map((e, i) =>
          i === prev.length - 1 && e.role === "bot" ? { ...e, final: true } : e,
        ),
      );
    }, []),
  );

  const onScroll = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    pinnedRef.current = el.scrollTop + el.clientHeight >= el.scrollHeight - 24;
  }, []);

  useEffect(() => {
    if (pinnedRef.current) {
      scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight });
    }
  }, [entries]);

  if (entries.length === 0) return null;

  return (
    <section className="panel transcript-panel">
      <h2 className="transcript-title">Transcript</h2>
      <div className="transcript-scroll" ref={scrollRef} onScroll={onScroll}>
        {entries.map((e, i) => (
          <div
            key={i}
            className={`line line-${e.role}${e.final ? "" : " line-partial"}`}
          >
            <span className="line-speaker">{e.role === "user" ? "You" : "Scout"}</span>
            <p className="line-text">
              {e.text}
              {e.role === "bot" && !e.final && <span className="caret" />}
            </p>
          </div>
        ))}
      </div>
    </section>
  );
}
