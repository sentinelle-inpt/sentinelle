import { lookup } from "node:dns/promises";
import { BlockList, isIP } from "node:net";

const blocked = new BlockList();
for (const [net, bits] of [["0.0.0.0", 8], ["10.0.0.0", 8], ["100.64.0.0", 10], ["127.0.0.0", 8], ["169.254.0.0", 16], ["172.16.0.0", 12], ["192.168.0.0", 16], ["224.0.0.0", 3]] as const) blocked.addSubnet(net, bits, "ipv4");
for (const [net, bits] of [["::", 127], ["fc00::", 7], ["fe80::", 10], ["ff00::", 8]] as const) blocked.addSubnet(net, bits, "ipv6");

export const hostOf = (url: string) => new URL(url).hostname.replace(/^www\./, "");

/** A public web address, or an error that says what is wrong. */
export async function publicUrl(input: string): Promise<string> {
  const text = input.trim();
  let url: URL;
  try {
    url = new URL(/^[a-z][a-z0-9+.-]*:/i.test(text) ? text : `https://${text}`);
  } catch {
    throw new Error(`“${text}” is not a web address. Use the form https://your-site.com.`);
  }
  if (url.protocol !== "https:" && url.protocol !== "http:") throw new Error(`“${text}” must start with https:// or http://.`);
  const host = url.hostname.replace(/^\[|\]$/g, "");
  const isPrivate = (ip: string) => blocked.check(ip, isIP(ip) === 6 ? "ipv6" : "ipv4");
  if (isIP(host) ? isPrivate(host) : !host.includes(".") || /\.(local|internal|localhost|home|lan)$/i.test(host)) {
    throw new Error(`“${host}” is a private address. Use a public website.`);
  }
  let found;
  try {
    found = await lookup(host, { all: true });
  } catch (e) {
    throw new Error(`“${host}” can’t be found (${(e as NodeJS.ErrnoException).code}). Check the spelling.`);
  }
  if (found.some((a) => isPrivate(a.address))) throw new Error(`“${host}” points to a private address. Use a public website.`);
  url.username = url.password = url.hash = "";
  return url.href;
}
