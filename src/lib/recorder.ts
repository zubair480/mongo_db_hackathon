/**
 * Browser mic capture for the live interview transcript.
 *
 * Records in fixed-length slices rather than one long take, so each slice can
 * be transcribed and appended while the engineer is still talking — that is
 * what makes the transcript look live. One long recording would produce a
 * single wall of text at the end.
 *
 * MediaRecorder emits webm/opus on Chrome and Edge; the content type is passed
 * through to the backend because Scribe rejects mislabelled uploads.
 */

export type ChunkHandler = (blob: Blob) => void;

export type Recorder = {
  stop: () => void;
  mimeType: string;
};

function pickMimeType(): string {
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/ogg;codecs=opus",
    "audio/mp4",
  ];
  for (const t of candidates) {
    if (typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported(t)) return t;
  }
  return "";
}

export function micSupported(): boolean {
  return (
    typeof navigator !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia &&
    typeof MediaRecorder !== "undefined"
  );
}

/**
 * Ask for the mic and start slicing. Rejects if permission is denied — the
 * caller surfaces that, because a silently dead mic is worse than an error.
 */
export async function startRecording(
  onChunk: ChunkHandler,
  sliceMs = 5000,
): Promise<Recorder> {
  if (!micSupported()) {
    throw new Error("This browser has no microphone API (needs https or localhost).");
  }

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { echoCancellation: true, noiseSuppression: true },
  });

  const mimeType = pickMimeType();
  let stopped = false;
  let current: MediaRecorder | null = null;
  let timer: number | undefined;

  /**
   * Record ONE complete segment, then immediately start the next.
   *
   * Do not be tempted to use rec.start(timeslice) here. With a timeslice,
   * MediaRecorder writes the webm/ogg header into the FIRST chunk only; every
   * later chunk is a headerless fragment. Uploaded on its own it is not a
   * valid audio file, and ElevenLabs rejects it with a 400 (surfacing as a 502
   * from our backend). Stopping and restarting produces a self-contained file
   * every time, at the cost of a few ms gap between segments.
   */
  function cycle() {
    if (stopped) return;
    const rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    current = rec;
    const parts: Blob[] = [];

    rec.addEventListener("dataavailable", (e) => {
      if (e.data && e.data.size > 0) parts.push(e.data);
    });

    rec.addEventListener("stop", () => {
      const blob = new Blob(parts, { type: rec.mimeType || mimeType || "audio/webm" });
      // tiny segments are silence; skip them rather than burning an API call
      if (blob.size > 4000) onChunk(blob);
      cycle();
    });

    rec.start();
    timer = window.setTimeout(() => {
      if (rec.state !== "inactive") rec.stop();
    }, sliceMs);
  }

  cycle();

  return {
    mimeType: mimeType || "audio/webm",
    stop: () => {
      stopped = true;
      if (timer !== undefined) window.clearTimeout(timer);
      try {
        if (current && current.state !== "inactive") current.stop();
      } finally {
        stream.getTracks().forEach((t) => t.stop());
      }
    },
  };
}
