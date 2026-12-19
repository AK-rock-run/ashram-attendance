
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import './index.css'
import App from './App.jsx'
import Login from './login.jsx'
import Enrol from "./Enrol.jsx";
import Scan from "./Scan.jsx";
import Guard from "./Guard.jsx";

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Login />} />
        <Route path="/register" element={<App />} />
        <Route path="/enrol" element={<Enrol />} />
        <Route path="/scan" element={<Scan />} />
        <Route path="/guard" element={<Guard />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
