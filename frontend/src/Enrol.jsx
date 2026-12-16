import { useEffect, useRef, useState } from "react";

const API = "http://127.0.0.1:8000";

// DRAFT wording. Replace with the text the ashram approves.
const CONSENT_TEXT =
  "I agree that the ashram stores my face photo and face data to mark my attendance. I understand I can ask for it to be deleted when I leave.";

const STEPS = [
  { key: "front", text: "Look straight at the camera" },
  { key: "left", text: "Turn your head slightly to one side" },
  { key: "right", text: "Turn your head slightly to the other side" },
];

const box = { display: "block", width: "100%", boxSizing: "border-box", padding: 12, marginBottom: 12, fontSize: 16 };

const STATUS_TEXT = {
  none: "No face photo saved yet.",
  pending: "Your photo is saved and waiting for a guard to approve it.",
  approved: "Your face photo is approved. You are ready to scan.",
  rejected: "Your photo was not approved. Please take it again.",
};

export default function Enrol() {
  const token = localStorage.getItem("token");
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [consent, setConsent] = useState(false);
  const [shots, setShots] = useState({}); // key -> { blob, url }
  const [serverStatus, setServerStatus] = useState(null);
  const [needLogin, setNeedLogin] = useState(!token);
  const [cameraError, setCameraError] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const nextStep = STEPS.find((s) => !shots[s.key]);
  const allDone = !nextStep;

  // Current status from the server
  useEffect(() => {
    if (!token) return;
    fetch(`${API}/face/status`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => {
        if (r.status === 401) { setNeedLogin(true); return null; }
        return r.json();
      })
      .then((d) => d && setServerStatus(d.status))
      .catch(() => setError("Cannot reach the server"));
  }, [token]);

  // Start the camera only after the person has agreed
  useEffect(() => {
    if (!consent || needLogin) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError("The camera needs a secure (https) page.");
      return;
    }
    let cancelled = false;
    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: "user", width: { ideal: 640 } }, audio: false })
      .then((stream) => {
        if (cancelled) { stream.getTracks().forEach((t) => t.stop()); return; }
        streamRef.current = stream;
        if (videoRef.current) videoRef.current.srcObject = stream;
      })
      .catch(() => setCameraError("Could not open the camera. Please allow camera access in your browser."));
    return () => {
      cancelled = true;
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, [consent, needLogin]);

  function capture() {
    const video = videoRef.current;
    if (!video || !video.videoWidth || !nextStep) return;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext("2d").drawImage(video, 0, 0);
    canvas.toBlob((blob) => {
      if (!blob) return;
      setError("");
      setShots((prev) => ({ ...prev, [nextStep.key]: { blob, url: URL.createObjectURL(blob) } }));
    }, "image/jpeg", 0.9);
  }

  function retake(key) {
    setShots((prev) => {
      const copy = { ...prev };
      if (copy[key]) URL.revokeObjectURL(copy[key].url);
      delete copy[key];
      return copy;
    });
    setError("");
  }

  async function submit() {
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("consent", "true");
      STEPS.forEach((s) => form.append(s.key, shots[s.key].blob, `${s.key}.jpg`));
      const res = await fetch(`${API}/face/enroll`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: form,
      });
      const data = await res.json().catch(() => ({}));
      if (res.status === 401) { setNeedLogin(true); return; }
      if (!res.ok) {
        setError(typeof data.detail === "string" ? data.detail : "Could not save the photos. Please retake them.");
        return;
      }
      setServerStatus(data.status);
      Object.values(shots).forEach((s) => URL.revokeObjectURL(s.url));
      setShots({});
      setConsent(false); // closes the camera and shows the status again
    } catch {
      setError("Cannot reach the server");
    } finally {
      setBusy(false);
    }
  }

  if (needLogin) {
    return (
      <main style={{ maxWidth: 360, margin: "40px auto", padding: 16 }}>
        <h2>Face photo</h2>
        <p>Please log in first.</p>
        <a href="/">Go to login</a>
      </main>
    );
  }

  return (
    <main style={{ maxWidth: 360, margin: "24px auto", padding: 16 }}>
      <h2>Face photo</h2>
      {serverStatus && <p data-testid="status">{STATUS_TEXT[serverStatus]}</p>}

      {!consent && (
        <p>{serverStatus && serverStatus !== "none" ? "To take it again, agree below:" : "To take your photo, agree below:"}</p>
      )}
      <label style={{ display: "flex", gap: 8, marginBottom: 12 }}>
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
        <span>{CONSENT_TEXT}</span>
      </label>

      {consent && (
        <>
          {cameraError ? (
            <p style={{ color: "#c62828" }}>{cameraError}</p>
          ) : (
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              style={{ width: "100%", borderRadius: 8, background: "#000", transform: "scaleX(-1)" }}
            />
          )}

          <p style={{ fontWeight: 600 }}>
            {allDone ? "All 3 photos taken. Check them below." : `Step ${STEPS.indexOf(nextStep) + 1} of 3: ${nextStep.text}`}
          </p>

          <div style={{ display: "flex", gap: 8, marginBottom: 12 }}>
            {STEPS.map((s) => (
              <div key={s.key} style={{ flex: 1, textAlign: "center" }}>
                {shots[s.key] ? (
                  <>
                    <img src={shots[s.key].url} alt={s.key} style={{ width: "100%", borderRadius: 6, transform: "scaleX(-1)" }} />
                    <button type="button" onClick={() => retake(s.key)}>Retake</button>
                  </>
                ) : (
                  <div style={{ aspectRatio: "4 / 3", border: "1px dashed #999", borderRadius: 6 }} />
                )}
              </div>
            ))}
          </div>

          {!allDone && <button style={box} onClick={capture} disabled={!!cameraError}>Take photo</button>}
          {allDone && (
            <button style={box} onClick={submit} disabled={busy}>
              {busy ? "Saving..." : "Save my face photos"}
            </button>
          )}
          {error && <p style={{ color: "#c62828" }} data-testid="error">{error}</p>}
          <p style={{ fontSize: 13, color: "#555" }}>
            Tip: good light on your face, no cap or mask, nobody else in the picture.
          </p>
        </>
      )}
      <p><a href="/">Back</a></p>
    </main>
  );
}
