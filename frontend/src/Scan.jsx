import { useEffect, useRef, useState } from "react";

const API = "http://127.0.0.1:8000";
const box = { display: "block", width: "100%", boxSizing: "border-box", padding: 14, marginBottom: 12, fontSize: 18 };

// Opened from the building QR code: /scan?b=<building id>
export default function Scan() {
  const token = localStorage.getItem("token");
  const buildingId = new URLSearchParams(window.location.search).get("b");
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const [needLogin, setNeedLogin] = useState(!token);
  const [cameraError, setCameraError] = useState("");
  const [place, setPlace] = useState(null); // { latitude, longitude, accuracy_m }
  const [placeError, setPlaceError] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  function goLogin() {
    sessionStorage.setItem("returnTo", window.location.pathname + window.location.search);
    window.location.href = "/";
  }

  function startLocation() {
    setPlaceError("");
    if (!navigator.geolocation) { setPlaceError("This phone cannot share its location."); return; }
    navigator.geolocation.getCurrentPosition(
      (p) => setPlace({ latitude: p.coords.latitude, longitude: p.coords.longitude, accuracy_m: p.coords.accuracy }),
      () => setPlaceError("Location is off. Please allow location access so we know you are at the building."),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    );
  }

  // Camera + location as soon as the page opens (only when logged in and not showing a result)
  useEffect(() => {
    if (needLogin || result) return;
    startLocation();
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
  }, [needLogin, result]);

  async function scan() {
    const video = videoRef.current;
    if (!video || !video.videoWidth) { setError("Camera is not ready yet."); return; }
    setBusy(true);
    setError("");
    try {
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      canvas.getContext("2d").drawImage(video, 0, 0);
      const blob = await new Promise((r) => canvas.toBlob(r, "image/jpeg", 0.9));
      const form = new FormData();
      form.append("photo", blob, "scan.jpg");
      if (place) {
        form.append("latitude", place.latitude);
        form.append("longitude", place.longitude);
        form.append("accuracy_m", place.accuracy_m);
      }
      if (buildingId) form.append("building_id", buildingId);
      const res = await fetch(`${API}/checkin`, { method: "POST", headers: { Authorization: `Bearer ${token}` }, body: form });
      const data = await res.json().catch(() => ({}));
      if (res.status === 401) { setNeedLogin(true); return; }
      if (!res.ok) {
        setError(typeof data.detail === "string" ? data.detail : "Could not scan. Please try again.");
        return;
      }
      setResult(data);
    } catch {
      setError("Cannot reach the server");
    } finally {
      setBusy(false);
    }
  }

  async function notRight() {
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`${API}/checkin/${result.scan_id}/correct`, { method: "POST", headers: { Authorization: `Bearer ${token}` } });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) { setError(typeof data.detail === "string" ? data.detail : "Could not change it."); return; }
      setResult({ ...result, direction: data.direction });
    } catch {
      setError("Cannot reach the server");
    } finally {
      setBusy(false);
    }
  }

  const wrap = { maxWidth: 380, margin: "24px auto", padding: 16, textAlign: "center" };

  if (needLogin) {
    return (
      <main style={wrap}>
        <h2>Ashram check-in</h2>
        <p>Please log in first.</p>
        <button style={box} onClick={goLogin}>Log in</button>
      </main>
    );
  }

  if (result) {
    const flagged = result.status === "flagged";
    return (
      <main style={wrap}>
        <h2>{result.name}</h2>
        <p style={{ fontSize: 56, margin: "8px 0", fontWeight: 700, color: result.direction === "IN" ? "#2e7d32" : "#1565c0" }}>
          {result.direction}
        </p>
        <p>{new Date(result.scanned_at).toLocaleString()}</p>
        {flagged ? (
          <p style={{ color: "#b26a00" }}>Recorded. A guard will check this entry ({result.flags.join(", ")}).</p>
        ) : (
          <p style={{ color: "#2e7d32" }}>Recorded. Thank you.</p>
        )}
        {error && <p style={{ color: "#c62828" }}>{error}</p>}
        <button style={box} onClick={notRight} disabled={busy}>Not right? Switch to {result.direction === "IN" ? "OUT" : "IN"}</button>
        <button style={box} onClick={() => { setResult(null); setError(""); }}>Done</button>
      </main>
    );
  }

  return (
    <main style={wrap}>
      <h2>Scan your face</h2>
      {cameraError ? (
        <p style={{ color: "#c62828" }}>{cameraError}</p>
      ) : (
        <video ref={videoRef} autoPlay playsInline muted style={{ width: "100%", borderRadius: 8, background: "#000", transform: "scaleX(-1)" }} />
      )}
      <p style={{ fontSize: 14 }}>
        {place ? `Location found (about ${Math.round(place.accuracy_m)} m)` : placeError || "Finding your location..."}
      </p>
      {placeError && <button style={box} onClick={startLocation}>Try location again</button>}
      {error && <p style={{ color: "#c62828" }}>{error}</p>}
      <button style={box} onClick={scan} disabled={busy || !!cameraError}>{busy ? "Please wait..." : "Scan"}</button>
    </main>
  );
}
