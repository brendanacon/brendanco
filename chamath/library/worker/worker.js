/* Holds one encrypted blob of reading progress so it follows the reader between
   devices. It never sees the library key and cannot read what it stores. */
import { DurableObject } from 'cloudflare:workers';
const MAX = 200_000;

export class Shelf extends DurableObject {
  async read() { return (await this.ctx.storage.get('s')) || { rev: 0, blob: null }; }
  /* Compare and swap: a device that is behind gets the current copy back to merge. */
  async write(rev, blob) {
    const now = await this.read();
    if (rev !== now.rev) return { ok: false, ...now };
    await this.ctx.storage.put('s', { rev: now.rev + 1, blob });
    return { ok: true, rev: now.rev + 1 };
  }
}

const hex = async s => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))].map(b => b.toString(16).padStart(2, '0')).join('');

export default {
  async fetch(req, env) {
    const origin = req.headers.get('origin') || '', ok = env.ORIGINS.split(',').includes(origin);
    const say = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json', 'cache-control': 'no-store', vary: 'origin', ...(ok && { 'access-control-allow-origin': origin }) } });
    const id = new URL(req.url).pathname.slice(1);
    /* Only this library's own id is accepted, so nobody else can store things here. */
    if (!/^[0-9a-f]{64}$/.test(id) || await hex(id) !== env.ALLOW) return say({ error: 'not found' }, 404);
    const shelf = env.SHELF.get(env.SHELF.idFromName(id));
    if (req.method === 'GET') return say(await shelf.read());
    /* Posted as plain text, which browsers send without a preflight, even while a page closes. */
    if (req.method !== 'POST') return say({ error: 'method' }, 405);
    const text = await req.text();
    if (text.length > MAX) return say({ error: 'too big' }, 413);
    let b; try { b = JSON.parse(text); } catch { return say({ error: 'bad json' }, 400); }
    if (!Number.isInteger(b?.rev) || typeof b.blob !== 'string' || !/^[\w+/=]+$/.test(b.blob)) return say({ error: 'bad body' }, 400);
    const r = await shelf.write(b.rev, b.blob);
    return say(r, r.ok ? 200 : 409);
  },
};
