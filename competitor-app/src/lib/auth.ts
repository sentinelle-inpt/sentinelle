// Accounts kept in the local database. Passwords are hashed; the browser only holds a random session token.
import { createHash, randomBytes, scrypt, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { all, currentBusiness, db, now, type Business } from "./db.ts";

const COOKIE = "session", DAYS = 30;
const sha = (token: string) => createHash("sha256").update(token).digest("hex");
const derive = (password: string, salt: Buffer) => new Promise<Buffer>((ok, bad) => scrypt(password, salt, 64, { N: 2 ** 15, r: 8, p: 1, maxmem: 2 ** 26 }, (e, key) => (e ? bad(e) : ok(key))));

export type User = { id: number; email: string };

/** Creates the account, or returns null if the email is already used. */
export async function register(email: string, password: string): Promise<User | null> {
  const salt = randomBytes(16), key = await derive(password, salt);
  const { changes, lastInsertRowid } = db().prepare("INSERT INTO user (email, password, created_at) VALUES (?, ?, ?) ON CONFLICT DO NOTHING")
    .run(email, `${salt.toString("hex")}:${key.toString("hex")}`, now());
  return changes ? { id: Number(lastInsertRowid), email } : null;
}

export async function checkPassword(email: string, password: string): Promise<User | null> {
  const user = all<User & { password: string }>("SELECT * FROM user WHERE email = ?", email)[0];
  const [salt, key] = (user?.password ?? `${"0".repeat(32)}:${"0".repeat(128)}`).split(":").map((x) => Buffer.from(x, "hex"));
  const same = timingSafeEqual(await derive(password, salt), key);
  return user && same ? { id: user.id, email: user.email } : null;
}

export async function openSession(user: User): Promise<void> {
  const token = randomBytes(32).toString("base64url"), expires = new Date(Date.now() + DAYS * 86_400_000);
  db().prepare("DELETE FROM session WHERE expires_at < ?").run(now());
  db().prepare("INSERT INTO session (token_hash, user_id, expires_at) VALUES (?, ?, ?)").run(sha(token), user.id, expires.toISOString());
  (await cookies()).set(COOKIE, token, { httpOnly: true, sameSite: "lax", path: "/", expires }); // not `secure`: the app runs on http://localhost
}

export async function closeSession(): Promise<void> {
  const jar = await cookies(), token = jar.get(COOKIE)?.value;
  if (token) db().prepare("DELETE FROM session WHERE token_hash = ?").run(sha(token));
  jar.delete(COOKIE);
}

export async function currentUser(): Promise<User | null> {
  const token = (await cookies()).get(COOKIE)?.value;
  if (!token) return null;
  return all<User>("SELECT u.id, u.email FROM session s JOIN user u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires_at > ?", sha(token), now())[0] ?? null;
}

/** Every private page and action starts here. */
export async function requireUser(): Promise<User> {
  return (await currentUser()) ?? redirect("/login");
}

export async function requireBusiness(): Promise<Business> {
  return currentBusiness((await requireUser()).id) ?? redirect("/setup");
}
