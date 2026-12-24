// Makes the starting data of the containers: node docker/snapshot.mjs. Login sessions are left out, and the weekly scan is off.
import { rmSync } from "node:fs";
import { DatabaseSync } from "node:sqlite";
const to = "docker/seed/app.db";
rmSync(to, { force: true });
new DatabaseSync("data/app.db", { readOnly: true }).exec(`VACUUM INTO '${to}'`);
const d = new DatabaseSync(to);
d.exec("DELETE FROM session; UPDATE business SET auto_scan = 0; VACUUM;");
console.log("Snapshot ready:", d.prepare("SELECT (SELECT count(*) FROM scan) AS scans, (SELECT count(*) FROM page) AS pages").get());
d.close();
