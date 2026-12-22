import { useState, useEffect, useRef } from "react";
import { Film, Download } from "lucide-react";
import { API } from "./api";

export default function Video({ active, configured }) {
  const [prompt, write] = useState(""),
    [ratio, aspect] = useState("16:9"),
    [seconds, duration] = useState(3),
    [clip, display] = useState(""),
    [error, warn] = useState(""),
    [busy, setBusy] = useState(false);
  const pending = useRef(false);
  useEffect(
    () => () => {
      if (clip) URL.revokeObjectURL(clip);
    },
    [clip],
  );
  if (!active) return null;
  async function generate() {
    if (!configured || pending.current || !prompt.trim()) return;
    if (
      !confirm(
        "Send this prompt to Google for one paid " +
          seconds +
          "s " +
          ratio +
          " Gemini Omni video? Google may bill your API account. Check current pricing first. Once sent, closing this tab will not cancel charges.",
      )
    )
      return;
    pending.current = true;
    setBusy(true);
    warn("");
    try {
      const r = await fetch(API + "/api/video", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Nexus-Paid-Video": "confirmed",
        },
        body: JSON.stringify({ prompt, ratio, seconds }),
      });
      if (!r.ok) {
        const d = await r.json();
        throw Error(
          typeof d.detail === "string"
            ? d.detail
            : "Check the video prompt and settings.",
        );
      }
      if (!r.headers.get("content-type")?.startsWith("video/mp4"))
        throw Error("No MP4 received. Check billing before retrying.");
      display(URL.createObjectURL(await r.blob()));
    } catch (e) {
      warn(
        e.message +
          " No automatic retry. Check Google usage before sending again.",
      );
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }
  return (
    <section className="panel-page video-page">
      <div className="page-heading">
        <div className="eyebrow">GOOGLE · GEMINI OMNI FLASH</div>
        <h1>Video studio</h1>
        <p>
          Create a short clip from a text prompt. Google processes the prompt
          and bills your API account.{" "}
          <a
            href="https://ai.google.dev/gemini-api/docs/pricing"
            target="_blank"
            rel="noreferrer"
          >
            Check pricing ↗
          </a>
        </p>
      </div>
      <div className="tool-card">
        {!configured && (
          <p>
            Run <b>SETUP-GEMINI.cmd</b> in the NEXUS folder and restart. Video
            requires paid Gemini API access.
          </p>
        )}
        <label htmlFor="clip-prompt">Scene, camera movement and sound</label>
        <textarea
          id="clip-prompt"
          value={prompt}
          maxLength={1600}
          rows="5"
          disabled={busy}
          onChange={(e) => write(e.target.value)}
          placeholder="An origami sailboat glides across a puddle after rain. Track it at water level. Soft raindrops."
        />
        <div className="st-actions">
          <select
            aria-label="Aspect ratio"
            value={ratio}
            disabled={busy}
            onChange={(e) => aspect(e.target.value)}
          >
            <option value="16:9">Landscape 16:9</option>
            <option value="9:16">Portrait 9:16</option>
          </select>
          <select
            aria-label="Clip duration"
            value={seconds}
            disabled={busy}
            onChange={(e) => duration(Number(e.target.value))}
          >
            {Array.from({ length: 13 }, (_, i) => (
              <option key={i} value={i + 3}>
                {i + 3} seconds
              </option>
            ))}
          </select>
        </div>
        <button
          className="primary-btn"
          disabled={!configured || busy || !prompt.trim()}
          onClick={generate}
        >
          <Film size={16} />
          {busy ? "Generating · keep NEXUS open" : "Generate paid video"}
        </button>
        {error && <p role="alert">{error}</p>}
        {clip && (
          <>
            <video controls src={clip} />
            <a href={clip} download="nexus-video.mp4">
              <Download size={15} /> Download MP4
            </a>
            <small>
              Download before refreshing or generating another clip.
            </small>
          </>
        )}
      </div>
    </section>
  );
}
