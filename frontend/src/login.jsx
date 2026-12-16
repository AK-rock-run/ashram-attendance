
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

const API = "http://127.0.0.1:8000";

const box = {
  display: "block",
  width: "100%",
  boxSizing: "border-box",
  padding: 12,
  marginBottom: 12,
  fontSize: 16,
};

async function getMe(token) {
  const res = await fetch(`${API}/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error("Please log in again");
  return res.json();
}

export default function Login() {
  const [hrId, setHrId] = useState("");
  const [pin, setPin] = useState("");
  const [member, setMember] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (token) {
      getMe(token)
        .then(setMember)
        .catch(() => localStorage.removeItem("token"));
    }
  }, []);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);

    try {
      const res = await fetch(`${API}/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ hr_id: hrId, pin }),
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Check your ID and PIN"
        );
      }

      localStorage.setItem("token", data.token);
      setMember(await getMe(data.token));
      setPin("");
    } catch (err) {
      setError(
        err instanceof TypeError
          ? "Cannot reach the server"
          : err.message
      );
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    localStorage.removeItem("token");
    setMember(null);
  }
 
  return (
    <main style={{ maxWidth: 360, margin: "40px auto", padding: 16 }}>
      {member ? (
        <>
          <h2>Welcome, {member.name}</h2>
          <p>ID: {member.hr_id}</p>
          <p>Room: {member.room_no}</p>
          <p><a href="/enrol">Set up my face photo</a></p>
          <button style={box} onClick={logout}>Log out</button>
        </>
      ) : (
        <form onSubmit={handleSubmit}>
          <h2>Ashram check-in</h2>

          <input
            style={box}
            placeholder="ID"
            value={hrId}
            onChange={(e) => setHrId(e.target.value)}
            required
          />

          <input
            style={box}
            placeholder="PIN"
            type="password"
            inputMode="numeric"
            minLength={4}
            value={pin}
            onChange={(e) => setPin(e.target.value)}
            required
          />

          <button style={box} disabled={busy}>
            {busy ? "Please wait..." : "Log in"}
          </button>

          {error && <p style={{ color: "#c62828" }}>{error}</p>}

          <p>New registration? <Link to="/register">Register here</Link></p>
        </form>
      )}
    </main>
  );
}
