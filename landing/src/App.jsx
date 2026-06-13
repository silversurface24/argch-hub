import { useState, createContext, useContext, useCallback, useMemo } from 'react'
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import Dashboard from './components/Dashboard.jsx'
import LoginPage from './pages/LoginPage.jsx'
import RegisterPage from './pages/RegisterPage.jsx'

const API_BASE = import.meta.env.VITE_API_BASE || 'https://terra-scanner-api.aekbuffalo.workers.dev'

const AuthContext = createContext(null)

export function useAuth() {
  return useContext(AuthContext)
}

function ProtectedRoute({ children }) {
  const { authed } = useAuth()
  const location = useLocation()

  if (!authed) {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  return children
}

export default function App() {
  const [authed, setAuthed] = useState(false)

  const login = useCallback(() => {
    setAuthed(true)
  }, [])

  const logout = useCallback(() => {
    setAuthed(false)
  }, [])

  const authValue = useMemo(
    () => ({ authed, login, logout }),
    [authed, login, logout]
  )

  return (
    <AuthContext.Provider value={authValue}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route
            path="/*"
            element={
              <ProtectedRoute>
                <Dashboard />
              </ProtectedRoute>
            }
          />
        </Routes>
      </BrowserRouter>
    </AuthContext.Provider>
  )
}
