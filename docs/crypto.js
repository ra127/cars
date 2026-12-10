// Shared crypto helpers. The data file is encrypted with a fresh AES-256-GCM key each week;
// that key is wrapped with an RSA-OAEP public key. The matching private key is stored in
// keys.json, itself encrypted with a key derived from your passphrase (PBKDF2-SHA256).
// So the weekly update needs no secret, and only your passphrase unlocks the page.
const b64 = {
  enc: buf => btoa(String.fromCharCode(...new Uint8Array(buf))),
  dec: s => Uint8Array.from(atob(s), c => c.charCodeAt(0))
};
const ITER = 600000;

async function passKey(pass, salt, usage) {
  const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(pass.normalize('NFC')), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey({name: 'PBKDF2', hash: 'SHA-256', salt, iterations: ITER}, base, {name: 'AES-GCM', length: 256}, false, usage);
}

async function unlockPrivateKey(keys, pass) {
  const k = await passKey(pass, b64.dec(keys.wrapped.salt), ['decrypt']);
  const pkcs8 = await crypto.subtle.decrypt({name: 'AES-GCM', iv: b64.dec(keys.wrapped.iv)}, k, b64.dec(keys.wrapped.ct));
  return crypto.subtle.importKey('pkcs8', pkcs8, {name: 'RSA-OAEP', hash: 'SHA-256'}, false, ['decrypt']);
}

async function decryptData(priv, blob) {
  const raw = await crypto.subtle.decrypt({name: 'RSA-OAEP'}, priv, b64.dec(blob.ek));
  const aes = await crypto.subtle.importKey('raw', raw, 'AES-GCM', false, ['decrypt']);
  const pt = await crypto.subtle.decrypt({name: 'AES-GCM', iv: b64.dec(blob.iv)}, aes, b64.dec(blob.ct));
  return JSON.parse(new TextDecoder().decode(pt));
}

// Trusted device: the unlocked private key is kept in this browser as a non-extractable key,
// so it can be used here but never read out, even by scripts.
const store = {
  db: () => new Promise((res, rej) => { const r = indexedDB.open('invest-dash', 1); r.onupgradeneeded = () => r.result.createObjectStore('k'); r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); }),
  async get() { try { const db = await this.db(); return await new Promise(res => { const q = db.transaction('k').objectStore('k').get('priv'); q.onsuccess = () => res(q.result || null); q.onerror = () => res(null); }); } catch { return null; } },
  async put(v) { try { const db = await this.db(); await new Promise(res => { const t = db.transaction('k', 'readwrite'); t.objectStore('k').put(v, 'priv'); t.oncomplete = res; t.onerror = res; }); } catch {} },
  async clear() { try { const db = await this.db(); await new Promise(res => { const t = db.transaction('k', 'readwrite'); t.objectStore('k').delete('priv'); t.oncomplete = res; t.onerror = res; }); } catch {} }
};
