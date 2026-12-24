import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import {
  GoogleAuthProvider,
  signInWithPopup,
  signOut,
} from 'firebase/auth';
import { authApi } from '../services/endpoints';
import { firebaseAuth, firebaseConfigError, googleProvider } from '../services/firebase';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('diaspark_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(true);

  const refreshProfile = useCallback(async () => {
    const token = localStorage.getItem('diaspark_access_token');
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const res = await authApi.me();
      setUser(res.data);
      localStorage.setItem('diaspark_user', JSON.stringify(res.data));
    } catch {
      localStorage.removeItem('diaspark_access_token');
      localStorage.removeItem('diaspark_refresh_token');
      localStorage.removeItem('diaspark_user');
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  useEffect(() => {
    const handleStorageChange = (event) => {
      if (event.key === 'diaspark_access_token' && !event.newValue) {
        setUser(null);
        setLoading(false);
      }
    };
    window.addEventListener('storage', handleStorageChange);
    return () => window.removeEventListener('storage', handleStorageChange);
  }, []);

  const storeBackendSession = (res) => {
    const { access_token, refresh_token, user: loggedUser } = res.data;
    localStorage.setItem('diaspark_access_token', access_token);
    if (refresh_token) {
      localStorage.setItem('diaspark_refresh_token', refresh_token);
    }
    localStorage.setItem('diaspark_user', JSON.stringify(loggedUser));
    setUser(loggedUser);
    return loggedUser;
  };

  const login = async (email, password, portal = null) => {
    const res = await authApi.login({ email, password, ...(portal ? { portal } : {}) });
    return storeBackendSession(res);
  };

  const completeGoogleLogin = async (firebaseUser, portal = null, googleAccessToken = null) => {
    try {
      const idToken = await firebaseUser.getIdToken();
      const res = await authApi.loginWithFirebase({
        id_token: idToken,
        ...(googleAccessToken ? { google_access_token: googleAccessToken } : {}),
        ...(portal ? { portal } : {}),
      });
      if (res.data.registration_required) {
        // Store the Google email so the registration page can pre-fill it
        sessionStorage.setItem('diaspark_google_reg_email', res.data.email || '');
        return { registrationRequired: true, googleAccessToken };
      }
      return storeBackendSession(res);
    } catch (error) {
      if (firebaseAuth) {
        try {
          await signOut(firebaseAuth);
        } catch (signOutError) {
          console.error('Unable to clear Firebase session after backend login failed', signOutError);
        }
      }
      throw error;
    }
  };

  const loginWithGoogle = async (portal = null) => {
    if (!firebaseAuth || !googleProvider) {
      throw new Error(
        firebaseConfigError || 'Google sign-in is not configured in this build.'
      );
    }
    const credential = await signInWithPopup(firebaseAuth, googleProvider);
    const googleCredential = GoogleAuthProvider.credentialFromResult(credential);
    return completeGoogleLogin(
      credential.user,
      portal,
      googleCredential?.accessToken || null,
    );
  };

  const logout = async () => {
    try {
      await authApi.logout();
    } catch {
      // Ignore network errors during logout cleanup
    } finally {
      try {
        if (firebaseAuth) {
          await signOut(firebaseAuth);
        }
      } finally {
        localStorage.removeItem('diaspark_access_token');
        localStorage.removeItem('diaspark_refresh_token');
        localStorage.removeItem('diaspark_user');
        setUser(null);
      }
    }
  };

  return (
    <AuthContext.Provider
      value={{ user, loading, login, loginWithGoogle, logout, refreshProfile }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
