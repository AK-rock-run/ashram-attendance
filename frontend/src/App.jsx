
import { useState } from 'react'
import './App.css'

function App() {
  const [form, setForm] = useState({
    name: '',
    phone: '',
    userType: 'Ashramite',
    building: '',
    room: '',
    stayStart: '',
    stayEnd: '',
  })

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value })
  }

  // function handleSubmit(e) {
  //   e.preventDefault()
  //   alert('Registration form submitted! Backend connection is coming next.')
  // }

async function handleSubmit(e) {
  e.preventDefault()

  try {
    const response = await fetch('http://127.0.0.1:8000/register', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(form),
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || 'Registration failed')
    }

    alert('Registration successful!')
    console.log('Server response:', data)

  } catch (error) {
    alert('Error: ' + error.message)
  }
}


  return (
    <div className="app">
      <header>
        <h2>Ashram Attendance</h2>
        <span>QR Based Check-in System</span>
      </header>

      <main>
        <div className="card">
          <h1>Welcome</h1>
          <p>Register to use the Ashram Attendance System.</p>

          <form onSubmit={handleSubmit}>
            <label>Full Name</label>
            <input name="name" value={form.name} onChange={handleChange}
              placeholder="Enter your full name" required />

            <label>Phone Number</label>
            <input name="phone" type="tel" value={form.phone}
              onChange={handleChange} placeholder="Enter phone number"
              pattern="[0-9]{10}" required />

            <label>User Type</label>
            <select name="userType" value={form.userType} onChange={handleChange}>
              <option>Ashramite</option>
              <option>Stay Guest</option>
            </select>

            <label>Building</label>
            <input name="building" value={form.building}
              onChange={handleChange} placeholder="Enter building name" required />

            <label>Room Number</label>
            <input name="room" value={form.room} onChange={handleChange}
              placeholder="Enter room number" required />

            <label>Stay Start Date</label>
            <input name="stayStart" type="date" value={form.stayStart}
              onChange={handleChange} required />

            <label>Stay End Date</label>
            <input name="stayEnd" type="date" value={form.stayEnd}
              onChange={handleChange} required />

            <button type="submit">Register</button>
          </form>
        </div>
      </main>

      <footer>
        Ashram Attendance System © 2026
      </footer>
    </div>
  )
}

export default App
