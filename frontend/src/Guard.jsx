import { useCallback, useEffect, useState } from "react";

const API = "http://127.0.0.1:8000";
const TOKEN_KEY = "guardToken"; // separate from the member token

const btn = { padding: "10px 14px", fontSize: 16, marginRight: 8, marginTop: 8 };
const input = { display: "block", width: "100%", boxSizing: "border-box", padding: 12, marginBottom: 12, fontSize: 16 };
const card = { border: "1px solid #ccc", borderRadius: 8, padding: 12, marginBottom: 12, textAlign: "left" };

async function api(path, token, options = {}) {
  const res = await fetch(`${API}${path}`, {
    ...options,
    headers: { ...(options.body ? { "Content-Type": "application/json" } : {}), Authorization: `Bearer ${token}` },
  });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401) throw Object.assign(new Error("Please log in again"), { expired: true });
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Something went wrong");
  return data;
}

// Photos need the login token, so they are fetched and shown from memory
function SecurePhoto({ path, token, label }) {
  const [url, setUrl] = useState(null);
  useEffect(() => {
    let alive = true;
    let objectUrl = null;
    fetch(`${API}${path}`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.blob() : null))
      .then((b) => {
        if (b && alive) { objectUrl = URL.createObjectURL(b); setUrl(objectUrl); }
      })
      .catch(() => {});
    return () => { alive = false; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [path, token]);
  if (!url) return <p style={{ fontSize: 13, color: "#666" }}>{label}: no photo</p>;
  return <img src={url} alt={label} style={{ width: "100%", maxWidth: 240, borderRadius: 6, display: "block" }} />;
}

function Flags({ token, onExpired }) {
  const [flags, setFlags] = useState(null);
  const [notes, setNotes] = useState({});
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api("/guard/flags", token).then(setFlags).catch((e) => (e.expired ? onExpired() : setError(e.message)));
  }, [token, onExpired]);
  useEffect(() => {
    load();
    const t = setInterval(load, 30000);
    return () => clearInterval(t);
  }, [load]);

  async function resolve(id, outcome) {
    setError("");
    try {
      await api(`/guard/flags/${id}/resolve`, token, { method: "POST", body: JSON.stringify({ outcome, note: notes[id] || "" }) });
      load();
    } catch (e) { e.expired ? onExpired() : setError(e.message); }
  }

  if (!flags) return <p>{error || "Loading..."}</p>;
  return (
    <>
      {error && <p style={{ color: "#c62828" }}>{error}</p>}
      {flags.length === 0 && <p>No open flags. All clear.</p>}
      {flags.map((f) => (
        <div key={f.flag_id} style={card}>
          <b>{f.name}</b> ({f.hr_id}) {f.room_no && `· Room ${f.room_no}`}
          <div>{f.building} · {f.direction} · {new Date(f.created_at).toLocaleString()}</div>
          <div style={{ color: "#b26a00", margin: "6px 0" }}>{f.reason}{f.level > 1 ? ` (level ${f.level})` : ""}</div>
          {f.face_score !== null && <div style={{ fontSize: 13 }}>Face score: {f.face_score}</div>}
          {f.has_scan_photo && <SecurePhoto path={`/guard/scan/${f.scan_id}/photo`} token={token} label="Scan" />}
          <input style={{ ...input, marginTop: 8, marginBottom: 0 }} placeholder="Note (optional)" maxLength={200}
            value={notes[f.flag_id] || ""} onChange={(e) => setNotes({ ...notes, [f.flag_id]: e.target.value })} />
          <button style={btn} onClick={() => resolve(f.flag_id, "ok")}>It is fine</button>
          <button style={btn} onClick={() => resolve(f.flag_id, "escalate")}>Send higher</button>
        </div>
      ))}
    </>
  );
}

function Faces({ token, onExpired }) {
  const [list, setList] = useState(null);
  const [error, setError] = useState("");
  const load = useCallback(() => {
    api("/guard/faces/pending", token).then(setList).catch((e) => (e.expired ? onExpired() : setError(e.message)));
  }, [token, onExpired]);
  useEffect(load, [load]);

  async function decide(id, decision) {
    setError("");
    try { await api(`/guard/faces/${id}/${decision}`, token, { method: "POST" }); load(); }
    catch (e) { e.expired ? onExpired() : setError(e.message); }
  }

  if (!list) return <p>{error || "Loading..."}</p>;
  return (
    <>
      {error && <p style={{ color: "#c62828" }}>{error}</p>}
      {list.length === 0 && <p>No faces waiting for approval.</p>}
      {list.map((m) => (
        <div key={m.member_id} style={card}>
          <b>{m.name}</b> ({m.hr_id}) {m.room_no && `· Room ${m.room_no}`}
          <p style={{ fontSize: 13, margin: "4px 0 8px" }}>Check that the photo is a clear face of the person standing in front of you.</p>
          <SecurePhoto path={`/guard/faces/${m.member_id}/photo`} token={token} label="Face" />
          <button style={btn} onClick={() => decide(m.member_id, "approve")}>Approve</button>
          <button style={btn} onClick={() => decide(m.member_id, "reject")}>Reject</button>
        </div>
      ))}
    </>
  );
}

export default function Guard() {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [who, setWho] = useState(null);
  const [tab, setTab] = useState("flags");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const logout = useCallback(() => { localStorage.removeItem(TOKEN_KEY); setToken(null); setWho(null); }, []);
  const expired = useCallback(() => { logout(); setError("Please log in again"); }, [logout]);

  useEffect(() => {
    if (!token) return;
    api("/guard/me", token).then(setWho).catch(() => logout());
  }, [token, logout]);

  async function login(e) {
    e.preventDefault();
    setBusy(true); setError("");
    try {
      const res = await fetch(`${API}/guard/login`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username, password }) });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Check your username and password");
      localStorage.setItem(TOKEN_KEY, data.token);
      setToken(data.token); setPassword("");
    } catch (err) {
      setError(err instanceof TypeError ? "Cannot reach the server" : err.message);
    } finally { setBusy(false); }
  }

  const wrap = { maxWidth: 440, margin: "24px auto", padding: 16 };
  if (!token) {
    return (
      <main style={wrap}>
        <form onSubmit={login}>
          <h2>Guard login</h2>
          <input style={input} placeholder="Username" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} required />
          <input style={input} placeholder="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          <button style={{ ...btn, width: "100%" }} disabled={busy}>{busy ? "Please wait..." : "Log in"}</button>
          {error && <p style={{ color: "#c62828" }}>{error}</p>}
        </form>
      </main>
    );
  }
  return (
    <main style={wrap}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h2 style={{ margin: 0 }}>{who ? `${who.name} (${who.role})` : "..."}</h2>
        <button style={btn} onClick={logout}>Log out</button>
      </div>
      <div style={{ margin: "12px 0" }}>
        <button style={{ ...btn, fontWeight: tab === "flags" ? 700 : 400 }} onClick={() => setTab("flags")}>Flags</button>
        <button style={{ ...btn, fontWeight: tab === "faces" ? 700 : 400 }} onClick={() => setTab("faces")}>Face approvals</button>
      </div>
      {tab === "flags" ? <Flags token={token} onExpired={expired} /> : <Faces token={token} onExpired={expired} />}
    </main>
  );
}
