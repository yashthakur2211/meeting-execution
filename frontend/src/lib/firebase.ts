import { initializeApp, type FirebaseApp } from 'firebase/app'
import {
  getAuth,
  GoogleAuthProvider,
  OAuthProvider,
  signInWithPopup,
  signOut,
  type Auth,
  type UserCredential,
} from 'firebase/auth'

const apiKey     = import.meta.env.VITE_FIREBASE_API_KEY     as string | undefined
const authDomain = import.meta.env.VITE_FIREBASE_AUTH_DOMAIN as string | undefined
const projectId  = import.meta.env.VITE_FIREBASE_PROJECT_ID  as string | undefined
const appId      = import.meta.env.VITE_FIREBASE_APP_ID      as string | undefined

const isConfigured = Boolean(apiKey && authDomain && projectId && appId)

let firebaseApp:  FirebaseApp | null = null
let firebaseAuth: Auth | null = null

if (isConfigured) {
  firebaseApp  = initializeApp({ apiKey, authDomain, projectId, appId })
  firebaseAuth = getAuth(firebaseApp)
}

const googleProvider = new GoogleAuthProvider()
googleProvider.addScope('email')
googleProvider.addScope('profile')

const appleProvider = new OAuthProvider('apple.com')
appleProvider.addScope('email')
appleProvider.addScope('name')

/** Sign in with Google popup. Returns Firebase UserCredential. */
export async function signInWithGoogle(): Promise<UserCredential> {
  if (!firebaseAuth) throw new Error('Firebase not configured. Add VITE_FIREBASE_* to .env.local')
  return signInWithPopup(firebaseAuth, googleProvider)
}

/** Sign in with Apple popup. Returns Firebase UserCredential. */
export async function signInWithApple(): Promise<UserCredential> {
  if (!firebaseAuth) throw new Error('Firebase not configured. Add VITE_FIREBASE_* to .env.local')
  return signInWithPopup(firebaseAuth, appleProvider)
}

/** Get the Firebase ID token for the current user. */
export async function getFirebaseToken(): Promise<string | null> {
  return firebaseAuth?.currentUser?.getIdToken() ?? null
}

export { signOut, firebaseApp, firebaseAuth, isConfigured }
