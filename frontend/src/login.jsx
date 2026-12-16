import { useEffect, useState } from "react";

const API = "http://127.0.0.1:8000";
const box = { display: "block", width: "100%", boxSizing: "border-box", padding: 12, marginBottom: 12, fontSize: 16 };

async function getJson(path, token) {
  const res = await fetch(`${API}${path}`, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error("Please log in again");
  return res.json();
}

export default function Login() {
  const [mobile, setMobile] = useState("");
  const [password, setPassword] = useState("");
  const [member, setMember] = useState(null);
  const [face, setFace] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function load(token) {
    const me = await getJson("/me", token);
    let status = "none";
    try {
      status = (await getJson("/face/status", token)).status;
    } catch {
      /* keep "none" */
    }
    setMember(me);
    setFace(status);
  }

  // Stay logged in on this device
  useEffect(() => {
    const token = localStorage.getItem("token");
    if (token) load(token).catch(() => localStorage.removeItem("token"));
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res = await fetch(`${API}/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mobile, password }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(typeof data.detail === "string" ? data.detail : "Check your mobile number and password");
      }
      localStorage.setItem("token", data.token);
      await load(data.token);
      setPassword("");
    } catch (err) {
      setError(err instanceof TypeError ? "Cannot reach the server" : err.message);
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    localStorage.removeItem("token");
    setMember(null);
    setFace(null);
  }

  return (
    <main style={{ maxWidth: 360, margin: "40px auto", padding: 16 }}>
      {member ? (
        <>
          <h2>Welcome, {member.name}</h2>
          <p>Building: {member.building}</p>
          <p>Room: {member.room_no}</p>
          {(face === "none" || face === "rejected") && (
            <p>
              {face === "rejected" ? "Your photos were not accepted. " : "Your face is not registered yet. "}
              <a href="/enrol">Register your face</a>
            </p>
          )}
          {face === "pending" && <p>Your photos are waiting for a guard to approve them.</p>}
          {face === "approved" && <p>Ready to scan.</p>}
          <button style={box} onClick={logout}>Log out</button>
        </>
      ) : (
        <form onSubmit={handleSubmit}>
          <h2>Ashram check-in</h2>
          <p>Use the same mobile number and password as your volunteer login.</p>
          <input style={box} placeholder="Mobile number" type="tel" inputMode="numeric" autoComplete="username" value={mobile} onChange={(e) => setMobile(e.target.value)} required />
          <input style={box} placeholder="Password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          <button style={box} disabled={busy}>{busy ? "Please wait..." : "Log in"}</button>
          {error && <p style={{ color: "#c62828" }}>{error}</p>}
        </form>
      )}
    </main>
  );
}
